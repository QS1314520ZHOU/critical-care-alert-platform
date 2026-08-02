"""Tests for MonitoringDashboardQueryService (Memory implementation)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.application.lifecycle_service import FixedClock
from ccalert.application.monitoring_query_service import (
    MemoryMonitoringQueryService,
    compute_freshness,
)
from ccalert.domain.clinical_data import ClinicalDataItem
from ccalert.domain.enums import AlertSeverity, DataQuality, RiskEventStatus
from ccalert.infra.memory_repository import (
    MemoryClinicalDataRepository,
    MemoryClinicalTaskRepository,
    MemoryEventHistoryRepository,
    MemoryRiskEventRepository,
)
from tests.conftest import make_event, utc_now

_ORG = "org-demo"
_FAC = "fac-demo"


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


@pytest.fixture
def clinical_data_repo() -> MemoryClinicalDataRepository:
    return MemoryClinicalDataRepository()


@pytest.fixture
def history_repo() -> MemoryEventHistoryRepository:
    return MemoryEventHistoryRepository()


@pytest.fixture
def service(
    event_repo,
    task_repo,
    clinical_data_repo,
    history_repo,
    clock,
) -> MemoryMonitoringQueryService:
    return MemoryMonitoringQueryService(
        event_repo=event_repo,
        task_repo=task_repo,
        clinical_data_repo=clinical_data_repo,
        history_repo=history_repo,
        clock=clock,
    )


def _make_clinical_data(
    *,
    item_id="item-001",
    organization_id=_ORG,
    encounter_id="enc-1",
    clinical_time=None,
    data_quality=DataQuality.VALID,
    now=None,
) -> ClinicalDataItem:
    ts = now or utc_now()
    ct = clinical_time or ts
    return ClinicalDataItem(
        item_id=item_id,
        organization_id=organization_id,
        facility_id=_FAC,
        patient_id="pat-1",
        encounter_id=encounter_id,
        item_type="clinical_score",
        code="SOFA",
        value=8.0,
        unit="points",
        clinical_time=ct,
        available_at=ct,
        data_quality=data_quality,
    )


# ---------------------------------------------------------------------------
# Freshness tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_freshness_fresh(now):
    assert compute_freshness(now - timedelta(seconds=100), now) == "fresh"


@pytest.mark.asyncio
async def test_freshness_delayed(now):
    assert compute_freshness(now - timedelta(minutes=10), now) == "delayed"


@pytest.mark.asyncio
async def test_freshness_stale(now):
    assert compute_freshness(now - timedelta(hours=2), now) == "stale"


@pytest.mark.asyncio
async def test_freshness_unknown_no_data():
    assert compute_freshness(None, datetime.now(UTC)) == "unknown"


@pytest.mark.asyncio
async def test_freshness_unknown_future_data(now):
    assert compute_freshness(now + timedelta(hours=1), now) == "unknown"


@pytest.mark.asyncio
async def test_freshness_boundary_fresh(now):
    assert compute_freshness(now - timedelta(seconds=299), now) == "fresh"


@pytest.mark.asyncio
async def test_freshness_boundary_delayed(now):
    assert compute_freshness(now - timedelta(seconds=300), now) == "delayed"


@pytest.mark.asyncio
async def test_freshness_boundary_stale(now):
    assert compute_freshness(now - timedelta(seconds=3600), now) == "stale"


# ---------------------------------------------------------------------------
# Summary tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_empty(service):
    summary = await service.get_summary(organization_id=_ORG, facility_id=_FAC)
    assert summary.total_monitored_patients == 0
    assert summary.generated_at != ""


@pytest.mark.asyncio
async def test_summary_with_events(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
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
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-2",
            encounter_id="enc-2",
            deduplication_key="dedup-002",
            severity=AlertSeverity.WARNING,
            status=RiskEventStatus.ACKNOWLEDGED,
            now=now,
        ),
        expected_version=0,
    )
    summary = await service.get_summary(organization_id=_ORG, facility_id=_FAC)
    assert summary.total_monitored_patients == 2
    assert summary.high_risk_count == 1
    assert summary.medium_risk_count == 1
    assert summary.open_event_count == 2
    assert summary.unacknowledged_event_count == 1


@pytest.mark.asyncio
async def test_summary_terminal_excluded(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.RESOLVED,
            now=now,
        ),
        expected_version=0,
    )
    summary = await service.get_summary(organization_id=_ORG, facility_id=_FAC)
    assert summary.total_monitored_patients == 0


@pytest.mark.asyncio
async def test_summary_unknown_risk(event_repo, service, now):
    """Ungraded severity maps to unknown risk."""
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.UNGRADED,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    summary = await service.get_summary(organization_id=_ORG, facility_id=_FAC)
    assert summary.unknown_risk_count == 1
    assert summary.high_risk_count == 0
    assert summary.low_risk_count == 0


@pytest.mark.asyncio
async def test_summary_open_vs_unacknowledged(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-open",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        make_event(
            event_id="evt-ack",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-2",
            encounter_id="enc-2",
            deduplication_key="dedup-ack",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.ACKNOWLEDGED,
            now=now,
        ),
        expected_version=0,
    )
    summary = await service.get_summary(organization_id=_ORG, facility_id=_FAC)
    assert summary.open_event_count == 2
    assert summary.unacknowledged_event_count == 1


@pytest.mark.asyncio
async def test_summary_generated_at_timezone_aware(service):
    summary = await service.get_summary(organization_id=_ORG, facility_id=_FAC)
    assert "+" in summary.generated_at or "Z" in summary.generated_at


# ---------------------------------------------------------------------------
# Dashboard tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_empty(service):
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.total == 0
    assert len(result.patients) == 0


@pytest.mark.asyncio
async def test_dashboard_multi_patient(event_repo, service, now):
    for i in range(3):
        await event_repo.save(
            make_event(
                event_id=f"evt-{i}",
                organization_id=_ORG,
                facility_id=_FAC,
                patient_id=f"pat-{i}",
                encounter_id=f"enc-{i}",
                deduplication_key=f"dedup-{i}",
                severity=AlertSeverity.HIGH,
                status=RiskEventStatus.OPEN,
                now=now,
            ),
            expected_version=0,
        )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.total == 3


@pytest.mark.asyncio
async def test_dashboard_risk_filter(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-high",
            organization_id=_ORG,
            facility_id=_FAC,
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
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-low",
            encounter_id="enc-low",
            deduplication_key="dedup-low",
            severity=AlertSeverity.INFO,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC, risk_level="high")
    assert result.total == 1
    assert result.patients[0].risk_level == "high"


@pytest.mark.asyncio
async def test_dashboard_unknown_risk_filter(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.UNGRADED,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC, risk_level="unknown")
    assert result.total == 1
    assert result.patients[0].risk_level == "unknown"


@pytest.mark.asyncio
async def test_dashboard_pagination(event_repo, service, now):
    for i in range(5):
        await event_repo.save(
            make_event(
                event_id=f"evt-{i}",
                organization_id=_ORG,
                facility_id=_FAC,
                patient_id=f"pat-{i:03d}",
                encounter_id=f"enc-{i}",
                deduplication_key=f"dedup-{i}",
                severity=AlertSeverity.HIGH,
                status=RiskEventStatus.OPEN,
                now=now,
            ),
            expected_version=0,
        )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC, page=1, page_size=2)
    assert len(result.patients) == 2
    assert result.total == 5
    assert result.total_pages == 3


@pytest.mark.asyncio
async def test_dashboard_risk_sort(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-low",
            organization_id=_ORG,
            facility_id=_FAC,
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
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-high",
            encounter_id="enc-high",
            deduplication_key="dedup-high",
            severity=AlertSeverity.CRITICAL,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC, sort_by="risk", sort_order="desc")
    assert result.patients[0].risk_level == "high"
    result2 = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC, sort_by="risk", sort_order="asc")
    assert result2.patients[0].risk_level == "low"


@pytest.mark.asyncio
async def test_dashboard_events_array(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            event_type="vital_sign_high",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    card = result.patients[0]
    assert len(card.events) == 1
    assert card.events[0].event_id == "evt-1"
    assert card.events[0].risk_score >= 0


@pytest.mark.asyncio
async def test_dashboard_has_unacknowledged(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.patients[0].has_unacknowledged is True


@pytest.mark.asyncio
async def test_dashboard_allowed_actions(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert "acknowledge" in result.patients[0].allowed_actions


@pytest.mark.asyncio
async def test_dashboard_detail_url(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert "/api/v1/risk-events/evt-1" in result.patients[0].detail_url


@pytest.mark.asyncio
async def test_dashboard_display_code(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-001",
            encounter_id="enc-001",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.patients[0].display_code == "P-001"


@pytest.mark.asyncio
async def test_dashboard_deterministic_sort(event_repo, service, now):
    for i in range(3):
        await event_repo.save(
            make_event(
                event_id=f"evt-{i}",
                organization_id=_ORG,
                facility_id=_FAC,
                patient_id=f"pat-{2 - i}",
                encounter_id=f"enc-{i}",
                deduplication_key=f"dedup-{i}",
                severity=AlertSeverity.HIGH,
                status=RiskEventStatus.OPEN,
                now=now,
            ),
            expected_version=0,
        )
    r1 = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    r2 = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert [p.patient_id for p in r1.patients] == [p.patient_id for p in r2.patients]


@pytest.mark.asyncio
async def test_dashboard_freshness_from_clinical_data(event_repo, clinical_data_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await clinical_data_repo.save(_make_clinical_data(clinical_time=now - timedelta(hours=2), now=now))
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.patients[0].freshness == "stale"


@pytest.mark.asyncio
async def test_dashboard_freshness_unknown_no_data(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.patients[0].freshness == "unknown"


@pytest.mark.asyncio
async def test_dashboard_future_data_excluded(event_repo, clinical_data_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await clinical_data_repo.save(_make_clinical_data(clinical_time=now + timedelta(hours=1), now=now))
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.patients[0].freshness == "unknown"


@pytest.mark.asyncio
async def test_dashboard_wards_list(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            dept_code="ICU",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        make_event(
            event_id="evt-2",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-2",
            encounter_id="enc-2",
            dept_code="ER",
            deduplication_key="dedup-002",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert "ICU" in result.wards
    assert "ER" in result.wards


@pytest.mark.asyncio
async def test_dashboard_summary_included(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.summary.total_monitored_patients == 1


@pytest.mark.asyncio
async def test_cross_org_isolation(event_repo, service, now):
    await event_repo.save(
        make_event(
            event_id="evt-mine",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-mine",
            encounter_id="enc-mine",
            deduplication_key="dedup-mine",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await event_repo.save(
        make_event(
            event_id="evt-other",
            organization_id="org-other",
            facility_id=_FAC,
            patient_id="pat-other",
            encounter_id="enc-other",
            deduplication_key="dedup-other",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    summary = await service.get_summary(organization_id=_ORG, facility_id=_FAC)
    assert summary.total_monitored_patients == 1
    result = await service.get_dashboard(organization_id=_ORG, facility_id=_FAC)
    assert result.total == 1
    assert result.patients[0].patient_id == "pat-mine"
