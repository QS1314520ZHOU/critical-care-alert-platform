"""PostgreSQL integration tests for monitoring queries.

Requires CCALERT_TEST_DATABASE_URL to be set.
Tests cover:
- Summary counts aggregation
- Patient card queries
- Task count queries
- Clinical data freshness
- Organization isolation
- Risk level filtering
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ccalert.domain.clinical_task import ClinicalTask
from ccalert.domain.enums import (
    AlertDomain,
    AlertSeverity,
    Priority,
    RiskEventStatus,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from ccalert.domain.risk_event import RiskEvent
from ccalert.infra.postgresql.monitoring_queries import MonitoringQueryService
from ccalert.infra.postgresql.repositories import (
    PGClinicalTaskRepository,
    PGRiskEventRepository,
)

# Skip entire module if CCALERT_TEST_DATABASE_URL is not set
pytestmark = pytest.mark.skipif(
    not os.environ.get("CCALERT_TEST_DATABASE_URL"),
    reason="CCALERT_TEST_DATABASE_URL not set",
)


def _now() -> datetime:
    return datetime.now(UTC)


def _make_event(
    *,
    event_id: str = "evt-001",
    org: str = "org-1",
    fac: str = "fac-1",
    patient_id: str = "pat-001",
    encounter_id: str = "enc-001",
    severity: AlertSeverity = AlertSeverity.HIGH,
    status: RiskEventStatus = RiskEventStatus.OPEN,
    risk_score: float = 8.0,
    now: datetime | None = None,
) -> RiskEvent:
    ts = now or _now()
    return RiskEvent(
        event_id=event_id,
        organization_id=org,
        facility_id=fac,
        patient_id=patient_id,
        encounter_id=encounter_id,
        dept_code="ICU",
        bed_code="B01",
        deduplication_key=f"dedup-{event_id}",
        source_finding_id=f"find-{event_id}",
        event_type="vital_sign_high",
        event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
        severity=severity,
        priority=Priority.P1,
        status=status,
        risk_score=risk_score,
        rule_id="RULE-001",
        rule_version="1.0",
        version=1,
        first_detected_at=ts,
        last_evaluated_at=ts,
        created_at=ts,
        updated_at=ts,
    )


def _make_task(
    *,
    task_id: str = "task-001",
    org: str = "org-1",
    fac: str = "fac-1",
    patient_id: str = "pat-001",
    encounter_id: str = "enc-001",
    event_id: str = "evt-001",
    status: TaskStatus = TaskStatus.PENDING,
    now: datetime | None = None,
) -> ClinicalTask:
    ts = now or _now()
    return ClinicalTask(
        task_id=task_id,
        task_key=f"key-{task_id}",
        organization_id=org,
        facility_id=fac,
        patient_id=patient_id,
        encounter_id=encounter_id,
        event_id=event_id,
        episode_key="ep-001",
        task_type=TaskType.ACKNOWLEDGE_EVENT,
        status=status,
        priority=TaskPriority.HIGH,
        title="Test task",
        description_code="test.task",
        created_at=ts,
    )


# ---------------------------------------------------------------------------
# Summary counts tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_counts_empty(session: AsyncSession):
    svc = MonitoringQueryService(session)
    counts = await svc.get_summary_counts(organization_id="org-1")
    assert counts["total_monitored_patients"] == 0
    assert counts["high_risk_count"] == 0
    assert counts["open_event_count"] == 0


@pytest.mark.asyncio
async def test_summary_counts_with_events(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()

    await event_repo.save(
        _make_event(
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
        _make_event(
            event_id="evt-2",
            patient_id="pat-2",
            encounter_id="enc-2",
            severity=AlertSeverity.WARNING,
            status=RiskEventStatus.ACKNOWLEDGED,
            now=now,
        ),
        expected_version=0,
    )

    svc = MonitoringQueryService(session)
    counts = await svc.get_summary_counts(organization_id="org-1")
    assert counts["total_monitored_patients"] == 2
    assert counts["high_risk_count"] == 1
    assert counts["medium_risk_count"] == 1
    assert counts["open_event_count"] == 2
    assert counts["unacknowledged_event_count"] == 1


@pytest.mark.asyncio
async def test_summary_counts_terminal_excluded(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()

    await event_repo.save(
        _make_event(
            event_id="evt-resolved",
            status=RiskEventStatus.RESOLVED,
            now=now,
        ),
        expected_version=0,
    )

    svc = MonitoringQueryService(session)
    counts = await svc.get_summary_counts(organization_id="org-1")
    assert counts["total_monitored_patients"] == 0


@pytest.mark.asyncio
async def test_summary_counts_stale_data(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    old_time = _now() - timedelta(hours=5)

    await event_repo.save(
        _make_event(event_id="evt-stale", now=old_time),
        expected_version=0,
    )

    svc = MonitoringQueryService(session)
    counts = await svc.get_summary_counts(organization_id="org-1", now=_now())
    assert counts["stale_data_count"] == 1


# ---------------------------------------------------------------------------
# Task counts tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task_counts_empty(session: AsyncSession):
    svc = MonitoringQueryService(session)
    counts = await svc.get_task_counts(organization_id="org-1")
    assert counts["assigned_task_count"] == 0
    assert counts["overdue_task_count"] == 0


@pytest.mark.asyncio
async def test_task_counts_with_tasks(session: AsyncSession):
    task_repo = PGClinicalTaskRepository(session)
    now = _now()

    await task_repo.save(_make_task(task_id="task-1", status=TaskStatus.ASSIGNED, now=now))
    await task_repo.save(_make_task(task_id="task-2", status=TaskStatus.OVERDUE, now=now))

    svc = MonitoringQueryService(session)
    counts = await svc.get_task_counts(organization_id="org-1")
    assert counts["assigned_task_count"] == 2
    assert counts["overdue_task_count"] == 1


# ---------------------------------------------------------------------------
# Clinical data freshness tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_latest_clinical_time_empty(session: AsyncSession):
    svc = MonitoringQueryService(session)
    result = await svc.get_latest_clinical_time(
        organization_id="org-1",
        encounter_id="enc-1",
    )
    assert result is None


@pytest.mark.asyncio
async def test_latest_clinical_time_with_data(session: AsyncSession):
    # Insert clinical data directly via ORM
    from ccalert.infra.postgresql.models import ClinicalDataItemRow

    now = _now()
    row = ClinicalDataItemRow(
        item_id="item-001",
        organization_id="org-1",
        facility_id="fac-1",
        patient_id="pat-001",
        encounter_id="enc-001",
        item_type="clinical_score",
        code="SOFA",
        value_number=8.0,
        unit="points",
        clinical_time=now,
        available_at=now,
        revision=1,
        logical_signature="sig-001",
        source_code="manual",
        data_quality="valid",
    )
    session.add(row)
    await session.flush()

    svc = MonitoringQueryService(session)
    result = await svc.get_latest_clinical_time(
        organization_id="org-1",
        encounter_id="enc-001",
    )
    assert result is not None


# ---------------------------------------------------------------------------
# Organization isolation tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_org_isolation(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()

    # Event for org-1
    await event_repo.save(
        _make_event(event_id="evt-org1", org="org-1", now=now),
        expected_version=0,
    )
    # Event for org-2
    await event_repo.save(
        _make_event(event_id="evt-org2", org="org-2", now=now),
        expected_version=0,
    )

    svc = MonitoringQueryService(session)
    counts = await svc.get_summary_counts(organization_id="org-1")
    assert counts["total_monitored_patients"] == 1

    counts2 = await svc.get_summary_counts(organization_id="org-2")
    assert counts2["total_monitored_patients"] == 1


@pytest.mark.asyncio
async def test_task_counts_org_isolation(session: AsyncSession):
    task_repo = PGClinicalTaskRepository(session)
    now = _now()

    await task_repo.save(_make_task(task_id="task-org1", org="org-1", now=now))
    await task_repo.save(_make_task(task_id="task-org2", org="org-2", now=now))

    svc = MonitoringQueryService(session)
    counts = await svc.get_task_counts(organization_id="org-1")
    assert counts["assigned_task_count"] == 1

    counts2 = await svc.get_task_counts(organization_id="org-2")
    assert counts2["assigned_task_count"] == 1


# ---------------------------------------------------------------------------
# Risk level filtering tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_counts_risk_levels(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()

    await event_repo.save(
        _make_event(event_id="evt-crit", severity=AlertSeverity.CRITICAL, now=now),
        expected_version=0,
    )
    await event_repo.save(
        _make_event(event_id="evt-high", severity=AlertSeverity.HIGH, now=now),
        expected_version=0,
    )
    await event_repo.save(
        _make_event(event_id="evt-warn", severity=AlertSeverity.WARNING, now=now),
        expected_version=0,
    )
    await event_repo.save(
        _make_event(event_id="evt-info", severity=AlertSeverity.INFO, now=now),
        expected_version=0,
    )
    await event_repo.save(
        _make_event(event_id="evt-ungraded", severity=AlertSeverity.UNGRADED, now=now),
        expected_version=0,
    )

    svc = MonitoringQueryService(session)
    counts = await svc.get_summary_counts(organization_id="org-1")
    assert counts["high_risk_count"] == 2  # critical + high
    assert counts["medium_risk_count"] == 1  # warning
    assert counts["low_risk_count"] == 1  # info
    assert counts["unknown_risk_count"] == 1  # ungraded


# ---------------------------------------------------------------------------
# Facility filter tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_facility_filter(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()

    await event_repo.save(
        _make_event(event_id="evt-1", fac="fac-1", now=now),
        expected_version=0,
    )
    await event_repo.save(
        _make_event(event_id="evt-2", fac="fac-2", now=now),
        expected_version=0,
    )

    svc = MonitoringQueryService(session)
    counts = await svc.get_summary_counts(organization_id="org-1", facility_id="fac-1")
    assert counts["total_monitored_patients"] == 1


# ---------------------------------------------------------------------------
# Patient card queries tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_patient_cards_empty(session: AsyncSession):
    svc = MonitoringQueryService(session)
    result = await svc.get_patient_cards(organization_id="org-1")
    assert result["total_count"] == 0
    assert result["cards"] == []


@pytest.mark.asyncio
async def test_patient_cards_with_events(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()

    await event_repo.save(
        _make_event(
            event_id="evt-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.CRITICAL,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    svc = MonitoringQueryService(session)
    result = await svc.get_patient_cards(organization_id="org-1")
    assert result["total_count"] == 1
    assert len(result["cards"]) == 1
    card = result["cards"][0]
    assert card["patient_id"] == "pat-1"
    assert card["risk_level"] == "high"
    assert card["event_status"] == "open"


@pytest.mark.asyncio
async def test_patient_cards_risk_filter(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()

    await event_repo.save(
        _make_event(
            event_id="evt-high",
            patient_id="pat-high",
            encounter_id="enc-high",
            severity=AlertSeverity.CRITICAL,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        _make_event(
            event_id="evt-low",
            patient_id="pat-low",
            encounter_id="enc-low",
            severity=AlertSeverity.INFO,
            now=now,
        ),
        expected_version=0,
    )

    svc = MonitoringQueryService(session)
    result = await svc.get_patient_cards(organization_id="org-1", risk_level="high")
    assert result["total_count"] == 1
    assert result["cards"][0]["risk_level"] == "high"


@pytest.mark.asyncio
async def test_patient_cards_pagination(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()

    for i in range(5):
        await event_repo.save(
            _make_event(
                event_id=f"evt-{i}",
                patient_id=f"pat-{i:03d}",
                encounter_id=f"enc-{i}",
                now=now,
            ),
            expected_version=0,
        )

    svc = MonitoringQueryService(session)
    result = await svc.get_patient_cards(organization_id="org-1", limit=2, offset=0)
    assert result["total_count"] == 5
    assert len(result["cards"]) == 2

    result2 = await svc.get_patient_cards(organization_id="org-1", limit=2, offset=2)
    assert len(result2["cards"]) == 2


# ---------------------------------------------------------------------------
# Task counts per patient tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task_counts_per_patient_empty(session: AsyncSession):
    svc = MonitoringQueryService(session)
    result = await svc.get_task_counts_per_patient(
        organization_id="org-1",
        patient_encounters=[("pat-1", "enc-1")],
    )
    assert result == {}


@pytest.mark.asyncio
async def test_task_counts_per_patient_with_tasks(session: AsyncSession):
    task_repo = PGClinicalTaskRepository(session)
    now = _now()

    await task_repo.save(
        _make_task(
            task_id="task-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            status=TaskStatus.ASSIGNED,
            now=now,
        )
    )
    await task_repo.save(
        _make_task(
            task_id="task-2",
            patient_id="pat-1",
            encounter_id="enc-1",
            status=TaskStatus.OVERDUE,
            now=now,
        )
    )

    svc = MonitoringQueryService(session)
    result = await svc.get_task_counts_per_patient(
        organization_id="org-1",
        patient_encounters=[("pat-1", "enc-1")],
    )
    assert result[("pat-1", "enc-1")]["open_task_count"] == 2
    assert result[("pat-1", "enc-1")]["overdue_task_count"] == 1
