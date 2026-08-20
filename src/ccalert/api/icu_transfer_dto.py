"""ICU 转入 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class CreateIcuTransferRequest(BaseModel):
    """创建 ICU 转入请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""
    diagnosis: str = ""
    transfer_type: str = "emergency"
    reason: str = ""
    clinical_summary: str = ""
    priority: str = "high"
    target_icu_code: str = ""
    target_icu_name: str = ""
    target_bed_code: str = ""
    requester_name: str = ""
    requester_dept: str = ""
    event_id: str = ""
    consultation_id: str = ""

    @field_validator("patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("patient_id cannot be empty")
        return v


class IcuTransferTransitionRequest(BaseModel):
    """ICU 转入状态转换请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_status: str
    expected_version: int
    note: str = ""
    rejection_reason: str = ""
    cancellation_reason: str = ""
    transfer_team: str = ""

    @field_validator("target_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        allowed = {"approved", "preparing", "transferring", "arrived", "admitted", "rejected", "cancelled"}
        if v not in allowed:
            raise ValueError(f"target_status must be one of {allowed}")
        return v


class IcuTransferRequestDTO(BaseModel):
    """ICU 转入响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    transfer_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""
    diagnosis: str = ""
    transfer_type: str = ""
    reason: str = ""
    clinical_summary: str = ""
    priority: str = ""
    target_icu_code: str = ""
    target_icu_name: str = ""
    target_bed_code: str = ""
    requester_id: str = ""
    requester_name: str = ""
    requester_dept: str = ""
    event_id: str = ""
    consultation_id: str = ""
    status: str = ""
    status_label: str = ""
    version: int = 1
    approved_by: str = ""
    approved_at: str = ""
    transfer_team: str = ""
    started_at: str = ""
    arrived_at: str = ""
    admitted_at: str = ""
    rejected_by: str = ""
    rejected_at: str = ""
    rejection_reason: str = ""
    cancelled_by: str = ""
    cancelled_at: str = ""
    cancellation_reason: str = ""
    requested_at: str = ""
    elapsed_minutes: int = 0


class IcuTransferTimelineEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    status: str
    actor_id: str = ""
    actor_name: str = ""
    timestamp: str
    note: str = ""


class IcuTransferStatsDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    active_count: int = 0
    requested_count: int = 0
    approved_count: int = 0
    transferring_count: int = 0
    admitted_count: int = 0


class IcuTransferListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    transfers: list[IcuTransferRequestDTO]
    total_count: int = 0


class IcuTransferTimelineResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    transfer_id: str
    entries: list[IcuTransferTimelineEntryDTO]
