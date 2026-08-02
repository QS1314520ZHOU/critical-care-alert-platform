"""监测大屏查询服务。

提供只读查询，不包含业务逻辑或状态变更。
不返回 PII，不硬编码 organization_id。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol, runtime_checkable

from ..domain.clinical_task import ClinicalTask
from ..domain.enums import (
    AlertSeverity,
    Priority,
    RiskEventStatus,
    TaskStatus,
)
from ..domain.risk_event import RiskEvent

# ---------------------------------------------------------------------------
# Risk level classification
# ---------------------------------------------------------------------------

# Map alert severity to dashboard risk level
_SEVERITY_TO_RISK: dict[str, str] = {
    AlertSeverity.CRITICAL.value: "high",
    AlertSeverity.HIGH.value: "high",
    AlertSeverity.WARNING.value: "medium",
    AlertSeverity.INFO.value: "low",
    AlertSeverity.UNGRADED.value: "unknown",
}

# Priority ordering for sorting (higher = more urgent)
_PRIORITY_ORDER: dict[str, int] = {
    Priority.P0.value: 3,
    Priority.P1.value: 2,
    Priority.P2.value: 1,
    Priority.P3.value: 0,
}

# Severity ordering for sorting (higher = more severe)
_SEVERITY_ORDER: dict[str, int] = {
    AlertSeverity.CRITICAL.value: 4,
    AlertSeverity.HIGH.value: 3,
    AlertSeverity.WARNING.value: 2,
    AlertSeverity.INFO.value: 1,
    AlertSeverity.UNGRADED.value: 0,
}

# Non-terminal event statuses
_NON_TERMINAL = frozenset(
    {
        RiskEventStatus.OPEN,
        RiskEventStatus.ACKNOWLEDGED,
        RiskEventStatus.ASSESSING,
        RiskEventStatus.ACTION_IN_PROGRESS,
        RiskEventStatus.PENDING_REVIEW,
    }
)

# Open task statuses (not completed/cancelled)
_OPEN_TASK_STATUSES = frozenset(
    {
        TaskStatus.PENDING,
        TaskStatus.ASSIGNED,
        TaskStatus.IN_PROGRESS,
        TaskStatus.OVERDUE,
        TaskStatus.ESCALATED,
    }
)

# Data freshness thresholds
_FRESH_THRESHOLD = timedelta(hours=1)
_ACCEPTABLE_THRESHOLD = timedelta(hours=4)


# ---------------------------------------------------------------------------
# Data freshness computation
# ---------------------------------------------------------------------------


def compute_data_freshness(
    latest_clinical_time: datetime | None,
    now: datetime,
) -> str:
    """Compute data freshness status.

    Returns: "fresh", "acceptable", "stale", or "unknown"
    Does NOT create RiskEvent.
    """
    if latest_clinical_time is None:
        return "unknown"

    age = now - latest_clinical_time
    if age <= _FRESH_THRESHOLD:
        return "fresh"
    if age <= _ACCEPTABLE_THRESHOLD:
        return "acceptable"
    return "stale"


# ---------------------------------------------------------------------------
# Risk trend computation
# ---------------------------------------------------------------------------


def compute_risk_trend(events: list[RiskEvent]) -> str:
    """Compute risk trend from recent events.

    Returns: "rising", "falling", "stable"
    Based on comparing last_evaluated_at ordering of severity changes.
    """
    if len(events) < 2:
        return "stable"

    # Sort by last_evaluated_at
    sorted_events = sorted(events, key=lambda e: e.last_evaluated_at)

    # Compare first and last severity
    first_sev = _SEVERITY_ORDER.get(sorted_events[0].severity.value, 0)
    last_sev = _SEVERITY_ORDER.get(sorted_events[-1].severity.value, 0)

    if last_sev > first_sev:
        return "rising"
    if last_sev < first_sev:
        return "falling"
    return "stable"


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MonitoringSummary:
    """Aggregated dashboard summary."""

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
class MonitoringPatientCard:
    """Single patient monitoring card."""

    patient_id: str = ""
    display_code: str = ""
    encounter_id: str = ""
    facility_id: str = ""
    ward: str = ""
    bed_display: str = ""
    risk_level: str = ""
    latest_score: float | None = None
    risk_trend: str = "stable"
    latest_clinical_time: str | None = None
    data_freshness: str = "unknown"
    open_event_id: str = ""
    event_status: str = ""
    open_task_count: int = 0
    overdue_task_count: int = 0
    allowed_actions: tuple[str, ...] = ()


@dataclass(frozen=True)
class MonitoringDashboardResult:
    """Full dashboard query result."""

    summary: MonitoringSummary
    patients: tuple[MonitoringPatientCard, ...] = ()
    next_cursor: str | None = None
    total_count: int = 0


# ---------------------------------------------------------------------------
# Allowed actions based on event status
# ---------------------------------------------------------------------------

_STATUS_ACTIONS: dict[str, tuple[str, ...]] = {
    RiskEventStatus.OPEN: ("acknowledge",),
    RiskEventStatus.ACKNOWLEDGED: ("start_assessment",),
    RiskEventStatus.ASSESSING: ("record_action",),
    RiskEventStatus.ACTION_IN_PROGRESS: ("schedule_review",),
    RiskEventStatus.PENDING_REVIEW: ("complete_review",),
}


def _allowed_actions_for_status(status: str) -> tuple[str, ...]:
    return _STATUS_ACTIONS.get(status, ())


# ---------------------------------------------------------------------------
# Clinical Data Repository Protocol (monitoring-specific)
# ---------------------------------------------------------------------------


@runtime_checkable
class MonitoringClinicalDataPort(Protocol):
    """Minimal clinical data port for monitoring freshness queries."""

    async def find_latest_clinical_time(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> datetime | None: ...


# ---------------------------------------------------------------------------
# MonitoringDashboardQueryService
# ---------------------------------------------------------------------------


class MonitoringDashboardQueryService:
    """监测大屏查询服务。"""

    def __init__(
        self,
        event_repo: Any,
        task_repo: Any,
        clinical_data_port: MonitoringClinicalDataPort,
        clock: Any,
    ) -> None:
        self._events = event_repo
        self._tasks = task_repo
        self._clinical_data = clinical_data_port
        self._clock = clock

    def _now(self) -> datetime:
        return self._clock.now()

    async def get_summary(
        self,
        organization_id: str,
        facility_id: str | None = None,
    ) -> MonitoringSummary:
        """Get aggregated dashboard summary for an organization."""
        now = self._now()

        # Get all active events for the org
        active_events = await self._events.list_active(
            organization_id=organization_id,
            facility_id=facility_id,
        )

        # Count patients (unique patient_id + encounter_id pairs)
        patient_encounters: set[tuple[str, str]] = set()
        risk_levels: dict[tuple[str, str], str] = {}  # (patient, encounter) -> highest risk

        high_risk = 0
        medium_risk = 0
        low_risk = 0
        unknown_risk = 0
        open_event_count = 0
        unacknowledged_count = 0
        stale_count = 0

        for event in active_events:
            if event.status not in _NON_TERMINAL:
                continue

            key = (event.patient_id, event.encounter_id)
            patient_encounters.add(key)

            # Compute risk level
            risk = _SEVERITY_TO_RISK.get(event.severity.value, "unknown")
            existing = risk_levels.get(key, "unknown")
            # Keep highest risk
            _RISK_ORDER = {"high": 3, "medium": 2, "low": 1, "unknown": 0}
            if _RISK_ORDER.get(risk, 0) > _RISK_ORDER.get(existing, 0):
                risk_levels[key] = risk

            # Count open events
            if event.status == RiskEventStatus.OPEN:
                open_event_count += 1
                unacknowledged_count += 1
            elif event.status in _NON_TERMINAL:
                open_event_count += 1

            # Check freshness from event's last_evaluated_at
            freshness = compute_data_freshness(event.last_evaluated_at, now)
            if freshness == "stale":
                stale_count += 1

        # Count patients by risk level
        for risk in risk_levels.values():
            if risk == "high":
                high_risk += 1
            elif risk == "medium":
                medium_risk += 1
            elif risk == "low":
                low_risk += 1
            else:
                unknown_risk += 1

        # Task counts
        tasks = await self._tasks.list_tasks(
            organization_id=organization_id,
            facility_id=facility_id,
            limit=10000,
        )

        now_ts = now
        assigned_count = 0
        near_due_count = 0
        overdue_count = 0

        for task in tasks:
            if not task.is_open:
                continue
            assigned_count += 1
            if task.status in {TaskStatus.OVERDUE, TaskStatus.ESCALATED}:
                overdue_count += 1
            elif task.due_at is not None and task.due_at <= now_ts + timedelta(minutes=30) and task.due_at > now_ts:
                near_due_count += 1

        return MonitoringSummary(
            total_monitored_patients=len(patient_encounters),
            high_risk_count=high_risk,
            medium_risk_count=medium_risk,
            low_risk_count=low_risk,
            unknown_risk_count=unknown_risk,
            open_event_count=open_event_count,
            unacknowledged_event_count=unacknowledged_count,
            assigned_task_count=assigned_count,
            near_due_task_count=near_due_count,
            overdue_task_count=overdue_count,
            stale_data_count=stale_count,
            generated_at=now.isoformat(),
        )

    async def get_dashboard(
        self,
        organization_id: str,
        facility_id: str | None = None,
        risk_level: str | None = None,
        sort_by: str = "risk_desc",
        limit: int = 50,
        cursor: str | None = None,
    ) -> MonitoringDashboardResult:
        """Get full dashboard: summary + patient cards with filtering/sorting/pagination."""
        now = self._now()
        limit = min(limit, 200)

        # Get summary
        summary = await self.get_summary(
            organization_id=organization_id,
            facility_id=facility_id,
        )

        # Get all active events
        active_events = await self._events.list_active(
            organization_id=organization_id,
            facility_id=facility_id,
        )

        # Group events by (patient_id, encounter_id)
        groups: dict[tuple[str, str], list[RiskEvent]] = {}
        for event in active_events:
            if event.status not in _NON_TERMINAL:
                continue
            key = (event.patient_id, event.encounter_id)
            groups.setdefault(key, []).append(event)

        # Get all tasks for the org
        all_tasks = await self._tasks.list_tasks(
            organization_id=organization_id,
            facility_id=facility_id,
            limit=10000,
        )

        # Group tasks by (patient_id, encounter_id)
        task_groups: dict[tuple[str, str], list[ClinicalTask]] = {}
        for task in all_tasks:
            key = (task.patient_id, task.encounter_id)
            task_groups.setdefault(key, []).append(task)

        # Build patient cards
        cards: list[MonitoringPatientCard] = []

        for (patient_id, encounter_id), events in groups.items():
            # Determine highest severity event
            highest_event = max(
                events,
                key=lambda e: (
                    _SEVERITY_ORDER.get(e.severity.value, 0),
                    _PRIORITY_ORDER.get(e.priority.value, 0),
                    e.last_evaluated_at,
                ),
            )

            risk_level_val = _SEVERITY_TO_RISK.get(highest_event.severity.value, "unknown")

            # Apply risk level filter
            if risk_level and risk_level_val != risk_level:
                continue

            # Compute trend
            trend = compute_risk_trend(events)

            # Get latest clinical time
            latest_clinical_time = await self._clinical_data.find_latest_clinical_time(
                organization_id=organization_id,
                encounter_id=encounter_id,
            )

            # Compute freshness
            freshness = compute_data_freshness(latest_clinical_time, now)

            # Task counts for this patient
            patient_tasks = task_groups.get((patient_id, encounter_id), [])
            open_task_count = sum(1 for t in patient_tasks if t.is_open)
            overdue_task_count = sum(
                1 for t in patient_tasks if t.is_open and t.status in {TaskStatus.OVERDUE, TaskStatus.ESCALATED}
            )

            # Allowed actions from highest priority event
            allowed = _allowed_actions_for_status(highest_event.status.value)

            # Display code: masked patient_id (no PII)
            display_code = f"P-{patient_id[-4:]}" if len(patient_id) > 4 else f"P-{patient_id}"

            cards.append(
                MonitoringPatientCard(
                    patient_id=patient_id,
                    display_code=display_code,
                    encounter_id=encounter_id,
                    facility_id=highest_event.facility_id,
                    ward=highest_event.dept_code,
                    bed_display=highest_event.bed_code,
                    risk_level=risk_level_val,
                    latest_score=highest_event.risk_score,
                    risk_trend=trend,
                    latest_clinical_time=latest_clinical_time.isoformat() if latest_clinical_time else None,
                    data_freshness=freshness,
                    open_event_id=highest_event.event_id,
                    event_status=highest_event.status.value,
                    open_task_count=open_task_count,
                    overdue_task_count=overdue_task_count,
                    allowed_actions=allowed,
                )
            )

        # Sort
        cards = _sort_cards(cards, sort_by)

        # Pagination
        total_count = len(cards)

        if cursor:
            found = False
            filtered: list[MonitoringPatientCard] = []
            for c in cards:
                if found:
                    filtered.append(c)
                elif c.patient_id == cursor:
                    found = True
            cards = filtered

        page = cards[:limit]
        next_cursor = page[-1].patient_id if len(page) == limit and len(cards) > limit else None

        return MonitoringDashboardResult(
            summary=summary,
            patients=tuple(page),
            next_cursor=next_cursor,
            total_count=total_count,
        )


def _sort_cards(cards: list[MonitoringPatientCard], sort_by: str) -> list[MonitoringPatientCard]:
    """Sort patient cards by the specified criteria.

    Always deterministic: secondary sort by patient_id, tertiary by encounter_id.
    """
    _RISK_ORDER = {"high": 3, "medium": 2, "low": 1, "unknown": 0}

    if sort_by == "risk_asc":
        return sorted(
            cards,
            key=lambda c: (
                _RISK_ORDER.get(c.risk_level, 0),
                c.patient_id,
                c.encounter_id,
            ),
        )
    if sort_by == "name_asc":
        return sorted(
            cards,
            key=lambda c: (c.display_code, c.patient_id, c.encounter_id),
        )
    if sort_by == "name_desc":
        return sorted(
            cards,
            key=lambda c: (c.display_code, c.patient_id, c.encounter_id),
            reverse=True,
        )
    if sort_by == "latest_desc":
        return sorted(
            cards,
            key=lambda c: (
                c.latest_clinical_time or "",
                c.patient_id,
                c.encounter_id,
            ),
            reverse=True,
        )
    # Default: risk_desc
    return sorted(
        cards,
        key=lambda c: (
            -_RISK_ORDER.get(c.risk_level, 0),
            c.patient_id,
            c.encounter_id,
        ),
    )
