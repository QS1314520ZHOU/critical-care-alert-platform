"""Evidence & Research API 测试。"""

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
# Evidence Record
# ------------------------------------------------------------------


async def test_create_evidence_record(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/evidence/records",
        json={
            "title": "万古霉素 TDM 指南",
            "source_type": "guideline",
            "clinical_question": "何时进行 TDM 检测",
            "recommendation": "首次给药前检测谷浓度",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "万古霉素 TDM 指南"
    assert data["status"] == "draft"
    assert data["organization_id"] == "org-test"


async def test_create_evidence_empty_title(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/evidence/records",
        json={"title": "", "source_type": "guideline"},
        headers=HEADERS,
    )
    assert resp.status_code == 422


async def test_list_evidence_records(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/evidence/records",
        json={"title": "Record 1", "source_type": "guideline"},
        headers=HEADERS,
    )
    await client.post(
        "/api/v1/evidence/records",
        json={"title": "Record 2", "source_type": "literature"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/evidence/records", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 2


async def test_get_evidence_record(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/records",
        json={"title": "Test Record", "source_type": "guideline"},
        headers=HEADERS,
    )
    evidence_id = create_resp.json()["evidence_id"]
    resp = await client.get(f"/api/v1/evidence/records/{evidence_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["title"] == "Test Record"


async def test_update_evidence_record(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/records",
        json={"title": "Old Title", "source_type": "guideline"},
        headers=HEADERS,
    )
    evidence_id = create_resp.json()["evidence_id"]
    resp = await client.put(
        f"/api/v1/evidence/records/{evidence_id}",
        json={"title": "New Title"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["title"] == "New Title"


async def test_publish_evidence(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/records",
        json={"title": "To Publish", "source_type": "guideline"},
        headers=HEADERS,
    )
    evidence_id = create_resp.json()["evidence_id"]
    resp = await client.post(f"/api/v1/evidence/records/{evidence_id}/publish", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "published"


async def test_archive_evidence(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/records",
        json={"title": "To Archive", "source_type": "guideline"},
        headers=HEADERS,
    )
    evidence_id = create_resp.json()["evidence_id"]
    resp = await client.post(f"/api/v1/evidence/records/{evidence_id}/archive", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"


async def test_delete_evidence_record(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/records",
        json={"title": "To Delete", "source_type": "guideline"},
        headers=HEADERS,
    )
    evidence_id = create_resp.json()["evidence_id"]
    resp = await client.delete(f"/api/v1/evidence/records/{evidence_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


async def test_delete_evidence_not_found(client: AsyncClient) -> None:
    resp = await client.delete("/api/v1/evidence/records/nonexistent", headers=HEADERS)
    assert resp.status_code == 404


# ------------------------------------------------------------------
# Research Dataset
# ------------------------------------------------------------------


async def test_create_dataset(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/evidence/datasets",
        json={"name": "ICU 患者预后数据集", "description": "2024 年 ICU 数据"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "ICU 患者预后数据集"
    assert data["status"] == "preparing"


async def test_prepare_dataset(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/datasets",
        json={"name": "Test Dataset"},
        headers=HEADERS,
    )
    dataset_id = create_resp.json()["dataset_id"]
    resp = await client.put(
        f"/api/v1/evidence/datasets/{dataset_id}/prepare",
        json={"patient_count": 100},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "ready"
    assert resp.json()["patient_count"] == 100


async def test_list_datasets(client: AsyncClient) -> None:
    await client.post("/api/v1/evidence/datasets", json={"name": "DS1"}, headers=HEADERS)
    await client.post("/api/v1/evidence/datasets", json={"name": "DS2"}, headers=HEADERS)
    resp = await client.get("/api/v1/evidence/datasets", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 2


async def test_delete_dataset(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/datasets",
        json={"name": "To Delete"},
        headers=HEADERS,
    )
    dataset_id = create_resp.json()["dataset_id"]
    resp = await client.delete(f"/api/v1/evidence/datasets/{dataset_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


# ------------------------------------------------------------------
# Data Export Request
# ------------------------------------------------------------------


async def test_create_export(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/evidence/exports",
        json={"dataset_id": "ds-001", "format": "csv"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["format"] == "csv"
    assert data["status"] == "pending"


async def test_process_export(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/exports",
        json={"dataset_id": "ds-001", "format": "csv"},
        headers=HEADERS,
    )
    export_id = create_resp.json()["export_id"]
    resp = await client.put(f"/api/v1/evidence/exports/{export_id}/process", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "processing"


async def test_complete_export(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/exports",
        json={"dataset_id": "ds-001", "format": "json"},
        headers=HEADERS,
    )
    export_id = create_resp.json()["export_id"]
    await client.put(f"/api/v1/evidence/exports/{export_id}/process", headers=HEADERS)
    resp = await client.put(f"/api/v1/evidence/exports/{export_id}/complete", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"


async def test_fail_export(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/evidence/exports",
        json={"dataset_id": "ds-001", "format": "xlsx"},
        headers=HEADERS,
    )
    export_id = create_resp.json()["export_id"]
    resp = await client.put(f"/api/v1/evidence/exports/{export_id}/fail", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "failed"
