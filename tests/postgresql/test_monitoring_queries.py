"""PostgreSQL integration tests for monitoring queries.

Requires CCALERT_TEST_DATABASE_URL to be set.
Tests cover: summary counts, patient cards, task counts, clinical data freshness,
organization isolation, risk level filtering.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from ccalert.application.lifecycle_service import FixedClock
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
from ccalert.infra.postgresql.monitoring_queries import PostgreSQLMonitoringQueryService
from ccalert.infra.postgresql.repositories import (
    PGClinicalTaskRepository,
    PGRiskEventRepository,
)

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
        risk_score=8.0,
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
    clock = FixedClock(_now())
    svc = PostgreSQLMonitoringQueryService(session, clock)
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.patient_count == 0
    assert summary.high_risk_count == 0
    assert summary.open_event_count == 0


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

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.patient_count == 2
    assert summary.high_risk_count == 1
    assert summary.medium_risk_count == 1
    assert summary.open_event_count == 2
    assert summary.unconfirmed_event_count == 1


@pytest.mark.asyncio
async def test_summary_terminal_excluded(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(
        _make_event(event_id="evt-resolved", status=RiskEventStatus.RESOLVED, now=now),
        expected_version=0,
    )

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.patient_count == 0


@pytest.mark.asyncio
async def test_summary_open_vs_unconfirmed(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(
        _make_event(
            event_id="evt-open",
            patient_id="pat-1",
            encounter_id="enc-1",
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        _make_event(
            event_id="evt-ack",
            patient_id="pat-2",
            encounter_id="enc-2",
            status=RiskEventStatus.ACKNOWLEDGED,
            now=now,
        ),
        expected_version=0,
    )

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.open_event_count == 2
    assert summary.unconfirmed_event_count == 1


@pytest.mark.asyncio
async def test_summary_org_isolation(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(_make_event(event_id="evt-org1", org="org-1", now=now), expected_version=0)
    await event_repo.save(_make_event(event_id="evt-org2", org="org-2", now=now), expected_version=0)

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    s1 = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert s1.patient_count == 1
    s2 = await svc.get_summary(organization_id="org-2", facility_id="fac-1")
    assert s2.patient_count == 1


# ---------------------------------------------------------------------------
# Task counts tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task_counts_empty(session: AsyncSession):
    clock = FixedClock(_now())
    svc = PostgreSQLMonitoringQueryService(session, clock)
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.due_soon_task_count == 0
    assert summary.overdue_task_count == 0


@pytest.mark.asyncio
async def test_task_counts_with_tasks(session: AsyncSession):
    task_repo = PGClinicalTaskRepository(session)
    now = _now()
    await task_repo.save(_make_task(task_id="task-1", status=TaskStatus.ASSIGNED, now=now))
    await task_repo.save(_make_task(task_id="task-2", status=TaskStatus.OVERDUE, now=now))

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.overdue_task_count == 1


# ---------------------------------------------------------------------------
# Clinical data freshness tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_latest_clinical_time_empty(session: AsyncSession):
    clock = FixedClock(_now())
    svc = PostgreSQLMonitoringQueryService(session, clock)
    result = await svc._get_latest_clinical_time(organization_id="org-1", encounter_id="enc-1", now=_now())
    assert result is None


@pytest.mark.asyncio
async def test_latest_clinical_time_with_data(session: AsyncSession):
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

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    result = await svc._get_latest_clinical_time(organization_id="org-1", encounter_id="enc-001", now=now)
    assert result is not None


# ---------------------------------------------------------------------------
# Risk level filtering tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_risk_levels(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(
        _make_event(event_id="evt-crit", severity=AlertSeverity.CRITICAL, now=now), expected_version=0
    )
    await event_repo.save(_make_event(event_id="evt-high", severity=AlertSeverity.HIGH, now=now), expected_version=0)
    await event_repo.save(_make_event(event_id="evt-warn", severity=AlertSeverity.WARNING, now=now), expected_version=0)
    await event_repo.save(_make_event(event_id="evt-info", severity=AlertSeverity.INFO, now=now), expected_version=0)

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.high_risk_count == 2
    assert summary.medium_risk_count == 1
    assert summary.low_risk_count == 1


# ---------------------------------------------------------------------------
# Patient card queries tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_patient_cards_empty(session: AsyncSession):
    clock = FixedClock(_now())
    svc = PostgreSQLMonitoringQueryService(session, clock)
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1")
    assert result.total == 0
    assert len(result.patients) == 0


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

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1")
    assert result.total == 1
    assert len(result.patients) == 1
    card = result.patients[0]
    assert card.patient_id == "pat-1"
    assert card.risk_level == "high"
    assert card.has_unconfirmed is True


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
            event_id="evt-low", patient_id="pat-low", encounter_id="enc-low", severity=AlertSeverity.INFO, now=now
        ),
        expected_version=0,
    )

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1", risk_level="high")
    assert result.total == 1
    assert result.patients[0].risk_level == "high"


@pytest.mark.asyncio
async def test_patient_cards_pagination(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    for i in range(5):
        await event_repo.save(
            _make_event(event_id=f"evt-{i}", patient_id=f"pat-{i:03d}", encounter_id=f"enc-{i}", now=now),
            expected_version=0,
        )

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1", page=1, page_size=2)
    assert result.total == 5
    assert len(result.patients) == 2
    result2 = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1", page=2, page_size=2)
    assert len(result2.patients) == 2


@pytest.mark.asyncio
async def test_patient_cards_org_isolation(session: AsyncSession):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(_make_event(event_id="evt-org1", org="org-1", now=now), expected_version=0)
    await event_repo.save(_make_event(event_id="evt-org2", org="org-2", now=now), expected_version=0)

    clock = FixedClock(now)
    svc = PostgreSQLMonitoringQueryService(session, clock)
    r1 = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1")
    assert r1.total == 1
    r2 = await svc.get_dashboard(organization_id="org-2", facility_id="fac-1")
    assert r2.total == 1
