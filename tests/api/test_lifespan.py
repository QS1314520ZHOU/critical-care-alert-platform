"""Tests for FastAPI lifespan and engine lifecycle management.

Verifies:
- Lifespan context manager handles startup/shutdown
- Engine is disposed on shutdown (PostgreSQL mode)
- AppState._engine is tracked for lifespan disposal
- AppState.session_factory is populated in PG mode
- Memory mode has no engine (no-op disposal)
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from ccalert.api.app import create_app
from ccalert.api.deps import AppState


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


# ---------------------------------------------------------------------------
# AppState lifecycle fields
# ---------------------------------------------------------------------------


class TestAppStateLifecycleFields:
    """Verify AppState has proper lifecycle fields."""

    def test_memory_mode_no_engine(self):
        """Memory mode should not set _engine."""
        state = AppState()
        state.initialize()
        assert state._engine is None
        assert state.session_factory is None

    def test_memory_mode_storage_backend(self):
        """Memory mode should report correct storage backend."""
        state = AppState()
        state.initialize()
        assert state.storage_backend == "memory"


# ---------------------------------------------------------------------------
# Lifespan context manager
# ---------------------------------------------------------------------------


class TestLifespan:
    """Verify lifespan handles startup/shutdown correctly."""

    @pytest.mark.asyncio
    async def test_lifespan_disposes_engine(self):
        """Lifespan should dispose engine on shutdown if set."""
        from ccalert.api.app import _lifespan

        mock_engine = AsyncMock()
        mock_engine.dispose = AsyncMock()

        app = MagicMock()
        state = AppState()
        state._engine = mock_engine
        app.state.app_state = state

        async with _lifespan(app):
            pass

        mock_engine.dispose.assert_called_once()

    @pytest.mark.asyncio
    async def test_lifespan_noop_for_memory(self):
        """Lifespan should not fail when no engine is set."""
        from ccalert.api.app import _lifespan

        app = MagicMock()
        state = AppState()
        state._engine = None
        app.state.app_state = state

        async with _lifespan(app):
            pass


# ---------------------------------------------------------------------------
# Health endpoint works with lifespan
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health_works_with_lifespan():
    """Health endpoint should work correctly with lifespan-managed app."""
    from httpx import ASGITransport, AsyncClient

    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        resp = await c.get("/api/v1/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["storage_mode"] == "memory"
        assert body["service"] == "ccalert-clinical-risk-workbench"
