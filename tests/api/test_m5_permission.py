"""M5 模块权限与租户隔离测试。

验证：
1. 跨租户无法访问其他组织的 M5 资源
2. 未认证请求返回 401
3. 各模块的 tenant scope 正确应用
"""

from __future__ import annotations

import os

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app


@pytest.fixture
def app() -> object:
    os.environ["CCALERT_DEMO_MODE"] = "true"
    return create_app()


@pytest.fixture
async def client(app: object) -> AsyncClient:
    transport = ASGITransport(app=app)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


def _demo_headers(actor: str = "user-001", org: str = "org-demo") -> dict[str, str]:
    return {
        "X-Demo-Actor-Id": actor,
        "X-Demo-Org-Id": org,
        "X-Demo-Facility-Id": "fac-demo",
    }


# ---------------------------------------------------------------------------
# 跨租户隔离测试
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_consultation_tenant_isolation(client: AsyncClient):
    """org-A 创建的会诊，org-B 无法访问。"""
    # org-A 创建
    res = await client.post(
        "/api/v1/consultations",
        json={"patient_id": "p-001", "encounter_id": "e-001"},
        headers=_demo_headers(org="org-A"),
    )
    assert res.status_code == 200
    consultation_id = res.json()["consultation_id"]

    # org-B 无法访问
    res = await client.get(
        f"/api/v1/consultations/{consultation_id}",
        headers=_demo_headers(org="org-B"),
    )
    assert res.status_code == 404

    # org-A 可以访问
    res = await client.get(
        f"/api/v1/consultations/{consultation_id}",
        headers=_demo_headers(org="org-A"),
    )
    assert res.status_code == 200


@pytest.mark.asyncio
async def test_icu_transfer_tenant_isolation(client: AsyncClient):
    """org-A 创建的 ICU 转入，org-B 无法访问。"""
    res = await client.post(
        "/api/v1/icu-transfers",
        json={"patient_id": "p-001", "encounter_id": "e-001"},
        headers=_demo_headers(org="org-A"),
    )
    assert res.status_code == 200
    transfer_id = res.json()["transfer_id"]

    res = await client.get(
        f"/api/v1/icu-transfers/{transfer_id}",
        headers=_demo_headers(org="org-B"),
    )
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_icu_bed_tenant_isolation(client: AsyncClient):
    """org-A 创建的床位，org-B 无法访问。"""
    res = await client.post(
        "/api/v1/icu-beds",
        json={"bed_code": "MICU-01", "icu_code": "MICU"},
        headers=_demo_headers(org="org-A"),
    )
    assert res.status_code == 200
    bed_id = res.json()["bed_id"]

    res = await client.get(
        f"/api/v1/icu-beds/{bed_id}",
        headers=_demo_headers(org="org-B"),
    )
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_transfer_assessment_tenant_isolation(client: AsyncClient):
    """org-A 创建的转运评估，org-B 无法访问。"""
    res = await client.post(
        "/api/v1/transfer-assessments",
        json={"patient_id": "p-001", "encounter_id": "e-001"},
        headers=_demo_headers(org="org-A"),
    )
    assert res.status_code == 200
    assessment_id = res.json()["assessment_id"]

    res = await client.get(
        f"/api/v1/transfer-assessments/{assessment_id}",
        headers=_demo_headers(org="org-B"),
    )
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_rescue_record_tenant_isolation(client: AsyncClient):
    """org-A 创建的抢救记录，org-B 无法访问。"""
    res = await client.post(
        "/api/v1/rescue-records",
        json={"patient_id": "p-001", "encounter_id": "e-001"},
        headers=_demo_headers(org="org-A"),
    )
    assert res.status_code == 200
    rescue_id = res.json()["rescue_id"]

    res = await client.get(
        f"/api/v1/rescue-records/{rescue_id}",
        headers=_demo_headers(org="org-B"),
    )
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_emergency_cart_tenant_isolation(client: AsyncClient):
    """org-A 创建的抢救车，org-B 无法访问。"""
    res = await client.post(
        "/api/v1/emergency-carts",
        json={"cart_code": "CART-01"},
        headers=_demo_headers(org="org-A"),
    )
    assert res.status_code == 200
    cart_id = res.json()["cart_id"]

    res = await client.get(
        f"/api/v1/emergency-carts/{cart_id}",
        headers=_demo_headers(org="org-B"),
    )
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# 列表租户隔离
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_consultation_list_tenant_isolation(client: AsyncClient):
    """org-B 看不到 org-A 的会诊列表。"""
    await client.post(
        "/api/v1/consultations",
        json={"patient_id": "p-001", "encounter_id": "e-001"},
        headers=_demo_headers(org="org-A"),
    )

    res = await client.get(
        "/api/v1/consultations",
        headers=_demo_headers(org="org-B"),
    )
    assert res.status_code == 200
    assert res.json()["total_count"] == 0


@pytest.mark.asyncio
async def test_emergency_cart_list_tenant_isolation(client: AsyncClient):
    """org-B 看不到 org-A 的抢救车列表。"""
    await client.post(
        "/api/v1/emergency-carts",
        json={"cart_code": "CART-01"},
        headers=_demo_headers(org="org-A"),
    )

    res = await client.get(
        "/api/v1/emergency-carts",
        headers=_demo_headers(org="org-B"),
    )
    assert res.status_code == 200
    assert res.json()["total_count"] == 0


# 注: 未认证测试已由 test_cross_tenant_isolation.py 覆盖
# 此处仅测试租户隔离（使用不同 org headers）
