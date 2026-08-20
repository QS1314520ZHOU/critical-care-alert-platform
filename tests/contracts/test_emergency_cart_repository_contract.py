"""Contract tests for EmergencyCartRepository implementations."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.commands import uuid_hex
from ccalert.domain.emergency_cart import (
    CartCheckRecord,
    CartItem,
    CartItemStatus,
    CartItemType,
    CartStatus,
    EmergencyCart,
)
from ccalert.infra.memory_emergency_cart_repository import (
    MemoryCartCheckRecordRepository,
    MemoryCartItemRepository,
    MemoryEmergencyCartRepository,
)


def _make_cart(
    cart_id: str | None = None,
    org_id: str = "org-001",
    cart_code: str = "CART-01",
    dept_code: str = "ICU",
) -> EmergencyCart:
    now = datetime.now(UTC)
    return EmergencyCart(
        cart_id=cart_id or uuid_hex(),
        organization_id=org_id,
        facility_id="fac-001",
        cart_code=cart_code,
        dept_code=dept_code,
        status=CartStatus.READY,
        created_at=now,
        updated_at=now,
    )


class TestMemoryEmergencyCartRepository:
    @pytest.fixture
    def repo(self) -> MemoryEmergencyCartRepository:
        return MemoryEmergencyCartRepository()

    async def test_save_and_find(self, repo: MemoryEmergencyCartRepository) -> None:
        c = _make_cart(cart_id="c-001")
        await repo.save(c)
        found = await repo.find_by_id("c-001", "org-001")
        assert found is not None
        assert found.cart_code == "CART-01"

    async def test_find_by_code(self, repo: MemoryEmergencyCartRepository) -> None:
        await repo.save(_make_cart(cart_id="c-001", cart_code="CART-01"))
        found = await repo.find_by_code("org-001", "CART-01")
        assert found is not None
        assert found.cart_id == "c-001"

    async def test_list_by_org(self, repo: MemoryEmergencyCartRepository) -> None:
        await repo.save(_make_cart(cart_id="c-001", org_id="org-001"))
        await repo.save(_make_cart(cart_id="c-002", org_id="org-002"))
        carts = await repo.list_by_org("org-001")
        assert len(carts) == 1

    async def test_list_by_dept(self, repo: MemoryEmergencyCartRepository) -> None:
        await repo.save(_make_cart(cart_code="CART-01", dept_code="ICU"))
        await repo.save(_make_cart(cart_code="CART-02", dept_code="ER"))
        carts = await repo.list_by_dept("org-001", "ICU")
        assert len(carts) == 1


class TestMemoryCartItemRepository:
    @pytest.fixture
    def repo(self) -> MemoryCartItemRepository:
        return MemoryCartItemRepository()

    async def test_save_and_find(self, repo: MemoryCartItemRepository) -> None:
        item = CartItem(
            item_id="i-001",
            cart_id="c-001",
            organization_id="org-001",
            item_type=CartItemType.DRUG,
            name="肾上腺素",
            quantity=10,
            required_quantity=10,
            status=CartItemStatus.AVAILABLE,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        await repo.save(item)
        found = await repo.find_by_id("i-001")
        assert found is not None
        assert found.name == "肾上腺素"

    async def test_list_by_cart(self, repo: MemoryCartItemRepository) -> None:
        await repo.save(
            CartItem(
                item_id="i-001",
                cart_id="c-001",
                organization_id="org-001",
                item_type=CartItemType.DRUG,
                name="肾上腺素",
                status=CartItemStatus.AVAILABLE,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        await repo.save(
            CartItem(
                item_id="i-002",
                cart_id="c-001",
                organization_id="org-001",
                item_type=CartItemType.EQUIPMENT,
                name="除颤仪",
                status=CartItemStatus.AVAILABLE,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        items = await repo.list_by_cart("c-001")
        assert len(items) == 2

    async def test_list_by_status(self, repo: MemoryCartItemRepository) -> None:
        await repo.save(
            CartItem(
                item_id="i-001",
                cart_id="c-001",
                organization_id="org-001",
                item_type=CartItemType.DRUG,
                name="肾上腺素",
                status=CartItemStatus.AVAILABLE,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        await repo.save(
            CartItem(
                item_id="i-002",
                cart_id="c-001",
                organization_id="org-001",
                item_type=CartItemType.DRUG,
                name="阿托品",
                status=CartItemStatus.USED,
                created_at=datetime.now(UTC),
                updated_at=datetime.now(UTC),
            )
        )
        available = await repo.list_by_status("c-001", "available")
        assert len(available) == 1


class TestMemoryCartCheckRecordRepository:
    @pytest.fixture
    def repo(self) -> MemoryCartCheckRecordRepository:
        return MemoryCartCheckRecordRepository()

    async def test_save_and_list(self, repo: MemoryCartCheckRecordRepository) -> None:
        await repo.save(
            CartCheckRecord(
                check_id="ch-001",
                cart_id="c-001",
                organization_id="org-001",
                checked_at=datetime.now(UTC),
                checker_name="李护士",
                check_type="daily",
                is_complete=True,
            )
        )
        await repo.save(
            CartCheckRecord(
                check_id="ch-002",
                cart_id="c-001",
                organization_id="org-001",
                checked_at=datetime.now(UTC),
                checker_name="王护士",
                check_type="weekly",
                is_complete=False,
                missing_items=["肾上腺素"],
            )
        )
        records = await repo.list_by_cart("c-001")
        assert len(records) == 2

    async def test_find_latest(self, repo: MemoryCartCheckRecordRepository) -> None:
        await repo.save(
            CartCheckRecord(
                check_id="ch-001",
                cart_id="c-001",
                organization_id="org-001",
                checked_at=datetime(2025, 1, 1, tzinfo=UTC),
                check_type="daily",
                is_complete=True,
            )
        )
        await repo.save(
            CartCheckRecord(
                check_id="ch-002",
                cart_id="c-001",
                organization_id="org-001",
                checked_at=datetime(2025, 1, 2, tzinfo=UTC),
                check_type="daily",
                is_complete=False,
            )
        )
        latest = await repo.find_latest("c-001")
        assert latest is not None
        assert latest.check_id == "ch-002"

    async def test_find_latest_empty(self, repo: MemoryCartCheckRecordRepository) -> None:
        assert await repo.find_latest("nope") is None
