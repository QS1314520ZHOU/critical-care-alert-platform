"""Tests for event history endpoint."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

ORG_ID = "org-demo"
ACTOR = "demo-clinician-001"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


@pytest.fixture
async def replayed_client(client: AsyncClient) -> AsyncClient:
    await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")
    return client


async def _get_first_event(client: AsyncClient) -> dict:
    res = await client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    return res.json()["events"][0]


@pytest.mark.asyncio
async def test_history_after_lifecycle(replayed_client: AsyncClient):
    """Test 11: lifecycle history is ordered correctly."""
    event = await _get_first_event(replayed_client)
    eid = event["event_id"]

    # Perform full lifecycle
    body = {"organization_id": ORG_ID, "actor_id": ACTOR, "occurred_at": _now_iso()}

    res = await replayed_client.post(
        f"/api/v1/risk-events/{eid}/acknowledge",
        json={**body, "expected_version": event["version"]},
    )
    v = res.json()["version"]

    res = await replayed_client.post(
        f"/api/v1/risk-events/{eid}/start-assessment",
        json={**body, "expected_version": v},
    )
    v = res.json()["version"]

    res = await replayed_client.post(
        f"/api/v1/risk-events/{eid}/actions",
        json={**body, "expected_version": v, "action_type": "intervention", "description": "Test"},
    )
    v = res.json()["version"]

    res = await replayed_client.post(
        f"/api/v1/risk-events/{eid}/schedule-review",
        json={**body, "expected_version": v},
    )
    v = res.json()["version"]

    res = await replayed_client.post(
        f"/api/v1/risk-events/{eid}/resolve",
        json={**body, "expected_version": v, "note": "Done"},
    )

    # Get history
    res = await replayed_client.get(f"/api/v1/risk-events/{eid}/history?organization_id={ORG_ID}")
    assert res.status_code == 200
    data = res.json()
    assert data["event_id"] == eid
    assert len(data["entries"]) >= 3  # ack, action, review (resolve)

    # Verify ordering
    timestamps = [e["timestamp"] for e in data["entries"]]
    assert timestamps == sorted(timestamps)


@pytest.mark.asyncio
async def test_history_not_found(replayed_client: AsyncClient):
    res = await replayed_client.get(f"/api/v1/risk-events/nonexistent/history?organization_id={ORG_ID}")
    assert res.status_code == 404
