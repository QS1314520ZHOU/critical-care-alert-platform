"""Tests for risk event list and detail endpoints."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

ORG_ID = "org-demo"


@pytest.fixture
async def replayed_client(client: AsyncClient) -> AsyncClient:
    """Client with demo data loaded."""
    await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")
    return client


@pytest.mark.asyncio
async def test_list_events_after_replay(replayed_client: AsyncClient):
    """Test 4: query event list."""
    res = await replayed_client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] > 0
    e = data["events"][0]
    assert "event_id" in e
    assert "severity" in e
    assert "status" in e
    assert "version" in e


@pytest.mark.asyncio
async def test_get_event_detail(replayed_client: AsyncClient):
    """Test 5: query event detail."""
    # Get list first
    res = await replayed_client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    event_id = res.json()["events"][0]["event_id"]

    res = await replayed_client.get(f"/api/v1/risk-events/{event_id}?organization_id={ORG_ID}")
    assert res.status_code == 200
    data = res.json()
    assert data["event_id"] == event_id
    assert data["organization_id"] == ORG_ID
    assert "evidence" in data
    assert "missing_data" in data
    assert data["version"]


@pytest.mark.asyncio
async def test_event_not_found(replayed_client: AsyncClient):
    """Test 16: nonexistent event returns 404."""
    res = await replayed_client.get(f"/api/v1/risk-events/nonexistent?organization_id={ORG_ID}")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_event_org_mismatch_returns_404(replayed_client: AsyncClient):
    """Test 14: org mismatch returns 404 (fail-closed)."""
    res = await replayed_client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    event_id = res.json()["events"][0]["event_id"]

    res = await replayed_client.get(f"/api/v1/risk-events/{event_id}?organization_id=other-org")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_patient_events_require_encounter(replayed_client: AsyncClient):
    """encounter_id is required for patient events."""
    res = await replayed_client.get(f"/api/v1/patients/pat-demo-001/events?organization_id={ORG_ID}")
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_patient_events_encounter_mismatch(replayed_client: AsyncClient):
    """Test 15: encounter mismatch returns empty."""
    res = await replayed_client.get(
        f"/api/v1/patients/pat-demo-001/events?organization_id={ORG_ID}&encounter_id=wrong-enc"
    )
    assert res.status_code == 200
    assert res.json()["events"] == []
