"""M5 端到端工作流测试。

测试完整的业务流程，从创建到结束，验证各模块间的集成。
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


async def _create_patient_and_encounter(client: AsyncClient) -> tuple[str, str]:
    """创建测试患者和就诊。"""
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
# 完整抢救流程：RRT → 抢救记录 → ICU 转入 → 床位分配
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_full_rescue_to_icu_workflow(client: AsyncClient):
    """完整抢救到 ICU 入科流程。

    1. 创建 RRT 呼叫
    2. RRT 接受并到达
    3. 开始抢救记录
    4. 记录抢救过程（生命体征、用药、操作）
    5. ROSC
    6. 创建 ICU 转入申请
    7. 批准转入
    8. 分配床位
    9. 确认入科
    """
    patient_id, encounter_id = await _create_patient_and_encounter(client)

    # 1. 创建 RRT 呼叫
    rrt_res = await client.post(
        "/api/v1/rrt/calls",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "测试患者",
            "patient_age": 65,
            "bed_code": "ER-03",
            "dept_code": "ER",
            "severity": "critical",
            "trigger_type": "manual_call",
            "trigger_reason": "心跳骤停",
        },
    )
    assert rrt_res.status_code == 200
    rrt_call = rrt_res.json()
    rrt_id = rrt_call["call_id"]
    assert rrt_call["status"] == "pending"

    # 2. RRT 接受
    res = await client.post(
        f"/api/v1/rrt/calls/{rrt_id}/transition",
        json={"target_status": "accepted", "expected_version": 1, "team_leader_id": "dr-zhang"},
    )
    assert res.status_code == 200
    version = res.json()["version"]

    # RRT 出发
    res = await client.post(
        f"/api/v1/rrt/calls/{rrt_id}/transition",
        json={"target_status": "en_route", "expected_version": version},
    )
    assert res.status_code == 200
    version = res.json()["version"]

    # RRT 到达
    res = await client.post(
        f"/api/v1/rrt/calls/{rrt_id}/transition",
        json={"target_status": "on_scene", "expected_version": version},
    )
    assert res.status_code == 200
    version = res.json()["version"]

    # 3. 开始抢救记录
    rescue_res = await client.post(
        "/api/v1/rescue-records",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "测试患者",
            "rescue_type": "cardiac_arrest",
            "trigger_reason": "心跳骤停",
            "rrt_call_id": rrt_id,
            "team_leader_name": "张主任",
        },
    )
    assert rescue_res.status_code == 200
    rescue_id = rescue_res.json()["rescue_id"]
    assert rescue_res.json()["status"] == "in_progress"

    # 4. 记录抢救过程
    # 记录初始生命体征
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={"event_type": "vital_sign", "title": "初始评估", "heart_rate": 0, "spo2": 0},
    )

    # 记录按压
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={"event_type": "action", "title": "开始胸外按压", "is_acls_action": True},
    )

    # 记录用药
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={
            "event_type": "drug",
            "title": "肾上腺素",
            "drug_name": "肾上腺素",
            "drug_dose": "1mg",
            "drug_route": "IV",
            "is_acls_action": True,
        },
    )

    # 记录除颤
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={"event_type": "action", "title": "除颤 200J", "is_acls_action": True},
    )

    # 5. ROSC
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={"event_type": "vital_sign", "title": "ROSC 后评估", "heart_rate": 110, "spo2": 95},
    )

    # RRT 完成
    res = await client.post(
        f"/api/v1/rrt/calls/{rrt_id}/transition",
        json={"target_status": "intervention", "expected_version": version},
    )
    assert res.status_code == 200
    version = res.json()["version"]

    res = await client.post(
        f"/api/v1/rrt/calls/{rrt_id}/transition",
        json={"target_status": "completed", "expected_version": version},
    )
    assert res.status_code == 200

    # 结束抢救
    res = await client.post(
        f"/api/v1/rescue-records/{rescue_id}/end",
        json={"outcome": "rosc", "outcome_notes": "自主循环恢复", "expected_version": 1},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "rosc"

    # 6. 创建 ICU 转入申请
    transfer_res = await client.post(
        "/api/v1/icu-transfers",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "测试患者",
            "transfer_type": "emergency",
            "reason": "ROSC 后需 ICU 监护",
            "target_icu_code": "MICU",
            "target_icu_name": "内科 ICU",
        },
    )
    assert transfer_res.status_code == 200
    transfer_id = transfer_res.json()["transfer_id"]
    assert transfer_res.json()["status"] == "requested"

    # 7. 批准转入
    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "approved", "expected_version": 1},
    )
    assert res.status_code == 200
    transfer_version = res.json()["version"]

    # 准备中
    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "preparing", "expected_version": transfer_version},
    )
    assert res.status_code == 200
    transfer_version = res.json()["version"]

    # 8. 分配床位
    bed_res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU", "icu_name": "内科 ICU"},
    )
    assert bed_res.status_code == 200
    bed_id = bed_res.json()["bed_id"]

    assign_res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/assign",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "测试患者",
            "expected_version": 1,
        },
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["status"] == "occupied"

    # 转运中
    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "transferring", "expected_version": transfer_version},
    )
    assert res.status_code == 200
    transfer_version = res.json()["version"]

    # 到达
    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "arrived", "expected_version": transfer_version},
    )
    assert res.status_code == 200
    transfer_version = res.json()["version"]

    # 9. 确认入科
    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "admitted", "expected_version": transfer_version},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "admitted"

    # 验证最终状态
    rrt_detail = await client.get(f"/api/v1/rrt/calls/{rrt_id}")
    assert rrt_detail.json()["status"] == "completed"

    rescue_detail = await client.get(f"/api/v1/rescue-records/{rescue_id}")
    assert rescue_detail.json()["status"] == "rosc"

    transfer_detail = await client.get(f"/api/v1/icu-transfers/{transfer_id}")
    assert transfer_detail.json()["status"] == "admitted"

    bed_detail = await client.get(f"/api/v1/icu-beds/{bed_id}")
    assert bed_detail.json()["status"] == "occupied"
    assert bed_detail.json()["patient_name"] == "测试患者"

    # 验证时间轴记录完整
    rescue_timeline = await client.get(f"/api/v1/rescue-records/{rescue_id}/timeline")
    entries = rescue_timeline.json()["entries"]
    assert len(entries) >= 7  # start + 4 actions + rosc + end


# ---------------------------------------------------------------------------
# 转运评估流程
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_transfer_assessment_workflow(client: AsyncClient):
    """转运评估完整流程。

    1. 创建低风险评估
    2. 提交审核
    3. 批准
    """
    patient_id, encounter_id = await _create_patient_and_encounter(client)

    # 创建评估
    res = await client.post(
        "/api/v1/transfer-assessments",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "transfer_type": "icu_to_icu",
            "source_location": "MICU-05",
            "destination_location": "SICU-01",
            "transfer_reason": "需要外科干预",
            "vital_signs_score": 8,
            "respiratory_score": 7,
            "circulatory_score": 8,
            "neurological_score": 9,
            "medication_score": 8,
            "equipment_score": 7,
        },
    )
    assert res.status_code == 200
    assessment = res.json()
    assessment_id = assessment["assessment_id"]
    assert assessment["total_score"] == 47
    assert assessment["risk_level"] == "moderate"
    assert assessment["is_transferable"] is True

    # 提交审核
    res = await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "submitted", "expected_version": 1},
    )
    assert res.status_code == 200
    version = res.json()["version"]

    # 批准
    res = await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={
            "target_status": "approved",
            "expected_version": version,
            "review_notes": "评估合理，同意转运",
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "approved"
    assert res.json()["review_notes"] == "评估合理，同意转运"


@pytest.mark.asyncio
async def test_transfer_assessment_critical_not_transferable(client: AsyncClient):
    """极高风险评估不适合转运。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)

    res = await client.post(
        "/api/v1/transfer-assessments",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "vital_signs_score": 3,
            "respiratory_score": 4,
            "circulatory_score": 4,
            "neurological_score": 5,
            "medication_score": 5,
            "equipment_score": 4,
        },
    )
    assert res.status_code == 200
    assert res.json()["total_score"] == 25
    assert res.json()["risk_level"] == "critical"
    assert res.json()["is_transferable"] is False


# ---------------------------------------------------------------------------
# 会诊流程
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_consultation_workflow(client: AsyncClient):
    """会诊完整流程。

    1. 创建会诊
    2. 接受
    3. 开始会诊
    4. 完成（带结论）
    """
    patient_id, encounter_id = await _create_patient_and_encounter(client)

    # 创建会诊
    res = await client.post(
        "/api/v1/consultations",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "测试患者",
            "severity": "emergency",
            "reason": "脓毒症休克",
            "target_dept": "ICU",
            "target_dept_name": "重症医学科",
        },
    )
    assert res.status_code == 200
    consultation_id = res.json()["consultation_id"]
    assert res.json()["status"] == "pending"

    # 接受
    res = await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={"target_status": "accepted", "expected_version": 1},
    )
    assert res.status_code == 200
    version = res.json()["version"]

    # 开始会诊
    res = await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={"target_status": "in_progress", "expected_version": version},
    )
    assert res.status_code == 200
    version = res.json()["version"]

    # 完成
    res = await client.post(
        f"/api/v1/consultations/{consultation_id}/transition",
        json={
            "target_status": "completed",
            "expected_version": version,
            "conclusion": "建议转入 ICU",
            "recommendations": "加强抗感染治疗，液体复苏",
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "completed"
    assert res.json()["conclusion"] == "建议转入 ICU"


# ---------------------------------------------------------------------------
# 抢救车管理流程
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_emergency_cart_workflow(client: AsyncClient):
    """抢救车管理完整流程。

    1. 创建抢救车
    2. 添加物品
    3. 检查（齐全）
    4. 使用
    5. 补给
    6. 就绪
    """
    # 创建抢救车
    res = await client.post(
        "/api/v1/emergency-carts",
        json={"cart_code": "CART-E2E", "location": "ICU护士站旁", "dept_code": "ICU"},
    )
    assert res.status_code == 200
    cart_id = res.json()["cart_id"]
    assert res.json()["status"] == "ready"

    # 添加物品
    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "drug", "name": "肾上腺素", "quantity": 10, "required_quantity": 10, "unit": "支"},
    )
    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "equipment", "name": "除颤仪", "quantity": 1, "required_quantity": 1, "unit": "台"},
    )

    # 检查（齐全）
    check_res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/check",
        json={"checker_name": "李护士", "check_type": "daily"},
    )
    assert check_res.status_code == 200
    assert check_res.json()["is_complete"] is True

    # 使用
    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/transition",
        json={"target_status": "in_use", "expected_version": 1},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "in_use"
    version = res.json()["version"]

    # 补给
    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/transition",
        json={"target_status": "restocking", "expected_version": version},
    )
    assert res.status_code == 200
    version = res.json()["version"]

    # 就绪
    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/transition",
        json={"target_status": "ready", "expected_version": version},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "ready"

    # 验证检查历史
    checks = await client.get(f"/api/v1/emergency-carts/{cart_id}/checks")
    assert len(checks.json()["records"]) >= 1


# ---------------------------------------------------------------------------
# ICU 床位池管理流程
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_icu_bed_pool_lifecycle(client: AsyncClient):
    """ICU 床位池完整流程。

    1. 创建多个床位
    2. 查看池统计
    3. 分配床位
    4. 释放床位
    5. 清洁完成
    """
    # 创建床位
    for i in range(1, 4):
        res = await client.post(
            "/api/v1/icu-beds",
            json={"bed_code": f"MICU-E2E-{i}", "icu_code": "MICU-E2E", "icu_name": "E2E测试ICU"},
        )
        assert res.status_code == 200

    # 查看池统计
    pools = await client.get("/api/v1/icu-beds/pools")
    micu = next(p for p in pools.json()["pools"] if p["icu_code"] == "MICU-E2E")
    assert micu["total_beds"] == 3
    assert micu["available_beds"] == 3
    assert micu["occupancy_rate"] == 0.0

    # 分配第一个床位
    beds = await client.get("/api/v1/icu-beds", params={"icu_code": "MICU-E2E"})
    bed_id = beds.json()["beds"][0]["bed_id"]

    patient_id, encounter_id = await _create_patient_and_encounter(client)
    res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/assign",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "测试患者",
            "expected_version": 1,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "occupied"

    # 再次查看池统计
    pools = await client.get("/api/v1/icu-beds/pools")
    micu = next(p for p in pools.json()["pools"] if p["icu_code"] == "MICU-E2E")
    assert micu["available_beds"] == 2
    assert micu["occupied_beds"] == 1

    # 释放床位
    res = await client.post(f"/api/v1/icu-beds/{bed_id}/release", params={"expected_version": 2})
    assert res.status_code == 200
    assert res.json()["status"] == "cleaning"

    # 清洁完成
    res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/transition",
        json={"target_status": "available", "expected_version": 3},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "available"
