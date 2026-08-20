"""抢救车管理 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class CreateCartRequest(BaseModel):
    """创建抢救车请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cart_code: str
    cart_name: str = ""
    location: str = ""
    dept_code: str = ""
    dept_name: str = ""

    @field_validator("cart_code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("cart_code cannot be empty")
        return v


class AddCartItemRequest(BaseModel):
    """添加物品请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_type: str
    name: str
    specification: str = ""
    quantity: int = 0
    required_quantity: int = 0
    unit: str = ""
    batch_number: str = ""

    @field_validator("item_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        allowed = {"drug", "equipment", "consumable"}
        if v not in allowed:
            raise ValueError(f"item_type must be one of {allowed}")
        return v

    @field_validator("name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name cannot be empty")
        return v


class CheckCartRequest(BaseModel):
    """检查抢救车请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    checker_name: str = ""
    check_type: str = "daily"
    notes: str = ""


class CartTransitionRequest(BaseModel):
    """抢救车状态转换请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_status: str
    expected_version: int

    @field_validator("target_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        allowed = {"ready", "in_use", "restocking", "maintenance", "expired"}
        if v not in allowed:
            raise ValueError(f"target_status must be one of {allowed}")
        return v


class EmergencyCartDTO(BaseModel):
    """抢救车响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cart_id: str
    organization_id: str
    cart_code: str = ""
    cart_name: str = ""
    location: str = ""
    dept_code: str = ""
    dept_name: str = ""
    status: str = ""
    status_label: str = ""
    last_checked_at: str = ""
    last_checked_by: str = ""
    version: int = 1


class CartItemDTO(BaseModel):
    """物品响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str
    cart_id: str
    item_type: str = ""
    name: str = ""
    specification: str = ""
    quantity: int = 0
    required_quantity: int = 0
    unit: str = ""
    expiry_date: str = ""
    batch_number: str = ""
    status: str = ""


class CartCheckRecordDTO(BaseModel):
    """检查记录响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    check_id: str
    cart_id: str
    checked_at: str = ""
    checked_by: str = ""
    checker_name: str = ""
    check_type: str = ""
    is_complete: bool = True
    missing_items: list[str] = []
    expired_items: list[str] = []
    notes: str = ""


class CartListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    carts: list[EmergencyCartDTO]
    total_count: int = 0


class CartItemListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[CartItemDTO]
    total_count: int = 0


class CartCheckListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    records: list[CartCheckRecordDTO]
