"""抢救车管理 API 测试。"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_cart(client: AsyncClient):
    """创建抢救车成功。"""
    res = await client.post(
        "/api/v1/emergency-carts",
        json={
            "cart_code": "CART-01",
            "cart_name": "ICU抢救车",
            "location": "ICU护士站旁",
            "dept_code": "ICU",
            "dept_name": "重症监护室",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["cart_code"] == "CART-01"
    assert data["status"] == "ready"
    assert data["status_label"] == "就绪"


@pytest.mark.asyncio
async def test_create_cart_empty_code_returns_422(client: AsyncClient):
    res = await client.post("/api/v1/emergency-carts", json={"cart_code": ""})
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_list_carts(client: AsyncClient):
    await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-02"})
    res = await client.get("/api/v1/emergency-carts")
    assert res.status_code == 200
    assert res.json()["total_count"] >= 2


@pytest.mark.asyncio
async def test_get_cart(client: AsyncClient):
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]
    res = await client.get(f"/api/v1/emergency-carts/{cart_id}")
    assert res.status_code == 200
    assert res.json()["cart_code"] == "CART-01"


@pytest.mark.asyncio
async def test_get_nonexistent_cart_returns_404(client: AsyncClient):
    res = await client.get("/api/v1/emergency-carts/nonexistent")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_add_item(client: AsyncClient):
    """添加物品到抢救车。"""
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]

    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={
            "item_type": "drug",
            "name": "肾上腺素",
            "specification": "1mg/支",
            "quantity": 10,
            "required_quantity": 10,
            "unit": "支",
            "batch_number": "B2025001",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["name"] == "肾上腺素"
    assert data["quantity"] == 10
    assert data["status"] == "available"


@pytest.mark.asyncio
async def test_add_item_empty_name_returns_422(client: AsyncClient):
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]

    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "drug", "name": ""},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_list_items(client: AsyncClient):
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]

    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "drug", "name": "肾上腺素", "quantity": 10, "required_quantity": 10},
    )
    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "equipment", "name": "除颤仪", "quantity": 1, "required_quantity": 1},
    )

    res = await client.get(f"/api/v1/emergency-carts/{cart_id}/items")
    assert res.status_code == 200
    assert res.json()["total_count"] == 2


@pytest.mark.asyncio
async def test_check_cart(client: AsyncClient):
    """检查抢救车。"""
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]

    # 添加物品（数量不足）
    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "drug", "name": "肾上腺素", "quantity": 5, "required_quantity": 10},
    )

    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/check",
        json={"checker_name": "李护士", "check_type": "daily"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["is_complete"] is False
    assert len(data["missing_items"]) == 1
    assert "肾上腺素" in data["missing_items"][0]


@pytest.mark.asyncio
async def test_check_cart_complete(client: AsyncClient):
    """检查抢救车 - 齐全。"""
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]

    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "drug", "name": "肾上腺素", "quantity": 10, "required_quantity": 10},
    )

    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/check",
        json={"checker_name": "李护士"},
    )
    assert res.status_code == 200
    assert res.json()["is_complete"] is True


@pytest.mark.asyncio
async def test_get_check_history(client: AsyncClient):
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]

    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/check",
        json={"checker_name": "李护士", "check_type": "daily"},
    )
    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/check",
        json={"checker_name": "王护士", "check_type": "weekly"},
    )

    res = await client.get(f"/api/v1/emergency-carts/{cart_id}/checks")
    assert res.status_code == 200
    assert len(res.json()["records"]) == 2


@pytest.mark.asyncio
async def test_transition_cart(client: AsyncClient):
    """抢救车状态转换。"""
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]

    # READY -> IN_USE
    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/transition",
        json={"target_status": "in_use", "expected_version": 1},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "in_use"
    assert res.json()["status_label"] == "使用中"


@pytest.mark.asyncio
async def test_invalid_transition_returns_409(client: AsyncClient):
    create_res = await client.post("/api/v1/emergency-carts", json={"cart_code": "CART-01"})
    cart_id = create_res.json()["cart_id"]

    # READY -> RESTOCKING 是非法的
    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/transition",
        json={"target_status": "restocking", "expected_version": 1},
    )
    assert res.status_code == 409


@pytest.mark.asyncio
async def test_full_cart_lifecycle(client: AsyncClient):
    """完整抢救车生命周期。"""
    # 创建
    create_res = await client.post(
        "/api/v1/emergency-carts",
        json={"cart_code": "CART-01", "location": "ICU护士站旁"},
    )
    cart_id = create_res.json()["cart_id"]

    # 添加物品
    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "drug", "name": "肾上腺素", "quantity": 10, "required_quantity": 10},
    )
    await client.post(
        f"/api/v1/emergency-carts/{cart_id}/items",
        json={"item_type": "equipment", "name": "除颤仪", "quantity": 1, "required_quantity": 1},
    )

    # 检查
    check_res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/check",
        json={"checker_name": "李护士"},
    )
    assert check_res.json()["is_complete"] is True

    # 使用
    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/transition",
        json={"target_status": "in_use", "expected_version": 1},
    )
    assert res.json()["status"] == "in_use"
    version = res.json()["version"]

    # 补给
    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/transition",
        json={"target_status": "restocking", "expected_version": version},
    )
    assert res.json()["status"] == "restocking"
    version = res.json()["version"]

    # 就绪
    res = await client.post(
        f"/api/v1/emergency-carts/{cart_id}/transition",
        json={"target_status": "ready", "expected_version": version},
    )
    assert res.json()["status"] == "ready"
