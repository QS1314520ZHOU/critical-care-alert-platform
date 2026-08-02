"""监测大屏查询服务。

统一协议 + Memory 实现。
PostgreSQL 实现在 infra/postgresql/monitoring_queries.py。
Router 只依赖 Protocol，不判断后端类型。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from ..domain.enums import (
    AlertSeverity,
    DataQuality,
    RiskEventStatus,
    TaskStatus,
)
from ..domain.risk_event import RiskEvent

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Map severity to dashboard risk level (ungraded -> unknown)
_SEVERITY_TO_RISK: dict[str, str] = {
    AlertSeverity.CRITICAL.value: "high",
    AlertSeverity.HIGH.value: "high",
    AlertSeverity.WARNING.value: "medium",
    AlertSeverity.INFO.value: "low",
    AlertSeverity.UNGRADED.value: "unknown",
}

# Risk level ordering for sorting
_RISK_ORDER: dict[str, int] = {"high": 4, "medium": 3, "low": 2, "unknown": 1}

# Terminal statuses
_TERMINAL = frozenset(
    {
        RiskEventStatus.RESOLVED,
        RiskEventStatus.DISMISSED_FALSE_POSITIVE,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    }
)

# Allowed actions by event status
_STATUS_ACTIONS: dict[str, tuple[str, ...]] = {
    RiskEventStatus.OPEN.value: ("acknowledge",),
    RiskEventStatus.ACKNOWLEDGED.value: ("start_assessment",),
    RiskEventStatus.ASSESSING.value: ("record_action",),
    RiskEventStatus.ACTION_IN_PROGRESS.value: ("schedule_review",),
    RiskEventStatus.PENDING_REVIEW.value: ("complete_review",),
}

# Data freshness thresholds (统一枚举: fresh/delayed/stale/unknown)
_FRESH_SECONDS = 300  # 5 min
_DELAYED_SECONDS = 3600  # 1 hour


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MonitoringSummary:
    """Aggregated dashboard summary — 完整 12 字段。"""

    total_monitored_patients: int = 0
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    unknown_risk_count: int = 0
    open_event_count: int = 0
    unacknowledged_event_count: int = 0
    assigned_task_count: int = 0
    near_due_task_count: int = 0
    overdue_task_count: int = 0
    stale_data_count: int = 0
    generated_at: str = ""


@dataclass(frozen=True)
class MonitoringEvent:
    """Event summary for patient card."""

    event_id: str = ""
    event_type: str = ""
    severity: str = ""
    status: str = ""
    risk_score: float = 0.0


@dataclass(frozen=True)
class MonitoringPatientCard:
    """Single patient monitoring card — 完整字段。"""

    patient_id: str = ""
    display_code: str = ""
    encounter_id: str = ""
    facility_id: str = ""
    ward: str = ""
    bed: str = ""
    risk_level: str = ""
    latest_score: float | None = None
    trend: str = "stable"
    latest_clinical_time: str | None = None
    freshness: str = "unknown"
    active_event_count: int = 0
    event_status: str = ""
    has_unacknowledged: bool = False
    pending_task_count: int = 0
    overdue_task_count: int = 0
    allowed_actions: tuple[str, ...] = ()
    data_quality_status: str = "valid"
    events: tuple[MonitoringEvent, ...] = ()
    detail_url: str = ""


@dataclass(frozen=True)
class MonitoringDashboardResult:
    """Full dashboard query result."""

    summary: MonitoringSummary
    patients: tuple[MonitoringPatientCard, ...] = ()
    total: int = 0
    page: int = 1
    page_size: int = 20
    total_pages: int = 0
    wards: tuple[str, ...] = ()


# ---------------------------------------------------------------------------
# Freshness computation (统一枚举)
# ---------------------------------------------------------------------------


def compute_freshness(
    latest_clinical_time: datetime | None,
    now: datetime,
) -> str:
    """Compute freshness from latest clinical data time.

    Returns: fresh/delayed/stale/unknown
    Excludes future data.
    """
    if latest_clinical_time is None:
        return "unknown"
    if latest_clinical_time > now:
        return "unknown"
    delta = (now - latest_clinical_time).total_seconds()
    if delta < _FRESH_SECONDS:
        return "fresh"
    if delta < _DELAYED_SECONDS:
        return "delayed"
    return "stale"


# ---------------------------------------------------------------------------
# Risk trend computation
# ---------------------------------------------------------------------------


def compute_risk_trend(events: list[RiskEvent]) -> str:
    """Compute risk trend from events.

    Returns: rising/falling/stable
    """
    if len(events) < 2:
        return "stable"
    sorted_events = sorted(events, key=lambda e: e.last_evaluated_at)
    sev_order = {"critical": 4, "high": 3, "warning": 2, "info": 1, "ungraded": 0}
    first = sev_order.get(sorted_events[0].severity.value, 0)
    last = sev_order.get(sorted_events[-1].severity.value, 0)
    if last > first:
        return "rising"
    if last < first:
        return "falling"
    return "stable"


# ---------------------------------------------------------------------------
# Protocol (统一查询契约)
# ---------------------------------------------------------------------------


@runtime_checkable
class MonitoringQueryProtocol(Protocol):
    """监测大屏查询协议。"""

    async def get_summary(
        self,
        organization_id: str,
        facility_id: str,
    ) -> MonitoringSummary: ...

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
    ) -> MonitoringDashboardResult: ...


# ---------------------------------------------------------------------------
# Memory 实现
# ---------------------------------------------------------------------------


class MemoryMonitoringQueryService:
    """Memory 后端监测大屏查询服务。

    使用现有 Memory 仓库，不创建新仓库。
    """

    def __init__(
        self,
        event_repo: Any,
        task_repo: Any,
        clinical_data_repo: Any,
        history_repo: Any,
        clock: Any,
    ) -> None:
        self._events = event_repo
        self._tasks = task_repo
        self._clinical_data = clinical_data_repo
        self._history = history_repo
        self._clock = clock

    def _now(self) -> datetime:
        return self._clock.now()

    async def get_summary(
        self,
        organization_id: str,
        facility_id: str,
    ) -> MonitoringSummary:
        now = self._now()
        active_events = await self._events.list_active(
            organization_id=organization_id,
            facility_id=facility_id,
        )

        patient_encounters: set[tuple[str, str]] = set()
        risk_levels: dict[tuple[str, str], str] = {}
        data_quality: dict[tuple[str, str], str] = {}

        high_risk = medium_risk = low_risk = unknown_risk = 0
        open_events = unacknowledged = stale_count = 0

        for event in active_events:
            if event.status in _TERMINAL:
                continue
            key = (event.patient_id, event.encounter_id)
            patient_encounters.add(key)
            risk = _SEVERITY_TO_RISK.get(event.severity.value, "unknown")
            existing = risk_levels.get(key)
            if existing is None or _RISK_ORDER.get(risk, 0) > _RISK_ORDER.get(existing, 0):
                risk_levels[key] = risk
            if event.missing_data:
                data_quality[key] = "partial"
            open_events += 1
            if event.status == RiskEventStatus.OPEN:
                unacknowledged += 1
            freshness = compute_freshness(event.last_evaluated_at, now)
            if freshness == "stale":
                stale_count += 1

        for risk in risk_levels.values():
            if risk == "high":
                high_risk += 1
            elif risk == "medium":
                medium_risk += 1
            elif risk == "low":
                low_risk += 1
            else:
                unknown_risk += 1

        tasks = await self._tasks.list_tasks(
            organization_id=organization_id,
            facility_id=facility_id,
            limit=10000,
        )

        assigned_count = near_due_count = overdue_count = 0
        for task in tasks:
            if not task.is_open:
                continue
            assigned_count += 1
            if task.status in {TaskStatus.OVERDUE, TaskStatus.ESCALATED}:
                overdue_count += 1
            elif task.due_at is not None:
                remaining = (task.due_at - now).total_seconds()
                if 0 < remaining <= 1800:
                    near_due_count += 1

        return MonitoringSummary(
            total_monitored_patients=len(patient_encounters),
            high_risk_count=high_risk,
            medium_risk_count=medium_risk,
            low_risk_count=low_risk,
            unknown_risk_count=unknown_risk,
            open_event_count=open_events,
            unacknowledged_event_count=unacknowledged,
            assigned_task_count=assigned_count,
            near_due_task_count=near_due_count,
            overdue_task_count=overdue_count,
            stale_data_count=stale_count,
            generated_at=now.isoformat(),
        )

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

        active_events = await self._events.list_active(
            organization_id=organization_id,
            facility_id=facility_id,
        )

        groups: dict[tuple[str, str], list[RiskEvent]] = {}
        for event in active_events:
            if event.status in _TERMINAL:
                continue
            key = (event.patient_id, event.encounter_id)
            groups.setdefault(key, []).append(event)

        cards: list[MonitoringPatientCard] = []

        for (patient_id, encounter_id), events in groups.items():
            sev_order = {"critical": 4, "high": 3, "warning": 2, "info": 1, "ungraded": 0}
            highest = max(events, key=lambda e: sev_order.get(e.severity.value, 0))
            risk_level_val = _SEVERITY_TO_RISK.get(highest.severity.value, "unknown")

            event_list = [
                MonitoringEvent(
                    event_id=ev.event_id,
                    event_type=ev.event_type,
                    severity=ev.severity.value,
                    status=ev.status.value,
                    risk_score=ev.risk_score,
                )
                for ev in events
            ]

            has_unacknowledged = any(ev.status == RiskEventStatus.OPEN for ev in events)
            has_missing = any(ev.missing_data for ev in events)
            dq_status = "partial" if has_missing else "valid"

            latest_ct = await self._get_latest_clinical_time(organization_id, encounter_id)
            freshness_val = compute_freshness(latest_ct, now)

            trend = compute_risk_trend(events)
            allowed = _STATUS_ACTIONS.get(highest.status.value, ())

            latest_score = highest.risk_score if highest.risk_score > 0 else None
            suffix = patient_id[-4:].lstrip("-")
            display_code = f"P-{suffix}" if suffix else f"P-{patient_id}"

            cards.append(
                MonitoringPatientCard(
                    patient_id=patient_id,
                    display_code=display_code,
                    encounter_id=encounter_id,
                    facility_id=highest.facility_id,
                    ward=highest.dept_code,
                    bed=highest.bed_code,
                    risk_level=risk_level_val,
                    latest_score=latest_score,
                    trend=trend,
                    latest_clinical_time=latest_ct.isoformat() if latest_ct else None,
                    freshness=freshness_val,
                    active_event_count=len(events),
                    event_status=highest.status.value,
                    has_unacknowledged=has_unacknowledged,
                    pending_task_count=0,
                    overdue_task_count=0,
                    allowed_actions=allowed,
                    data_quality_status=dq_status,
                    events=tuple(event_list),
                    detail_url=f"/api/v1/risk-events/{highest.event_id}",
                )
            )

        # Apply filters
        if ward:
            cards = [c for c in cards if c.ward == ward]
        if risk_level:
            cards = [c for c in cards if c.risk_level == risk_level]
        if event_status:
            cards = [c for c in cards if any(e.status == event_status for e in c.events)]
        if freshness:
            cards = [c for c in cards if c.freshness == freshness]

        wards = sorted({c.ward for c in cards if c.ward})

        # Sort
        reverse = sort_order == "desc"
        if sort_by == "risk":
            cards.sort(key=lambda c: _RISK_ORDER.get(c.risk_level, 0), reverse=reverse)
        elif sort_by == "score":
            cards.sort(key=lambda c: c.latest_score or 0.0, reverse=reverse)
        elif sort_by == "updated":
            cards.sort(key=lambda c: c.latest_clinical_time or "", reverse=reverse)

        total = len(cards)
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
        start = (page - 1) * page_size
        page_cards = cards[start : start + page_size]

        summary = await self.get_summary(organization_id, facility_id)

        return MonitoringDashboardResult(
            summary=summary,
            patients=tuple(page_cards),
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            wards=tuple(wards),
        )

    async def _get_latest_clinical_time(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> datetime | None:
        now = self._now()
        items = await self._clinical_data.list_by_encounter(
            organization_id=organization_id,
            encounter_id=encounter_id,
            limit=200,
            include_history=False,
        )
        if not items:
            return None
        latest: datetime | None = None
        for item in items:
            if item.clinical_time > now:
                continue
            if item.data_quality == DataQuality.STALE:
                continue
            if latest is None or item.clinical_time > latest:
                latest = item.clinical_time
        return latest
