"""E2E test fixtures."""

from __future__ import annotations

import os

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from ccalert.api.deps import AppState


@pytest.fixture(autouse=True)
def _demo_mode():
    os.environ["CCALERT_DEMO_MODE"] = "true"
    yield
    os.environ.pop("CCALERT_DEMO_MODE", None)


def _create_e2e_app() -> FastAPI:
    """Create app with all routers for E2E testing."""
    from ccalert.api.app import create_app

    return create_app()


@pytest.fixture
def app():
    return _create_e2e_app()


@pytest.fixture
def state(app: FastAPI) -> AppState:
    return app.state.app_state  # type: ignore[attr-type]


@pytest.fixture
async def client(app: FastAPI) -> AsyncClient:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
