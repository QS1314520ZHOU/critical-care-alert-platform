"""PostgreSQL monitoring queries. Uses session_factory for concurrency safety."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import case, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ...application.monitoring_query_service import (
    MonitoringDashboardResult,
    MonitoringEvent,
    MonitoringPatientCard,
    MonitoringSummary,
    compute_freshness,
)
from .models import ClinicalDataItemRow, ClinicalTaskRow, RiskEventRow

# Duplicate constants to avoid private-import pyright errors
_SEVERITY_TO_RISK: dict[str, str] = {
    "critical": "high",
    "high": "high",
    "warning": "medium",
    "info": "low",
    "ungraded": "unknown",
}

_STATUS_ACTIONS: dict[str, tuple[str, ...]] = {
    "open": ("acknowledge",),
    "acknowledged": ("start_assessment",),
    "assessing": ("record_action",),
    "action_in_progress": ("schedule_review",),
    "pending_review": ("complete_review",),
}

_NON_TERMINAL = ("open", "acknowledged", "assessing", "action_in_progress", "pending_review")
_OPEN_TASK = ("pending", "assigned", "in_progress", "overdue", "escalated")


class PostgreSQLMonitoringQueryService:
    """PostgreSQL monitoring query service.

    Accepts async_sessionmaker; each query creates its own session.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession], clock: Any) -> None:
        self._session_factory = session_factory
        self._clock = clock

    def _now(self) -> datetime:
        return self._clock.now()

    async def get_summary(self, organization_id: str, facility_id: str) -> MonitoringSummary:
        now = self._now()
        async with self._session_factory() as session:
            return await self._compute_summary(session, organization_id, facility_id, now)

    async def get_dashboard(
        self,
        organization_id: str,
        facility_id: str,
        *,
        ward: str | None = None,
        risk_level: str | None = None,
        event_status: str | None = None,
        freshness: str | None = None,
        sort_by: str = "risk",
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 20,
    ) -> MonitoringDashboardResult:
        now = self._now()
        page_size = min(page_size, 100)
        page = max(page, 1)

        async with self._session_factory() as session:
            summary = await self._compute_summary(session, organization_id, facility_id, now)

            event_filters = [
                RiskEventRow.organization_id == organization_id,
                RiskEventRow.status.in_(_NON_TERMINAL),
            ]
            if facility_id:
                event_filters.append(RiskEventRow.facility_id == facility_id)

            sev_rank = case(
                (RiskEventRow.severity == "critical", 4),
                (RiskEventRow.severity == "high", 3),
                (RiskEventRow.severity == "warning", 2),
                (RiskEventRow.severity == "info", 1),
                else_=0,
            )

            ranked = (
                select(
                    RiskEventRow.patient_id,
                    RiskEventRow.encounter_id,
                    RiskEventRow.facility_id,
                    RiskEventRow.dept_code,
                    RiskEventRow.bed_code,
                    RiskEventRow.severity,
                    RiskEventRow.status,
                    RiskEventRow.risk_score,
                    RiskEventRow.event_type,
                    RiskEventRow.event_id,
                    RiskEventRow.missing_data,
                    func.row_number()
                    .over(
                        partition_by=(RiskEventRow.patient_id, RiskEventRow.encounter_id),
                        order_by=(sev_rank.desc(), RiskEventRow.last_evaluated_at.desc()),
                    )
                    .label("rn"),
                    func.count(RiskEventRow.event_id)
                    .over(partition_by=(RiskEventRow.patient_id, RiskEventRow.encounter_id))
                    .label("event_count"),
                    func.count(text("CASE WHEN status = 'open' THEN 1 END"))
                    .over(partition_by=(RiskEventRow.patient_id, RiskEventRow.encounter_id))
                    .label("unack_count"),
                )
                .select_from(RiskEventRow)
                .where(*event_filters)
                .subquery("ranked_events")
            )

            query = select(ranked).where(ranked.c.rn == 1)

            if ward:
                query = query.where(ranked.c.dept_code == ward)
            if risk_level:
                risk_map = {
                    "high": ("critical", "high"),
                    "medium": ("warning",),
                    "low": ("info",),
                    "unknown": ("ungraded",),
                }
                sevs = risk_map.get(risk_level, ())
                if sevs:
                    query = query.where(ranked.c.severity.in_(sevs))

            if sort_by == "risk":
                outer_sev_rank = case(
                    (ranked.c.severity == "critical", 4),
                    (ranked.c.severity == "high", 3),
                    (ranked.c.severity == "warning", 2),
                    (ranked.c.severity == "info", 1),
                    else_=0,
                )
                query = query.order_by(
                    outer_sev_rank.desc() if sort_order == "desc" else outer_sev_rank.asc(),
                    ranked.c.patient_id.asc(),
                )
            elif sort_by == "score":
                query = query.order_by(
                    ranked.c.risk_score.desc() if sort_order == "desc" else ranked.c.risk_score.asc(),
                    ranked.c.patient_id.asc(),
                )
            else:
                query = query.order_by(ranked.c.patient_id.asc())

            count_q = select(func.count()).select_from(query.subquery())
            total = (await session.execute(count_q)).scalar() or 0

            offset = (page - 1) * page_size
            query = query.offset(offset).limit(page_size)
            rows = (await session.execute(query)).all()

            cards: list[MonitoringPatientCard] = []
            for row in rows:
                risk = _SEVERITY_TO_RISK.get(row.severity, "unknown")
                has_missing = bool(row.missing_data and len(row.missing_data) > 0)

                latest_ct = await self._get_latest_clinical_time(session, organization_id, row.encounter_id, now)
                freshness_val = compute_freshness(latest_ct, now)

                evts = await self._get_patient_events(session, organization_id, row.patient_id, row.encounter_id)
                has_unack = any(e.status == "open" for e in evts)

                allowed = _STATUS_ACTIONS.get(row.status, ())
                suffix = row.patient_id[-4:].lstrip("-")
                display_code = f"P-{suffix}" if suffix else f"P-{row.patient_id}"

                cards.append(
                    MonitoringPatientCard(
                        patient_id=row.patient_id,
                        display_code=display_code,
                        encounter_id=row.encounter_id,
                        facility_id=row.facility_id or "",
                        ward=row.dept_code or "",
                        bed=row.bed_code or "",
                        risk_level=risk,
                        latest_score=row.risk_score if row.risk_score > 0 else None,
                        trend="stable",
                        latest_clinical_time=latest_ct.isoformat() if latest_ct else None,
                        freshness=freshness_val,
                        active_event_count=row.event_count,
                        event_status=row.status,
                        has_unacknowledged=has_unack,
                        pending_task_count=0,
                        overdue_task_count=0,
                        allowed_actions=allowed,
                        data_quality_status="partial" if has_missing else "valid",
                        events=tuple(evts),
                        detail_url=f"/api/v1/risk-events/{row.event_id}",
                    )
                )

            if event_status:
                cards = [c for c in cards if any(e.status == event_status for e in c.events)]
            if freshness:
                cards = [c for c in cards if c.freshness == freshness]

            wards = sorted({c.ward for c in cards if c.ward})
            total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0

            return MonitoringDashboardResult(
                summary=summary,
                patients=tuple(cards),
                total=total,
                page=page,
                page_size=page_size,
                total_pages=total_pages,
                wards=tuple(wards),
            )

    async def _compute_summary(
        self, session: AsyncSession, organization_id: str, facility_id: str, now: datetime
    ) -> MonitoringSummary:
        event_filters = [
            RiskEventRow.organization_id == organization_id,
            RiskEventRow.status.in_(_NON_TERMINAL),
        ]
        if facility_id:
            event_filters.append(RiskEventRow.facility_id == facility_id)

        patient_q = (
            select(
                func.count(func.distinct(func.concat(RiskEventRow.patient_id, text("'|'"), RiskEventRow.encounter_id)))
            )
            .select_from(RiskEventRow)
            .where(*event_filters)
        )

        risk_case = case(
            (RiskEventRow.severity.in_(("critical", "high")), "high"),
            (RiskEventRow.severity == "warning", "medium"),
            (RiskEventRow.severity == "info", "low"),
            else_="unknown",
        )
        risk_q = (
            select(
                risk_case.label("level"),
                func.count(
                    func.distinct(func.concat(RiskEventRow.patient_id, text("'|'"), RiskEventRow.encounter_id))
                ).label("cnt"),
            )
            .select_from(RiskEventRow)
            .where(*event_filters)
            .group_by(risk_case)
        )

        open_q = (
            select(
                func.count(RiskEventRow.event_id).label("open_count"),
                func.count(text("CASE WHEN status = 'open' THEN 1 END")).label("unack_count"),
            )
            .select_from(RiskEventRow)
            .where(*event_filters)
        )

        stale_q = (
            select(func.count(RiskEventRow.event_id))
            .select_from(RiskEventRow)
            .where(*event_filters, RiskEventRow.last_evaluated_at < now - timedelta(hours=1))
        )

        task_base = [
            ClinicalTaskRow.organization_id == organization_id,
            ClinicalTaskRow.status.in_(_OPEN_TASK),
        ]
        if facility_id:
            task_base.append(ClinicalTaskRow.facility_id == facility_id)

        assigned_q = select(func.count(ClinicalTaskRow.task_id)).select_from(ClinicalTaskRow).where(*task_base)
        overdue_q = (
            select(func.count(ClinicalTaskRow.task_id))
            .select_from(ClinicalTaskRow)
            .where(*task_base, ClinicalTaskRow.status.in_(("overdue", "escalated")))
        )
        near_due_q = (
            select(func.count(ClinicalTaskRow.task_id))
            .select_from(ClinicalTaskRow)
            .where(
                *task_base,
                ClinicalTaskRow.status.in_(("assigned", "in_progress")),
                ClinicalTaskRow.due_at.isnot(None),
                ClinicalTaskRow.due_at <= now + timedelta(minutes=30),
                ClinicalTaskRow.due_at > now,
            )
        )

        patient_count = (await session.execute(patient_q)).scalar() or 0
        risk_counts = {r.level: r.cnt for r in (await session.execute(risk_q)).all()}
        open_row = (await session.execute(open_q)).one()
        stale_count = (await session.execute(stale_q)).scalar() or 0
        assigned_count = (await session.execute(assigned_q)).scalar() or 0
        overdue_count = (await session.execute(overdue_q)).scalar() or 0
        near_due_count = (await session.execute(near_due_q)).scalar() or 0

        return MonitoringSummary(
            total_monitored_patients=patient_count,
            high_risk_count=risk_counts.get("high", 0),
            medium_risk_count=risk_counts.get("medium", 0),
            low_risk_count=risk_counts.get("low", 0),
            unknown_risk_count=risk_counts.get("unknown", 0),
            open_event_count=open_row.open_count or 0,
            unacknowledged_event_count=open_row.unack_count or 0,
            assigned_task_count=assigned_count,
            near_due_task_count=near_due_count,
            overdue_task_count=overdue_count,
            stale_data_count=stale_count,
            generated_at=now.isoformat(),
        )

    async def _get_latest_clinical_time(
        self, session: AsyncSession, organization_id: str, encounter_id: str, now: datetime
    ) -> datetime | None:
        q = (
            select(ClinicalDataItemRow.clinical_time)
            .where(
                ClinicalDataItemRow.organization_id == organization_id,
                ClinicalDataItemRow.encounter_id == encounter_id,
                ClinicalDataItemRow.clinical_time <= now,
                ClinicalDataItemRow.data_quality != "stale",
            )
            .order_by(ClinicalDataItemRow.clinical_time.desc())
            .limit(1)
        )
        return (await session.execute(q)).scalar_one_or_none()

    async def _get_patient_events(
        self, session: AsyncSession, organization_id: str, patient_id: str, encounter_id: str
    ) -> list[MonitoringEvent]:
        q = select(
            RiskEventRow.event_id,
            RiskEventRow.event_type,
            RiskEventRow.severity,
            RiskEventRow.status,
            RiskEventRow.risk_score,
        ).where(
            RiskEventRow.organization_id == organization_id,
            RiskEventRow.patient_id == patient_id,
            RiskEventRow.encounter_id == encounter_id,
            RiskEventRow.status.in_(_NON_TERMINAL),
        )
        rows = (await session.execute(q)).all()
        return [
            MonitoringEvent(
                event_id=r.event_id,
                event_type=r.event_type,
                severity=r.severity,
                status=r.status,
                risk_score=r.risk_score,
            )
            for r in rows
        ]
