"""抢救车管理领域模型。

管理抢救车的药品、设备和状态：
- 抢救车清单管理
- 药品/设备检查记录
- 使用后补给追踪
- 过期预警
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class CartStatus(StrEnum):
    """抢救车状态。"""

    READY = "ready"  # 就绪
    IN_USE = "in_use"  # 使用中
    RESTOCKING = "restocking"  # 补给中
    MAINTENANCE = "maintenance"  # 维护中
    EXPIRED = "expired"  # 过期（需检查）


class CartItemType(StrEnum):
    """物品类型。"""

    DRUG = "drug"  # 药品
    EQUIPMENT = "equipment"  # 设备
    CONSUMABLE = "consumable"  # 耗材


class CartItemStatus(StrEnum):
    """物品状态。"""

    AVAILABLE = "available"  # 可用
    USED = "used"  # 已使用
    EXPIRED = "expired"  # 已过期
    MISSING = "missing"  # 缺失


class EmergencyCart(BaseModel):
    """抢救车。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cart_id: str
    organization_id: str
    facility_id: str

    # 抢救车信息
    cart_code: str = ""  # 编号 e.g. "CART-01"
    cart_name: str = ""
    location: str = ""  # 存放位置
    dept_code: str = ""
    dept_name: str = ""
    status: CartStatus = CartStatus.READY

    # 检查信息
    last_checked_at: datetime | None = None
    last_checked_by: str = ""
    next_check_due_at: datetime | None = None

    # 版本
    version: int = 1
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CartItem(BaseModel):
    """抢救车物品。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str
    cart_id: str
    organization_id: str

    # 物品信息
    item_type: CartItemType = CartItemType.DRUG
    name: str = ""  # 药品/设备名称
    specification: str = ""  # 规格
    quantity: int = 0  # 当前数量
    required_quantity: int = 0  # 要求数量
    unit: str = ""  # 单位

    # 有效期
    expiry_date: datetime | None = None
    batch_number: str = ""

    # 状态
    status: CartItemStatus = CartItemStatus.AVAILABLE

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CartCheckRecord(BaseModel):
    """抢救车检查记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    check_id: str
    cart_id: str
    organization_id: str

    # 检查信息
    checked_at: datetime | None = None
    checked_by: str = ""
    checker_name: str = ""
    check_type: str = "daily"  # daily / post_use / weekly

    # 结果
    is_complete: bool = True  # 是否齐全
    missing_items: list[str] = []  # 缺失物品
    expired_items: list[str] = []  # 过期物品
    notes: str = ""

    # 版本
    version: int = 1


# 抢救车状态转换
CART_VALID_TRANSITIONS: dict[CartStatus, set[CartStatus]] = {
    CartStatus.READY: {CartStatus.IN_USE, CartStatus.MAINTENANCE, CartStatus.EXPIRED},
    CartStatus.IN_USE: {CartStatus.RESTOCKING, CartStatus.READY},
    CartStatus.RESTOCKING: {CartStatus.READY},
    CartStatus.MAINTENANCE: {CartStatus.READY},
    CartStatus.EXPIRED: {CartStatus.READY, CartStatus.MAINTENANCE},
}
