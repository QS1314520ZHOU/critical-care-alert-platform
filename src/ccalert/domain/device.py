"""设备绑定。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class DeviceBinding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    binding_id: str
    patient_id: str
    device_type: str
    device_id: str
    bind_time: datetime | None = None
    unbind_time: datetime | None = None
    parameters: dict[str, Any] = {}
    source_system: str = ""
    source_record_id: str = ""

    @field_validator("binding_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("bind_time", "unbind_time")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v
