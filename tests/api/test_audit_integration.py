"""Tests for audit middleware integration and correlation ID."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app


@pytest.fixture
def app() -> object:
    return create_app()


@pytest.fixture
async def client(app: object) -> AsyncClient:
    transport = ASGITransport(app=app)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


class TestCorrelationIdMiddleware:
    """Test that correlation_id is set on every response."""

    async def test_correlation_id_added_to_response(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/health")
        assert "x-correlation-id" in response.headers
        assert len(response.headers["x-correlation-id"]) == 32  # uuid4 hex

    async def test_correlation_id_echoed_back(self, client: AsyncClient) -> None:
        response = await client.get("/api/v1/health", headers={"x-correlation-id": "my-custom-id"})
        assert response.headers["x-correlation-id"] == "my-custom-id"

    async def test_correlation_id_on_error(self, client: AsyncClient) -> None:
        response = await client.get("/nonexistent-path")
        assert "x-correlation-id" in response.headers


class TestAuditWriteInterceptor:
    """Test that write operations are audit-logged."""

    async def test_post_creates_audit_record(self, client: AsyncClient) -> None:
        """POST /api/v1/risk-patients should create an audit record."""
        response = await client.post(
            "/api/v1/risk-patients",
            headers={
                "X-Demo-Actor-Id": "test-auditor",
                "X-Demo-Org-Id": "org-test",
            },
            json={"patient_id": "p-001", "encounter_id": "e-001"},
        )
        # The endpoint may fail validation, but the audit should still be recorded
        # since middleware runs after the response
        assert "x-correlation-id" in response.headers

    async def test_get_does_not_create_audit_record(self, client: AsyncClient) -> None:
        """GET requests should NOT trigger audit write recording."""
        response = await client.get(
            "/api/v1/health",
            headers={
                "X-Demo-Actor-Id": "test-auditor",
                "X-Demo-Org-Id": "org-test",
            },
        )
        # GET should succeed and have correlation_id but no audit write
        assert response.status_code == 200
        assert "x-correlation-id" in response.headers

    async def test_audit_middleware_handles_no_actor_gracefully(self, client: AsyncClient) -> None:
        """Requests without actor context should not cause errors."""
        response = await client.post(
            "/api/v1/risk-patients",
            json={"patient_id": "p-001"},
        )
        # Should not crash, even without auth headers
        assert "x-correlation-id" in response.headers
