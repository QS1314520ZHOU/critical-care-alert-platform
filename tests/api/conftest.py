"""Shared fixtures for API tests."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app
from ccalert.api.deps import AppState


@pytest.fixture
def app():
    """Create a fresh FastAPI app for each test."""
    return create_app()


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
