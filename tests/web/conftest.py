"""Shared fixtures for web page tests."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ccalert.api.deps import AppState


def _create_test_app() -> FastAPI:
    """Create a test-specific FastAPI app with monitoring page route."""
    from ccalert.api.monitoring_page_router import router as monitoring_router
    from ccalert.api.notification_page_router import router as notification_page_router
    from ccalert.api.task_page_router import router as task_page_router

    app = FastAPI(title="Test App")

    # Initialize application state
    state = AppState()
    state.initialize()
    app.state.app_state = state

    # Include monitoring page router (provides GET /monitoring-dashboard)
    app.include_router(monitoring_router)

    # Include notification page router (provides GET /notification-center)
    app.include_router(notification_page_router)

    # Include task page router (provides GET /clinical-task-center)
    app.include_router(task_page_router)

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
