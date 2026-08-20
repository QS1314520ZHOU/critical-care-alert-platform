"""抢救记录 API 测试。"""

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


@pytest.mark.asyncio
async def test_start_rescue(client: AsyncClient):
    """开始抢救成功。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    res = await client.post(
        "/api/v1/rescue-records",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "王建国",
            "patient_age": 68,
            "patient_gender": "男",
            "bed_code": "ICU-05",
            "dept_code": "ICU",
            "dept_name": "重症监护室",
            "diagnosis": "脓毒症",
            "rescue_type": "cardiac_arrest",
            "trigger_reason": "心跳骤停",
            "team_leader_name": "张主任",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "in_progress"
    assert data["status_label"] == "抢救中"
    assert data["patient_name"] == "王建国"
    assert data["rescue_type"] == "cardiac_arrest"


@pytest.mark.asyncio
async def test_start_rescue_empty_patient_returns_422(client: AsyncClient):
    res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": "", "encounter_id": "enc-1"},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_list_active_rescues(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    res = await client.get("/api/v1/rescue-records/active")
    assert res.status_code == 200
    assert res.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_get_rescue_record(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    res = await client.get(f"/api/v1/rescue-records/{rescue_id}")
    assert res.status_code == 200
    assert res.json()["rescue_id"] == rescue_id


@pytest.mark.asyncio
async def test_get_nonexistent_returns_404(client: AsyncClient):
    res = await client.get("/api/v1/rescue-records/nonexistent")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_add_timeline_entry(client: AsyncClient):
    """添加时间轴节点。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    # 添加生命体征记录
    res = await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={
            "event_type": "vital_sign",
            "title": "生命体征记录",
            "heart_rate": 128,
            "blood_pressure_systolic": 86,
            "blood_pressure_diastolic": 54,
            "spo2": 88,
            "respiratory_rate": 28,
            "temperature": 38.6,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["event_type"] == "vital_sign"
    assert data["heart_rate"] == 128
    assert data["spo2"] == 88


@pytest.mark.asyncio
async def test_add_drug_entry(client: AsyncClient):
    """添加用药记录。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    res = await client.post(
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
    assert res.status_code == 200
    assert res.json()["drug_name"] == "肾上腺素"
    assert res.json()["is_acls_action"] is True


@pytest.mark.asyncio
async def test_add_team_member(client: AsyncClient):
    """添加团队成员。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    res = await client.post(
        f"/api/v1/rescue-records/{rescue_id}/team",
        json={
            "actor_id": "nurse-001",
            "actor_name": "李护士",
            "role": "ICU护士",
        },
    )
    assert res.status_code == 200
    assert res.json()["actor_name"] == "李护士"
    assert res.json()["role"] == "ICU护士"


@pytest.mark.asyncio
async def test_get_timeline(client: AsyncClient):
    """获取时间轴。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    # 添加几个节点
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={"event_type": "action", "title": "开始胸外按压"},
    )
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={"event_type": "drug", "title": "肾上腺素 1mg IV"},
    )

    res = await client.get(f"/api/v1/rescue-records/{rescue_id}/timeline")
    assert res.status_code == 200
    entries = res.json()["entries"]
    assert len(entries) >= 3  # start + 2 added


@pytest.mark.asyncio
async def test_get_team(client: AsyncClient):
    """获取团队成员。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/team",
        json={"actor_id": "nurse-001", "actor_name": "李护士", "role": "ICU护士"},
    )
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/team",
        json={"actor_id": "dr-001", "actor_name": "王医生", "role": "麻醉科"},
    )

    res = await client.get(f"/api/v1/rescue-records/{rescue_id}/team")
    assert res.status_code == 200
    assert len(res.json()["members"]) == 2


@pytest.mark.asyncio
async def test_end_rescue_rosc(client: AsyncClient):
    """结束抢救 - 自主循环恢复。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    res = await client.post(
        f"/api/v1/rescue-records/{rescue_id}/end",
        json={
            "outcome": "rosc",
            "outcome_notes": "自主循环恢复，转入 ICU",
            "expected_version": 1,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "rosc"
    assert res.json()["status_label"] == "自主循环恢复"
    assert res.json()["duration_seconds"] >= 0


@pytest.mark.asyncio
async def test_end_rescue_terminated(client: AsyncClient):
    """结束抢救 - 终止抢救。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    res = await client.post(
        f"/api/v1/rescue-records/{rescue_id}/end",
        json={
            "outcome": "terminated",
            "outcome_notes": "抢救 30 分钟无自主循环恢复",
            "expected_version": 1,
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "terminated"


@pytest.mark.asyncio
async def test_version_conflict_returns_422(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    rescue_id = create_res.json()["rescue_id"]

    res = await client.post(
        f"/api/v1/rescue-records/{rescue_id}/end",
        json={"outcome": "rosc", "expected_version": 99},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_full_rescue_lifecycle(client: AsyncClient):
    """完整抢救生命周期。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)

    # 开始抢救
    create_res = await client.post(
        "/api/v1/rescue-records",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "trigger_reason": "心跳骤停",
            "team_leader_name": "张主任",
        },
    )
    rescue_id = create_res.json()["rescue_id"]

    # 添加团队成员
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/team",
        json={"actor_id": "nurse-001", "actor_name": "李护士", "role": "ICU护士"},
    )

    # 记录生命体征
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={
            "event_type": "vital_sign",
            "title": "初始生命体征",
            "heart_rate": 0,
            "spo2": 0,
        },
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

    # ROSC
    await client.post(
        f"/api/v1/rescue-records/{rescue_id}/timeline",
        json={
            "event_type": "vital_sign",
            "title": "ROSC 后生命体征",
            "heart_rate": 110,
            "blood_pressure_systolic": 90,
            "blood_pressure_diastolic": 60,
            "spo2": 95,
        },
    )

    # 结束抢救
    end_res = await client.post(
        f"/api/v1/rescue-records/{rescue_id}/end",
        json={
            "outcome": "rosc",
            "outcome_notes": "自主循环恢复，转入 ICU 继续治疗",
            "expected_version": 1,
        },
    )
    assert end_res.status_code == 200
    assert end_res.json()["status"] == "rosc"
    assert end_res.json()["duration_seconds"] >= 0

    # 验证时间轴
    timeline = await client.get(f"/api/v1/rescue-records/{rescue_id}/timeline")
    entries = timeline.json()["entries"]
    assert len(entries) >= 7  # start + team + 4 actions + end

    # 验证团队
    team = await client.get(f"/api/v1/rescue-records/{rescue_id}/team")
    assert len(team.json()["members"]) >= 1
