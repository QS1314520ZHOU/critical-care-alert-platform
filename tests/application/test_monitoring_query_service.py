"""Tests for MonitoringDashboardQueryService."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.application.lifecycle_service import FixedClock
from ccalert.application.monitoring_query_service import (
    MonitoringDashboardQueryService,
    compute_data_freshness,
    compute_risk_trend,
)
from ccalert.domain.clinical_task import ClinicalTask
from ccalert.domain.enums import (
    AlertSeverity,
    RiskEventStatus,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from ccalert.infra.memory_repository import (
    MemoryClinicalTaskRepository,
    MemoryRiskEventRepository,
)
from tests.conftest import make_event, utc_now

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def now() -> datetime:
    return datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


@pytest.fixture
def clock(now: datetime) -> FixedClock:
    return FixedClock(now)


@pytest.fixture
def event_repo() -> MemoryRiskEventRepository:
    return MemoryRiskEventRepository()


@pytest.fixture
def task_repo() -> MemoryClinicalTaskRepository:
    return MemoryClinicalTaskRepository()


class _NoOpClinicalDataAdapter:
    """Test adapter that returns None for clinical time."""

    async def find_latest_clinical_time(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> None:
        return None


@pytest.fixture
def service(
    event_repo: MemoryRiskEventRepository,
    task_repo: MemoryClinicalTaskRepository,
    clock: FixedClock,
) -> MonitoringDashboardQueryService:
    return MonitoringDashboardQueryService(
        event_repo=event_repo,
        task_repo=task_repo,
        clinical_data_port=_NoOpClinicalDataAdapter(),
        clock=clock,
    )


# Helper to make a task
def _make_task(
    *,
    task_id: str = "task-001",
    organization_id: str = "org-1",
    facility_id: str = "fac-1",
    patient_id: str = "pat-1",
    encounter_id: str = "enc-1",
    event_id: str = "evt-001",
    task_type: TaskType = TaskType.ACKNOWLEDGE_EVENT,
    status: TaskStatus = TaskStatus.PENDING,
    priority: TaskPriority = TaskPriority.HIGH,
    due_at: datetime | None = None,
    now: datetime | None = None,
) -> ClinicalTask:
    ts = now or utc_now()
    return ClinicalTask(
        task_id=task_id,
        task_key=f"key-{task_id}",
        organization_id=organization_id,
        facility_id=facility_id,
        patient_id=patient_id,
        encounter_id=encounter_id,
        event_id=event_id,
        episode_key="ep-001",
        task_type=task_type,
        status=status,
        priority=priority,
        title="Test task",
        description_code="test.task",
        created_at=ts,
        due_at=due_at,
    )


# ---------------------------------------------------------------------------
# Unit tests: compute_data_freshness
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_freshness_fresh(now: datetime):
    assert compute_data_freshness(now - timedelta(minutes=30), now) == "fresh"


@pytest.mark.asyncio
async def test_freshness_acceptable(now: datetime):
    assert compute_data_freshness(now - timedelta(hours=2), now) == "acceptable"


@pytest.mark.asyncio
async def test_freshness_stale(now: datetime):
    assert compute_data_freshness(now - timedelta(hours=5), now) == "stale"


@pytest.mark.asyncio
async def test_freshness_unknown():
    assert compute_data_freshness(None, datetime.now(UTC)) == "unknown"


# ---------------------------------------------------------------------------
# Unit tests: compute_risk_trend
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_trend_empty():
    assert compute_risk_trend([]) == "stable"


@pytest.mark.asyncio
async def test_trend_single(now: datetime):
    event = make_event(severity=AlertSeverity.HIGH, now=now)
    assert compute_risk_trend([event]) == "stable"


@pytest.mark.asyncio
async def test_trend_rising(now: datetime):
    e1 = make_event(event_id="e1", severity=AlertSeverity.INFO, now=now)
    e2 = make_event(event_id="e2", severity=AlertSeverity.HIGH, now=now + timedelta(minutes=5))
    assert compute_risk_trend([e1, e2]) == "rising"


@pytest.mark.asyncio
async def test_trend_falling(now: datetime):
    e1 = make_event(event_id="e1", severity=AlertSeverity.HIGH, now=now)
    e2 = make_event(event_id="e2", severity=AlertSeverity.INFO, now=now + timedelta(minutes=5))
    assert compute_risk_trend([e1, e2]) == "falling"


@pytest.mark.asyncio
async def test_trend_stable_same_severity(now: datetime):
    e1 = make_event(event_id="e1", severity=AlertSeverity.HIGH, now=now)
    e2 = make_event(event_id="e2", severity=AlertSeverity.HIGH, now=now + timedelta(minutes=5))
    assert compute_risk_trend([e1, e2]) == "stable"


# ---------------------------------------------------------------------------
# Summary tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_empty(service: MonitoringDashboardQueryService):
    summary = await service.get_summary(organization_id="org-1")
    assert summary.total_monitored_patients == 0
    assert summary.high_risk_count == 0
    assert summary.open_event_count == 0


@pytest.mark.asyncio
async def test_summary_with_events(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.CRITICAL,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        make_event(
            event_id="evt-2",
            patient_id="pat-2",
            encounter_id="enc-2",
            severity=AlertSeverity.WARNING,
            status=RiskEventStatus.ACKNOWLEDGED,
            deduplication_key="dedup-002",
            now=now,
        ),
        expected_version=0,
    )

    summary = await service.get_summary(organization_id="org-1")
    assert summary.total_monitored_patients == 2
    assert summary.high_risk_count == 1
    assert summary.medium_risk_count == 1
    assert summary.open_event_count == 2
    assert summary.unacknowledged_event_count == 1


@pytest.mark.asyncio
async def test_summary_terminal_events_excluded(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.RESOLVED,
            now=now,
        ),
        expected_version=0,
    )

    summary = await service.get_summary(organization_id="org-1")
    assert summary.total_monitored_patients == 0


@pytest.mark.asyncio
async def test_summary_stale_data_count(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    # Event with last_evaluated_at 5 hours ago (stale)
    old_time = now - timedelta(hours=5)
    await event_repo.save(
        make_event(
            event_id="evt-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=old_time,
        ),
        expected_version=0,
    )

    summary = await service.get_summary(organization_id="org-1")
    assert summary.stale_data_count == 1


@pytest.mark.asyncio
async def test_summary_task_counts(
    event_repo: MemoryRiskEventRepository,
    task_repo: MemoryClinicalTaskRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    # Add an event first
    await event_repo.save(
        make_event(
            event_id="evt-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    # Add tasks
    await task_repo.save(
        _make_task(
            task_id="task-1",
            status=TaskStatus.ASSIGNED,
            now=now,
        )
    )
    await task_repo.save(
        _make_task(
            task_id="task-2",
            status=TaskStatus.OVERDUE,
            now=now,
        )
    )

    summary = await service.get_summary(organization_id="org-1")
    assert summary.assigned_task_count == 2
    assert summary.overdue_task_count == 1


# ---------------------------------------------------------------------------
# Dashboard tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_empty(service: MonitoringDashboardQueryService):
    result = await service.get_dashboard(organization_id="org-1")
    assert result.total_count == 0
    assert len(result.patients) == 0
    assert result.next_cursor is None


@pytest.mark.asyncio
async def test_dashboard_multi_patient(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    for i in range(3):
        await event_repo.save(
            make_event(
                event_id=f"evt-{i}",
                patient_id=f"pat-{i}",
                encounter_id=f"enc-{i}",
                deduplication_key=f"dedup-{i}",
                severity=AlertSeverity.HIGH if i == 0 else AlertSeverity.WARNING,
                status=RiskEventStatus.OPEN,
                now=now,
            ),
            expected_version=0,
        )

    result = await service.get_dashboard(organization_id="org-1")
    assert result.total_count == 3
    assert len(result.patients) == 3


@pytest.mark.asyncio
async def test_dashboard_risk_sort_desc(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    await event_repo.save(
        make_event(
            event_id="evt-low",
            patient_id="pat-low",
            encounter_id="enc-low",
            deduplication_key="dedup-low",
            severity=AlertSeverity.INFO,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        make_event(
            event_id="evt-high",
            patient_id="pat-high",
            encounter_id="enc-high",
            deduplication_key="dedup-high",
            severity=AlertSeverity.CRITICAL,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    result = await service.get_dashboard(organization_id="org-1", sort_by="risk_desc")
    assert result.patients[0].risk_level == "high"
    assert result.patients[1].risk_level == "low"


@pytest.mark.asyncio
async def test_dashboard_risk_sort_asc(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    await event_repo.save(
        make_event(
            event_id="evt-low",
            patient_id="pat-low",
            encounter_id="enc-low",
            deduplication_key="dedup-low",
            severity=AlertSeverity.INFO,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        make_event(
            event_id="evt-high",
            patient_id="pat-high",
            encounter_id="enc-high",
            deduplication_key="dedup-high",
            severity=AlertSeverity.CRITICAL,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    result = await service.get_dashboard(organization_id="org-1", sort_by="risk_asc")
    assert result.patients[0].risk_level == "low"
    assert result.patients[1].risk_level == "high"


@pytest.mark.asyncio
async def test_dashboard_filter_risk_level(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    await event_repo.save(
        make_event(
            event_id="evt-high",
            patient_id="pat-high",
            encounter_id="enc-high",
            deduplication_key="dedup-high",
            severity=AlertSeverity.CRITICAL,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        make_event(
            event_id="evt-low",
            patient_id="pat-low",
            encounter_id="enc-low",
            deduplication_key="dedup-low",
            severity=AlertSeverity.INFO,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    result = await service.get_dashboard(organization_id="org-1", risk_level="high")
    assert result.total_count == 1
    assert result.patients[0].risk_level == "high"


@pytest.mark.asyncio
async def test_dashboard_pagination(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    for i in range(5):
        await event_repo.save(
            make_event(
                event_id=f"evt-{i}",
                patient_id=f"pat-{i:03d}",
                encounter_id=f"enc-{i}",
                deduplication_key=f"dedup-{i}",
                severity=AlertSeverity.HIGH,
                status=RiskEventStatus.OPEN,
                now=now,
            ),
            expected_version=0,
        )

    # Get first page
    result = await service.get_dashboard(organization_id="org-1", limit=2)
    assert len(result.patients) == 2
    assert result.next_cursor is not None

    # Get second page using cursor
    result2 = await service.get_dashboard(organization_id="org-1", limit=2, cursor=result.next_cursor)
    assert len(result2.patients) == 2

    # Ensure no overlap
    ids_page1 = {p.patient_id for p in result.patients}
    ids_page2 = {p.patient_id for p in result2.patients}
    assert ids_page1.isdisjoint(ids_page2)


@pytest.mark.asyncio
async def test_dashboard_deterministic_sort(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    """Same severity/priority events are sorted deterministically by patient_id."""
    for i in range(3):
        await event_repo.save(
            make_event(
                event_id=f"evt-{i}",
                patient_id=f"pat-{2 - i}",  # pat-2, pat-1, pat-0
                encounter_id=f"enc-{i}",
                deduplication_key=f"dedup-{i}",
                severity=AlertSeverity.HIGH,
                status=RiskEventStatus.OPEN,
                now=now,
            ),
            expected_version=0,
        )

    result1 = await service.get_dashboard(organization_id="org-1")
    result2 = await service.get_dashboard(organization_id="org-1")

    ids1 = [p.patient_id for p in result1.patients]
    ids2 = [p.patient_id for p in result2.patients]
    assert ids1 == ids2


@pytest.mark.asyncio
async def test_dashboard_allowed_actions(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    result = await service.get_dashboard(organization_id="org-1")
    assert "acknowledge" in result.patients[0].allowed_actions


@pytest.mark.asyncio
async def test_dashboard_no_pii(
    event_repo: MemoryRiskEventRepository,
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    """Patient cards do not contain PII."""
    await event_repo.save(
        make_event(
            event_id="evt-1",
            patient_id="pat-001",
            encounter_id="enc-001",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    result = await service.get_dashboard(organization_id="org-1")
    card = result.patients[0]
    # display_code is masked
    assert "P-" in card.display_code
    assert card.display_code != "pat-001"


@pytest.mark.asyncio
async def test_summary_generated_at(
    service: MonitoringDashboardQueryService,
    now: datetime,
):
    summary = await service.get_summary(organization_id="org-1")
    assert summary.generated_at == now.isoformat()
