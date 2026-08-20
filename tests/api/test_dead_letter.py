"""死信队列与重放 API 测试。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from ccalert.api.app import create_app


@pytest.fixture()
def client() -> TestClient:
    app = create_app()
    return TestClient(app)


_HEADERS = {"X-Demo-Auth": "true"}


class TestDeadLetterCRUD:
    def test_create_dead_letter(self, client: TestClient) -> None:
        resp = client.post(
            "/api/v1/dead-letters",
            json={"source_system": "HIS", "message_type": "HL7_ADT", "error_message": "解析失败"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "pending"
        assert data["error_message"] == "解析失败"

    def test_list_dead_letters(self, client: TestClient) -> None:
        client.post("/api/v1/dead-letters", json={"source_system": "HIS"}, headers=_HEADERS)
        client.post("/api/v1/dead-letters", json={"source_system": "LIS"}, headers=_HEADERS)
        resp = client.get("/api/v1/dead-letters", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["total_count"] >= 2

    def test_list_with_status_filter(self, client: TestClient) -> None:
        create_resp = client.post("/api/v1/dead-letters", json={"source_system": "HIS"}, headers=_HEADERS)
        record_id = create_resp.json()["record_id"]
        client.post(f"/api/v1/dead-letters/{record_id}/resolve", json={"note": "已修复"}, headers=_HEADERS)

        resp = client.get("/api/v1/dead-letters?status=resolved", headers=_HEADERS)
        assert resp.status_code == 200
        for item in resp.json()["items"]:
            assert item["status"] == "resolved"

    def test_get_dead_letter(self, client: TestClient) -> None:
        create_resp = client.post("/api/v1/dead-letters", json={"source_system": "HIS"}, headers=_HEADERS)
        record_id = create_resp.json()["record_id"]
        resp = client.get(f"/api/v1/dead-letters/{record_id}", headers=_HEADERS)
        assert resp.status_code == 200

    def test_get_nonexistent(self, client: TestClient) -> None:
        resp = client.get("/api/v1/dead-letters/nonexistent", headers=_HEADERS)
        assert resp.status_code == 404

    def test_resolve_dead_letter(self, client: TestClient) -> None:
        create_resp = client.post("/api/v1/dead-letters", json={"source_system": "HIS"}, headers=_HEADERS)
        record_id = create_resp.json()["record_id"]
        resp = client.post(
            f"/api/v1/dead-letters/{record_id}/resolve",
            json={"note": "手动修复编码"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "resolved"
        assert resp.json()["resolution_note"] == "手动修复编码"

    def test_discard_dead_letter(self, client: TestClient) -> None:
        create_resp = client.post("/api/v1/dead-letters", json={"source_system": "HIS"}, headers=_HEADERS)
        record_id = create_resp.json()["record_id"]
        resp = client.post(
            f"/api/v1/dead-letters/{record_id}/discard",
            json={"note": "测试数据，无需处理"},
            headers=_HEADERS,
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "discarded"


class TestReplay:
    def test_create_and_execute_replay(self, client: TestClient) -> None:
        # Create dead letters
        r1 = client.post("/api/v1/dead-letters", json={"source_system": "HIS"}, headers=_HEADERS)
        r2 = client.post("/api/v1/dead-letters", json={"source_system": "HIS"}, headers=_HEADERS)
        ids = [r1.json()["record_id"], r2.json()["record_id"]]

        # Create replay
        resp = client.post("/api/v1/replays", json={"record_ids": ids}, headers=_HEADERS)
        assert resp.status_code == 200
        job_id = resp.json()["job_id"]
        assert resp.json()["status"] == "pending"

        # Execute replay
        resp = client.post(f"/api/v1/replays/{job_id}/execute", headers=_HEADERS)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "completed"
        assert data["success_count"] == 2
        assert data["failure_count"] == 0

        # Verify dead letters are replayed
        for rid in ids:
            resp = client.get(f"/api/v1/dead-letters/{rid}", headers=_HEADERS)
            assert resp.json()["status"] == "replayed"

    def test_execute_nonexistent(self, client: TestClient) -> None:
        resp = client.post("/api/v1/replays/nonexistent/execute", headers=_HEADERS)
        assert resp.status_code == 404

    def test_list_replays(self, client: TestClient) -> None:
        r1 = client.post("/api/v1/dead-letters", json={"source_system": "HIS"}, headers=_HEADERS)
        client.post("/api/v1/replays", json={"record_ids": [r1.json()["record_id"]]}, headers=_HEADERS)
        resp = client.get("/api/v1/replays", headers=_HEADERS)
        assert resp.status_code == 200
        assert resp.json()["total_count"] >= 1

    def test_create_replay_empty_records(self, client: TestClient) -> None:
        resp = client.post("/api/v1/replays", json={"record_ids": []}, headers=_HEADERS)
        assert resp.status_code == 422
