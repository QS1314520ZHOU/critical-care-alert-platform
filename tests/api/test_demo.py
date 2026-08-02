"""Tests for demo timeline replay endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_replay_gradual_deterioration(client: AsyncClient):
    """Test 2: Load gradual-deterioration demo and get a replay report."""
    res = await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")
    assert res.status_code == 200
    data = res.json()
    assert data["result_status"] == "success"
    assert data["total_steps"] > 0
    assert data["created_event_count"] > 0
    assert data["replay_hash"]


@pytest.mark.asyncio
async def test_replay_unknown_scenario_returns_422(client: AsyncClient):
    res = await client.post("/api/v1/demo/timelines/unknown-scenario/replay")
    assert res.status_code == 422
    data = res.json()
    assert "unknown_scenario" in data["error"]


@pytest.mark.asyncio
async def test_list_scenarios(client: AsyncClient):
    res = await client.get("/api/v1/demo/scenarios")
    assert res.status_code == 200
    data = res.json()
    assert "gradual-deterioration" in data
    assert len(data) == 6
