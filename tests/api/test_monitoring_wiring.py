"""Integration tests for monitoring dashboard wiring.

Verifies:
- All three final routes exist exactly once
- Page router does not contain /api/v1/monitoring/* routes
- Missing monitoring_query_service fails explicitly
- Memory mode: explicit injection
- PostgreSQL mode: explicit injection via session_factory
- PostgreSQL mode: no long-lived AsyncSession
- Page returns Cache-Control: no-store
- API enforces auth, permissions, and org isolation
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app
from ccalert.api.deps import AppState
from ccalert.api.monitoring_page_router import router as page_router
from ccalert.api.monitoring_router import router as api_router
from ccalert.application.lifecycle_service import FixedClock
from ccalert.application.monitoring_query_service import (
    MemoryMonitoringQueryService,
)


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


@pytest.fixture
def now():
    return datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


# ---------------------------------------------------------------------------
# 1. Three final routes exist exactly once
# ---------------------------------------------------------------------------


def test_monitoring_page_route_exists():
    """GET /monitoring-dashboard route exists in page router."""
    page_routes = [r for r in page_router.routes if hasattr(r, "path") and r.path == "/monitoring-dashboard"]
    assert len(page_routes) == 1, f"Expected 1 /monitoring-dashboard route, got {len(page_routes)}"


def test_monitoring_summary_route_exists():
    """GET /api/v1/monitoring/summary route exists in API router."""
    summary_routes = [r for r in api_router.routes if hasattr(r, "path") and r.path == "/api/v1/monitoring/summary"]
    assert len(summary_routes) == 1, f"Expected 1 /summary route, got {len(summary_routes)}"


def test_monitoring_dashboard_api_route_exists():
    """GET /api/v1/monitoring/dashboard route exists in API router."""
    dashboard_routes = [r for r in api_router.routes if hasattr(r, "path") and r.path == "/api/v1/monitoring/dashboard"]
    assert len(dashboard_routes) == 1, f"Expected 1 /dashboard route, got {len(dashboard_routes)}"


def test_all_routes_unique_in_app():
    """All three monitoring routes are registered exactly once in the app."""
    app = create_app()  # create_app now registers both routers

    monitoring_page = [r for r in app.routes if hasattr(r, "path") and r.path == "/monitoring-dashboard"]
    summary_api = [r for r in app.routes if hasattr(r, "path") and r.path == "/api/v1/monitoring/summary"]
    dashboard_api = [r for r in app.routes if hasattr(r, "path") and r.path == "/api/v1/monitoring/dashboard"]

    assert len(monitoring_page) == 1, f"Expected 1 /monitoring-dashboard, got {len(monitoring_page)}"
    assert len(summary_api) == 1, f"Expected 1 /api/v1/monitoring/summary, got {len(summary_api)}"
    assert len(dashboard_api) == 1, f"Expected 1 /api/v1/monitoring/dashboard, got {len(dashboard_api)}"


# ---------------------------------------------------------------------------
# 2. Page router does not contain /api/v1/monitoring/* routes
# ---------------------------------------------------------------------------


def test_page_router_has_no_api_routes():
    """monitoring_page_router must not define any /api/v1/monitoring/* routes."""
    api_routes = [r for r in page_router.routes if hasattr(r, "path") and "/api/" in r.path]
    assert len(api_routes) == 0, f"Page router must not contain API routes: {api_routes}"


# ---------------------------------------------------------------------------
# 3. Missing monitoring_query_service fails explicitly
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_500_when_service_missing():
    """GET /api/v1/monitoring/summary returns 500 when service not configured."""
    app = create_app()
    app.state.app_state.clock = FixedClock(datetime.now(UTC))
    # Remove monitoring_query_service to simulate missing config
    app.state.app_state.monitoring_query_service = None

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/api/v1/monitoring/summary")
        assert res.status_code == 500
        body = res.json()
        assert body["error"] == "service_not_configured"


@pytest.mark.asyncio
async def test_dashboard_500_when_service_missing():
    """GET /api/v1/monitoring/dashboard returns 500 when service not configured."""
    app = create_app()
    app.state.app_state.clock = FixedClock(datetime.now(UTC))
    app.state.app_state.monitoring_query_service = None

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/api/v1/monitoring/dashboard")
        assert res.status_code == 500
        body = res.json()
        assert body["error"] == "service_not_configured"


# ---------------------------------------------------------------------------
# 4. Memory mode: explicit injection
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_memory_mode_explicit_injection():
    """Memory mode creates MemoryMonitoringQueryService on AppState."""
    app = create_app()
    app.include_router(api_router)
    state = app.state.app_state

    assert state.storage_backend == "memory"
    assert hasattr(state, "monitoring_query_service")
    assert state.monitoring_query_service is not None
    assert isinstance(state.monitoring_query_service, MemoryMonitoringQueryService)


@pytest.mark.asyncio
async def test_memory_mode_service_works():
    """Injected MemoryMonitoringQueryService can handle requests."""
    app = create_app()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/api/v1/monitoring/summary")
        assert res.status_code == 200
        body = res.json()
        assert "total_monitored_patients" in body


# ---------------------------------------------------------------------------
# 5. PostgreSQL mode: explicit injection via session_factory
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_postgresql_mode_explicit_injection():
    """PostgreSQL mode creates PostgreSQLMonitoringQueryService via session_factory."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from ccalert.infra.postgresql.monitoring_queries import PostgreSQLMonitoringQueryService

    mock_session_factory = MagicMock(spec=async_sessionmaker)

    with (
        patch("ccalert.api.deps.is_postgresql_backend", return_value=True),
        patch("ccalert.infra.storage_backend.create_repositories_and_uow") as mock_create,
    ):
        mock_create.return_value = {
            "event_repo": MagicMock(),
            "history_repo": MagicMock(),
            "command_repo": MagicMock(),
            "receipt_repo": MagicMock(),
            "task_repo": MagicMock(),
            "notification_repo": MagicMock(),
            "patient_record_repo": MagicMock(),
            "encounter_record_repo": MagicMock(),
            "clinical_data_repo": MagicMock(),
            "import_session_repo": MagicMock(),
            "uow_factory": MagicMock(),
            "full_uow_factory": MagicMock(),
            "session_factory": mock_session_factory,
        }

        state = AppState()
        state.initialize()

        assert state.storage_backend == "postgresql"
        assert hasattr(state, "monitoring_query_service")
        assert state.monitoring_query_service is not None
        assert isinstance(state.monitoring_query_service, PostgreSQLMonitoringQueryService)


# ---------------------------------------------------------------------------
# 6. PostgreSQL mode: no long-lived AsyncSession
# ---------------------------------------------------------------------------


def test_postgresql_monitoring_service_uses_session_factory():
    """PostgreSQLMonitoringQueryService uses session_factory, not a long-lived session."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from ccalert.infra.postgresql.monitoring_queries import PostgreSQLMonitoringQueryService

    mock_factory = MagicMock(spec=async_sessionmaker)
    mock_clock = MagicMock()

    service = PostgreSQLMonitoringQueryService(session_factory=mock_factory, clock=mock_clock)

    # Service should store the factory, not a session
    assert hasattr(service, "_session_factory")
    assert service._session_factory is mock_factory
    # Should NOT have a _session attribute
    assert not hasattr(service, "_session")


def test_postgresql_storage_backend_returns_session_factory():
    """PostgreSQL storage backend must return session_factory in the dict."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    mock_sf = MagicMock(spec=async_sessionmaker)

    with (
        patch("ccalert.infra.postgresql.engine.get_database_url", return_value="postgresql+asyncpg://test"),
        patch("sqlalchemy.ext.asyncio.create_async_engine"),
        patch("sqlalchemy.ext.asyncio.async_sessionmaker", return_value=mock_sf),
    ):
        from ccalert.infra.storage_backend import _create_postgresql_repositories

        result = _create_postgresql_repositories()

        assert "session_factory" in result
        assert result["session_factory"] is not None


# ---------------------------------------------------------------------------
# 7. Page returns Cache-Control: no-store
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_monitoring_page_returns_no_store():
    """GET /monitoring-dashboard returns Cache-Control: no-store."""
    app = create_app()
    app.include_router(page_router)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/monitoring-dashboard")
        assert res.status_code == 200
        assert "no-store" in res.headers.get("cache-control", "")


@pytest.mark.asyncio
async def test_monitoring_page_returns_html():
    """GET /monitoring-dashboard returns Content-Type: text/html."""
    app = create_app()
    app.include_router(page_router)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/monitoring-dashboard")
        assert "text/html" in res.headers.get("content-type", "")


# ---------------------------------------------------------------------------
# 8. API enforces auth, permissions, and org isolation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_requires_auth():
    """Summary endpoint requires authentication (returns 401 without demo mode)."""
    app = create_app()
    app.include_router(api_router)
    state = app.state.app_state
    state.monitoring_query_service = MemoryMonitoringQueryService(
        event_repo=state.event_repo,
        task_repo=state.task_repo,
        clinical_data_repo=state.clinical_data_repo,
        history_repo=state.history_repo,
        clock=state.clock,
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        import os

        old = os.environ.get("CCALERT_DEMO_MODE")
        os.environ["CCALERT_DEMO_MODE"] = "false"
        try:
            res = await c.get("/api/v1/monitoring/summary")
            assert res.status_code == 401
        finally:
            if old is not None:
                os.environ["CCALERT_DEMO_MODE"] = old
            else:
                os.environ.pop("CCALERT_DEMO_MODE", None)


@pytest.mark.asyncio
async def test_dashboard_requires_auth():
    """Dashboard endpoint requires authentication (returns 401 without demo mode)."""
    app = create_app()
    app.include_router(api_router)
    state = app.state.app_state
    state.monitoring_query_service = MemoryMonitoringQueryService(
        event_repo=state.event_repo,
        task_repo=state.task_repo,
        clinical_data_repo=state.clinical_data_repo,
        history_repo=state.history_repo,
        clock=state.clock,
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        import os

        old = os.environ.get("CCALERT_DEMO_MODE")
        os.environ["CCALERT_DEMO_MODE"] = "false"
        try:
            res = await c.get("/api/v1/monitoring/dashboard")
            assert res.status_code == 401
        finally:
            if old is not None:
                os.environ["CCALERT_DEMO_MODE"] = old
            else:
                os.environ.pop("CCALERT_DEMO_MODE", None)


@pytest.mark.asyncio
async def test_org_isolation():
    """Dashboard only returns data for the requesting user's organization."""
    from ccalert.domain.enums import AlertSeverity, RiskEventStatus
    from tests.conftest import make_event

    app = create_app()
    app.include_router(api_router)
    state = app.state.app_state
    state.clock = FixedClock(datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC))
    state.monitoring_query_service = MemoryMonitoringQueryService(
        event_repo=state.event_repo,
        task_repo=state.task_repo,
        clinical_data_repo=state.clinical_data_repo,
        history_repo=state.history_repo,
        clock=state.clock,
    )

    now = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)

    # Insert data for a different org
    await state.event_repo.save(
        make_event(
            event_id="evt-other",
            organization_id="org-other",
            facility_id="fac-other",
            patient_id="pat-other",
            encounter_id="enc-other",
            deduplication_key="dedup-other",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    # Insert data for the demo org
    await state.event_repo.save(
        make_event(
            event_id="evt-mine",
            organization_id="org-demo",
            facility_id="fac-demo",
            patient_id="pat-mine",
            encounter_id="enc-mine",
            deduplication_key="dedup-mine",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=now,
        ),
        expected_version=0,
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        res = await c.get("/api/v1/monitoring/dashboard")
        assert res.status_code == 200
        body = res.json()
        assert body["total"] == 1
        assert body["patients"][0]["patient_id"] == "pat-mine"
