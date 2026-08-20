"""Hospital Infection API 测试。"""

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
# Infection Case
# ------------------------------------------------------------------


async def test_create_case(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/infection/cases",
        json={
            "patient_id": "p-001",
            "encounter_id": "enc-001",
            "infection_type": "nosocomial",
            "infection_site": "肺部",
            "pathogen": "铜绿假单胞菌",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["infection_type"] == "nosocomial"
    assert data["status"] == "suspected"
    assert data["organization_id"] == "org-test"


async def test_confirm_case(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/cases",
        json={
            "patient_id": "p-001",
            "encounter_id": "enc-001",
            "infection_type": "bloodstream",
        },
        headers=HEADERS,
    )
    case_id = create_resp.json()["case_id"]
    resp = await client.put(
        f"/api/v1/infection/cases/{case_id}/status",
        json={"action": "confirm"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "confirmed"


async def test_start_treatment(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/cases",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "infection_type": "urinary_tract"},
        headers=HEADERS,
    )
    case_id = create_resp.json()["case_id"]
    await client.put(
        f"/api/v1/infection/cases/{case_id}/status",
        json={"action": "confirm"},
        headers=HEADERS,
    )
    resp = await client.put(
        f"/api/v1/infection/cases/{case_id}/status",
        json={"action": "start_treatment"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "treating"


async def test_rule_out(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/cases",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "infection_type": "respiratory"},
        headers=HEADERS,
    )
    case_id = create_resp.json()["case_id"]
    resp = await client.put(
        f"/api/v1/infection/cases/{case_id}/status",
        json={"action": "rule_out"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "ruled_out"


async def test_list_cases(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/infection/cases",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "infection_type": "nosocomial"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/infection/cases?patient_id=p-001", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 1


async def test_delete_case(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/cases",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "infection_type": "nosocomial"},
        headers=HEADERS,
    )
    case_id = create_resp.json()["case_id"]
    resp = await client.delete(f"/api/v1/infection/cases/{case_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


# ------------------------------------------------------------------
# Infection Alert
# ------------------------------------------------------------------


async def test_create_infection_alert(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/infection/alerts",
        json={
            "patient_id": "p-001",
            "case_id": "case-001",
            "severity": "critical",
            "message": "多重耐药菌感染",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["severity"] == "critical"


async def test_acknowledge_infection_alert(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/alerts",
        json={"patient_id": "p-001", "case_id": "case-001", "severity": "warning", "message": "感染风险"},
        headers=HEADERS,
    )
    alert_id = create_resp.json()["alert_id"]
    resp = await client.put(f"/api/v1/infection/alerts/{alert_id}/acknowledge", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "acknowledged"


async def test_resolve_infection_alert(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/alerts",
        json={"patient_id": "p-001", "case_id": "case-001", "severity": "info", "message": "提醒"},
        headers=HEADERS,
    )
    alert_id = create_resp.json()["alert_id"]
    resp = await client.put(f"/api/v1/infection/alerts/{alert_id}/resolve", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "resolved"


async def test_dismiss_infection_alert(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/alerts",
        json={"patient_id": "p-001", "case_id": "case-001", "severity": "info", "message": "信息"},
        headers=HEADERS,
    )
    alert_id = create_resp.json()["alert_id"]
    resp = await client.put(f"/api/v1/infection/alerts/{alert_id}/dismiss", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "dismissed"


async def test_list_infection_alerts(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/infection/alerts",
        json={"patient_id": "p-001", "case_id": "case-001", "severity": "warning", "message": "告警"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/infection/alerts?patient_id=p-001", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 1


# ------------------------------------------------------------------
# Antibiotic Record
# ------------------------------------------------------------------


async def test_create_antibiotic(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/infection/antibiotics",
        json={
            "patient_id": "p-001",
            "encounter_id": "enc-001",
            "drug_name": "美罗培南",
            "dose": 1000.0,
            "route": "iv",
            "frequency": "q8h",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["drug_name"] == "美罗培南"
    assert data["end_time"] is None


async def test_stop_antibiotic(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/antibiotics",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "美罗培南"},
        headers=HEADERS,
    )
    abx_id = create_resp.json()["antibiotic_id"]
    resp = await client.put(f"/api/v1/infection/antibiotics/{abx_id}/stop", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["end_time"] is not None


async def test_de_escalate_antibiotic(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/antibiotics",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "美罗培南"},
        headers=HEADERS,
    )
    abx_id = create_resp.json()["antibiotic_id"]
    resp = await client.put(f"/api/v1/infection/antibiotics/{abx_id}/de-escalate", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["de_escalated"] is True


async def test_list_antibiotics(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/infection/antibiotics",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "美罗培南"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/infection/antibiotics?patient_id=p-001", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 1


async def test_delete_antibiotic(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/infection/antibiotics",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "drug_name": "美罗培南"},
        headers=HEADERS,
    )
    abx_id = create_resp.json()["antibiotic_id"]
    resp = await client.delete(f"/api/v1/infection/antibiotics/{abx_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True
