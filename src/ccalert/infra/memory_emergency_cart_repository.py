"""Memory Emergency Cart Repository 实现。"""

from __future__ import annotations

from ..domain.emergency_cart import (
    CartCheckRecord,
    CartItem,
    EmergencyCart,
)


class MemoryEmergencyCartRepository:
    """内存抢救车仓库。"""

    def __init__(self) -> None:
        self._carts: dict[str, EmergencyCart] = {}

    async def save(self, cart: EmergencyCart) -> None:
        self._carts[cart.cart_id] = cart

    async def find_by_id(self, cart_id: str, organization_id: str) -> EmergencyCart | None:
        c = self._carts.get(cart_id)
        if c and c.organization_id == organization_id:
            return c
        return None

    async def find_by_code(self, organization_id: str, cart_code: str) -> EmergencyCart | None:
        for c in self._carts.values():
            if c.organization_id == organization_id and c.cart_code == cart_code:
                return c
        return None

    async def list_by_org(self, organization_id: str) -> list[EmergencyCart]:
        return [c for c in self._carts.values() if c.organization_id == organization_id]

    async def list_by_dept(self, organization_id: str, dept_code: str) -> list[EmergencyCart]:
        return [c for c in self._carts.values() if c.organization_id == organization_id and c.dept_code == dept_code]


class MemoryCartItemRepository:
    """内存抢救车物品仓库。"""

    def __init__(self) -> None:
        self._items: dict[str, CartItem] = {}

    async def save(self, item: CartItem) -> None:
        self._items[item.item_id] = item

    async def find_by_id(self, item_id: str) -> CartItem | None:
        return self._items.get(item_id)

    async def list_by_cart(self, cart_id: str) -> list[CartItem]:
        return [i for i in self._items.values() if i.cart_id == cart_id]

    async def list_expiring(self, organization_id: str, before: object) -> list[CartItem]:

        results: list[CartItem] = []
        for item in self._items.values():
            if item.organization_id != organization_id:
                continue
            if item.expiry_date and item.expiry_date <= before:  # type: ignore[operator]
                results.append(item)
        return results

    async def list_by_status(self, cart_id: str, status: str) -> list[CartItem]:
        return [i for i in self._items.values() if i.cart_id == cart_id and i.status.value == status]


class MemoryCartCheckRecordRepository:
    """内存检查记录仓库。"""

    def __init__(self) -> None:
        self._records: dict[str, list[CartCheckRecord]] = {}

    async def save(self, record: CartCheckRecord) -> None:
        records = self._records.setdefault(record.cart_id, [])
        records.append(record)

    async def list_by_cart(self, cart_id: str, limit: int = 50) -> list[CartCheckRecord]:
        return list(reversed(self._records.get(cart_id, [])))[:limit]

    async def find_latest(self, cart_id: str) -> CartCheckRecord | None:
        records = self._records.get(cart_id, [])
        return records[-1] if records else None
