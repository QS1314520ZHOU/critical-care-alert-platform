"""Tests for health endpoint."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_returns_memory_and_non_production(client: AsyncClient):
    """Test 1: health returns memory storage and non-production flag."""
    res = await client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["storage_mode"] == "memory"
    assert data["production_ready"] is False
    assert "version" in data
    assert "service" in data
