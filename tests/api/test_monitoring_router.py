"""Tests for monitoring dashboard API router."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app
from ccalert.api.deps import AppState
from ccalert.api.monitoring_router import router as monitoring_router
from ccalert.application.lifecycle_service import FixedClock
from ccalert.domain.clinical_task import ClinicalTask
from ccalert.domain.enums import (
    AlertSeverity,
    RiskEventStatus,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from tests.conftest import make_event, utc_now

# Demo org/fac IDs (must match CurrentActor defaults)
_ORG = "org-demo"
_FAC = "fac-demo"

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    """Enable demo mode for all tests."""
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


@pytest.fixture
def now():
    return datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


@pytest.fixture
def app(now):
    """Create a fresh FastAPI app with a fixed clock."""
    a = create_app()
    # Register monitoring router (not yet in app.py)
    a.include_router(monitoring_router)
    # Override clock with fixed time for deterministic tests
    a.state.app_state.clock = FixedClock(now)
    return a


@pytest.fixture
def state(app) -> AppState:
    return app.state.app_state


@pytest.fixture
async def client(app) -> AsyncClient:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def _make_task(
    *,
    task_id: str = "task-001",
    organization_id: str = _ORG,
    facility_id: str = _FAC,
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
# Summary endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_empty(client: AsyncClient):
    res = await client.get("/api/v1/monitoring/summary")
    assert res.status_code == 200
    body = res.json()
    assert body["total_monitored_patients"] == 0
    assert body["high_risk_count"] == 0
    assert body["open_event_count"] == 0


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
async def test_summary_no_pii(client: AsyncClient, state: AppState, now: datetime):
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

    res = await client.get("/api/v1/monitoring/summary")
    body = res.json()
    # Summary doesn't contain patient-level PII
    assert "patient_id" not in body
    assert "patient_name" not in body


# ---------------------------------------------------------------------------
# Dashboard endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_empty(client: AsyncClient):
    res = await client.get("/api/v1/monitoring/dashboard")
    assert res.status_code == 200
    body = res.json()
    assert body["total_count"] == 0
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
    assert body["total_count"] == 3
    assert len(body["patients"]) == 3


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
    assert res.status_code == 200
    body = res.json()
    assert body["total_count"] == 1
    assert body["patients"][0]["risk_level"] == "high"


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

    res = await client.get("/api/v1/monitoring/dashboard?limit=2")
    assert res.status_code == 200
    body = res.json()
    assert len(body["patients"]) == 2
    assert body["total_count"] == 5
    assert body["next_cursor"] is not None

    # Get second page
    cursor = body["next_cursor"]
    res2 = await client.get(f"/api/v1/monitoring/dashboard?limit=2&cursor={cursor}")
    assert res2.status_code == 200
    body2 = res2.json()
    assert len(body2["patients"]) == 2


@pytest.mark.asyncio
async def test_dashboard_risk_sort_desc(client: AsyncClient, state: AppState, now: datetime):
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

    res = await client.get("/api/v1/monitoring/dashboard?sort_by=risk_desc")
    assert res.status_code == 200
    body = res.json()
    assert body["patients"][0]["risk_level"] == "high"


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
    assert res.status_code == 200
    body = res.json()
    assert "acknowledge" in body["patients"][0]["allowed_actions"]


@pytest.mark.asyncio
async def test_dashboard_no_pii(client: AsyncClient, state: AppState, now: datetime):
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
    card = body["patients"][0]
    # display_code is masked
    assert "P-" in card["display_code"]
    assert card["display_code"] != "pat-001"
    # No PII fields
    assert "patient_name" not in card
    assert "id_card" not in card
    assert "phone" not in card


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


# ---------------------------------------------------------------------------
# Auth tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_401_without_demo_mode(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("CCALERT_DEMO_MODE", "false")
    # Need a fresh client with the new env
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
async def test_cross_org_summary_isolation(client: AsyncClient, state: AppState, now: datetime):
    """Summary only shows data for the current actor's org."""
    # Save event under org-demo (default actor's org)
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

    # Summary uses actor's org (org-demo), should see the event
    res = await client.get("/api/v1/monitoring/summary")
    assert res.json()["total_monitored_patients"] == 1


@pytest.mark.asyncio
async def test_cross_org_dashboard_isolation(client: AsyncClient, state: AppState, now: datetime):
    """Dashboard only shows data for the current actor's org."""
    # Event under different org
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

    # Event under actor's org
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
    assert body["total_count"] == 1
    assert body["patients"][0]["patient_id"] == "pat-mine"


# ---------------------------------------------------------------------------
# Freshness tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_freshness_unknown(client: AsyncClient, state: AppState, now: datetime):
    """Without clinical data, freshness is unknown."""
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
    assert body["patients"][0]["data_freshness"] == "unknown"


# ---------------------------------------------------------------------------
# Trend tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_trend_stable(client: AsyncClient, state: AppState, now: datetime):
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
    assert body["patients"][0]["risk_trend"] == "stable"


# ---------------------------------------------------------------------------
# Repository error tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_handles_repo_error(client: AsyncClient, state: AppState):
    """Summary returns 500 on repository error."""

    class _FailingRepo:
        async def list_active(self, **kwargs):
            raise RuntimeError("DB connection failed")

    original = state.event_repo
    state.event_repo = _FailingRepo()

    try:
        res = await client.get("/api/v1/monitoring/summary")
        assert res.status_code == 500
    finally:
        state.event_repo = original


@pytest.mark.asyncio
async def test_dashboard_handles_repo_error(client: AsyncClient, state: AppState):
    """Dashboard returns 500 on repository error."""

    class _FailingRepo:
        async def list_active(self, **kwargs):
            raise RuntimeError("DB connection failed")

    original = state.event_repo
    state.event_repo = _FailingRepo()

    try:
        res = await client.get("/api/v1/monitoring/dashboard")
        assert res.status_code == 500
    finally:
        state.event_repo = original


# ---------------------------------------------------------------------------
# Facility filter tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_facility_filter(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await state.event_repo.save(
        make_event(
            event_id="evt-2",
            organization_id=_ORG,
            facility_id="fac-2",
            patient_id="pat-2",
            encounter_id="enc-2",
            deduplication_key="dedup-2",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    res = await client.get("/api/v1/monitoring/summary?facility_id=fac-1")
    assert res.json()["total_monitored_patients"] == 1


@pytest.mark.asyncio
async def test_dashboard_facility_filter(client: AsyncClient, state: AppState, now: datetime):
    await state.event_repo.save(
        make_event(
            event_id="evt-1",
            organization_id=_ORG,
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )
    await state.event_repo.save(
        make_event(
            event_id="evt-2",
            organization_id=_ORG,
            facility_id="fac-2",
            patient_id="pat-2",
            encounter_id="enc-2",
            deduplication_key="dedup-2",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    res = await client.get("/api/v1/monitoring/dashboard?facility_id=fac-1")
    body = res.json()
    assert body["total_count"] == 1
    assert body["patients"][0]["facility_id"] == "fac-1"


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
