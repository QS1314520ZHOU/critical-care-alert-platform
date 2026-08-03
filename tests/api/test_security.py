"""Tests for security and isolation boundaries."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

ORG_ID = "org-demo"


@pytest.fixture
async def replayed_client(client: AsyncClient) -> AsyncClient:
    await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")
    return client


@pytest.mark.asyncio
async def test_cross_org_event_isolation(replayed_client: AsyncClient):
    """Test 35: cross-organization data isolation."""
    res = await replayed_client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    assert res.json()["total_count"] > 0

    # Query with different org returns nothing
    res = await replayed_client.get("/api/v1/risk-events?organization_id=other-org")
    assert res.status_code == 200
    assert res.json()["total_count"] == 0


@pytest.mark.asyncio
async def test_cross_org_patient_isolation(replayed_client: AsyncClient):
    res = await replayed_client.get(f"/api/v1/risk-patients?organization_id={ORG_ID}")
    assert res.json()["total_count"] > 0

    res = await replayed_client.get("/api/v1/risk-patients?organization_id=other-org")
    assert res.json()["total_count"] == 0


@pytest.mark.asyncio
async def test_event_detail_org_scope(replayed_client: AsyncClient):
    """Event detail requires matching org."""
    res = await replayed_client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    eid = res.json()["events"][0]["event_id"]

    # Wrong org
    res = await replayed_client.get(f"/api/v1/risk-events/{eid}?organization_id=wrong")
    assert res.status_code == 404

    # Correct org
    res = await replayed_client.get(f"/api/v1/risk-events/{eid}?organization_id={ORG_ID}")
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_error_no_stack_trace(replayed_client: AsyncClient):
    """Test 20: error responses don't leak stack traces."""
    res = await replayed_client.get(f"/api/v1/risk-events/nonexistent?organization_id={ORG_ID}")
    assert res.status_code == 404
    body = res.text
    assert "Traceback" not in body
    assert "File" not in body
    assert "line" not in body.lower() or "not found" in body.lower()


@pytest.mark.asyncio
async def test_demo_data_no_pii(replayed_client: AsyncClient):
    """Test 19: demo data does not contain direct PII."""
    res = await replayed_client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    for event in res.json()["events"]:
        # Check no real names, phone numbers, or IDs in key fields
        pid = event["patient_id"]
        assert pid.startswith("pat-demo-"), f"patient_id should be synthetic: {pid}"
        eid = event["encounter_id"]
        assert eid.startswith("enc-demo-"), f"encounter_id should be synthetic: {eid}"
