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

# Map severity to dashboard risk level (前端契约)
_SEVERITY_TO_RISK: dict[str, str] = {
    AlertSeverity.CRITICAL.value: "high",
    AlertSeverity.HIGH.value: "high",
    AlertSeverity.WARNING.value: "medium",
    AlertSeverity.INFO.value: "low",
    AlertSeverity.UNGRADED.value: "low",
}

# Terminal statuses
_TERMINAL = frozenset(
    {
        RiskEventStatus.RESOLVED,
        RiskEventStatus.DISMISSED_FALSE_POSITIVE,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    }
)

# Data freshness thresholds (前端契约: fresh/recent/stale/expired/unknown)
_FRESH_SECONDS = 300  # 5 min
_RECENT_SECONDS = 3600  # 1 hour
_STALE_SECONDS = 86400  # 24 hours


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MonitoringSummary:
    """Aggregated dashboard summary — 前端 9 字段。"""

    patient_count: int = 0
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    open_event_count: int = 0
    unconfirmed_event_count: int = 0
    due_soon_task_count: int = 0
    overdue_task_count: int = 0
    data_interrupted_count: int = 0


@dataclass(frozen=True)
class MonitoringEvent:
    """Event summary for patient card — 前端 events[] 字段。"""

    event_id: str = ""
    event_type: str = ""
    severity: str = ""
    status: str = ""


@dataclass(frozen=True)
class MonitoringPatientCard:
    """Single patient monitoring card — 前端 patients[] 字段。"""

    patient_id: str = ""
    encounter_id: str = ""
    dept_code: str = ""
    bed_code: str = ""
    risk_level: str = ""
    active_event_count: int = 0
    has_unconfirmed: bool = False
    data_quality_status: str = "valid"
    freshness: str = "unknown"
    events: tuple[MonitoringEvent, ...] = ()


@dataclass(frozen=True)
class MonitoringDashboardResult:
    """Full dashboard query result — 前端顶层结构。"""

    patients: tuple[MonitoringPatientCard, ...] = ()
    total: int = 0
    page: int = 1
    page_size: int = 20
    total_pages: int = 0
    wards: tuple[str, ...] = ()


# ---------------------------------------------------------------------------
# Freshness computation (基于 ClinicalData 时间)
# ---------------------------------------------------------------------------


def compute_freshness(
    latest_clinical_time: datetime | None,
    now: datetime,
) -> str:
    """Compute freshness from latest clinical data time.

    Returns: fresh/recent/stale/expired/unknown
    Excludes future data.
    Does NOT create RiskEvent.
    """
    if latest_clinical_time is None:
        return "unknown"

    # 排除未来数据
    if latest_clinical_time > now:
        return "unknown"

    delta = (now - latest_clinical_time).total_seconds()
    if delta < _FRESH_SECONDS:
        return "fresh"
    if delta < _RECENT_SECONDS:
        return "recent"
    if delta < _STALE_SECONDS:
        return "stale"
    return "expired"


# ---------------------------------------------------------------------------
# Protocol (统一查询契约)
# ---------------------------------------------------------------------------


@runtime_checkable
class MonitoringQueryProtocol(Protocol):
    """监测大屏查询协议。

    Memory 和 PostgreSQL 实现都必须遵守此协议。
    Router 只依赖此协议，不判断后端类型。
    """

    async def get_summary(
        self,
        organization_id: str,
        facility_id: str,
    ) -> MonitoringSummary:
        """获取汇总统计。organization 来自 CurrentActor。"""
        ...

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
        """获取患者卡片数据。支持筛选、排序、分页。"""
        ...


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
        """获取汇总统计。"""
        now = self._now()

        # Patient summaries via existing query service logic
        active_events = await self._events.list_active(
            organization_id=organization_id,
            facility_id=facility_id,
        )

        # Group by patient+encounter
        patient_encounters: set[tuple[str, str]] = set()
        risk_levels: dict[tuple[str, str], str] = {}
        data_quality: dict[tuple[str, str], str] = {}

        high_risk = 0
        medium_risk = 0
        low_risk = 0
        open_events = 0
        unconfirmed_events = 0
        data_interrupted = 0

        for event in active_events:
            if event.status in _TERMINAL:
                continue

            key = (event.patient_id, event.encounter_id)
            patient_encounters.add(key)

            # Risk level
            risk = _SEVERITY_TO_RISK.get(event.severity.value, "low")
            existing_risk = risk_levels.get(key, "low")
            _RISK_ORDER = {"high": 3, "medium": 2, "low": 1}
            if _RISK_ORDER.get(risk, 0) > _RISK_ORDER.get(existing_risk, 0):
                risk_levels[key] = risk

            # Data quality
            if event.missing_data:
                data_quality[key] = "partial"

            # Open events (非终态)
            open_events += 1

            # Unconfirmed: status == OPEN (未确认)
            if event.status == RiskEventStatus.OPEN:
                unconfirmed_events += 1

        # Count patients by risk level
        for risk in risk_levels.values():
            if risk == "high":
                high_risk += 1
            elif risk == "medium":
                medium_risk += 1
            else:
                low_risk += 1

        # Count data interrupted
        for dq in data_quality.values():
            if dq == "partial":
                data_interrupted += 1

        # Task counts
        tasks = await self._tasks.list_tasks(
            organization_id=organization_id,
            facility_id=facility_id,
            limit=10000,
        )

        due_soon_count = 0
        overdue_count = 0

        for task in tasks:
            if not task.is_open:
                continue
            if task.status in {TaskStatus.OVERDUE, TaskStatus.ESCALATED}:
                overdue_count += 1
            elif task.due_at is not None:
                remaining = (task.due_at - now).total_seconds()
                if 0 < remaining <= 1800:  # 30 min
                    due_soon_count += 1

        return MonitoringSummary(
            patient_count=len(patient_encounters),
            high_risk_count=high_risk,
            medium_risk_count=medium_risk,
            low_risk_count=low_risk,
            open_event_count=open_events,
            unconfirmed_event_count=unconfirmed_events,
            due_soon_task_count=due_soon_count,
            overdue_task_count=overdue_count,
            data_interrupted_count=data_interrupted,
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
        """获取患者卡片数据。"""
        now = self._now()
        page_size = min(page_size, 100)
        page = max(page, 1)

        # Get all active events
        active_events = await self._events.list_active(
            organization_id=organization_id,
            facility_id=facility_id,
        )

        # Group events by (patient_id, encounter_id)
        groups: dict[tuple[str, str], list[RiskEvent]] = {}
        for event in active_events:
            if event.status in _TERMINAL:
                continue
            key = (event.patient_id, event.encounter_id)
            groups.setdefault(key, []).append(event)

        # Build cards
        cards: list[MonitoringPatientCard] = []

        for (patient_id, encounter_id), events in groups.items():
            # Determine highest severity
            _SEV_ORDER = {"critical": 4, "high": 3, "warning": 2, "info": 1, "ungraded": 0}
            highest = max(events, key=lambda e: _SEV_ORDER.get(e.severity.value, 0))

            risk_level_val = _SEVERITY_TO_RISK.get(highest.severity.value, "low")
            dept_code = highest.dept_code
            bed_code = highest.bed_code

            # Data quality
            has_missing = any(e.missing_data for e in events)
            data_quality_status = "partial" if has_missing else "valid"

            # Events list (前端契约)
            event_list: list[MonitoringEvent] = []
            has_unconfirmed = False
            for ev in events:
                event_list.append(
                    MonitoringEvent(
                        event_id=ev.event_id,
                        event_type=ev.event_type,
                        severity=ev.severity.value,
                        status=ev.status.value,
                    )
                )
                if ev.status == RiskEventStatus.OPEN:
                    has_unconfirmed = True

            # Freshness: use latest clinical data time
            latest_clinical_time = await self._get_latest_clinical_time(
                organization_id=organization_id,
                encounter_id=encounter_id,
            )
            freshness_val = compute_freshness(latest_clinical_time, now)

            cards.append(
                MonitoringPatientCard(
                    patient_id=patient_id,
                    encounter_id=encounter_id,
                    dept_code=dept_code,
                    bed_code=bed_code,
                    risk_level=risk_level_val,
                    active_event_count=len(events),
                    has_unconfirmed=has_unconfirmed,
                    data_quality_status=data_quality_status,
                    freshness=freshness_val,
                    events=tuple(event_list),
                )
            )

        # Apply filters
        if ward:
            cards = [c for c in cards if c.dept_code == ward]
        if risk_level:
            cards = [c for c in cards if c.risk_level == risk_level]
        if event_status:
            cards = [c for c in cards if any(e.status == event_status for e in c.events)]
        if freshness:
            cards = [c for c in cards if c.freshness == freshness]

        # Collect wards
        wards = sorted({c.dept_code for c in cards if c.dept_code})

        # Sort
        _RISK_ORDER = {"high": 3, "medium": 2, "low": 1}
        reverse = sort_order == "desc"

        if sort_by == "risk":
            cards.sort(key=lambda c: _RISK_ORDER.get(c.risk_level, 0), reverse=reverse)
        elif sort_by == "score":
            sev_order = {"critical": 4, "high": 3, "warning": 2, "info": 1, "ungraded": 0}

            def _max_score(card: MonitoringPatientCard) -> float:
                return max((sev_order.get(e.severity, 0) for e in card.events), default=0)

            cards.sort(key=_max_score, reverse=reverse)
        elif sort_by == "updated":
            # Sort by first event's status (proxy for recency)
            cards.sort(key=lambda c: c.patient_id, reverse=reverse)

        # Pagination (offset-based, 前端契约)
        total = len(cards)
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
        start = (page - 1) * page_size
        end = start + page_size
        page_cards = cards[start:end]

        return MonitoringDashboardResult(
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
        """Get latest valid clinical data time for an encounter.

        Excludes future data. Returns None if no data.
        """
        now = self._now()

        # Get all clinical data for this encounter
        items = await self._clinical_data.list_by_encounter(
            organization_id=organization_id,
            encounter_id=encounter_id,
            limit=200,
            include_history=False,
        )

        if not items:
            return None

        # Find latest valid clinical_time (排除未来数据)
        latest: datetime | None = None
        for item in items:
            if item.clinical_time > now:
                continue
            if item.data_quality == DataQuality.STALE:
                continue
            if latest is None or item.clinical_time > latest:
                latest = item.clinical_time

        return latest
