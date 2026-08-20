"""Prognosis & Follow-up API 测试。"""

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
# Prognosis Record
# ------------------------------------------------------------------


async def test_create_prognosis(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/prognosis/records",
        json={
            "patient_id": "p-001",
            "encounter_id": "enc-001",
            "predicted_outcome": "fair",
            "notes": "需长期随访",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["predicted_outcome"] == "fair"
    assert data["status"] == "draft"


async def test_finalize_prognosis(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001"},
        headers=HEADERS,
    )
    prognosis_id = create_resp.json()["prognosis_id"]
    resp = await client.put(f"/api/v1/prognosis/records/{prognosis_id}/finalize", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "finalized"


async def test_update_outcome(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001", "predicted_outcome": "unknown"},
        headers=HEADERS,
    )
    prognosis_id = create_resp.json()["prognosis_id"]
    resp = await client.put(
        f"/api/v1/prognosis/records/{prognosis_id}/outcome",
        json={"predicted_outcome": "good", "detail": "恢复良好"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["predicted_outcome"] == "good"


async def test_archive_prognosis(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001"},
        headers=HEADERS,
    )
    prognosis_id = create_resp.json()["prognosis_id"]
    resp = await client.put(f"/api/v1/prognosis/records/{prognosis_id}/archive", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"


async def test_list_prognoses(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/prognosis/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/prognosis/records?patient_id=p-001", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 1


async def test_delete_prognosis(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/records",
        json={"patient_id": "p-001", "encounter_id": "enc-001"},
        headers=HEADERS,
    )
    prognosis_id = create_resp.json()["prognosis_id"]
    resp = await client.delete(f"/api/v1/prognosis/records/{prognosis_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


# ------------------------------------------------------------------
# Follow-Up Plan
# ------------------------------------------------------------------


async def test_create_plan(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/prognosis/plans",
        json={
            "patient_id": "p-001",
            "plan_name": "术后随访",
            "description": "30 天随访计划",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["plan_name"] == "术后随访"
    assert data["status"] == "active"


async def test_pause_plan(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/plans",
        json={"patient_id": "p-001", "plan_name": "暂停测试"},
        headers=HEADERS,
    )
    plan_id = create_resp.json()["plan_id"]
    resp = await client.put(
        f"/api/v1/prognosis/plans/{plan_id}/action",
        json={"action": "pause"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "paused"


async def test_resume_plan(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/plans",
        json={"patient_id": "p-001", "plan_name": "恢复测试"},
        headers=HEADERS,
    )
    plan_id = create_resp.json()["plan_id"]
    await client.put(
        f"/api/v1/prognosis/plans/{plan_id}/action",
        json={"action": "pause"},
        headers=HEADERS,
    )
    resp = await client.put(
        f"/api/v1/prognosis/plans/{plan_id}/action",
        json={"action": "resume"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "active"


async def test_complete_plan(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/plans",
        json={"patient_id": "p-001", "plan_name": "完成测试"},
        headers=HEADERS,
    )
    plan_id = create_resp.json()["plan_id"]
    resp = await client.put(
        f"/api/v1/prognosis/plans/{plan_id}/action",
        json={"action": "complete"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"


async def test_cancel_plan(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/plans",
        json={"patient_id": "p-001", "plan_name": "取消测试"},
        headers=HEADERS,
    )
    plan_id = create_resp.json()["plan_id"]
    resp = await client.put(
        f"/api/v1/prognosis/plans/{plan_id}/action",
        json={"action": "cancel"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


async def test_list_plans(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/prognosis/plans",
        json={"patient_id": "p-001", "plan_name": "Plan A"},
        headers=HEADERS,
    )
    resp = await client.get("/api/v1/prognosis/plans?patient_id=p-001", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 1


async def test_delete_plan(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/plans",
        json={"patient_id": "p-001", "plan_name": "To Delete"},
        headers=HEADERS,
    )
    plan_id = create_resp.json()["plan_id"]
    resp = await client.delete(f"/api/v1/prognosis/plans/{plan_id}", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["deleted"] is True


# ------------------------------------------------------------------
# Follow-Up Task
# ------------------------------------------------------------------


async def test_create_task(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/v1/prognosis/tasks",
        json={
            "patient_id": "p-001",
            "plan_id": "plan-001",
            "task_type": "phone_call",
            "task_name": "电话随访",
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["task_type"] == "phone_call"
    assert data["status"] == "pending"


async def test_complete_task(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/tasks",
        json={
            "patient_id": "p-001",
            "plan_id": "plan-001",
            "task_type": "clinic_visit",
            "task_name": "门诊复查",
        },
        headers=HEADERS,
    )
    task_id = create_resp.json()["task_id"]
    resp = await client.put(
        f"/api/v1/prognosis/tasks/{task_id}/complete",
        json={"outcome_notes": "恢复良好"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"
    assert resp.json()["outcome_notes"] == "恢复良好"


async def test_miss_task(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/tasks",
        json={"patient_id": "p-001", "plan_id": "plan-001", "task_type": "lab_test"},
        headers=HEADERS,
    )
    task_id = create_resp.json()["task_id"]
    resp = await client.put(f"/api/v1/prognosis/tasks/{task_id}/miss", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "missed"


async def test_cancel_task(client: AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/prognosis/tasks",
        json={"patient_id": "p-001", "plan_id": "plan-001", "task_type": "imaging"},
        headers=HEADERS,
    )
    task_id = create_resp.json()["task_id"]
    resp = await client.put(f"/api/v1/prognosis/tasks/{task_id}/cancel", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


async def test_list_tasks_by_plan(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/prognosis/tasks",
        json={"patient_id": "p-001", "plan_id": "plan-002", "task_type": "phone_call"},
        headers=HEADERS,
    )
    resp = await client.get(
        "/api/v1/prognosis/tasks/by-plan?plan_id=plan-002",
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 1


async def test_list_tasks_by_patient(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/prognosis/tasks",
        json={"patient_id": "p-002", "plan_id": "plan-001", "task_type": "questionnaire"},
        headers=HEADERS,
    )
    resp = await client.get(
        "/api/v1/prognosis/tasks/by-patient?patient_id=p-002",
        headers=HEADERS,
    )
    assert resp.status_code == 200
    assert resp.json()["total_count"] == 1


async def test_get_task_not_found(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/prognosis/tasks/nonexistent", headers=HEADERS)
    assert resp.status_code == 404
