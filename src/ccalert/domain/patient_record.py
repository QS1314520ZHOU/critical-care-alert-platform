"""患者脱敏记录：本地 MVP 患者管理。"""

from __future__ import annotations

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class PatientRecord(BaseModel):
    """脱敏患者记录。

    禁止存储姓名、身份证、电话、地址等直接 PII。
    patient_id 由服务端生成，客户端不可指定。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str
    patient_id: str
    status: str = "active"  # active | archived
    created_at: datetime
    archived_at: datetime | None = None
    metadata: dict[str, str] = {}

    @field_validator("organization_id", "facility_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("created_at", "archived_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    @model_validator(mode="after")
    def _status_consistent(self) -> Self:
        if self.status == "archived" and self.archived_at is None:
            raise ValueError("archived 状态必须提供 archived_at")
        return self


class EncounterRecord(BaseModel):
    """住院记录。

    使用 optimistic version 实现并发控制。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    status: str = "active"  # active | discharged
    admitted_at: datetime
    discharged_at: datetime | None = None
    care_unit_code: str = ""
    created_at: datetime
    version: int = 1

    @field_validator("organization_id", "facility_id", "patient_id", "encounter_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("admitted_at", "discharged_at", "created_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    @model_validator(mode="after")
    def _status_consistent(self) -> Self:
        if self.status == "discharged" and self.discharged_at is None:
            raise ValueError("discharged 状态必须提供 discharged_at")
        return self

    @property
    def is_active(self) -> bool:
        return self.status == "active"
