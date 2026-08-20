"""ICU 床位池 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class CreateBedRequest(BaseModel):
    """创建床位请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bed_code: str
    bed_name: str = ""
    icu_code: str = ""
    icu_name: str = ""
    bed_type: str = "standard"
    has_ventilator: bool = False
    has_monitor: bool = True
    has_infusion_pump: bool = False
    notes: str = ""

    @field_validator("bed_code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("bed_code cannot be empty")
        return v


class AssignBedRequest(BaseModel):
    """分配床位请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    patient_name: str = ""
    expected_version: int

    @field_validator("patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("patient_id cannot be empty")
        return v


class BedTransitionRequest(BaseModel):
    """床位状态转换请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_status: str
    expected_version: int

    @field_validator("target_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        allowed = {"available", "occupied", "reserved", "maintenance", "cleaning"}
        if v not in allowed:
            raise ValueError(f"target_status must be one of {allowed}")
        return v


class IcuBedDTO(BaseModel):
    """ICU 床位响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bed_id: str
    organization_id: str
    bed_code: str = ""
    bed_name: str = ""
    icu_code: str = ""
    icu_name: str = ""
    bed_type: str = ""
    status: str = ""
    status_label: str = ""
    patient_id: str = ""
    encounter_id: str = ""
    patient_name: str = ""
    admitted_at: str = ""
    has_ventilator: bool = False
    has_monitor: bool = True
    has_infusion_pump: bool = False
    notes: str = ""
    version: int = 1


class IcuBedPoolDTO(BaseModel):
    """ICU 床位池统计 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    icu_code: str
    icu_name: str
    total_beds: int = 0
    available_beds: int = 0
    occupied_beds: int = 0
    reserved_beds: int = 0
    maintenance_beds: int = 0
    cleaning_beds: int = 0
    occupancy_rate: float = 0.0


class IcuBedListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    beds: list[IcuBedDTO]
    total_count: int = 0


class IcuBedPoolListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    pools: list[IcuBedPoolDTO]
