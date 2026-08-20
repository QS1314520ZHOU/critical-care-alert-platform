"""检验危急值 API 测试。"""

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


def _create_lab(client: TestClient, headers: dict[str, str], **overrides: object) -> dict:
    """Helper to create a critical lab value."""
    payload = {
        "patient_id": "patient-001",
        "encounter_id": "enc-001",
        "test_item": "K⁺ (钾离子)",
        "result_value": "6.8",
        "flag": "critical_high",
        "severity": "critical",
        "unit": "mmol/L",
        "reference_range": "3.5-5.5",
        "patient_name": "王建国",
        "bed_code": "A-101",
        "dept_code": "ICU",
        "notifier_id": "doctor-001",
        "notifier_name": "张医生",
    }
    payload.update(overrides)
    resp = client.post("/api/v1/critical-labs", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


class TestCreateCriticalLab:
    """创建危急值测试。"""

    def test_create_returns_201(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        assert data["value_id"]
        assert data["status"] == "pending"
        assert data["version"] == 1
        assert data["test_item"] == "K⁺ (钾离子)"
        assert data["result_value"] == "6.8"
        assert data["severity"] == "critical"
        assert "acknowledge" in data["allowed_actions"]

    def test_create_with_minimal_fields(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {
            "patient_id": "patient-002",
            "test_item": "GLU",
            "result_value": "2.1",
            "flag": "critical_low",
            "severity": "critical",
        }
        resp = client.post("/api/v1/critical-labs", json=payload, headers=demo_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["patient_id"] == "patient-002"
        assert data["status"] == "pending"

    def test_create_missing_required_field_returns_422(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        payload = {"patient_id": "p1", "test_item": "K⁺"}
        resp = client.post("/api/v1/critical-labs", json=payload, headers=demo_headers)
        assert resp.status_code == 422

    def test_create_extra_field_rejected(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        """DTO extra='forbid' should reject unknown fields."""
        payload = {
            "patient_id": "p1",
            "test_item": "K⁺",
            "result_value": "6.8",
            "flag": "high",
            "severity": "critical",
            "actor_id": "should-not-be-here",
        }
        resp = client.post("/api/v1/critical-labs", json=payload, headers=demo_headers)
        assert resp.status_code == 422


class TestAcknowledgeCriticalLab:
    """签收测试。"""

    def test_acknowledge_success(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        resp = client.post(
            f"/api/v1/critical-labs/{data['value_id']}/acknowledge",
            json={"expected_version": 1},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["status"] == "acknowledged"
        assert result["version"] == 2
        assert result["acknowledged_by"] == DEMO_ACTOR_ID
        assert "handle" in result["allowed_actions"]

    def test_acknowledge_version_conflict(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        resp = client.post(
            f"/api/v1/critical-labs/{data['value_id']}/acknowledge",
            json={"expected_version": 99},
            headers=demo_headers,
        )
        assert resp.status_code == 409
        assert resp.json()["error"] == "version_conflict"

    def test_acknowledge_not_found(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        resp = client.post(
            "/api/v1/critical-labs/nonexistent/acknowledge",
            json={"expected_version": 1},
            headers=demo_headers,
        )
        assert resp.status_code == 404


class TestHandleCriticalLab:
    """处置测试。"""

    def test_handle_after_acknowledge(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        # acknowledge first
        client.post(
            f"/api/v1/critical-labs/{data['value_id']}/acknowledge",
            json={"expected_version": 1},
            headers=demo_headers,
        )
        # then handle
        resp = client.post(
            f"/api/v1/critical-labs/{data['value_id']}/handle",
            json={"expected_version": 2},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["status"] == "handling"
        assert result["version"] == 3
        assert "recheck" in result["allowed_actions"]

    def test_handle_without_acknowledge_returns_409(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        resp = client.post(
            f"/api/v1/critical-labs/{data['value_id']}/handle",
            json={"expected_version": 1},
            headers=demo_headers,
        )
        assert resp.status_code == 409
        assert resp.json()["error"] == "invalid_transition"


class TestRecheckAndClose:
    """复查与闭环测试。"""

    def _get_to_handling(self, client: TestClient, headers: dict[str, str]) -> dict:
        data = _create_lab(client, headers)
        vid = data["value_id"]
        client.post(f"/api/v1/critical-labs/{vid}/acknowledge", json={"expected_version": 1}, headers=headers)
        client.post(f"/api/v1/critical-labs/{vid}/handle", json={"expected_version": 2}, headers=headers)
        return data

    def test_recheck_submit(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = self._get_to_handling(client, demo_headers)
        resp = client.post(
            f"/api/v1/critical-labs/{data['value_id']}/recheck",
            json={"expected_version": 3, "recheck_value": "5.2"},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["status"] == "recheck_pending"
        assert result["recheck_value"] == "5.2"
        assert "close" in result["allowed_actions"]
        assert "escalate" in result["allowed_actions"]

    def test_close_after_recheck(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = self._get_to_handling(client, demo_headers)
        vid = data["value_id"]
        client.post(
            f"/api/v1/critical-labs/{vid}/recheck",
            json={"expected_version": 3, "recheck_value": "5.2"},
            headers=demo_headers,
        )
        resp = client.post(
            f"/api/v1/critical-labs/{vid}/close",
            json={"expected_version": 4},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["status"] == "closed"
        assert result["allowed_actions"] == []

    def test_escalate_after_recheck(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = self._get_to_handling(client, demo_headers)
        vid = data["value_id"]
        client.post(
            f"/api/v1/critical-labs/{vid}/recheck",
            json={"expected_version": 3, "recheck_value": "7.1"},
            headers=demo_headers,
        )
        resp = client.post(
            f"/api/v1/critical-labs/{vid}/escalate",
            json={"expected_version": 4, "escalation_note": "复查仍异常"},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["status"] == "escalated"
        assert result["allowed_actions"] == []


class TestCancel:
    """取消测试。"""

    def test_cancel_from_pending(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        resp = client.post(
            f"/api/v1/critical-labs/{data['value_id']}/cancel",
            json={"expected_version": 1, "cancel_reason": "数据错误"},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["status"] == "cancelled"
        assert result["allowed_actions"] == []

    def test_cancel_from_handling(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        vid = data["value_id"]
        client.post(f"/api/v1/critical-labs/{vid}/acknowledge", json={"expected_version": 1}, headers=demo_headers)
        client.post(f"/api/v1/critical-labs/{vid}/handle", json={"expected_version": 2}, headers=demo_headers)
        resp = client.post(
            f"/api/v1/critical-labs/{vid}/cancel",
            json={"expected_version": 3},
            headers=demo_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "cancelled"


class TestFullLifecycle:
    """完整生命周期测试。"""

    def test_full_lifecycle_pending_to_closed(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers, test_item="cTnI (肌钙蛋白)", result_value="8.5", flag="critical_high")
        vid = data["value_id"]

        # PENDING → ACKNOWLEDGED
        r = client.post(f"/api/v1/critical-labs/{vid}/acknowledge", json={"expected_version": 1}, headers=demo_headers)
        assert r.status_code == 200
        assert r.json()["status"] == "acknowledged"

        # ACKNOWLEDGED → HANDLING
        r = client.post(f"/api/v1/critical-labs/{vid}/handle", json={"expected_version": 2}, headers=demo_headers)
        assert r.status_code == 200
        assert r.json()["status"] == "handling"

        # HANDLING → RECHECK_PENDING
        r = client.post(
            f"/api/v1/critical-labs/{vid}/recheck",
            json={"expected_version": 3, "recheck_value": "0.8"},
            headers=demo_headers,
        )
        assert r.status_code == 200
        assert r.json()["status"] == "recheck_pending"

        # RECHECK_PENDING → CLOSED
        r = client.post(f"/api/v1/critical-labs/{vid}/close", json={"expected_version": 4}, headers=demo_headers)
        assert r.status_code == 200
        assert r.json()["status"] == "closed"
        assert r.json()["allowed_actions"] == []

        # Verify version progression
        assert r.json()["version"] == 5


class TestTimeline:
    """时间轴测试。"""

    def test_timeline_records_all_transitions(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        vid = data["value_id"]
        client.post(f"/api/v1/critical-labs/{vid}/acknowledge", json={"expected_version": 1}, headers=demo_headers)
        client.post(f"/api/v1/critical-labs/{vid}/handle", json={"expected_version": 2}, headers=demo_headers)

        resp = client.get(f"/api/v1/critical-labs/{vid}/timeline", headers=demo_headers)
        assert resp.status_code == 200
        entries = resp.json()
        assert len(entries) == 3  # created + acknowledged + handling
        assert entries[0]["action"] == "created"
        assert entries[1]["action"] == "acknowledged"
        assert entries[2]["action"] == "handling"


class TestListAndStats:
    """列表与统计测试。"""

    def test_list_returns_values(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        _create_lab(client, demo_headers, test_item="K⁺")
        _create_lab(client, demo_headers, test_item="GLU", result_value="2.1", flag="critical_low")
        resp = client.get("/api/v1/critical-labs", headers=demo_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert len(data["items"]) == 2

    def test_list_filter_by_status(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        data = _create_lab(client, demo_headers)
        _create_lab(client, demo_headers, test_item="GLU")
        # acknowledge one
        client.post(
            f"/api/v1/critical-labs/{data['value_id']}/acknowledge",
            json={"expected_version": 1},
            headers=demo_headers,
        )

        resp = client.get("/api/v1/critical-labs?status=pending", headers=demo_headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 1

        resp = client.get("/api/v1/critical-labs?status=acknowledged", headers=demo_headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 1

    def test_stats(self, client: TestClient, demo_headers: dict[str, str]) -> None:
        _create_lab(client, demo_headers)
        _create_lab(client, demo_headers, test_item="GLU")
        resp = client.get("/api/v1/critical-labs/stats", headers=demo_headers)
        assert resp.status_code == 200
        stats = resp.json()
        assert stats["total"] == 2
        assert stats["pending"] == 2
        assert stats["handling"] == 0
        assert stats["closed"] == 0
