"""手术、操作记录。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator


class ProcedureRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    procedure_id: str
    patient_id: str
    procedure_type: str
    procedure_name: str
    start_time: datetime | None = None
    end_time: datetime | None = None
    status: str = "active"
    performer: str = ""
    source_system: str = ""
    source_record_id: str = ""

    @field_validator("procedure_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("start_time", "end_time")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v
