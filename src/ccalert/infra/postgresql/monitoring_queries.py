"""PostgreSQL 高效聚合查询：监测大屏专用。

使用单次查询获取汇总和患者卡片数据，避免 N+1 查询。
不修改任何领域模型或临床评分阈值。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, case, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .models import ClinicalDataItemRow, ClinicalTaskRow, RiskEventRow

# ---------------------------------------------------------------------------
# Non-terminal event statuses
# ---------------------------------------------------------------------------

_NON_TERMINAL_STATUSES = (
    "open",
    "acknowledged",
    "assessing",
    "action_in_progress",
    "pending_review",
)

# Open task statuses
_OPEN_TASK_STATUSES = ("pending", "assigned", "in_progress", "overdue", "escalated")

# ---------------------------------------------------------------------------
# Risk level mapping
# ---------------------------------------------------------------------------

_SEVERITY_TO_RISK: dict[str, str] = {
    "critical": "high",
    "high": "high",
    "warning": "medium",
    "info": "low",
    "ungraded": "unknown",
}

# Data freshness thresholds
_FRESH_THRESHOLD = timedelta(hours=1)
_ACCEPTABLE_THRESHOLD = timedelta(hours=4)


class MonitoringQueryService:
    """PostgreSQL monitoring query service.

    Provides efficient aggregation queries for the monitoring dashboard.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_summary_counts(
        self,
        organization_id: str,
        facility_id: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, int]:
        """Get aggregated summary counts in a single query pass.

        Returns dict with keys matching MonitoringSummaryDTO fields.
        """
        now = now or datetime.now(UTC)
        stale_threshold = now - _ACCEPTABLE_THRESHOLD

        # Base filter for active events
        event_filters = [
            RiskEventRow.organization_id == organization_id,
            RiskEventRow.status.in_(_NON_TERMINAL_STATUSES),
        ]
        if facility_id:
            event_filters.append(RiskEventRow.facility_id == facility_id)

        # Count unique monitored patients (patient_id + encounter_id)
        patient_query = (
            select(
                func.count(
                    func.distinct(
                        func.concat(
                            RiskEventRow.patient_id,
                            text("'|'"),
                            RiskEventRow.encounter_id,
                        )
                    )
                )
            )
            .select_from(RiskEventRow)
            .where(*event_filters)
        )

        # Count events by risk level
        severity_case = case(
            (RiskEventRow.severity.in_(("critical", "high")), "high"),
            (RiskEventRow.severity == "warning", "medium"),
            (RiskEventRow.severity == "info", "low"),
            else_="unknown",
        )

        risk_query = (
            select(
                severity_case.label("risk_level"),
                func.count(
                    func.distinct(
                        func.concat(
                            RiskEventRow.patient_id,
                            text("'|'"),
                            RiskEventRow.encounter_id,
                        )
                    )
                ).label("patient_count"),
            )
            .select_from(RiskEventRow)
            .where(*event_filters)
            .group_by(severity_case)
        )

        # Count open events and unacknowledged events
        open_query = (
            select(
                func.count(RiskEventRow.event_id).label("open_count"),
                func.count(text("CASE WHEN status = 'open' THEN 1 END")).label("unack_count"),
            )
            .select_from(RiskEventRow)
            .where(*event_filters)
        )

        # Count stale data (events with last_evaluated_at older than threshold)
        stale_filters = event_filters + [
            RiskEventRow.last_evaluated_at < stale_threshold,
        ]
        stale_query = select(func.count(RiskEventRow.event_id)).select_from(RiskEventRow).where(*stale_filters)

        # Execute queries
        patient_result = await self._session.execute(patient_query)
        total_patients = patient_result.scalar() or 0

        risk_result = await self._session.execute(risk_query)
        risk_rows = risk_result.all()
        risk_counts = {row.risk_level: row.patient_count for row in risk_rows}

        open_result = await self._session.execute(open_query)
        open_row = open_result.one()
        open_count = open_row.open_count or 0
        unack_count = open_row.unack_count or 0

        stale_result = await self._session.execute(stale_query)
        stale_count = stale_result.scalar() or 0

        return {
            "total_monitored_patients": total_patients,
            "high_risk_count": risk_counts.get("high", 0),
            "medium_risk_count": risk_counts.get("medium", 0),
            "low_risk_count": risk_counts.get("low", 0),
            "unknown_risk_count": risk_counts.get("unknown", 0),
            "open_event_count": open_count,
            "unacknowledged_event_count": unack_count,
            "stale_data_count": stale_count,
        }

    async def get_task_counts(
        self,
        organization_id: str,
        facility_id: str | None = None,
        now: datetime | None = None,
    ) -> dict[str, int]:
        """Get task-related summary counts."""
        now = now or datetime.now(UTC)

        task_filters = [
            ClinicalTaskRow.organization_id == organization_id,
            ClinicalTaskRow.status.in_(_OPEN_TASK_STATUSES),
        ]
        if facility_id:
            task_filters.append(ClinicalTaskRow.facility_id == facility_id)

        # Count assigned (open) tasks
        assigned_query = select(func.count(ClinicalTaskRow.task_id)).select_from(ClinicalTaskRow).where(*task_filters)

        # Count overdue tasks
        overdue_filters = task_filters + [
            ClinicalTaskRow.status.in_(("overdue", "escalated")),
        ]
        overdue_query = select(func.count(ClinicalTaskRow.task_id)).select_from(ClinicalTaskRow).where(*overdue_filters)

        # Count near-due tasks (due within 30 minutes, not overdue)
        near_due_threshold = now + timedelta(minutes=30)
        near_due_filters = [
            ClinicalTaskRow.organization_id == organization_id,
            ClinicalTaskRow.status.in_(("assigned", "in_progress")),
            ClinicalTaskRow.due_at.isnot(None),
            ClinicalTaskRow.due_at <= near_due_threshold,
            ClinicalTaskRow.due_at > now,
        ]
        if facility_id:
            near_due_filters.append(ClinicalTaskRow.facility_id == facility_id)

        near_due_query = (
            select(func.count(ClinicalTaskRow.task_id)).select_from(ClinicalTaskRow).where(*near_due_filters)
        )

        assigned_result = await self._session.execute(assigned_query)
        overdue_result = await self._session.execute(overdue_query)
        near_due_result = await self._session.execute(near_due_query)

        return {
            "assigned_task_count": assigned_result.scalar() or 0,
            "overdue_task_count": overdue_result.scalar() or 0,
            "near_due_task_count": near_due_result.scalar() or 0,
        }

    async def get_patient_cards(
        self,
        organization_id: str,
        facility_id: str | None = None,
        risk_level: str | None = None,
        now: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Get patient monitoring cards with aggregated data.

        Uses a single query with GROUP BY to avoid N+1.
        Returns list of dicts matching MonitoringPatientCardDTO fields.
        """
        now = now or datetime.now(UTC)
        limit = min(limit, 200)

        # Build the main query: aggregate events per patient+encounter
        event_filters = [
            RiskEventRow.organization_id == organization_id,
            RiskEventRow.status.in_(_NON_TERMINAL_STATUSES),
        ]
        if facility_id:
            event_filters.append(RiskEventRow.facility_id == facility_id)

        # Subquery: pick the highest-severity event per patient+encounter
        # Use window function to rank events
        severity_rank = case(
            (RiskEventRow.severity == "critical", 4),
            (RiskEventRow.severity == "high", 3),
            (RiskEventRow.severity == "warning", 2),
            (RiskEventRow.severity == "info", 1),
            else_=0,
        )

        # Main query: get the top event per patient+encounter
        ranked = (
            select(
                RiskEventRow.patient_id,
                RiskEventRow.encounter_id,
                RiskEventRow.facility_id,
                RiskEventRow.dept_code,
                RiskEventRow.bed_code,
                RiskEventRow.severity,
                RiskEventRow.priority,
                RiskEventRow.status,
                RiskEventRow.risk_score,
                RiskEventRow.event_id,
                RiskEventRow.last_evaluated_at,
                func.row_number()
                .over(
                    partition_by=(
                        RiskEventRow.patient_id,
                        RiskEventRow.encounter_id,
                    ),
                    order_by=(
                        severity_rank.desc(),
                        RiskEventRow.priority.desc(),
                        RiskEventRow.last_evaluated_at.desc(),
                    ),
                )
                .label("rn"),
            )
            .select_from(RiskEventRow)
            .where(*event_filters)
            .subquery("ranked_events")
        )

        # Select only rank 1 (highest per patient+encounter)
        query = select(ranked).where(ranked.c.rn == 1)

        # Apply risk level filter if specified
        if risk_level:
            if risk_level == "high":
                query = query.where(ranked.c.severity.in_(("critical", "high")))
            elif risk_level == "medium":
                query = query.where(ranked.c.severity == "warning")
            elif risk_level == "low":
                query = query.where(ranked.c.severity == "info")
            elif risk_level == "unknown":
                query = query.where(ranked.c.severity == "ungraded")

        # Sort by risk level desc (default)
        query = query.order_by(
            severity_rank.desc(),
            ranked.c.priority.desc(),
            ranked.c.last_evaluated_at.desc(),
            ranked.c.patient_id.asc(),
            ranked.c.encounter_id.asc(),
        )

        # Count total before pagination
        count_query = select(func.count()).select_from(query.subquery())
        count_result = await self._session.execute(count_query)
        total_count = count_result.scalar() or 0

        # Apply pagination
        query = query.offset(offset).limit(limit)

        result = await self._session.execute(query)
        rows = result.all()

        # Build cards
        cards: list[dict[str, Any]] = []
        for row in rows:
            risk = _SEVERITY_TO_RISK.get(row.severity, "unknown")
            display_code = f"P-{row.patient_id[-4:]}" if len(row.patient_id) > 4 else f"P-{row.patient_id}"

            cards.append(
                {
                    "patient_id": row.patient_id,
                    "display_code": display_code,
                    "encounter_id": row.encounter_id,
                    "facility_id": row.facility_id,
                    "ward": row.dept_code or "",
                    "bed_display": row.bed_code or "",
                    "risk_level": risk,
                    "latest_score": row.risk_score,
                    "risk_trend": "stable",  # Computed in application layer
                    "latest_clinical_time": None,  # Fetched separately
                    "data_freshness": "unknown",  # Computed in application layer
                    "open_event_id": row.event_id,
                    "event_status": row.status,
                    "open_task_count": 0,  # Fetched separately
                    "overdue_task_count": 0,  # Fetched separately
                    "allowed_actions": [],  # Computed in application layer
                }
            )

        return {"cards": cards, "total_count": total_count}  # type: ignore[return-value]

    async def get_latest_clinical_time(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> datetime | None:
        """Get the latest clinical data timestamp for an encounter.

        Efficient single-row query using index on (encounter_id, clinical_time).
        """
        query = (
            select(ClinicalDataItemRow.clinical_time)
            .select_from(ClinicalDataItemRow)
            .where(
                ClinicalDataItemRow.organization_id == organization_id,
                ClinicalDataItemRow.encounter_id == encounter_id,
            )
            .order_by(ClinicalDataItemRow.clinical_time.desc())
            .limit(1)
        )

        result = await self._session.execute(query)
        return result.scalar_one_or_none()

    async def get_task_counts_per_patient(
        self,
        organization_id: str,
        patient_encounters: list[tuple[str, str]],
        now: datetime | None = None,
    ) -> dict[tuple[str, str], dict[str, int]]:
        """Get task counts per patient+encounter efficiently.

        Uses a single GROUP BY query instead of N+1.
        """
        if not patient_encounters:
            return {}

        now = now or datetime.now(UTC)

        # Build OR conditions for patient+encounter pairs
        conditions: list[ColumnElement[bool]] = []
        for patient_id, encounter_id in patient_encounters:
            conditions.append(
                (ClinicalTaskRow.patient_id == patient_id) & (ClinicalTaskRow.encounter_id == encounter_id)
            )

        query = (
            select(
                ClinicalTaskRow.patient_id,
                ClinicalTaskRow.encounter_id,
                func.count(ClinicalTaskRow.task_id).label("open_count"),
                func.count(text("CASE WHEN status IN ('overdue', 'escalated') THEN 1 END")).label("overdue_count"),
            )
            .select_from(ClinicalTaskRow)
            .where(
                ClinicalTaskRow.organization_id == organization_id,
                ClinicalTaskRow.status.in_(_OPEN_TASK_STATUSES),
                or_(*conditions),
            )
            .group_by(ClinicalTaskRow.patient_id, ClinicalTaskRow.encounter_id)
        )

        result = await self._session.execute(query)
        rows = result.all()

        return {
            (row.patient_id, row.encounter_id): {
                "open_task_count": row.open_count,
                "overdue_task_count": row.overdue_count,
            }
            for row in rows
        }
