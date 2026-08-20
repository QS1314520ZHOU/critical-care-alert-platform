"""Insurance & Cost API 测试。"""

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app

pytestmark = pytest.mark.api


@pytest.fixture()
def app():
    import os

    os.environ["CCALERT_DEMO_MODE"] = "true"
    application = create_app()
    yield application
    os.environ.pop("CCALERT_DEMO_MODE", None)


@pytest.fixture()
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


HEADERS = {
    "X-Demo-Actor-Id": "test-actor",
    "X-Demo-Org-Id": "org-test",
    "X-Demo-Facility-Id": "fac-test",
}


@pytest.mark.asyncio
async def test_create_claim(client):
    resp = await client.post(
        "/api/v1/insurance/claims",
        json={
            "patient_id": "p-001",
            "encounter_id": "e-001",
            "insurance_code": "YB001",
            "insurance_name": "城镇职工医保",
            "claim_amount": 5000.0,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["insurance_code"] == "YB001"
    assert data["status"] == "draft"
    assert data["claim_id"].startswith("clm-")


@pytest.mark.asyncio
async def test_list_claims(client):
    await client.post(
        "/api/v1/insurance/claims",
        json={"patient_id": "p-001", "encounter_id": "e-001", "insurance_code": "YB002"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/insurance/claims", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_submit_claim(client):
    create_resp = await client.post(
        "/api/v1/insurance/claims",
        json={"patient_id": "p-001", "encounter_id": "e-001", "insurance_code": "YB003"},
        headers=HEADERS,
    )
    claim_id = create_resp.json()["claim_id"]
    resp = await client.post(f"/api/v1/insurance/claims/{claim_id}/submit", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "submitted"


@pytest.mark.asyncio
async def test_add_claim_item(client):
    create_resp = await client.post(
        "/api/v1/insurance/claims",
        json={"patient_id": "p-001", "encounter_id": "e-001", "insurance_code": "YB004"},
        headers=HEADERS,
    )
    claim_id = create_resp.json()["claim_id"]
    resp = await client.post(
        f"/api/v1/insurance/claims/{claim_id}/items",
        json={"name": "药品费", "category": "medication", "unit_price": 100.0, "quantity": 5},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["claim_amount"] == 500.0


@pytest.mark.asyncio
async def test_create_cost_analysis(client):
    resp = await client.post(
        "/api/v1/insurance/cost-analysis",
        json={
            "encounter_id": "e-001",
            "patient_id": "p-001",
            "total_cost": 10000.0,
            "insurance_covered": 7000.0,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["total_cost"] == 10000.0
    assert resp.json()["self_pay"] == 3000.0


@pytest.mark.asyncio
async def test_create_mapping(client):
    resp = await client.post(
        "/api/v1/insurance/mappings",
        json={
            "internal_code": "ICD10-J18",
            "insurance_code": "YL-J18",
            "insurance_name": "肺炎",
            "category": "diagnosis",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["internal_code"] == "ICD10-J18"


@pytest.mark.asyncio
async def test_list_mappings(client):
    resp = await client.get("/api/v1/insurance/mappings", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 0
