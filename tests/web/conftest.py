"""Shared fixtures for web page tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from httpx import ASGITransport, AsyncClient

from ccalert.api.deps import AppState


def _create_test_app() -> FastAPI:
    """Create a test-specific FastAPI app with monitoring page route."""
    from ccalert.api.monitoring_page_router import router as monitoring_router

    app = FastAPI(title="Test App")

    # Initialize application state
    state = AppState()
    state.initialize()
    app.state.app_state = state

    # Include monitoring router for API contract tests
    app.include_router(monitoring_router)

    # Serve monitoring dashboard page
    @app.get("/monitoring-dashboard", response_class=HTMLResponse)
    async def monitoring_dashboard() -> HTMLResponse:
        html_file = Path(__file__).parent.parent.parent / "src" / "ccalert" / "web" / "monitoring-dashboard.html"
        if html_file.exists():
            return HTMLResponse(
                content=html_file.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(content="<h1>Monitoring dashboard page not found</h1>", status_code=404)

    return app


@pytest.fixture
def app():
    """Create a fresh FastAPI app for each test."""
    return _create_test_app()


@pytest.fixture
async def client(app) -> AsyncClient:
    """Create an async test client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
