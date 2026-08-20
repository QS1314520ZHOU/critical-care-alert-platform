"""抢救车管理应用服务。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.emergency_cart import (
    CART_VALID_TRANSITIONS,
    CartCheckRecord,
    CartItem,
    CartItemStatus,
    CartItemType,
    CartStatus,
    EmergencyCart,
)


class CartInvalidTransitionError(Exception):
    def __init__(self, current: CartStatus, target: CartStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(f"抢救车非法状态转换: {current.value} -> {target.value}")


class EmergencyCartService:
    """抢救车管理服务。"""

    def __init__(
        self,
        cart_repo: Any,
        cart_item_repo: Any,
        check_record_repo: Any,
        clock: Any = None,
    ) -> None:
        self._cart_repo = cart_repo
        self._item_repo = cart_item_repo
        self._check_repo = check_record_repo
        self._clock = clock

    def _now(self) -> datetime:
        if self._clock and hasattr(self._clock, "now"):
            return self._clock.now()
        return datetime.now(UTC)

    async def create_cart(
        self,
        *,
        organization_id: str,
        facility_id: str,
        cart_code: str,
        cart_name: str = "",
        location: str = "",
        dept_code: str = "",
        dept_name: str = "",
    ) -> EmergencyCart:
        now = self._now()
        cart = EmergencyCart(
            cart_id=uuid_hex(),
            organization_id=organization_id,
            facility_id=facility_id,
            cart_code=cart_code,
            cart_name=cart_name,
            location=location,
            dept_code=dept_code,
            dept_name=dept_name,
            status=CartStatus.READY,
            created_at=now,
            updated_at=now,
        )
        await self._cart_repo.save(cart)
        return cart

    async def add_item(
        self,
        cart_id: str,
        *,
        organization_id: str,
        item_type: str,
        name: str,
        specification: str = "",
        quantity: int = 0,
        required_quantity: int = 0,
        unit: str = "",
        expiry_date: datetime | None = None,
        batch_number: str = "",
    ) -> CartItem:
        cart = await self._cart_repo.find_by_id(cart_id, organization_id)
        if cart is None:
            raise ValueError(f"抢救车不存在: {cart_id}")

        now = self._now()
        item = CartItem(
            item_id=uuid_hex(),
            cart_id=cart_id,
            organization_id=organization_id,
            item_type=CartItemType(item_type),
            name=name,
            specification=specification,
            quantity=quantity,
            required_quantity=required_quantity,
            unit=unit,
            expiry_date=expiry_date,
            batch_number=batch_number,
            status=CartItemStatus.AVAILABLE if quantity > 0 else CartItemStatus.MISSING,
            created_at=now,
            updated_at=now,
        )
        await self._item_repo.save(item)
        return item

    async def check_cart(
        self,
        cart_id: str,
        *,
        organization_id: str,
        checked_by: str = "",
        checker_name: str = "",
        check_type: str = "daily",
        notes: str = "",
    ) -> CartCheckRecord:
        cart = await self._cart_repo.find_by_id(cart_id, organization_id)
        if cart is None:
            raise ValueError(f"抢救车不存在: {cart_id}")

        now = self._now()
        items = await self._item_repo.list_by_cart(cart_id)

        missing: list[str] = []
        expired: list[str] = []
        for item in items:
            if item.quantity < item.required_quantity:
                missing.append(f"{item.name} (需要{item.required_quantity}{item.unit}, 现有{item.quantity})")
            if item.expiry_date and item.expiry_date <= now:
                expired.append(f"{item.name} (批次: {item.batch_number})")

        record = CartCheckRecord(
            check_id=uuid_hex(),
            cart_id=cart_id,
            organization_id=organization_id,
            checked_at=now,
            checked_by=checked_by,
            checker_name=checker_name,
            check_type=check_type,
            is_complete=len(missing) == 0 and len(expired) == 0,
            missing_items=missing,
            expired_items=expired,
            notes=notes,
        )
        await self._check_repo.save(record)

        # Update cart last_checked
        data = cart.model_dump(mode="python")
        data["last_checked_at"] = now
        data["last_checked_by"] = checked_by
        data["updated_at"] = now
        await self._cart_repo.save(EmergencyCart.model_validate(data))

        return record

    async def transition_cart(
        self,
        cart_id: str,
        *,
        organization_id: str,
        target_status: str,
        expected_version: int,
    ) -> EmergencyCart:
        target = CartStatus(target_status)
        cart = await self._cart_repo.find_by_id(cart_id, organization_id)
        if cart is None:
            raise ValueError(f"抢救车不存在: {cart_id}")
        if cart.version != expected_version:
            raise ValueError(f"版本冲突: expected=v{expected_version}, actual=v{cart.version}")

        allowed = CART_VALID_TRANSITIONS.get(cart.status, set())
        if target not in allowed:
            raise CartInvalidTransitionError(cart.status, target)

        now = self._now()
        data = cart.model_dump(mode="python")
        data["status"] = target
        data["version"] = cart.version + 1
        data["updated_at"] = now
        new_cart = EmergencyCart.model_validate(data)
        await self._cart_repo.save(new_cart)
        return new_cart

    async def get_cart(self, cart_id: str, organization_id: str) -> EmergencyCart | None:
        return await self._cart_repo.find_by_id(cart_id, organization_id)

    async def list_carts(self, organization_id: str, dept_code: str | None = None) -> list[EmergencyCart]:
        if dept_code:
            return await self._cart_repo.list_by_dept(organization_id, dept_code)
        return await self._cart_repo.list_by_org(organization_id)

    async def list_items(self, cart_id: str) -> list[CartItem]:
        return await self._item_repo.list_by_cart(cart_id)

    async def list_expiring_items(self, organization_id: str, days: int = 30) -> list[CartItem]:
        from datetime import timedelta

        cutoff = self._now() + timedelta(days=days)
        return await self._item_repo.list_expiring(organization_id, cutoff)

    async def get_check_history(self, cart_id: str, limit: int = 10) -> list[CartCheckRecord]:
        return await self._check_repo.list_by_cart(cart_id, limit)
