"""转运评估 API 测试。"""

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
async def test_create_assessment(client: AsyncClient):
    """创建转运评估成功。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    res = await client.post(
        "/api/v1/transfer-assessments",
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
            "transfer_type": "icu_to_icu",
            "source_location": "MICU-05",
            "destination_location": "SICU-01",
            "transfer_reason": "需要外科干预",
            "vital_signs_score": 7,
            "respiratory_score": 6,
            "circulatory_score": 7,
            "neurological_score": 8,
            "medication_score": 9,
            "equipment_score": 7,
            "required_equipment": ["转运呼吸机", "监护仪", "输液泵"],
            "required_personnel": ["ICU医生", "ICU护士"],
            "assessor_name": "张医生",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "draft"
    assert data["status_label"] == "草稿"
    assert data["total_score"] == 44
    assert data["risk_level"] == "moderate"
    assert data["risk_level_label"] == "中风险"
    assert data["is_transferable"] is True
    assert len(data["required_equipment"]) == 3


@pytest.mark.asyncio
async def test_create_assessment_critical_risk(client: AsyncClient):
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
    data = res.json()
    assert data["total_score"] == 25
    assert data["risk_level"] == "critical"
    assert data["is_transferable"] is False


@pytest.mark.asyncio
async def test_create_assessment_empty_patient_returns_422(client: AsyncClient):
    res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": "", "encounter_id": "enc-1"},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_transition_draft_to_submitted(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    assessment_id = create_res.json()["assessment_id"]

    res = await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "submitted", "expected_version": 1, "note": "提交审核"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "submitted"
    assert res.json()["version"] == 2


@pytest.mark.asyncio
async def test_full_assessment_lifecycle(client: AsyncClient):
    """完整评估生命周期: draft → submitted → reviewed → approved。"""
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    assessment_id = create_res.json()["assessment_id"]
    version = 1

    steps = [
        ("submitted", "提交审核"),
        ("reviewed", "已审核"),
        ("approved", "已批准"),
    ]

    for target, note in steps:
        extra = {}
        if target == "reviewed":
            extra = {"review_notes": "评估合理，同意转运"}
        res = await client.post(
            f"/api/v1/transfer-assessments/{assessment_id}/transition",
            json={"target_status": target, "expected_version": version, "note": note, **extra},
        )
        assert res.status_code == 200, f"Failed at {target}: {res.json()}"
        data = res.json()
        assert data["status"] == target
        version = data["version"]

    detail = await client.get(f"/api/v1/transfer-assessments/{assessment_id}")
    assert detail.json()["status"] == "approved"
    assert detail.json()["reviewed_at"] != ""


@pytest.mark.asyncio
async def test_invalid_transition_returns_409(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    assessment_id = create_res.json()["assessment_id"]

    # DRAFT -> APPROVED 是非法的
    res = await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "approved", "expected_version": 1},
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_version_conflict_returns_409(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    assessment_id = create_res.json()["assessment_id"]

    await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "submitted", "expected_version": 1},
    )

    res = await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "reviewed", "expected_version": 1},
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_reject_assessment(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    assessment_id = create_res.json()["assessment_id"]

    await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "submitted", "expected_version": 1},
    )

    res = await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "rejected", "expected_version": 2, "review_notes": "风险过高"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "rejected"
    assert res.json()["review_notes"] == "风险过高"


@pytest.mark.asyncio
async def test_cancel_assessment(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    assessment_id = create_res.json()["assessment_id"]

    res = await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "cancelled", "expected_version": 1},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_timeline_records_transitions(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    assessment_id = create_res.json()["assessment_id"]

    await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "submitted", "expected_version": 1},
    )

    res = await client.get(f"/api/v1/transfer-assessments/{assessment_id}/timeline")
    assert res.status_code == 200
    entries = res.json()["entries"]
    assert len(entries) >= 2
    assert entries[0]["status"] == "draft"
    assert entries[1]["status"] == "submitted"


@pytest.mark.asyncio
async def test_list_pending_review(client: AsyncClient):
    patient_id, encounter_id = await _create_patient_and_encounter(client)
    create_res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": patient_id, "encounter_id": encounter_id},
    )
    assessment_id = create_res.json()["assessment_id"]

    await client.post(
        f"/api/v1/transfer-assessments/{assessment_id}/transition",
        json={"target_status": "submitted", "expected_version": 1},
    )

    res = await client.get("/api/v1/transfer-assessments")
    assert res.status_code == 200
    assert res.json()["total_count"] >= 1


@pytest.mark.asyncio
async def test_assessment_stats(client: AsyncClient):
    res = await client.get("/api/v1/transfer-assessments/stats/summary")
    assert res.status_code == 200
    data = res.json()
    assert "total_count" in data
    assert "draft_count" in data


@pytest.mark.asyncio
async def test_get_nonexistent_returns_404(client: AsyncClient):
    res = await client.get("/api/v1/transfer-assessments/nonexistent")
    assert res.status_code == 404
