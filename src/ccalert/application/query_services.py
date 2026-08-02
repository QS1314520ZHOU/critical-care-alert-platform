"""Query application services for the clinical risk workbench.

These services provide read-only queries over the repository layer.
They do NOT contain business logic or state mutation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..domain.enums import AlertSeverity, Priority, RiskEventStatus
from ..domain.repository import EventHistoryRepository, RiskEventRepository
from ..domain.risk_event import RiskEvent

# ---------------------------------------------------------------------------
# Data classes for query results
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PatientRiskSummary:
    """Aggregated risk summary for a single patient encounter."""

    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    active_event_count: int
    highest_severity: str
    highest_priority: str
    latest_event_at: datetime | None
    data_quality_status: str


@dataclass(frozen=True)
class EventListResult:
    """Paginated event list."""

    events: list[RiskEvent]
    next_cursor: str | None
    total_count: int


# ---------------------------------------------------------------------------
# Severity / Priority ordering
# ---------------------------------------------------------------------------

_SEVERITY_ORDER: dict[str, int] = {
    AlertSeverity.UNGRADED.value: 0,
    AlertSeverity.INFO.value: 1,
    AlertSeverity.WARNING.value: 2,
    AlertSeverity.HIGH.value: 3,
    AlertSeverity.CRITICAL.value: 4,
}

_PRIORITY_ORDER: dict[str, int] = {
    Priority.P3.value: 0,
    Priority.P2.value: 1,
    Priority.P1.value: 2,
    Priority.P0.value: 3,
}


def _higher_severity(a: str, b: str) -> str:
    return a if _SEVERITY_ORDER.get(a, 0) >= _SEVERITY_ORDER.get(b, 0) else b


def _higher_priority(a: str, b: str) -> str:
    return a if _PRIORITY_ORDER.get(a, 0) >= _PRIORITY_ORDER.get(b, 0) else b


# ---------------------------------------------------------------------------
# PatientRiskQueryService
# ---------------------------------------------------------------------------


class PatientRiskQueryService:
    """Query patient-level risk summaries."""

    def __init__(self, event_repo: RiskEventRepository) -> None:
        self._events = event_repo

    async def list_patients(
        self,
        organization_id: str,
        facility_id: str | None = None,
        event_status: str | None = None,
        minimum_severity: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[PatientRiskSummary]:
        """List patient risk summaries, aggregated from active events."""
        limit = min(limit, 100)

        # Get all active events for the organization
        active_events = await self._events.list_active(
            organization_id=organization_id,
            facility_id=facility_id,
        )

        # Apply status filter (for active events, only non-terminal are returned by list_active)
        # If event_status is specified, we need to filter differently
        if event_status:
            status_val = RiskEventStatus(event_status)
            # For non-active statuses, we'd need a different query; for now filter active set
            if status_val not in {
                RiskEventStatus.OPEN,
                RiskEventStatus.ACKNOWLEDGED,
                RiskEventStatus.ASSESSING,
                RiskEventStatus.ACTION_IN_PROGRESS,
                RiskEventStatus.PENDING_REVIEW,
            }:
                return []

        # Apply minimum severity filter
        if minimum_severity:
            min_sev_order = _SEVERITY_ORDER.get(minimum_severity, 0)
            active_events = [e for e in active_events if _SEVERITY_ORDER.get(e.severity.value, 0) >= min_sev_order]

        # Group by patient+encounter
        groups: dict[tuple[str, str, str, str], list[RiskEvent]] = {}
        for event in active_events:
            key = (event.organization_id, event.facility_id, event.patient_id, event.encounter_id)
            groups.setdefault(key, []).append(event)

        # Build summaries
        summaries: list[PatientRiskSummary] = []
        for (org_id, fac_id, pat_id, enc_id), events in groups.items():
            highest_sev = AlertSeverity.UNGRADED.value
            highest_pri = Priority.P3.value
            latest_at: datetime | None = None
            dq_status = "valid"

            for e in events:
                highest_sev = _higher_severity(highest_sev, e.severity.value)
                highest_pri = _higher_priority(highest_pri, e.priority.value)
                if latest_at is None or e.updated_at > latest_at:
                    latest_at = e.updated_at
                # Check data quality from missing_data
                if e.missing_data:
                    dq_status = "partial"

            summaries.append(
                PatientRiskSummary(
                    organization_id=org_id,
                    facility_id=fac_id,
                    patient_id=pat_id,
                    encounter_id=enc_id,
                    active_event_count=len(events),
                    highest_severity=highest_sev,
                    highest_priority=highest_pri,
                    latest_event_at=latest_at,
                    data_quality_status=dq_status,
                )
            )

        # Sort by severity desc, then priority desc, then latest_event_at desc
        summaries.sort(
            key=lambda s: (
                -_SEVERITY_ORDER.get(s.highest_severity, 0),
                -_PRIORITY_ORDER.get(s.highest_priority, 0),
                -(s.latest_event_at.timestamp() if s.latest_event_at else 0),
            )
        )

        # Apply cursor pagination
        if cursor:
            # Cursor is patient_id of last item
            found = False
            filtered: list[PatientRiskSummary] = []
            for s in summaries:
                if found:
                    filtered.append(s)
                elif s.patient_id == cursor:
                    found = True
            summaries = filtered

        return summaries[:limit]


# ---------------------------------------------------------------------------
# RiskEventQueryService
# ---------------------------------------------------------------------------


class RiskEventQueryService:
    """Query risk events with filtering and pagination."""

    def __init__(self, event_repo: RiskEventRepository) -> None:
        self._events = event_repo

    async def list_events(
        self,
        organization_id: str,
        facility_id: str | None = None,
        patient_id: str | None = None,
        encounter_id: str | None = None,
        status: str | None = None,
        severity: str | None = None,
        priority: str | None = None,
        rule_id: str | None = None,
        episode_key: str | None = None,
        updated_since: datetime | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> EventListResult:
        """List events with filtering and cursor pagination."""
        limit = min(limit, 100)

        # If patient_id is specified, use patient-scoped query
        if patient_id and encounter_id:
            events = await self._events.find_by_encounter(
                organization_id=organization_id,
                encounter_id=encounter_id,
            )
            events = [e for e in events if e.patient_id == patient_id]
        elif patient_id:
            events = await self._events.find_active_by_patient(
                organization_id=organization_id,
                patient_id=patient_id,
            )
        elif encounter_id:
            events = await self._events.find_by_encounter(
                organization_id=organization_id,
                encounter_id=encounter_id,
            )
        else:
            # Get active events (includes all non-terminal)
            events = await self._events.list_active(
                organization_id=organization_id,
                facility_id=facility_id,
            )

        # Apply filters
        if facility_id and not patient_id and not encounter_id:
            events = [e for e in events if e.facility_id == facility_id]
        if status:
            events = [e for e in events if e.status.value == status]
        if severity:
            events = [e for e in events if e.severity.value == severity]
        if priority:
            events = [e for e in events if e.priority.value == priority]
        if rule_id:
            events = [e for e in events if e.rule_id == rule_id]
        if episode_key:
            events = [e for e in events if e.episode_key == episode_key]
        if updated_since:
            events = [e for e in events if e.updated_at >= updated_since]

        # Sort by updated_at desc, then event_id for determinism
        events.sort(key=lambda e: (e.updated_at, e.event_id), reverse=True)

        total_count = len(events)

        # Apply cursor pagination
        if cursor:
            found = False
            filtered: list[RiskEvent] = []
            for e in events:
                if found:
                    filtered.append(e)
                elif e.event_id == cursor:
                    found = True
            events = filtered

        page = events[:limit]
        next_cursor = page[-1].event_id if len(page) == limit and len(events) > limit else None

        return EventListResult(
            events=page,
            next_cursor=next_cursor,
            total_count=total_count,
        )

    async def get_event(
        self,
        event_id: str,
        organization_id: str,
    ) -> RiskEvent | None:
        """Get a single event by ID, scoped to organization."""
        event = await self._events.find_by_id(event_id)
        if event is None:
            return None
        if event.organization_id != organization_id:
            return None  # fail-closed: cross-org returns None
        return event

    async def get_events_for_patient(
        self,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
    ) -> list[RiskEvent]:
        """Get all events for a specific patient encounter."""
        events = await self._events.find_by_encounter(
            organization_id=organization_id,
            encounter_id=encounter_id,
        )
        return [e for e in events if e.patient_id == patient_id]


# ---------------------------------------------------------------------------
# EventHistoryQueryService
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HistoryEntry:
    """A single history record for display."""

    record_type: str
    timestamp: datetime
    actor: str
    detail: str
    version: int | None = None


class EventHistoryQueryService:
    """Query event lifecycle history."""

    def __init__(self, history_repo: EventHistoryRepository) -> None:
        self._history = history_repo

    async def get_history(self, event_id: str) -> list[HistoryEntry]:
        """Get all history records for an event, sorted by timestamp."""
        raw: dict[str, list[Any]] = await self._history.list_by_event(event_id)
        entries: list[HistoryEntry] = []

        for ack in raw.get("acknowledgements", []):
            entries.append(
                HistoryEntry(
                    record_type="ACKNOWLEDGEMENT",
                    timestamp=ack.acknowledged_at,
                    actor=ack.acknowledged_by,
                    detail="确认事件" + (f"：{ack.note}" if ack.note else ""),
                )
            )

        for action in raw.get("actions", []):
            entries.append(
                HistoryEntry(
                    record_type="INTERVENTION",
                    timestamp=action.performed_at,
                    actor=action.performed_by,
                    detail=f"处置措施：{action.action_type} — {action.description}",
                )
            )

        for review in raw.get("reviews", []):
            outcome_cn = {
                "resolved": "解除事件",
                "dismissed_false_positive": "排除误报",
                "cancelled_data_error": "因数据问题取消",
            }.get(review.outcome, review.outcome)
            entries.append(
                HistoryEntry(
                    record_type="REVIEW",
                    timestamp=review.reviewed_at,
                    actor=review.reviewed_by,
                    detail=f"临床复查：{outcome_cn}" + (f" — {review.note}" if review.note else ""),
                )
            )

        for esc in raw.get("escalations", []):
            entries.append(
                HistoryEntry(
                    record_type="ESCALATION",
                    timestamp=esc.triggered_at,
                    actor=esc.escalated_by,
                    detail=f"风险升级：{esc.previous_priority.value} → {esc.new_priority.value}（{esc.reason}）",
                )
            )

        for reopen in raw.get("reopens", []):
            from_status_cn = {
                "resolved": "已解除",
                "open": "待确认",
                "acknowledged": "已确认",
                "assessing": "评估中",
                "action_in_progress": "处置中",
                "pending_review": "待复查",
            }.get(reopen.from_status.value, reopen.from_status.value)
            entries.append(
                HistoryEntry(
                    record_type="REOPENED",
                    timestamp=reopen.reopened_at,
                    actor=reopen.reopened_by,
                    detail=f"重新开启（原状态：{from_status_cn}）：{reopen.reason}",
                )
            )

        # Sort by timestamp
        entries.sort(key=lambda e: e.timestamp)
        return entries
