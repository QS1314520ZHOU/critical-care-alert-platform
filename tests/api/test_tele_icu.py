"""Tele-ICU 远程协同 API 测试。"""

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
        "X-Demo-Roles": "director",
    }


def _request_consult(client: TestClient, headers: dict[str, str], **overrides: object) -> dict:
    """Helper to request a tele-ICU consult."""
    payload = {
        "requesting_facility_id": "fac-guangzhou",
        "requesting_facility_name": "广州XX医院",
        "requesting_doctor_id": "doctor-001",
        "requesting_doctor_name": "王医生",
        "requesting_dept": "ICU",
        "receiving_facility_id": "fac-beijing",
        "receiving_facility_name": "主院区（北京）",
        "patient_id": "patient-001",
        "patient_name": "张XX",
        "patient_age": 52,
        "patient_gender": "男",
        "bed_code": "广州-ICU-08",
        "primary_diagnosis": "急性呼吸窘迫综合征（ARDS）",
        "isbar": {
            "identification": "患者氧合性下降，考虑ARDS",
            "situation": "既往健康，发病5天，气管插管3天",
            "assessment": "低氧血症反应，P/F 110，肺顺应性下降",
            "recommendation": "建议ECMO指征，优化容量与通气策略",
        },
        "vital_signs": {"hr": 112, "bp": "92/58", "spo2": "88%", "rr": 28, "temp": 37.6},
    }
    payload.update(overrides)
    resp = client.post("/api/v1/tele-icu/consults", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _request_transfer(client: TestClient, headers: dict[str, str], **overrides: object) -> dict:
    """Helper to request a cross-facility transfer."""
    payload = {
        "patient_id": "patient-002",
        "patient_name": "李XX",
        "patient_age": 68,
        "patient_gender": "男",
        "from_facility_id": "fac-xian",
        "from_facility_name": "西安XX医院",
        "to_facility_id": "fac-beijing",
        "to_facility_name": "主院区（北京）",
        "risk_level": "high",
        "diagnosis": "重症肺炎",
        "eta_minutes": 120,
    }
    payload.update(overrides)
    resp = client.post("/api/v1/tele-icu/transfers", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


class TestRequestConsult:
    """远程会诊申请测试。"""

    def test_request_returns_201(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _request_consult(client, demo_headers)
        assert data["consult_id"]
        assert data["status"] == "requested"
        assert data["primary_diagnosis"] == "急性呼吸窘迫综合征（ARDS）"
        assert data["isbar"]["recommendation"] == "建议ECMO指征，优化容量与通气策略"
        assert data["vital_signs"]["hr"] == 112

    def test_request_minimal(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "requesting_facility_id": "fac-a",
            "receiving_facility_id": "fac-b",
            "patient_id": "p1",
        }
        resp = client.post("/api/v1/tele-icu/consults", json=payload, headers=demo_headers)
        assert resp.status_code == 201

    def test_request_missing_required_returns_422(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {"requesting_facility_id": "fac-a"}
        resp = client.post("/api/v1/tele-icu/consults", json=payload, headers=demo_headers)
        assert resp.status_code == 422


class TestConsultLifecycle:
    """会诊生命周期测试。"""

    def test_accept_and_start(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _request_consult(client, demo_headers)
        cid = data["consult_id"]

        # Accept
        resp = client.post(
            f"/api/v1/tele-icu/consults/{cid}/accept",
            json={"receiving_doctor_id": "doc-001", "receiving_doctor_name": "张主任"},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "accepted"
        assert resp.json()["receiving_doctor_name"] == "张主任"

        # Start
        resp = client.post(f"/api/v1/tele-icu/consults/{cid}/start", headers=demo_headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "in_progress"

    def test_complete_consult(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _request_consult(client, demo_headers)
        cid = data["consult_id"]
        client.post(
            f"/api/v1/tele-icu/consults/{cid}/accept",
            json={"receiving_doctor_id": "doc-001"},
            headers=demo_headers,
        )
        client.post(f"/api/v1/tele-icu/consults/{cid}/start", headers=demo_headers)

        resp = client.post(f"/api/v1/tele-icu/consults/{cid}/complete", headers=demo_headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "completed"

    def test_not_found_returns_404(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        resp = client.get("/api/v1/tele-icu/consults/nonexistent", headers=demo_headers)
        assert resp.status_code == 404


class TestListConsults:
    """会诊列表测试。"""

    def test_list_returns_consults(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        _request_consult(client, demo_headers)
        _request_consult(client, demo_headers, patient_id="p2", patient_name="李XX")
        resp = client.get("/api/v1/tele-icu/consults", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 2

    def test_list_filter_by_status(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _request_consult(client, demo_headers)
        _request_consult(client, demo_headers, patient_id="p2")
        # Accept one
        client.post(
            f"/api/v1/tele-icu/consults/{data['consult_id']}/accept",
            json={"receiving_doctor_id": "doc-001"},
            headers=demo_headers,
        )
        resp = client.get("/api/v1/tele-icu/consults?status=accepted", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 1


class TestCrossFacilityTransfer:
    """跨院转诊测试。"""

    def test_request_transfer(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _request_transfer(client, demo_headers)
        assert data["transfer_id"]
        assert data["status"] == "requested"
        assert data["risk_level"] == "high"
        assert data["eta_minutes"] == 120

    def test_transfer_lifecycle(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _request_transfer(client, demo_headers)
        tid = data["transfer_id"]

        # Evaluating
        resp = client.post(
            f"/api/v1/tele-icu/transfers/{tid}/transition",
            json={"target_status": "evaluating"},
            headers=demo_headers,
        )
        assert resp.json()["status"] == "evaluating"

        # Accepted
        resp = client.post(
            f"/api/v1/tele-icu/transfers/{tid}/transition",
            json={"target_status": "accepted"},
            headers=demo_headers,
        )
        assert resp.json()["status"] == "accepted"

        # Transferring
        resp = client.post(
            f"/api/v1/tele-icu/transfers/{tid}/transition",
            json={"target_status": "transferring"},
            headers=demo_headers,
        )
        assert resp.json()["status"] == "transferring"

        # Received
        resp = client.post(
            f"/api/v1/tele-icu/transfers/{tid}/transition",
            json={"target_status": "received"},
            headers=demo_headers,
        )
        assert resp.json()["status"] == "received"

    def test_list_transfers(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        _request_transfer(client, demo_headers)
        _request_transfer(client, demo_headers, patient_id="p2")
        resp = client.get("/api/v1/tele-icu/transfers", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 2


class TestFacilityStatus:
    """院区状态测试。"""

    def test_update_facility_status(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "facility_id": "fac-beijing",
            "facility_name": "主院区（北京）",
            "icu_total_beds": 60,
            "icu_occupied_beds": 48,
            "critical_patients": 48,
            "experts_on_duty": 8,
        }
        resp = client.post("/api/v1/tele-icu/facilities", json=payload, headers=demo_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["facility_id"] == "fac-beijing"
        assert data["icu_occupancy_rate"] == pytest.approx(0.8)

    def test_list_facilities(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        for fid, name in [("f1", "院区A"), ("f2", "院区B")]:
            client.post(
                "/api/v1/tele-icu/facilities",
                json={"facility_id": fid, "facility_name": name, "icu_total_beds": 30, "icu_occupied_beds": 20},
                headers=demo_headers,
            )
        resp = client.get("/api/v1/tele-icu/facilities", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 2


class TestFullTeleIcuLifecycle:
    """完整 Tele-ICU 生命周期测试。"""

    def test_consult_to_transfer(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        """会诊后决定转诊的完整流程。"""
        # Request consult
        consult = _request_consult(client, demo_headers)
        cid = consult["consult_id"]

        # Accept and complete
        client.post(
            f"/api/v1/tele-icu/consults/{cid}/accept",
            json={"receiving_doctor_id": "doc-001", "receiving_doctor_name": "张主任"},
            headers=demo_headers,
        )
        client.post(f"/api/v1/tele-icu/consults/{cid}/start", headers=demo_headers)
        resp = client.post(f"/api/v1/tele-icu/consults/{cid}/complete", headers=demo_headers)
        assert resp.json()["status"] == "completed"

        # Request transfer based on consult
        transfer = _request_transfer(client, demo_headers, patient_id=consult["patient_id"])
        tid = transfer["transfer_id"]

        # Full transfer lifecycle
        for target in ["evaluating", "accepted", "transferring", "received"]:
            resp = client.post(
                f"/api/v1/tele-icu/transfers/{tid}/transition",
                json={"target_status": target},
                headers=demo_headers,
            )
            assert resp.json()["status"] == target

        # Update facility status after receiving
        resp = client.post(
            "/api/v1/tele-icu/facilities",
            json={
                "facility_id": "fac-beijing",
                "facility_name": "主院区（北京）",
                "icu_total_beds": 60,
                "icu_occupied_beds": 49,
                "critical_patients": 49,
                "experts_on_duty": 8,
            },
            headers=demo_headers,
        )
        assert resp.status_code == 201
        assert resp.json()["icu_occupancy_rate"] > 0.8
