"""ICU 床位池 API 测试。"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_bed(client: AsyncClient):
    """创建 ICU 床位成功。"""
    res = await client.post(
        "/api/v1/icu-beds",
        json={
            "bed_code": "MICU-01",
            "bed_name": "MICU 1号床",
            "icu_code": "MICU",
            "icu_name": "内科 ICU",
            "bed_type": "standard",
            "has_ventilator": True,
            "has_monitor": True,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["bed_code"] == "MICU-01"
    assert data["status"] == "available"
    assert data["status_label"] == "空闲可用"
    assert data["has_ventilator"] is True


@pytest.mark.asyncio
async def test_create_bed_empty_code_returns_422(client: AsyncClient):
    res = await client.post("/api/v1/icu-beds", json={"bed_code": ""})
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_list_beds_by_icu(client: AsyncClient):
    """按 ICU 单元查询床位列表。"""
    await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-02", "icu_code": "MICU"},
    )
    await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "SICU-01", "icu_code": "SICU"},
    )

    res = await client.get("/api/v1/icu-beds", params={"icu_code": "MICU"})
    assert res.status_code == 200
    assert res.json()["total_count"] == 2


@pytest.mark.asyncio
async def test_list_available_beds(client: AsyncClient):
    """查询可用床位。"""
    await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    res = await client.get("/api/v1/icu-beds/available", params={"icu_code": "MICU"})
    assert res.status_code == 200
    assert res.json()["total_count"] == 1


@pytest.mark.asyncio
async def test_assign_bed(client: AsyncClient):
    """分配床位给患者。"""
    create_res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    bed_id = create_res.json()["bed_id"]

    res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/assign",
        json={
            "patient_id": "p-001",
            "encounter_id": "e-001",
            "patient_name": "李建国",
            "expected_version": 1,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "occupied"
    assert data["status_label"] == "已占用"
    assert data["patient_name"] == "李建国"
    assert data["version"] == 2


@pytest.mark.asyncio
async def test_assign_bed_already_occupied_returns_409(client: AsyncClient):
    """已占用的床位再次分配返回 409。"""
    create_res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    bed_id = create_res.json()["bed_id"]

    await client.post(
        f"/api/v1/icu-beds/{bed_id}/assign",
        json={"patient_id": "p-001", "encounter_id": "e-001", "expected_version": 1},
    )

    res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/assign",
        json={"patient_id": "p-002", "encounter_id": "e-002", "expected_version": 2},
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_release_bed(client: AsyncClient):
    """释放床位。"""
    create_res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    bed_id = create_res.json()["bed_id"]

    # 先分配
    await client.post(
        f"/api/v1/icu-beds/{bed_id}/assign",
        json={"patient_id": "p-001", "encounter_id": "e-001", "expected_version": 1},
    )

    # 释放
    res = await client.post(f"/api/v1/icu-beds/{bed_id}/release", params={"expected_version": 2})
    assert res.status_code == 200
    assert res.json()["status"] == "cleaning"
    assert res.json()["patient_id"] == ""


@pytest.mark.asyncio
async def test_transition_bed(client: AsyncClient):
    """床位状态转换。"""
    create_res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    bed_id = create_res.json()["bed_id"]

    # AVAILABLE -> MAINTENANCE
    res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/transition",
        json={"target_status": "maintenance", "expected_version": 1},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "maintenance"


@pytest.mark.asyncio
async def test_invalid_bed_transition_returns_409(client: AsyncClient):
    """非法床位状态转换返回 409。"""
    create_res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    bed_id = create_res.json()["bed_id"]

    # AVAILABLE -> CLEANING 是非法的
    res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/transition",
        json={"target_status": "cleaning", "expected_version": 1},
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_get_bed(client: AsyncClient):
    """获取床位详情。"""
    create_res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    bed_id = create_res.json()["bed_id"]

    res = await client.get(f"/api/v1/icu-beds/{bed_id}")
    assert res.status_code == 200
    assert res.json()["bed_code"] == "MICU-01"


@pytest.mark.asyncio
async def test_get_nonexistent_bed_returns_404(client: AsyncClient):
    res = await client.get("/api/v1/icu-beds/nonexistent")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_pool_stats(client: AsyncClient):
    """ICU 床位池统计。"""
    await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-02", "icu_code": "MICU"},
    )

    res = await client.get("/api/v1/icu-beds/pools")
    assert res.status_code == 200
    pools = res.json()["pools"]
    assert len(pools) >= 1
    micu = next(p for p in pools if p["icu_code"] == "MICU")
    assert micu["total_beds"] == 2
    assert micu["available_beds"] == 2


@pytest.mark.asyncio
async def test_full_bed_lifecycle(client: AsyncClient):
    """完整床位生命周期: 创建 → 分配 → 释放 → 清洁完成。"""
    create_res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
    )
    bed_id = create_res.json()["bed_id"]
    version = 1

    # 分配
    res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/assign",
        json={"patient_id": "p-001", "encounter_id": "e-001", "expected_version": version},
    )
    assert res.json()["status"] == "occupied"
    version = res.json()["version"]

    # 释放
    res = await client.post(f"/api/v1/icu-beds/{bed_id}/release", params={"expected_version": version})
    assert res.json()["status"] == "cleaning"
    version = res.json()["version"]

    # 清洁完成 → 可用
    res = await client.post(
        f"/api/v1/icu-beds/{bed_id}/transition",
        json={"target_status": "available", "expected_version": version},
    )
    assert res.json()["status"] == "available"
