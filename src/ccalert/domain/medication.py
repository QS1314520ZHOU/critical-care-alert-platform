"""医嘱与用药执行。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator


class MedicationOrder(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    order_id: str
    patient_id: str
    drug_name: str
    drug_code: str = ""
    dose: str
    dose_unit: str = ""
    route: str = ""
    frequency: str = ""
    start_time: datetime | None = None
    stop_time: datetime | None = None
    status: str = "active"
    ordering_provider: str = ""
    source_system: str = ""
    source_record_id: str = ""

    @field_validator("order_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("start_time", "stop_time")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


class MedicationAdministration(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    administration_id: str
    patient_id: str
    order_id: str | None = None
    drug_name: str
    dose_given: str = ""
    dose_unit: str = ""
    route: str = ""
    execute_time: datetime
    performer: str = ""
    source_system: str = ""
    source_record_id: str = ""

    @field_validator("administration_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("execute_time")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("execute_time 必须为 timezone-aware datetime")
        return v
