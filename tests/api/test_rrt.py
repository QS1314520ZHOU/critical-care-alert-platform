"""RRT/MET 快速反应团队 API 测试。"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


async def _create_patient_and_encounter(client: AsyncClient) -> tuple[str, str]:
    p = await client.post("/api/v1/patients", json={"organization_id": "org-demo", "facility_id": "fac-demo"})
    patient_id = p.json()["patient_id"]
    e = await client.post(
        f"/api/v1/patients/{patient_id}/encounters", json={"organization_id": "org-demo", "facility_id": "fac-demo"}
    )
    encounter_id = e.json()["encounter_id"]
    return patient_id, encounter_id


# ---------------------------------------------------------------------------
# 创建 RRT 呼叫
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_rrt_call(client: AsyncClient):
    """创建 RRT 呼叫成功。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "李建国",
            "patient_age": 68,
            "patient_gender": "男",
            "bed_code": "ICU-05",
            "dept_code": "ICU",
            "dept_name": "重症监护室",
            "trigger_type": "manual_call",
            "trigger_reason": "呼吸心跳骤停",
            "severity": "critical",
            "event_type": "呼吸心跳骤停",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "pending"
    assert data["status_label"] == "待接受"
    assert data["patient_name"] == "李建国"
    assert data["bed_code"] == "ICU-05"
    assert data["severity"] == "critical"
    assert data["version"] == 1


@pytest.mark.asyncio
async def test_create_rrt_empty_patient_returns_422(client: AsyncClient):
    """空 patient_id 返回 422。"""
    res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": "",
            "encounter_id": "enc-1",
        },
    )
    assert res.status_code == 422


# ---------------------------------------------------------------------------
# 查询活跃 RRT 呼叫
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_active_rrt_calls(client: AsyncClient):
    """查询活跃 RRT 呼叫列表。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "severity": "high",
        },
    )
    res = await client.get("/api/v1/rrt/calls")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] >= 1
    assert len(data["calls"]) >= 1
    assert data["calls"][0]["status"] == "pending"


@pytest.mark.asyncio
async def test_list_active_filter_by_severity(client: AsyncClient):
    """按严重度筛选。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "severity": "high",
        },
    )
    res = await client.get("/api/v1/rrt/calls", params={"severity": "critical"})
    assert res.status_code == 200
    assert res.json()["total_count"] == 0


# ---------------------------------------------------------------------------
# 状态转换
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_transition_pending_to_accepted(client: AsyncClient):
    """PENDING -> ACCEPTED。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "severity": "critical",
            "event_type": "呼吸心跳骤停",
        },
    )
    call_id = create_res.json()["call_id"]

    res = await client.post(
        f"/api/v1/rrt/calls/{call_id}/transition",
        json={
            "target_status": "accepted",
            "expected_version": 1,
            "note": "张主任已接受",
            "team_leader_id": "dr-zhang",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "accepted"
    assert data["status_label"] == "已接受"
    assert data["version"] == 2
    assert data["team_leader_id"] == "dr-zhang"
    assert data["accepted_at"] != ""


@pytest.mark.asyncio
async def test_full_rrt_lifecycle(client: AsyncClient):
    """完整 RRT 生命周期: pending -> accepted -> en_route -> on_scene -> intervention -> completed。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "severity": "critical",
            "event_type": "急性心衰",
        },
    )
    call_id = create_res.json()["call_id"]
    version = 1

    steps = [
        ("accepted", "张主任已接受"),
        ("en_route", "团队出发"),
        ("on_scene", "到达床旁"),
        ("intervention", "开始抢救"),
        ("completed", "抢救完成"),
    ]

    for target, note in steps:
        res = await client.post(
            f"/api/v1/rrt/calls/{call_id}/transition",
            json={
                "target_status": target,
                "expected_version": version,
                "note": note,
            },
        )
        assert res.status_code == 200, f"Failed at {target}: {res.json()}"
        data = res.json()
        assert data["status"] == target
        version = data["version"]

    # 验证最终状态
    detail = await client.get(f"/api/v1/rrt/calls/{call_id}")
    assert detail.json()["status"] == "completed"
    assert detail.json()["completed_at"] != ""


@pytest.mark.asyncio
async def test_invalid_transition_returns_409(client: AsyncClient):
    """非法状态转换返回 409。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    call_id = create_res.json()["call_id"]

    # PENDING -> COMPLETED 是非法的
    res = await client.post(
        f"/api/v1/rrt/calls/{call_id}/transition",
        json={
            "target_status": "completed",
            "expected_version": 1,
        },
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_version_conflict_returns_409(client: AsyncClient):
    """版本冲突返回 409。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    call_id = create_res.json()["call_id"]

    # 先接受
    await client.post(
        f"/api/v1/rrt/calls/{call_id}/transition",
        json={
            "target_status": "accepted",
            "expected_version": 1,
        },
    )

    # 再用旧版本尝试
    res = await client.post(
        f"/api/v1/rrt/calls/{call_id}/transition",
        json={
            "target_status": "en_route",
            "expected_version": 1,  # 已经是 v2 了
        },
    )
    assert res.status_code == 409


# ---------------------------------------------------------------------------
# 时间轴
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_timeline_records_transitions(client: AsyncClient):
    """时间轴记录所有状态转换。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    call_id = create_res.json()["call_id"]

    await client.post(
        f"/api/v1/rrt/calls/{call_id}/transition",
        json={
            "target_status": "accepted",
            "expected_version": 1,
        },
    )

    res = await client.get(f"/api/v1/rrt/calls/{call_id}/timeline")
    assert res.status_code == 200
    entries = res.json()["entries"]
    assert len(entries) >= 2  # create + accept
    assert entries[0]["status"] == "pending"
    assert entries[1]["status"] == "accepted"


# ---------------------------------------------------------------------------
# 统计
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_rrt_stats(client: AsyncClient):
    """RRT 统计数据。"""
    res = await client.get("/api/v1/rrt/stats")
    assert res.status_code == 200
    data = res.json()
    assert "active_count" in data
    assert "avg_response_time_seconds" in data
    assert "success_rate" in data


# ---------------------------------------------------------------------------
# 取消
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cancel_rrt_call(client: AsyncClient):
    """取消 RRT 呼叫。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    call_id = create_res.json()["call_id"]

    res = await client.post(
        f"/api/v1/rrt/calls/{call_id}/transition",
        json={
            "target_status": "cancelled",
            "expected_version": 1,
            "note": "误触发，取消",
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    # 已取消的呼叫不应出现在活跃列表中
    active = await client.get("/api/v1/rrt/calls")
    call_ids = [c["call_id"] for c in active.json()["calls"]]
    assert call_id not in call_ids
