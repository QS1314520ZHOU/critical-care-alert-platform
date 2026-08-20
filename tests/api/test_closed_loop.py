"""Closed-Loop Control Simulation API 测试。"""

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
async def test_create_policy(client):
    resp = await client.post(
        "/api/v1/closed-loop/policies",
        json={
            "name": "默认仿真策略",
            "description": "默认安全策略",
            "enabled": True,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "默认仿真策略"
    assert data["enabled"] is True
    assert data["policy_id"].startswith("pol-")


@pytest.mark.asyncio
async def test_list_policies(client):
    await client.post(
        "/api/v1/closed-loop/policies",
        json={"name": "Test Policy"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/closed-loop/policies", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_create_simulation(client):
    # Create enabled policy first
    policy_resp = await client.post(
        "/api/v1/closed-loop/policies",
        json={"name": "Enabled Policy", "enabled": True},
        headers=HEADERS,
    )
    policy_id = policy_resp.json()["policy_id"]
    resp = await client.post(
        "/api/v1/closed-loop/simulations",
        json={"patient_id": "p-001", "policy_id": policy_id},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["simulation_only"] is True
    assert data["status"] == "idle"
    assert data["simulation_id"].startswith("cls-")


@pytest.mark.asyncio
async def test_simulation_lifecycle(client):
    # Create policy and simulation
    policy_resp = await client.post(
        "/api/v1/closed-loop/policies",
        json={"name": "Lifecycle Policy", "enabled": True},
        headers=HEADERS,
    )
    policy_id = policy_resp.json()["policy_id"]
    sim_resp = await client.post(
        "/api/v1/closed-loop/simulations",
        json={"patient_id": "p-001", "policy_id": policy_id},
        headers=HEADERS,
    )
    sim_id = sim_resp.json()["simulation_id"]

    # Start
    resp = await client.post(f"/api/v1/closed-loop/simulations/{sim_id}/start", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"

    # Pause
    resp = await client.post(f"/api/v1/closed-loop/simulations/{sim_id}/pause", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "paused"

    # Resume
    resp = await client.post(f"/api/v1/closed-loop/simulations/{sim_id}/resume", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "running"

    # Complete
    resp = await client.post(f"/api/v1/closed-loop/simulations/{sim_id}/complete", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"


@pytest.mark.asyncio
async def test_emergency_stop(client):
    policy_resp = await client.post(
        "/api/v1/closed-loop/policies",
        json={"name": "Emergency Policy", "enabled": True},
        headers=HEADERS,
    )
    policy_id = policy_resp.json()["policy_id"]
    sim_resp = await client.post(
        "/api/v1/closed-loop/simulations",
        json={"patient_id": "p-002", "policy_id": policy_id},
        headers=HEADERS,
    )
    sim_id = sim_resp.json()["simulation_id"]
    await client.post(f"/api/v1/closed-loop/simulations/{sim_id}/start", headers=HEADERS)

    resp = await client.post(
        f"/api/v1/closed-loop/simulations/{sim_id}/emergency-stop",
        json={"reason": "safety_limit", "description": "超过安全阈值"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "emergency_stop"


@pytest.mark.asyncio
async def test_add_infusion(client):
    policy_resp = await client.post(
        "/api/v1/closed-loop/policies",
        json={"name": "Infusion Policy", "enabled": True},
        headers=HEADERS,
    )
    policy_id = policy_resp.json()["policy_id"]
    sim_resp = await client.post(
        "/api/v1/closed-loop/simulations",
        json={"patient_id": "p-003", "policy_id": policy_id},
        headers=HEADERS,
    )
    sim_id = sim_resp.json()["simulation_id"]
    resp = await client.post(
        f"/api/v1/closed-loop/simulations/{sim_id}/infusions",
        json={"drug_name": "Norepinephrine", "rate": 0.1, "unit": "mcg/kg/min"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert len(resp.json()["infusions"]) == 1


@pytest.mark.asyncio
async def test_add_ventilator(client):
    policy_resp = await client.post(
        "/api/v1/closed-loop/policies",
        json={"name": "Vent Policy", "enabled": True},
        headers=HEADERS,
    )
    policy_id = policy_resp.json()["policy_id"]
    sim_resp = await client.post(
        "/api/v1/closed-loop/simulations",
        json={"patient_id": "p-004", "policy_id": policy_id},
        headers=HEADERS,
    )
    sim_id = sim_resp.json()["simulation_id"]
    resp = await client.post(
        f"/api/v1/closed-loop/simulations/{sim_id}/ventilator",
        json={"mode": "AC/VC", "tidal_volume": 500, "respiratory_rate": 16, "peep": 8, "fio2": 0.4},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert len(resp.json()["ventilator_params"]) == 1


@pytest.mark.asyncio
async def test_get_emergency_stops(client):
    policy_resp = await client.post(
        "/api/v1/closed-loop/policies",
        json={"name": "Stop Policy", "enabled": True},
        headers=HEADERS,
    )
    policy_id = policy_resp.json()["policy_id"]
    sim_resp = await client.post(
        "/api/v1/closed-loop/simulations",
        json={"patient_id": "p-005", "policy_id": policy_id},
        headers=HEADERS,
    )
    sim_id = sim_resp.json()["simulation_id"]
    await client.post(f"/api/v1/closed-loop/simulations/{sim_id}/start", headers=HEADERS)
    await client.post(
        f"/api/v1/closed-loop/simulations/{sim_id}/emergency-stop",
        json={"reason": "anomaly_detected"},
        headers=HEADERS,
    )
    resp = await client.get(
        f"/api/v1/closed-loop/simulations/{sim_id}/emergency-stops",
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["total_count"] >= 1
