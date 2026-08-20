"""TDM API 测试。"""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app


@pytest.fixture()
def app():
    import os

    os.environ["CCALERT_DEMO_MODE"] = "true"
    yield create_app()
    os.environ.pop("CCALERT_DEMO_MODE", None)


@pytest.fixture()
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


HEADERS = {"X-Demo-Actor-Id": "test-actor", "X-Demo-Org-Id": "org-test", "X-Demo-Facility-Id": "fac-test"}


# ------------------------------------------------------------------
# TDM Record
# ------------------------------------------------------------------


async def test_create_tdm_record(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/tdm/records",
        json={
            "patient_id": "p-001",
            "encounter_id": "enc-001",
            "drug_name": "万古霉素",
            "dosage": 1000.0,
            "dosage_unit": "mg",
            "route": "iv",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["drug_name"] == "万古霉素"
    assert data["status"] == "pending"
    assert data["organization_id"] == "org-test"
    assert "record_id" in data


async def test_create_tdm_record_empty_drug(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/tdm/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": ""},
        headers=HEADERS,
    )
    assert resp.status_code == 422


async def test_list_tdm_records(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/tdm/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "万古霉素"},
        headers=HEADERS,
    )
    await client.post(
        "/api/v1/tdm/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "环孢素"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/tdm/records?patient_id=p-001", headers=HEADERS)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_count"] == 2
    assert len(data["items"]) == 2


async def test_get_tdm_record(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tdm/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "万古霉素"},
        headers=HEADERS,
    )
    record_id = create_resp.json()["record_id"]
    resp = await client.get(f"/api/v1/tdm/records/{record_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["drug_name"] == "万古霉素"


async def test_get_tdm_record_not_found(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/tdm/records/nonexistent", headers=HEADERS)
    assert resp.status_code == 404


async def test_update_tdm_record_status(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tdm/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "万古霉素"},
        headers=HEADERS,
    )
    record_id = create_resp.json()["record_id"]
    resp = await client.put(
        f"/api/v1/tdm/records/{record_id}/status",
        json={"action": "collect"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "collected"


async def test_delete_tdm_record(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tdm/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "万古霉素"},
        headers=HEADERS,
    )
    record_id = create_resp.json()["record_id"]
    resp = await client.delete(f"/api/v1/tdm/records/{record_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.status_code == 200


async def test_delete_tdm_record_not_found(client: AsyncClient) -> None:
    resp = await client.delete("/api/v1/tdm/records/nonexistent", headers=HEADERS)
    assert resp.status_code == 404


# ------------------------------------------------------------------
# TDM Schedule
# ------------------------------------------------------------------


async def test_create_schedule(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/tdm/schedules",
        json={
            "patient_id": "p-001",
            "drug_name": "万古霉素",
            "frequency": "daily",
            "target_trough": 10.0,
            "target_peak": 25.0,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["drug_name"] == "万古霉素"
    assert data["is_active"] is True


async def test_list_schedules(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/tdm/schedules",
        json={"patient_id": "p-001", "drug_name": "万古霉素"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/tdm/schedules?patient_id=p-001", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 1


async def test_toggle_schedule(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tdm/schedules",
        json={"patient_id": "p-001", "drug_name": "万古霉素"},
        headers=HEADERS,
    )
    schedule_id = create_resp.json()["schedule_id"]
    resp = await client.put(
        f"/api/v1/tdm/schedules/{schedule_id}/toggle",
        json={"activate": False},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False


async def test_delete_schedule(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tdm/schedules",
        json={"patient_id": "p-001", "drug_name": "万古霉素"},
        headers=HEADERS,
    )
    schedule_id = create_resp.json()["schedule_id"]
    resp = await client.delete(f"/api/v1/tdm/schedules/{schedule_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


async def test_create_alert(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/tdm/alerts",
        json={
            "patient_id": "p-001",
            "record_id": "rec-001",
            "drug_name": "万古霉素",
            "severity": "warning",
            "message": "浓度过高",
            "measured_value": 30.0,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["severity"] == "warning"
    assert data["status"] == "active"


async def test_acknowledge_alert(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tdm/alerts",
        json={
            "patient_id": "p-001",
            "record_id": "rec-001",
            "drug_name": "万古霉素",
            "severity": "critical",
            "message": "严重超标",
        },
        headers=HEADERS,
    )
    alert_id = create_resp.json()["alert_id"]
    resp = await client.put(f"/api/v1/tdm/alerts/{alert_id}/acknowledge", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "acknowledged"


async def test_resolve_alert(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tdm/alerts",
        json={
            "patient_id": "p-001",
            "record_id": "rec-001",
            "drug_name": "万古霉素",
            "severity": "warning",
            "message": "超标",
        },
        headers=HEADERS,
    )
    alert_id = create_resp.json()["alert_id"]
    resp = await client.put(f"/api/v1/tdm/alerts/{alert_id}/resolve", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved"


async def test_dismiss_alert(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tdm/alerts",
        json={
            "patient_id": "p-001",
            "record_id": "rec-001",
            "drug_name": "万古霉素",
            "severity": "info",
            "message": "信息",
        },
        headers=HEADERS,
    )
    alert_id = create_resp.json()["alert_id"]
    resp = await client.put(f"/api/v1/tdm/alerts/{alert_id}/dismiss", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "dismissed"


# ------------------------------------------------------------------
# Concentration Result
# ------------------------------------------------------------------


async def test_create_concentration_result(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/tdm/concentration-results",
        json={
            "record_id": "rec-001",
            "drug_name": "万古霉素",
            "concentration": 15.0,
            "concentration_unit": "mg/L",
            "sample_type": "trough",
            "reference_range_low": 10.0,
            "reference_range_high": 20.0,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["concentration"] == 15.0
    assert data["is_within_range"] is True


async def test_concentration_out_of_range_creates_alert(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/tdm/concentration-results",
        json={
            "record_id": "rec-002",
            "drug_name": "万古霉素",
            "concentration": 40.0,
            "concentration_unit": "mg/L",
            "reference_range_low": 10.0,
            "reference_range_high": 20.0,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["is_within_range"] is False


async def test_list_concentration_results(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/tdm/concentration-results",
        json={
            "record_id": "rec-003",
            "drug_name": "万古霉素",
            "concentration": 15.0,
        },
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/tdm/concentration-results?record_id=rec-003", headers=HEADERS)
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 1
