"""临床事件与数据质量问题。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .enums import DataQuality


class ClinicalEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    patient_id: str
    event_type: str
    event_time: datetime
    description: str = ""
    severity: str = ""
    source_system: str = ""
    source_record_id: str = ""

    @field_validator("event_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("event_time")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("event_time 必须为 timezone-aware datetime")
        return v


class DataQualityIssue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    field_path: str
    quality: DataQuality
    detail: str = ""
    detected_at: datetime

    @field_validator("detected_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("detected_at 必须为 timezone-aware datetime")
        return v
