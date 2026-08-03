"""Tests for risk patient list endpoint."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

ORG_ID = "org-demo"


@pytest.mark.asyncio
async def test_risk_patients_empty_initially(client: AsyncClient):
    """Risk patients endpoint returns empty list before demo load."""
    res = await client.get(f"/api/v1/risk-patients?organization_id={ORG_ID}")
    assert res.status_code == 200
    data = res.json()
    assert data["patients"] == []
    assert data["total_count"] == 0


@pytest.mark.asyncio
async def test_risk_patients_after_demo_replay(client: AsyncClient):
    """Test 3: After replay, risk patients are listed."""
    # Load demo data first
    await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")

    res = await client.get(f"/api/v1/risk-patients?organization_id={ORG_ID}")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] > 0
    p = data["patients"][0]
    assert p["organization_id"] == ORG_ID
    assert p["active_event_count"] > 0
    assert p["highest_severity"]


@pytest.mark.asyncio
async def test_risk_patients_require_organization_id(client: AsyncClient):
    res = await client.get("/api/v1/risk-patients")
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_risk_patients_limit_enforced(client: AsyncClient):
    """Test 17: limit parameter is enforced."""
    res = await client.get(f"/api/v1/risk-patients?organization_id={ORG_ID}&limit=1")
    assert res.status_code == 200
    data = res.json()
    assert len(data["patients"]) <= 1
