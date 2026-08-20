"""危急会诊 API 测试。"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


async def _create_patient_and_encounter(client: AsyncClient) -> tuple[str, str]:
    p = await client.post(
        "/api/v1/patients",
        json={"organization_id": "org-demo", "facility_id": "fac-demo"},
    )
    patient_id = p.json()["patient_id"]
    e = await client.post(
        f"/api/v1/patients/{patient_id}/encounters",
        json={"organization_id": "org-demo", "facility_id": "fac-demo"},
    )
    encounter_id = e.json()["encounter_id"]
    return patient_id, encounter_id


# ---------------------------------------------------------------------------
# 创建会诊请求
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_consultation(client: AsyncClient):
    """创建危急会诊请求成功。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    res = await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "王建国",
            "patient_age": 68,
            "patient_gender": "男",
            "bed_code": "ICU-05",
            "dept_code": "ICU",
            "dept_name": "重症监护室",
            "diagnosis": "脓毒症、感染性休克",
            "consultation_type": "critical",
            "severity": "emergency",
            "reason": "呼吸心跳骤停",
            "clinical_summary": "患者突发意识丧失",
            "requester_name": "张医生",
            "requester_dept": "急诊科",
            "target_dept": "ICU",
            "target_dept_name": "重症医学科",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "pending"
    assert data["status_label"] == "待响应"
    assert data["patient_name"] == "王建国"
    assert data["severity"] == "emergency"
    assert data["consultation_type"] == "critical"
    assert data["version"] == 1


@pytest.mark.asyncio
async def test_create_consultation_empty_patient_returns_422(client: AsyncClient):
    """空 patient_id 返回 422。"""
    res = await client.post(
        "/api/v1/consultations",
        json={"patient_id": "", "encounter_id": "enc-1"},
    )
    assert res.status_code == 422


# ---------------------------------------------------------------------------
# 查询活跃会诊
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_active_consultations(client: AsyncClient):
    """查询活跃会诊列表。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "severity": "emergency",
        },
    )
    res = await client.get("/api/v1/consultations")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] >= 1
    assert len(data["consultations"]) >= 1
    assert data["consultations"][0]["status"] == "pending"


@pytest.mark.asyncio
async def test_list_active_filter_by_severity(client: AsyncClient):
    """按紧急程度筛选。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "severity": "emergency",
        },
    )
    res = await client.get("/api/v1/consultations", params={"severity": "routine"})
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
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "severity": "emergency",
        },
    )
    consultation_id = create_res.json()["consultation_id"]

    res = await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={
            "target_status": "accepted",
            "expected_version": 1,
            "note": "ICU 主任已接受",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "accepted"
    assert data["status_label"] == "已接受"
    assert data["version"] == 2
    assert data["accepted_at"] != ""


@pytest.mark.asyncio
async def test_full_consultation_lifecycle(client: AsyncClient):
    """完整会诊生命周期: pending -> accepted -> in_progress -> completed。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "severity": "emergency",
        },
    )
    consultation_id = create_res.json()["consultation_id"]
    version = 1

    steps = [
        ("accepted", "已接受"),
        ("in_progress", "会诊中"),
        ("completed", "已完成"),
    ]

    for target, note in steps:
        extra = {}
        if target == "completed":
            extra = {"conclusion": "建议转入 ICU", "recommendations": "加强抗感染治疗"}
        res = await client.post(
            f"/api/v1/consultations/{consultation_id}/transition",
            json={
                "target_status": target,
                "expected_version": version,
                "note": note,
                **extra,
            },
        )
        assert res.status_code == 200, f"Failed at {target}: {res.json()}"
        data = res.json()
        assert data["status"] == target
        version = data["version"]

    # 验证最终状态
    detail = await client.get(f"/api/v1/consultations/{consultation_id}")
    assert detail.json()["status"] == "completed"
    assert detail.json()["completed_at"] != ""
    assert detail.json()["conclusion"] == "建议转入 ICU"


@pytest.mark.asyncio
async def test_invalid_transition_returns_409(client: AsyncClient):
    """非法状态转换返回 409。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    consultation_id = create_res.json()["consultation_id"]

    # PENDING -> COMPLETED 是非法的
    res = await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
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
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    consultation_id = create_res.json()["consultation_id"]

    # 先接受
    await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={
            "target_status": "accepted",
            "expected_version": 1,
        },
    )

    # 再用旧版本尝试
    res = await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={
            "target_status": "in_progress",
            "expected_version": 1,  # 已经是 v2 了
        },
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_reject_consultation(client: AsyncClient):
    """拒绝会诊。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    consultation_id = create_res.json()["consultation_id"]

    res = await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={
            "target_status": "rejected",
            "expected_version": 1,
            "rejection_reason": "患者已转院",
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "rejected"
    assert res.json()["rejection_reason"] == "患者已转院"


@pytest.mark.asyncio
async def test_cancel_consultation(client: AsyncClient):
    """取消会诊。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    consultation_id = create_res.json()["consultation_id"]

    res = await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={
            "target_status": "cancelled",
            "expected_version": 1,
            "cancellation_reason": "误触发，取消",
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    # 已取消的会诊不应出现在活跃列表中
    active = await client.get("/api/v1/consultations")
    ids = [c["consultation_id"] for c in active.json()["consultations"]]
    assert consultation_id not in ids


# ---------------------------------------------------------------------------
# 时间轴
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_timeline_records_transitions(client: AsyncClient):
    """时间轴记录所有状态转换。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
        },
    )
    consultation_id = create_res.json()["consultation_id"]

    await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={
            "target_status": "accepted",
            "expected_version": 1,
        },
    )

    res = await client.get(f"/api/v1/consultations/{consultation_id}/timeline")
    assert res.status_code == 200
    entries = res.json()["entries"]
    assert len(entries) >= 2  # create + accept
    assert entries[0]["status"] == "pending"
    assert entries[1]["status"] == "accepted"


# ---------------------------------------------------------------------------
# 统计
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_consultation_stats(client: AsyncClient):
    """会诊统计数据。"""
    res = await client.get("/api/v1/consultations/stats/summary")
    assert res.status_code == 200
    data = res.json()
    assert "active_count" in data
    assert "pending_count" in data
    assert "completed_count" in data


# ---------------------------------------------------------------------------
# 详情 404
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_nonexistent_returns_404(client: AsyncClient):
    """获取不存在的会诊返回 404。"""
    res = await client.get("/api/v1/consultations/nonexistent")
    assert res.status_code == 404
