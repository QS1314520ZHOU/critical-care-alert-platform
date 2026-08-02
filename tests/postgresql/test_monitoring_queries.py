"""PostgreSQL integration tests for monitoring queries.

Requires CCALERT_TEST_DATABASE_URL to be set.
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
from ccalert.infra.postgresql.models import ClinicalDataItemRow
from ccalert.infra.postgresql.monitoring_queries import PostgreSQLMonitoringQueryService
from ccalert.infra.postgresql.repositories import PGClinicalTaskRepository, PGRiskEventRepository

pytestmark = pytest.mark.skipif(
    not os.environ.get("CCALERT_TEST_DATABASE_URL"),
    reason="CCALERT_TEST_DATABASE_URL not set",
)


def _now() -> datetime:
    return datetime.now(UTC)


def _make_event(
    *,
    event_id="evt-001",
    org="org-1",
    fac="fac-1",
    patient_id="pat-001",
    encounter_id="enc-001",
    severity=AlertSeverity.HIGH,
    status=RiskEventStatus.OPEN,
    now=None,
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
    task_id="task-001",
    org="org-1",
    fac="fac-1",
    patient_id="pat-001",
    encounter_id="enc-001",
    event_id="evt-001",
    status=TaskStatus.PENDING,
    now=None,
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


async def _ensure_patient_encounter(session: AsyncSession, org: str, patient_id: str, encounter_id: str):
    """Create parent records required by FK constraints using ORM.

    Flushes the patient record first so the FK from encounter_records is
    satisfied.  Caller must pass unique IDs that do not collide with other
    tests.
    """
    from ccalert.infra.postgresql.models import EncounterRecordRow, PatientRecordRow

    session.add(
        PatientRecordRow(
            organization_id=org,
            patient_id=patient_id,
            facility_id="fac-1",
            status="active",
            created_at=_now(),
            metadata_={},
        )
    )
    await session.flush()  # patient must exist before encounter

    session.add(
        EncounterRecordRow(
            encounter_id=encounter_id,
            organization_id=org,
            facility_id="fac-1",
            patient_id=patient_id,
            status="active",
            admitted_at=_now(),
            created_at=_now(),
            version=1,
        )
    )
    await session.flush()  # encounter must exist before clinical data


# ---------------------------------------------------------------------------
# Summary counts tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_counts_empty(session: AsyncSession, session_factory):
    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(_now()))
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.total_monitored_patients == 0
    assert summary.high_risk_count == 0
    assert summary.open_event_count == 0


@pytest.mark.asyncio
async def test_summary_counts_with_events(session: AsyncSession, session_factory):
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

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.total_monitored_patients == 2
    assert summary.high_risk_count == 1
    assert summary.medium_risk_count == 1
    assert summary.open_event_count == 2
    assert summary.unacknowledged_event_count == 1


@pytest.mark.asyncio
async def test_summary_terminal_excluded(session: AsyncSession, session_factory):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(
        _make_event(event_id="evt-resolved", status=RiskEventStatus.RESOLVED, now=now),
        expected_version=0,
    )

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.total_monitored_patients == 0


@pytest.mark.asyncio
async def test_summary_open_vs_unacknowledged(session: AsyncSession, session_factory):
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

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.open_event_count == 2
    assert summary.unacknowledged_event_count == 1


@pytest.mark.asyncio
async def test_summary_org_isolation(session: AsyncSession, session_factory):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(_make_event(event_id="evt-org1", org="org-1", now=now), expected_version=0)
    await event_repo.save(_make_event(event_id="evt-org2", org="org-2", now=now), expected_version=0)

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    s1 = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert s1.total_monitored_patients == 1
    s2 = await svc.get_summary(organization_id="org-2", facility_id="fac-1")
    assert s2.total_monitored_patients == 1


# ---------------------------------------------------------------------------
# Task counts tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_task_counts_empty(session: AsyncSession, session_factory):
    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(_now()))
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.assigned_task_count == 0
    assert summary.overdue_task_count == 0


@pytest.mark.asyncio
async def test_task_counts_with_tasks(session: AsyncSession, session_factory):
    task_repo = PGClinicalTaskRepository(session)
    now = _now()
    t1_id = await task_repo.save(_make_task(task_id="task-1", status=TaskStatus.ASSIGNED, now=now))
    t2_id = await task_repo.save(_make_task(task_id="task-2", status=TaskStatus.OVERDUE, now=now))
    assert t1_id == "task-1"
    assert t2_id == "task-2"

    # Verify both tasks exist
    found1 = await task_repo.find_by_id("task-1")
    found2 = await task_repo.find_by_id("task-2")
    assert found1 is not None, "task-1 not found after save"
    assert found2 is not None, "task-2 not found after save"

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.assigned_task_count == 2
    assert summary.overdue_task_count == 1


# ---------------------------------------------------------------------------
# Clinical data freshness tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_latest_clinical_time_empty(session: AsyncSession, session_factory):
    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(_now()))
    async with session_factory() as s:
        result = await svc._get_latest_clinical_time(s, "org-1", "enc-1", _now())
    assert result is None


@pytest.mark.asyncio
async def test_latest_clinical_time_with_data(session: AsyncSession, session_factory):
    now = _now()
    org_id = "org-latest-clinical"
    patient_id = "pat-latest-clinical"
    encounter_id = "enc-latest-clinical"
    await _ensure_patient_encounter(session, org_id, patient_id, encounter_id)
    session.add(
        ClinicalDataItemRow(
            item_id="item-latest-clinical",
            organization_id=org_id,
            facility_id="fac-1",
            patient_id=patient_id,
            encounter_id=encounter_id,
            item_type="clinical_score",
            code="SOFA",
            value_number=8.0,
            unit="points",
            clinical_time=now,
            available_at=now,
            revision=1,
            logical_signature="sig-latest-clinical",
            source_code="manual",
            data_quality="valid",
        )
    )
    await session.flush()

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    async with session_factory() as s:
        result = await svc._get_latest_clinical_time(s, org_id, encounter_id, now)
    assert result is not None


# ---------------------------------------------------------------------------
# Risk level filtering tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_risk_levels(session: AsyncSession, session_factory):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    for i, sev in enumerate([AlertSeverity.CRITICAL, AlertSeverity.HIGH, AlertSeverity.WARNING, AlertSeverity.INFO]):
        await event_repo.save(
            _make_event(
                event_id=f"evt-{i}",
                patient_id=f"pat-{i}",
                encounter_id=f"enc-{i}",
                severity=sev,
                now=now,
            ),
            expected_version=0,
        )

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    summary = await svc.get_summary(organization_id="org-1", facility_id="fac-1")
    assert summary.high_risk_count == 2
    assert summary.medium_risk_count == 1
    assert summary.low_risk_count == 1


# ---------------------------------------------------------------------------
# Patient card queries tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_patient_cards_empty(session: AsyncSession, session_factory):
    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(_now()))
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1")
    assert result.total == 0
    assert len(result.patients) == 0


@pytest.mark.asyncio
async def test_patient_cards_with_events(session: AsyncSession, session_factory):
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

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1")
    assert result.total == 1
    card = result.patients[0]
    assert card.patient_id == "pat-1"
    assert card.risk_level == "high"
    assert card.has_unacknowledged is True
    assert card.detail_url != ""


@pytest.mark.asyncio
async def test_patient_cards_risk_filter(session: AsyncSession, session_factory):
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

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1", risk_level="high")
    assert result.total == 1
    assert result.patients[0].risk_level == "high"


@pytest.mark.asyncio
async def test_patient_cards_pagination(session: AsyncSession, session_factory):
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

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1", page=1, page_size=2)
    assert result.total == 5
    assert len(result.patients) == 2
    result2 = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1", page=2, page_size=2)
    assert len(result2.patients) == 2


@pytest.mark.asyncio
async def test_patient_cards_org_isolation(session: AsyncSession, session_factory):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(_make_event(event_id="evt-org1", org="org-1", now=now), expected_version=0)
    await event_repo.save(_make_event(event_id="evt-org2", org="org-2", now=now), expected_version=0)

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    r1 = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1")
    assert r1.total == 1
    r2 = await svc.get_dashboard(organization_id="org-2", facility_id="fac-1")
    assert r2.total == 1


@pytest.mark.asyncio
async def test_patient_cards_unknown_risk(session: AsyncSession, session_factory):
    event_repo = PGRiskEventRepository(session)
    now = _now()
    await event_repo.save(
        _make_event(
            event_id="evt-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.UNGRADED,
            now=now,
        ),
        expected_version=0,
    )

    svc = PostgreSQLMonitoringQueryService(session_factory, FixedClock(now))
    result = await svc.get_dashboard(organization_id="org-1", facility_id="fac-1")
    assert result.patients[0].risk_level == "unknown"
