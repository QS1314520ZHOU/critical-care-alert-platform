"""Digital Twin API 测试。"""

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
async def test_create_simulation(client):
    resp = await client.post(
        "/api/v1/digital-twin/simulations",
        json={
            "patient_id": "p-001",
            "simulation_type": "physiological",
            "parameters": {"heart_rate": 120},
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["simulation_only"] is True
    assert data["status"] == "created"
    assert data["simulation_id"].startswith("sim-")


@pytest.mark.asyncio
async def test_list_simulations(client):
    await client.post(
        "/api/v1/digital-twin/simulations",
        json={"patient_id": "p-001", "simulation_type": "pharmacokinetic"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/digital-twin/simulations", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_simulation_lifecycle(client):
    create_resp = await client.post(
        "/api/v1/digital-twin/simulations",
        json={"patient_id": "p-002", "simulation_type": "physiological"},
        headers=HEADERS,
    )
    sim_id = create_resp.json()["simulation_id"]

    # Start
    resp = await client.post(f"/api/v1/digital-twin/simulations/{sim_id}/start", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"

    # Complete
    resp = await client.post(f"/api/v1/digital-twin/simulations/{sim_id}/complete", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"


@pytest.mark.asyncio
async def test_create_scenario(client):
    resp = await client.post(
        "/api/v1/digital-twin/scenarios",
        json={
            "name": "脓毒症场景",
            "description": "模拟脓毒症进展",
            "simulation_type": "physiological",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "脓毒症场景"


@pytest.mark.asyncio
async def test_list_scenarios(client):
    resp = await client.get("/api/v1/digital-twin/scenarios", headers=HEADERS)
    assert resp.status_code == 200
    assert "items" in resp.json()
