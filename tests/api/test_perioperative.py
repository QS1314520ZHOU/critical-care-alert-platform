"""围术期与手麻协同 API 测试。"""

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
        "X-Demo-Roles": "anesthesiologist",
    }


def _schedule_surgery(client: TestClient, headers: dict[str, str], **overrides: object) -> dict:
    """Helper to schedule a surgery."""
    payload = {
        "patient_id": "patient-001",
        "encounter_id": "enc-001",
        "surgery_name": "腹腔镜胆囊切除术",
        "or_room": "OR-3",
        "scheduled_start": "2025-06-15T09:30:00",
        "scheduled_end": "2025-06-15T11:45:00",
        "anesthesia_type": "general",
        "patient_name": "王建国",
        "patient_age": 62,
        "patient_gender": "男",
        "surgeon_id": "surgeon-001",
        "surgeon_name": "赵敏",
        "anesthesiologist_id": "anes-001",
        "anesthesiologist_name": "吴强",
        "bleeding_risk": "medium",
    }
    payload.update(overrides)
    resp = client.post("/api/v1/perioperative/surgeries", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


class TestScheduleSurgery:
    """手术排程测试。"""

    def test_schedule_returns_201(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        assert data["surgery_id"]
        assert data["surgery_name"] == "腹腔镜胆囊切除术"
        assert data["or_room"] == "OR-3"
        assert data["status"] == "scheduled"
        assert data["version"] == 1
        assert data["surgeon_name"] == "赵敏"
        assert data["bleeding_risk"] == "medium"

    def test_schedule_missing_required_returns_422(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {"patient_id": "p1"}
        resp = client.post("/api/v1/perioperative/surgeries", json=payload, headers=demo_headers)
        assert resp.status_code == 422


class TestListSurgeries:
    """手术列表测试。"""

    def test_list_by_date(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        _schedule_surgery(client, demo_headers)
        _schedule_surgery(client, demo_headers, surgery_name="阑尾切除术", or_room="OR-1")
        resp = client.get("/api/v1/perioperative/surgeries?target_date=2025-06-15", headers=demo_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 2

    def test_list_empty_date(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        _schedule_surgery(client, demo_headers)
        resp = client.get("/api/v1/perioperative/surgeries?target_date=2025-12-25", headers=demo_headers)
        assert resp.status_code == 200
        assert len(resp.json()["items"]) == 0


class TestSurgeryTransition:
    """手术状态转换测试。"""

    def test_transition_to_in_progress(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        resp = client.post(
            f"/api/v1/perioperative/surgeries/{data['surgery_id']}/transition",
            json={"target_status": "in_progress", "expected_version": 1},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["status"] == "in_progress"
        assert result["version"] == 2
        assert result["actual_start"] is not None

    def test_transition_to_completed(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        sid = data["surgery_id"]
        client.post(
            f"/api/v1/perioperative/surgeries/{sid}/transition",
            json={"target_status": "in_progress", "expected_version": 1},
            headers=demo_headers,
        )
        resp = client.post(
            f"/api/v1/perioperative/surgeries/{sid}/transition",
            json={"target_status": "completed", "expected_version": 2},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["status"] == "completed"
        assert result["actual_end"] is not None

    def test_not_found_returns_404(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        resp = client.post(
            "/api/v1/perioperative/surgeries/nonexistent/transition",
            json={"target_status": "in_progress", "expected_version": 1},
            headers=demo_headers,
        )
        assert resp.status_code == 404


class TestTeamMember:
    """团队成员测试。"""

    def test_add_team_member(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        resp = client.post(
            f"/api/v1/perioperative/surgeries/{data['surgery_id']}/team",
            json={"actor_id": "nurse-001", "name": "陈芳", "role": "器械"},
            headers=demo_headers,
        )
        assert resp.status_code == 201
        result = resp.json()
        assert len(result["team_members"]) == 1
        assert result["team_members"][0]["name"] == "陈芳"


class TestPreOpAssessment:
    """术前评估测试。"""

    def test_create_preop(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        resp = client.post(
            f"/api/v1/perioperative/surgeries/{data['surgery_id']}/preop",
            json={
                "asa_grade": "III",
                "cardiac_function": "II级",
                "lee_score": 3,
                "lee_risk": "medium",
                "mallampati": "II",
                "mouth_opening": ">3cm",
                "neck_mobility": "正常",
                "difficult_airway_risk": "low",
                "platelet_count": 186,
                "pt": 12.8,
                "aptt": 32.1,
                "bleeding_risk": "medium",
                "checklist": {"术前禁食": True, "手术部位标记": True, "知情同意": True},
            },
            headers=demo_headers,
        )
        assert resp.status_code == 201
        result = resp.json()
        assert result["asa_grade"] == "III"
        assert result["lee_score"] == 3
        assert result["platelet_count"] == 186
        assert result["checklist"]["术前禁食"] is True

    def test_get_preop(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        sid = data["surgery_id"]
        client.post(
            f"/api/v1/perioperative/surgeries/{sid}/preop",
            json={"asa_grade": "II"},
            headers=demo_headers,
        )
        resp = client.get(f"/api/v1/perioperative/surgeries/{sid}/preop", headers=demo_headers)
        assert resp.status_code == 200
        assert resp.json()["asa_grade"] == "II"

    def test_get_preop_not_found(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        resp = client.get(
            f"/api/v1/perioperative/surgeries/{data['surgery_id']}/preop",
            headers=demo_headers,
        )
        assert resp.status_code == 404


class TestIntraOpRecord:
    """术中记录测试。"""

    def test_create_intraop(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        resp = client.post(
            f"/api/v1/perioperative/surgeries/{data['surgery_id']}/intraop",
            headers=demo_headers,
        )
        assert resp.status_code == 201
        result = resp.json()
        assert result["surgery_id"] == data["surgery_id"]
        assert result["blood_loss_ml"] == 0

    def test_add_vital_signs(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        sid = data["surgery_id"]
        client.post(f"/api/v1/perioperative/surgeries/{sid}/intraop", headers=demo_headers)
        resp = client.post(
            f"/api/v1/perioperative/surgeries/{sid}/intraop/vitals",
            json={
                "recorded_at": "2025-06-15T10:00:00",
                "heart_rate": 88,
                "systolic_bp": 126,
                "diastolic_bp": 78,
                "spo2": 99,
                "temperature": 36.4,
            },
            headers=demo_headers,
        )
        assert resp.status_code == 201
        result = resp.json()
        assert len(result["vital_signs"]) == 1
        assert result["vital_signs"][0]["heart_rate"] == 88


class TestPostOpRecovery:
    """术后转归测试。"""

    def test_create_recovery(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        resp = client.post(
            f"/api/v1/perioperative/surgeries/{data['surgery_id']}/recovery",
            headers=demo_headers,
        )
        assert resp.status_code == 201
        result = resp.json()
        assert result["current_phase"] == "pre_op"
        assert result["phases"] == []

    def test_advance_phase(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        sid = data["surgery_id"]
        client.post(f"/api/v1/perioperative/surgeries/{sid}/recovery", headers=demo_headers)
        resp = client.post(
            f"/api/v1/perioperative/surgeries/{sid}/recovery/advance",
            json={"target_phase": "pacu", "aldrete_score": 8, "consciousness": "清醒"},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["current_phase"] == "pacu"
        assert "pre_op" in result["phases"]
        assert result["aldrete_score"] == 8


class TestFullLifecycle:
    """完整生命周期测试。"""

    def test_full_surgery_lifecycle(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _schedule_surgery(client, demo_headers)
        sid = data["surgery_id"]

        # Add team
        client.post(
            f"/api/v1/perioperative/surgeries/{sid}/team",
            json={"actor_id": "n-1", "name": "陈芳", "role": "器械"},
            headers=demo_headers,
        )

        # Pre-op assessment
        client.post(
            f"/api/v1/perioperative/surgeries/{sid}/preop",
            json={"asa_grade": "III", "checklist": {"禁食": True}},
            headers=demo_headers,
        )

        # Start surgery
        r = client.post(
            f"/api/v1/perioperative/surgeries/{sid}/transition",
            json={"target_status": "in_progress", "expected_version": 1},
            headers=demo_headers,
        )
        assert r.json()["status"] == "in_progress"

        # Create intraop record + vitals
        client.post(f"/api/v1/perioperative/surgeries/{sid}/intraop", headers=demo_headers)
        client.post(
            f"/api/v1/perioperative/surgeries/{sid}/intraop/vitals",
            json={"recorded_at": "2025-06-15T10:00:00", "heart_rate": 88, "spo2": 99},
            headers=demo_headers,
        )

        # Complete surgery
        r = client.post(
            f"/api/v1/perioperative/surgeries/{sid}/transition",
            json={"target_status": "completed", "expected_version": 2},
            headers=demo_headers,
        )
        assert r.json()["status"] == "completed"

        # Post-op recovery
        client.post(f"/api/v1/perioperative/surgeries/{sid}/recovery", headers=demo_headers)
        r = client.post(
            f"/api/v1/perioperative/surgeries/{sid}/recovery/advance",
            json={"target_phase": "pacu", "aldrete_score": 8},
            headers=demo_headers,
        )
        assert r.json()["current_phase"] == "pacu"
        assert r.json()["aldrete_score"] == 8
