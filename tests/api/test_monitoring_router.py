"""Tests for monitoring dashboard API router."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app
from ccalert.api.deps import AppState
from ccalert.api.monitoring_router import router as monitoring_router
from ccalert.application.lifecycle_service import FixedClock
from ccalert.application.monitoring_query_service import MemoryMonitoringQueryService
from ccalert.domain.enums import AlertSeverity, RiskEventStatus
from tests.conftest import make_event

_ORG = "org-demo"
_FAC = "fac-demo"


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


@pytest.fixture
def now():
    return datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


@pytest.fixture
def app(now):
    a = create_app()
    a.include_router(monitoring_router)
    a.state.app_state.clock = FixedClock(now)
    # Inject monitoring service explicitly
    state = a.state.app_state
    state.monitoring_query_service = MemoryMonitoringQueryService(
        event_repo=state.event_repo,
        task_repo=state.task_repo,
        clinical_data_repo=state.clinical_data_repo,
        history_repo=state.history_repo,
        clock=state.clock,
    )
    return a


@pytest.fixture
def state(app) -> AppState:
    return app.state.app_state


@pytest.fixture
async def client(app) -> AsyncClient:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


# ---------------------------------------------------------------------------
# Service not configured test
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_500_when_service_not_configured():
    """Router returns 500 when monitoring_query_service is not set."""
    a = create_app()
    a.include_router(monitoring_router)
    a.state.app_state.clock = FixedClock(datetime.now(UTC))
    # Do NOT inject monitoring_query_service
    transport = ASGITransport(app=a)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        import os

        os.environ["CCALERT_DEMO_MODE"] = "true"
        res = await c.get("/api/v1/monitoring/summary")
        assert res.status_code == 500
        body = res.json()
        assert body["error"] == "service_not_configured"


# ---------------------------------------------------------------------------
# Summary endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_empty(client: AsyncClient):
    res = await client.get("/api/v1/monitoring/summary")
    assert res.status_code == 200
    body = res.json()
    assert body["total_monitored_patients"] == 0
    assert body["unknown_risk_count"] == 0
    assert body["generated_at"] != ""


@pytest.mark.asyncio
async def test_summary_with_events(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/summary")
    assert res.status_code == 200
    body = res.json()
    assert body["total_monitored_patients"] == 1
    assert body["high_risk_count"] == 1
    assert body["unacknowledged_event_count"] == 1


@pytest.mark.asyncio
async def test_summary_unknown_risk(client: AsyncClient, state: AppState, now: datetime):
    """Ungraded severity maps to unknown risk."""
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/summary")
    body = res.json()
    assert body["unknown_risk_count"] == 1
    assert body["high_risk_count"] == 0


@pytest.mark.asyncio
async def test_summary_generated_at_timezone_aware(client: AsyncClient):
    res = await client.get("/api/v1/monitoring/summary")
    body = res.json()
    assert "T" in body["generated_at"]
    assert "+" in body["generated_at"] or "Z" in body["generated_at"]


# ---------------------------------------------------------------------------
# Dashboard endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_empty(client: AsyncClient):
    res = await client.get("/api/v1/monitoring/dashboard")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 0
    assert body["patients"] == []


@pytest.mark.asyncio
async def test_dashboard_multi_patient(client: AsyncClient, state: AppState, now: datetime):
    for i in range(3):
        await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 3


@pytest.mark.asyncio
async def test_dashboard_risk_filter(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard?risk_level=high")
    body = res.json()
    assert body["total"] == 1
    assert body["patients"][0]["risk_level"] == "high"


@pytest.mark.asyncio
async def test_dashboard_unknown_risk_filter(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard?risk_level=unknown")
    body = res.json()
    assert body["total"] == 1
    assert body["patients"][0]["risk_level"] == "unknown"


@pytest.mark.asyncio
async def test_dashboard_invalid_risk_level(client: AsyncClient):
    res = await client.get("/api/v1/monitoring/dashboard?risk_level=invalid")
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_dashboard_invalid_sort_by(client: AsyncClient):
    res = await client.get("/api/v1/monitoring/dashboard?sort_by=invalid")
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_dashboard_pagination(client: AsyncClient, state: AppState, now: datetime):
    for i in range(5):
        await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard?page=1&page_size=2")
    body = res.json()
    assert len(body["patients"]) == 2
    assert body["total"] == 5
    assert body["total_pages"] == 3


@pytest.mark.asyncio
async def test_dashboard_risk_sort(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard?sort_by=risk&sort_order=desc")
    body = res.json()
    assert body["patients"][0]["risk_level"] == "high"


@pytest.mark.asyncio
async def test_dashboard_events_array(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    card = body["patients"][0]
    assert len(card["events"]) == 1
    assert card["events"][0]["event_id"] == "evt-1"
    assert card["events"][0]["risk_score"] >= 0


@pytest.mark.asyncio
async def test_dashboard_has_unacknowledged(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    assert body["patients"][0]["has_unacknowledged"] is True


@pytest.mark.asyncio
async def test_dashboard_allowed_actions(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    assert "acknowledge" in body["patients"][0]["allowed_actions"]


@pytest.mark.asyncio
async def test_dashboard_detail_url(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    assert "/api/v1/risk-events/evt-1" in body["patients"][0]["detail_url"]


@pytest.mark.asyncio
async def test_dashboard_display_code(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    assert body["patients"][0]["display_code"] == "P-001"


@pytest.mark.asyncio
async def test_dashboard_deterministic_sort(client: AsyncClient, state: AppState, now: datetime):
    for i in range(3):
        await state.event_repo.save(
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
    res1 = await client.get("/api/v1/monitoring/dashboard")
    res2 = await client.get("/api/v1/monitoring/dashboard")
    ids1 = [p["patient_id"] for p in res1.json()["patients"]]
    ids2 = [p["patient_id"] for p in res2.json()["patients"]]
    assert ids1 == ids2


@pytest.mark.asyncio
async def test_dashboard_wards_list(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    assert "ICU" in body["wards"]


@pytest.mark.asyncio
async def test_dashboard_summary_included(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    assert "summary" in body
    assert body["summary"]["total_monitored_patients"] == 1


# ---------------------------------------------------------------------------
# Auth tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_401_without_demo_mode(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("CCALERT_DEMO_MODE", "false")
    app = create_app()
    app.include_router(monitoring_router)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/api/v1/monitoring/summary")
        assert res.status_code == 401


@pytest.mark.asyncio
async def test_dashboard_401_without_demo_mode(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("CCALERT_DEMO_MODE", "false")
    app = create_app()
    app.include_router(monitoring_router)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/api/v1/monitoring/dashboard")
        assert res.status_code == 401


# ---------------------------------------------------------------------------
# Cross-org isolation tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cross_org_isolation(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
        make_event(
            event_id="evt-other",
            organization_id="org-other",
            patient_id="pat-other",
            encounter_id="enc-other",
            deduplication_key="dedup-other",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await state.event_repo.save(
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
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    assert body["total"] == 1
    assert body["patients"][0]["patient_id"] == "pat-mine"


# ---------------------------------------------------------------------------
# Repository error tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_handles_repo_error(client: AsyncClient, state: AppState):
    class _FailingRepo:
        async def list_active(self, **kwargs):
            raise RuntimeError("DB connection failed")

    original = state.event_repo
    state.event_repo = _FailingRepo()
    # Re-inject service with failing repo
    state.monitoring_query_service = MemoryMonitoringQueryService(
        event_repo=state.event_repo,
        task_repo=state.task_repo,
        clinical_data_repo=state.clinical_data_repo,
        history_repo=state.history_repo,
        clock=state.clock,
    )
    try:
        res = await client.get("/api/v1/monitoring/summary")
        assert res.status_code == 500
    finally:
        state.event_repo = original
        state.monitoring_query_service = MemoryMonitoringQueryService(
            event_repo=state.event_repo,
            task_repo=state.task_repo,
            clinical_data_repo=state.clinical_data_repo,
            history_repo=state.history_repo,
            clock=state.clock,
        )


# ---------------------------------------------------------------------------
# Default sort (highest risk first)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_default_sort_highest_risk_first(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
        make_event(
            event_id="evt-info",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-info",
            encounter_id="enc-info",
            deduplication_key="dedup-info",
            severity=AlertSeverity.INFO,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await state.event_repo.save(
        make_event(
            event_id="evt-critical",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-critical",
            encounter_id="enc-critical",
            deduplication_key="dedup-critical",
            severity=AlertSeverity.CRITICAL,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await state.event_repo.save(
        make_event(
            event_id="evt-warning",
            organization_id=_ORG,
            facility_id=_FAC,
            patient_id="pat-warning",
            encounter_id="enc-warning",
            deduplication_key="dedup-warning",
            severity=AlertSeverity.WARNING,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    res = await client.get("/api/v1/monitoring/dashboard")
    body = res.json()
    risk_levels = [p["risk_level"] for p in body["patients"]]
    assert risk_levels == ["high", "medium", "low"]
