"""Shared fixtures for API tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from httpx import ASGITransport, AsyncClient

from ccalert.api.deps import AppState


@pytest.fixture(autouse=True)
def _demo_mode():
    """Enable demo mode for all tests.

    This ensures CurrentActor dependency works correctly.
    """
    os.environ["CCALERT_DEMO_MODE"] = "true"
    yield
    os.environ.pop("CCALERT_DEMO_MODE", None)


def _create_test_app() -> FastAPI:
    """Create a test-specific FastAPI app with all routes registered.

    This mirrors create_app() but also registers the monitoring_page_router
    so monitoring page tests can run without modifying the production app.py.
    """
    from ccalert.api.consultation_router import router as consultation_router
    from ccalert.api.emergency_cart_router import router as emergency_cart_router
    from ccalert.api.evaluation_router import router as evaluation_router
    from ccalert.api.icu_bed_pool_router import router as icu_bed_pool_router
    from ccalert.api.icu_transfer_router import router as icu_transfer_router
    from ccalert.api.import_router import router as import_router
    from ccalert.api.monitoring_page_router import router as monitoring_router
    from ccalert.api.notification_page_router import router as notification_page_router
    from ccalert.api.patient_router import router as patient_router
    from ccalert.api.rescue_record_router import router as rescue_record_router
    from ccalert.api.router import router
    from ccalert.api.rrt_router import router as rrt_router
    from ccalert.api.task_page_router import router as task_page_router
    from ccalert.api.task_router import router as task_router
    from ccalert.api.transfer_assessment_router import router as transfer_assessment_router
    from ccalert.api.trends_router import router as trends_router

    app = FastAPI(
        title="Clinical Risk Event Workbench (Test)",
        description="Test app with all routes including monitoring dashboard.",
        version="0.1.0",
    )

    # Initialize application state
    state = AppState()
    state.initialize()
    app.state.app_state = state

    # Include all API routers (same as create_app)
    app.include_router(router)
    app.include_router(task_router)
    app.include_router(patient_router)
    app.include_router(trends_router)
    app.include_router(import_router)
    app.include_router(evaluation_router)
    app.include_router(rrt_router)
    app.include_router(consultation_router)
    app.include_router(icu_transfer_router)
    app.include_router(icu_bed_pool_router)
    app.include_router(transfer_assessment_router)
    app.include_router(rescue_record_router)
    app.include_router(emergency_cart_router)

    # Include monitoring page router (provides GET /monitoring-dashboard)
    app.include_router(monitoring_router)

    # Include notification page router (provides GET /notification-center)
    app.include_router(notification_page_router)

    # Include task page router (provides GET /clinical-task-center)
    app.include_router(task_page_router)

    # Serve workbench page (needed by existing tests)
    @app.get("/workbench", response_class=HTMLResponse)
    async def workbench() -> HTMLResponse:
        html_file = Path(__file__).parent.parent.parent / "src" / "ccalert" / "web" / "workbench.html"
        if html_file.exists():
            return HTMLResponse(
                content=html_file.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(content="<h1>Workbench page not found</h1>", status_code=404)

    # Serve patient monitor page (needed by existing tests)
    @app.get("/patient-monitor", response_class=HTMLResponse)
    async def patient_monitor() -> HTMLResponse:
        html_file = Path(__file__).parent.parent.parent / "src" / "ccalert" / "web" / "patient-monitor.html"
        if html_file.exists():
            return HTMLResponse(
                content=html_file.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(content="<h1>Patient monitor page not found</h1>", status_code=404)

    return app


@pytest.fixture
def app():
    """Create a fresh FastAPI app for each test."""
    return _create_test_app()


@pytest.fixture
def state(app) -> AppState:
    """Get the app state."""
    return app.state.app_state


@pytest.fixture
async def client(app) -> AsyncClient:
    """Create an async test client."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
