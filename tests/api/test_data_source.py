"""数据源管理 API 测试。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ccalert.api.app import create_app


@pytest.fixture()
def client() -> TestClient:
    app = create_app()
    return TestClient(app)


_HEADERS = {"X-Demo-Auth": "true"}


# ---------------------------------------------------------------------------
# DataSource CRUD
# ---------------------------------------------------------------------------


class TestDataSourceCRUD:
    def test_create_data_source(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/data-sources",
            json={
                "name": "HIS 数据接口",
                "source_type": "hl7v2",
                "description": "医院信息系统 HL7v2 接口",
            },
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "HIS 数据接口"
        assert data["source_type"] == "hl7v2"
        assert data["status"] == "active"
        assert data["organization_id"] == "org-demo"
        assert "source_id" in data

    def test_create_data_source_invalid_type(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/data-sources",
            json={"name": "Test", "source_type": "invalid_type"},
            headers=_HEADERS,
        )
        assert resp.status_code == 422

    def test_create_data_source_empty_name(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/data-sources",
            json={"name": "", "source_type": "hl7v2"},
            headers=_HEADERS,
        )
        assert resp.status_code == 422

    def test_list_data_sources(self, client: TestClient) -> None:
        client.post(
            "/api/v1/data-sources",
            json={"name": "Source 1", "source_type": "hl7v2"},
            headers=_HEADERS,
        )
        client.post(
            "/api/v1/data-sources",
            json={"name": "Source 2", "source_type": "fhir"},
            headers=_HEADERS,
        )
        resp = client.get("/api/v1/data-sources", headers=_HEADERS)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_count"] == 2
        assert len(data["items"]) == 2

    def test_get_data_source(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-sources",
            json={"name": "Test Source", "source_type": "csv"},
            headers=_HEADERS,
        )
        source_id = create_resp.json()["source_id"]

        resp = client.get(f"/api/v1/data-sources/{source_id}", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["name"] == "Test Source"

    def test_get_nonexistent(self, client: TestClient) -> None:
        resp = client.get("/api/v1/data-sources/nonexistent", headers=_HEADERS)
        assert resp.status_code == 404

    def test_update_data_source(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-sources",
            json={"name": "Original", "source_type": "hl7v2"},
            headers=_HEADERS,
        )
        source_id = create_resp.json()["source_id"]

        resp = client.put(
            f"/api/v1/data-sources/{source_id}",
            json={"name": "Updated", "description": "新描述"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated"
        assert resp.json()["description"] == "新描述"

    def test_update_status(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-sources",
            json={"name": "Test", "source_type": "hl7v2"},
            headers=_HEADERS,
        )
        source_id = create_resp.json()["source_id"]

        resp = client.put(
            f"/api/v1/data-sources/{source_id}",
            json={"status": "inactive"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "inactive"

    def test_delete_data_source(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-sources",
            json={"name": "To Delete", "source_type": "csv"},
            headers=_HEADERS,
        )
        source_id = create_resp.json()["source_id"]

        resp = client.delete(f"/api/v1/data-sources/{source_id}", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["deleted"] is True

        # Verify deleted
        resp = client.get(f"/api/v1/data-sources/{source_id}", headers=_HEADERS)
        assert resp.status_code == 404

    def test_delete_nonexistent(self, client: TestClient) -> None:
        resp = client.delete("/api/v1/data-sources/nonexistent", headers=_HEADERS)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Endpoint Management
# ---------------------------------------------------------------------------


class TestEndpointManagement:
    def _create_source(self, client: TestClient) -> str:
        resp = client.post(
            "/api/v1/data-sources",
            json={"name": "Test Source", "source_type": "hl7v2"},
            headers=_HEADERS,
        )
        return resp.json()["source_id"]

    def test_create_endpoint(self, client: TestClient) -> None:
        source_id = self._create_source(client)
        resp = client.post(
            f"/api/v1/data-sources/{source_id}/endpoints",
            json={"endpoint_type": "push", "name": "MLLP Endpoint", "host": "10.0.0.1", "port": 2575},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["endpoint_type"] == "push"
        assert data["host"] == "10.0.0.1"
        assert data["port"] == 2575

    def test_create_endpoint_invalid_type(self, client: TestClient) -> None:
        source_id = self._create_source(client)
        resp = client.post(
            f"/api/v1/data-sources/{source_id}/endpoints",
            json={"endpoint_type": "invalid"},
            headers=_HEADERS,
        )
        assert resp.status_code == 422

    def test_create_endpoint_nonexistent_source(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/data-sources/nonexistent/endpoints",
            json={"endpoint_type": "push"},
            headers=_HEADERS,
        )
        assert resp.status_code == 404

    def test_list_endpoints(self, client: TestClient) -> None:
        source_id = self._create_source(client)
        client.post(
            f"/api/v1/data-sources/{source_id}/endpoints",
            json={"endpoint_type": "push", "name": "EP1"},
            headers=_HEADERS,
        )
        client.post(
            f"/api/v1/data-sources/{source_id}/endpoints",
            json={"endpoint_type": "pull", "name": "EP2"},
            headers=_HEADERS,
        )
        resp = client.get(f"/api/v1/data-sources/{source_id}/endpoints", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["total_count"] == 2

    def test_update_endpoint(self, client: TestClient) -> None:
        source_id = self._create_source(client)
        create_resp = client.post(
            f"/api/v1/data-sources/{source_id}/endpoints",
            json={"endpoint_type": "push", "name": "Original"},
            headers=_HEADERS,
        )
        ep_id = create_resp.json()["endpoint_id"]

        resp = client.put(
            f"/api/v1/data-sources/endpoints/{ep_id}",
            json={"name": "Updated", "url": "http://new-url"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated"

    def test_delete_endpoint(self, client: TestClient) -> None:
        source_id = self._create_source(client)
        create_resp = client.post(
            f"/api/v1/data-sources/{source_id}/endpoints",
            json={"endpoint_type": "push"},
            headers=_HEADERS,
        )
        ep_id = create_resp.json()["endpoint_id"]

        resp = client.delete(f"/api/v1/data-sources/endpoints/{ep_id}", headers=_HEADERS)
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Health Check
# ---------------------------------------------------------------------------


class TestHealthCheck:
    def test_trigger_health_check(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-sources",
            json={"name": "Test Source", "source_type": "hl7v2"},
            headers=_HEADERS,
        )
        source_id = create_resp.json()["source_id"]

        resp = client.post(f"/api/v1/data-sources/{source_id}/health-check", headers=_HEADERS)
        assert resp.status_code == 200
        data = resp.json()
        assert data["source_id"] == source_id
        assert data["status"] in {"healthy", "degraded", "unhealthy"}

    def test_health_check_nonexistent(self, client: TestClient) -> None:
        resp = client.post("/api/v1/data-sources/nonexistent/health-check", headers=_HEADERS)
        assert resp.status_code == 404

    def test_health_history(self, client: TestClient) -> None:
        create_resp = client.post(
            "/api/v1/data-sources",
            json={"name": "Test Source", "source_type": "hl7v2"},
            headers=_HEADERS,
        )
        source_id = create_resp.json()["source_id"]

        # Trigger two checks
        client.post(f"/api/v1/data-sources/{source_id}/health-check", headers=_HEADERS)
        client.post(f"/api/v1/data-sources/{source_id}/health-check", headers=_HEADERS)

        resp = client.get(f"/api/v1/data-sources/{source_id}/health", headers=_HEADERS)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["snapshots"]) == 2


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


class TestAuth:
    def test_demo_mode_auto_auth(self, client: TestClient) -> None:
        """Demo mode auto-authenticates with default org."""
        resp = client.get("/api/v1/data-sources", headers=_HEADERS)
        assert resp.status_code == 200

    def test_tenant_scoping(self, client: TestClient) -> None:
        """Data sources are scoped to the authenticated org."""
        # Create source
        resp = client.post(
            "/api/v1/data-sources",
            json={"name": "Scoped Source", "source_type": "hl7v2"},
            headers=_HEADERS,
        )
        source_id = resp.json()["source_id"]

        # Verify it appears in list
        resp = client.get("/api/v1/data-sources", headers=_HEADERS)
        assert resp.status_code == 200
        ids = [s["source_id"] for s in resp.json()["items"]]
        assert source_id in ids
