"""ICU 转入协同 API 测试。"""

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
async def test_create_icu_transfer(client: AsyncClient):
    """创建 ICU 转入请求成功。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    res = await client.post(
        "/api/v1/icu-transfers",
        json={
            "patient_id": patient_id,
            "encounter_id": encounter_id,
            "patient_name": "李建国",
            "patient_age": 68,
            "patient_gender": "男",
            "bed_code": "ER-03",
            "dept_code": "ER",
            "dept_name": "急诊科",
            "diagnosis": "感染性休克",
            "transfer_type": "emergency",
            "reason": "血流动力学不稳定",
            "priority": "critical",
            "target_icu_code": "MICU",
            "target_icu_name": "内科 ICU",
            "requester_name": "张医生",
            "requester_dept": "急诊科",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "requested"
    assert data["status_label"] == "已申请"
    assert data["patient_name"] == "李建国"
    assert data["transfer_type"] == "emergency"
    assert data["priority"] == "critical"


@pytest.mark.asyncio
async def test_create_icu_transfer_empty_patient_returns_422(client: AsyncClient):
    res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": "", "encounter_id": "enc-1"},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_list_active_icu_transfers(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": patient_id, "encounter_id": encounter_id, "priority": "high"},
    )
    res = await client.get("/api/v1/icu-transfers")
    assert res.status_code == 200
    assert res.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_transition_requested_to_approved(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    transfer_id = create_res.json()["transfer_id"]

    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "approved", "expected_version": 1, "note": "ICU 主任批准"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "approved"
    assert res.json()["version"] == 2


@pytest.mark.asyncio
async def test_full_icu_transfer_lifecycle(client: AsyncClient):
    """完整 ICU 转入生命周期。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    transfer_id = create_res.json()["transfer_id"]
    version = 1

    steps = [
        ("approved", "已批准"),
        ("preparing", "准备中"),
        ("transferring", "转运中"),
        ("arrived", "已到达"),
        ("admitted", "已入科"),
    ]

    for target, note in steps:
        extra = {}
        if target == "transferring":
            extra = {"transfer_team": "ICU 转运小组"}
        res = await client.post(
            f"/api/v1/icu-transfers/{transfer_id}/transition",
            json={"target_status": target, "expected_version": version, "note": note, **extra},
        )
        assert res.status_code == 200, f"Failed at {target}: {res.json()}"
        data = res.json()
        assert data["status"] == target
        version = data["version"]

    detail = await client.get(f"/api/v1/icu-transfers/{transfer_id}")
    assert detail.json()["status"] == "admitted"
    assert detail.json()["admitted_at"] != ""


@pytest.mark.asyncio
async def test_invalid_transition_returns_409(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    transfer_id = create_res.json()["transfer_id"]

    # REQUESTED -> ADMITTED 是非法的
    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "admitted", "expected_version": 1},
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_version_conflict_returns_409(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    transfer_id = create_res.json()["transfer_id"]

    await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "approved", "expected_version": 1},
    )

    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "preparing", "expected_version": 1},  # 已经是 v2
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_reject_icu_transfer(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    transfer_id = create_res.json()["transfer_id"]

    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "rejected", "expected_version": 1, "rejection_reason": "床位已满"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "rejected"
    assert res.json()["rejection_reason"] == "床位已满"


@pytest.mark.asyncio
async def test_cancel_icu_transfer(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    transfer_id = create_res.json()["transfer_id"]

    res = await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "cancelled", "expected_version": 1, "cancellation_reason": "患者病情好转"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"

    active = await client.get("/api/v1/icu-transfers")
    ids = [t["transfer_id"] for t in active.json()["transfers"]]
    assert transfer_id not in ids


@pytest.mark.asyncio
async def test_timeline_records_transitions(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    transfer_id = create_res.json()["transfer_id"]

    await client.post(
        f"/api/v1/icu-transfers/{transfer_id}/transition",
        json={"target_status": "approved", "expected_version": 1},
    )

    res = await client.get(f"/api/v1/icu-transfers/{transfer_id}/timeline")
    assert res.status_code == 200
    entries = res.json()["entries"]
    assert len(entries) >= 2
    assert entries[0]["status"] == "requested"
    assert entries[1]["status"] == "approved"


@pytest.mark.asyncio
async def test_icu_transfer_stats(client: AsyncClient):
    res = await client.get("/api/v1/icu-transfers/stats/summary")
    assert res.status_code == 200
    data = res.json()
    assert "active_count" in data
    assert "requested_count" in data


@pytest.mark.asyncio
async def test_get_nonexistent_returns_404(client: AsyncClient):
    res = await client.get("/api/v1/icu-transfers/nonexistent")
    assert res.status_code == 404
