"""数据质量事件 API 测试。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ccalert.api.app import create_app


@pytest.fixture()
def client() -> TestClient:
    app = create_app()
    return TestClient(app)


_HEADERS = {"X-Demo-Auth": "true"}


class TestIncidentCRUD:
    def test_create_incident(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "missing_data", "severity": "high", "title": "SpO2 数据缺失"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["incident_type"] == "missing_data"
        assert data["severity"] == "high"
        assert data["status"] == "detected"

    def test_create_invalid_type(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "invalid"},
            headers=_HEADERS,
        )
        assert resp.status_code == 422

    def test_list_incidents(self, client: TestClient) -> None:
        client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "missing_data"},
            headers=_HEADERS,
        )
        client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "duplicate_data"},
            headers=_HEADERS,
        )
        resp = client.get("/api/v1/data-quality/incidents", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["total_count"] >= 2

    def test_list_with_status_filter(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "missing_data"},
            headers=_HEADERS,
        )
        incident_id = create_resp.json()["incident_id"]
        client.post(
            f"/api/v1/data-quality/incidents/{incident_id}/transition",
            json={"new_status": "resolved", "resolution": "数据已补录"},
            headers=_HEADERS,
        )
        resp = client.get("/api/v1/data-quality/incidents?status=resolved", headers=_HEADERS)
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["status"] == "resolved"

    def test_get_incident(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "out_of_range"},
            headers=_HEADERS,
        )
        incident_id = create_resp.json()["incident_id"]
        resp = client.get(f"/api/v1/data-quality/incidents/{incident_id}", headers=_HEADERS)
        assert resp.status_code == 200

    def test_get_nonexistent(self, client: TestClient) -> None:
        resp = client.get("/api/v1/data-quality/incidents/nonexistent", headers=_HEADERS)
        assert resp.status_code == 404


class TestIncidentTransition:
    def test_transition_to_analyzing(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "missing_data"},
            headers=_HEADERS,
        )
        incident_id = create_resp.json()["incident_id"]
        resp = client.post(
            f"/api/v1/data-quality/incidents/{incident_id}/transition",
            json={"new_status": "analyzing"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "analyzing"

    def test_transition_to_resolved(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "format_error"},
            headers=_HEADERS,
        )
        incident_id = create_resp.json()["incident_id"]
        resp = client.post(
            f"/api/v1/data-quality/incidents/{incident_id}/transition",
            json={"new_status": "resolved", "resolution": "修复了编码解析器"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "resolved"
        assert data["resolution"] == "修复了编码解析器"
        assert data["resolved_at"] is not None

    def test_transition_invalid_status(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "missing_data"},
            headers=_HEADERS,
        )
        incident_id = create_resp.json()["incident_id"]
        resp = client.post(
            f"/api/v1/data-quality/incidents/{incident_id}/transition",
            json={"new_status": "invalid_status"},
            headers=_HEADERS,
        )
        assert resp.status_code == 422

    def test_transition_nonexistent(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/data-quality/incidents/nonexistent/transition",
            json={"new_status": "resolved"},
            headers=_HEADERS,
        )
        assert resp.status_code == 404

    def test_delete_incident(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-quality/incidents",
            json={"incident_type": "other"},
            headers=_HEADERS,
        )
        incident_id = create_resp.json()["incident_id"]
        resp = client.delete(f"/api/v1/data-quality/incidents/{incident_id}", headers=_HEADERS)
        assert resp.status_code == 200
