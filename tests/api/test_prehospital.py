"""院前急救衔接 API 测试。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ccalert.api.app import create_app
from ccalert.api.deps import DEMO_ACTOR_ID, DEMO_FACILITY_ID, DEMO_ORG_ID

pytestmark = pytest.mark.api


@pytest.fixture()
def client() -> TestClient:
    app = create_app()
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def demo_headers() -> dict[str, str]:
    return {
        "X-Demo-Actor-Id": DEMO_ACTOR_ID,
        "X-Demo-Organization-Id": DEMO_ORG_ID,
        "X-Demo-Facility-Id": DEMO_FACILITY_ID,
        "X-Demo-Roles": "doctor",
    }


def _create_case(client: TestClient, headers: dict[str, str], **overrides: object) -> dict:
    """Helper to create a prehospital case."""
    payload = {
        "patient_name": "张XX",
        "chief_complaint": "胸痛1小时",
        "ambulance_plate": "京A-120-006",
        "ambulance_type": "monitoring",
        "distance_km": 8.2,
        "eta_minutes": 14,
        "diagnosis": "STEMI前壁",
        "vital_signs": {"hr": 112, "spo2": "94%"},
        "ecg_findings": "12导联心电图: STEMI前壁",
        "medications_given": ["阿司匹林300mg", "氯吡格雷300mg"],
        "target_dept": "急诊科CCU",
        "patient_id": "patient-001",
        "patient_age": 45,
        "patient_gender": "男",
    }
    payload.update(overrides)
    resp = client.post("/api/v1/prehospital/cases", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


class TestCreateCase:
    """创建院前急救病例测试。"""

    def test_create_returns_201(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_case(client, demo_headers)
        assert data["case_id"]
        assert data["patient_name"] == "张XX"
        assert data["chief_complaint"] == "胸痛1小时"
        assert data["status"] == "dispatched"
        assert data["ambulance_type"] == "monitoring"
        assert data["eta_minutes"] == 14
        assert data["diagnosis"] == "STEMI前壁"
        assert len(data["medications_given"]) == 2
        assert data["checklist"] is not None
        assert len(data["checklist"]["items"]) == 5

    def test_create_minimal(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {"patient_name": "李XX", "chief_complaint": "呼吸困难"}
        resp = client.post("/api/v1/prehospital/cases", json=payload, headers=demo_headers)
        assert resp.status_code == 201

    def test_create_missing_required_returns_422(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {"patient_name": "李XX"}
        resp = client.post("/api/v1/prehospital/cases", json=payload, headers=demo_headers)
        assert resp.status_code == 422


class TestCaseLifecycle:
    """病例生命周期测试。"""

    def test_full_lifecycle(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_case(client, demo_headers)
        cid = data["case_id"]

        # DISPATCHED → EN_ROUTE
        resp = client.post(
            f"/api/v1/prehospital/cases/{cid}/transition",
            json={"target_status": "en_route", "expected_version": 1},
            headers=demo_headers,
        )
        assert resp.json()["status"] == "en_route"

        # EN_ROUTE → ARRIVING
        resp = client.post(
            f"/api/v1/prehospital/cases/{cid}/transition",
            json={"target_status": "arriving", "expected_version": 2},
            headers=demo_headers,
        )
        assert resp.json()["status"] == "arriving"

        # ARRIVING → HOSPITAL_RECEIVED
        resp = client.post(
            f"/api/v1/prehospital/cases/{cid}/transition",
            json={"target_status": "hospital_received", "expected_version": 3},
            headers=demo_headers,
        )
        assert resp.json()["status"] == "hospital_received"

        # HOSPITAL_RECEIVED → COMPLETED
        resp = client.post(
            f"/api/v1/prehospital/cases/{cid}/transition",
            json={"target_status": "completed", "expected_version": 4},
            headers=demo_headers,
        )
        assert resp.json()["status"] == "completed"
        assert resp.json()["version"] == 5

    def test_not_found_returns_404(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        resp = client.post(
            "/api/v1/prehospital/cases/nonexistent/transition",
            json={"target_status": "en_route", "expected_version": 1},
            headers=demo_headers,
        )
        assert resp.status_code == 404


class TestListAndStats:
    """列表与统计测试。"""

    def test_list_returns_cases(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        _create_case(client, demo_headers)
        _create_case(client, demo_headers, patient_name="李XX", chief_complaint="呼吸困难")
        resp = client.get("/api/v1/prehospital/cases", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 2

    def test_list_filter_by_status(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_case(client, demo_headers)
        _create_case(client, demo_headers, patient_name="李XX")
        # Transition one
        client.post(
            f"/api/v1/prehospital/cases/{data['case_id']}/transition",
            json={"target_status": "en_route", "expected_version": 1},
            headers=demo_headers,
        )
        resp = client.get("/api/v1/prehospital/cases?status=en_route", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 1

    def test_stats(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_case(client, demo_headers, eta_minutes=3)
        _create_case(client, demo_headers, patient_name="李XX", eta_minutes=20)
        # Transition first case to EN_ROUTE so it counts as arriving_soon
        client.post(
            f"/api/v1/prehospital/cases/{data['case_id']}/transition",
            json={"target_status": "en_route", "expected_version": 1},
            headers=demo_headers,
        )
        resp = client.get("/api/v1/prehospital/cases/stats", headers=demo_headers)
        assert resp.status_code == 200
        stats = resp.json()
        assert stats["active_count"] == 2
        assert stats["arriving_soon"] == 1


class TestAlerts:
    """预警测试。"""

    def test_add_alert(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_case(client, demo_headers)
        resp = client.post(
            f"/api/v1/prehospital/cases/{data['case_id']}/alerts",
            json={
                "severity": "critical",
                "title": "STEMI前壁",
                "detail": "12导联心电图显示STEMI前壁",
                "source": "ecg",
            },
            headers=demo_headers,
        )
        assert resp.status_code == 201
        result = resp.json()
        assert len(result["alerts"]) == 1
        assert result["alerts"][0]["severity"] == "critical"
        assert result["alerts"][0]["title"] == "STEMI前壁"


class TestChecklist:
    """转运清单测试。"""

    def test_check_item(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_case(client, demo_headers)
        item_id = data["checklist"]["items"][0]["item_id"]
        resp = client.post(
            f"/api/v1/prehospital/cases/{data['case_id']}/checklist/check",
            json={"item_id": item_id},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        checked_items = [i for i in result["checklist"]["items"] if i["status"] == "done"]
        assert len(checked_items) == 1

    def test_check_multiple_items(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_case(client, demo_headers)
        for item in data["checklist"]["items"][:3]:
            client.post(
                f"/api/v1/prehospital/cases/{data['case_id']}/checklist/check",
                json={"item_id": item["item_id"]},
                headers=demo_headers,
            )
        resp = client.get(
            f"/api/v1/prehospital/cases/{data['case_id']}",
            headers=demo_headers,
        )
        result = resp.json()
        checked = [i for i in result["checklist"]["items"] if i["status"] == "done"]
        assert len(checked) == 3


class TestFullPrehospitalLifecycle:
    """完整院前急救生命周期测试。"""

    def test_dispatch_to_completion(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        """从派车到完成的完整流程。"""
        # Create case
        data = _create_case(client, demo_headers)
        cid = data["case_id"]

        # Add ECG alert
        client.post(
            f"/api/v1/prehospital/cases/{cid}/alerts",
            json={"severity": "critical", "title": "STEMI前壁", "source": "ecg"},
            headers=demo_headers,
        )

        # Complete checklist items
        for item in data["checklist"]["items"]:
            client.post(
                f"/api/v1/prehospital/cases/{cid}/checklist/check",
                json={"item_id": item["item_id"]},
                headers=demo_headers,
            )

        # Lifecycle transitions
        for target, ver in [("en_route", 1), ("arriving", 2), ("hospital_received", 3), ("completed", 4)]:
            resp = client.post(
                f"/api/v1/prehospital/cases/{cid}/transition",
                json={"target_status": target, "expected_version": ver},
                headers=demo_headers,
            )
            assert resp.status_code == 200
            assert resp.json()["status"] == target

        # Verify final state
        resp = client.get(f"/api/v1/prehospital/cases/{cid}", headers=demo_headers)
        final = resp.json()
        assert final["status"] == "completed"
        assert len(final["alerts"]) == 1
        checked = [i for i in final["checklist"]["items"] if i["status"] == "done"]
        assert len(checked) == 5
