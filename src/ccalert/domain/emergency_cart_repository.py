"""抢救车 Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .emergency_cart import CartCheckRecord, CartItem, EmergencyCart


@runtime_checkable
class EmergencyCartRepository(Protocol):
    """抢救车持久化。"""

    async def save(self, cart: EmergencyCart) -> None: ...

    async def find_by_id(self, cart_id: str, organization_id: str) -> EmergencyCart | None: ...

    async def find_by_code(self, organization_id: str, cart_code: str) -> EmergencyCart | None: ...

    async def list_by_org(self, organization_id: str) -> list[EmergencyCart]: ...

    async def list_by_dept(self, organization_id: str, dept_code: str) -> list[EmergencyCart]: ...


@runtime_checkable
class CartItemRepository(Protocol):
    """抢救车物品持久化。"""

    async def save(self, item: CartItem) -> None: ...

    async def find_by_id(self, item_id: str) -> CartItem | None: ...

    async def list_by_cart(self, cart_id: str) -> list[CartItem]: ...

    async def list_expiring(self, organization_id: str, before: object) -> list[CartItem]: ...

    async def list_by_status(self, cart_id: str, status: str) -> list[CartItem]: ...


@runtime_checkable
class CartCheckRecordRepository(Protocol):
    """检查记录持久化。"""

    async def save(self, record: CartCheckRecord) -> None: ...

    async def list_by_cart(self, cart_id: str, limit: int = 50) -> list[CartCheckRecord]: ...

    async def find_latest(self, cart_id: str) -> CartCheckRecord | None: ...
