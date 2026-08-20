"""危急会诊 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class CreateConsultationRequest(BaseModel):
    """创建会诊请求。"""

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
    consultation_type: str = "critical"
    severity: str = "emergency"
    reason: str = ""
    clinical_summary: str = ""
    key_findings: str = ""
    requester_name: str = ""
    requester_dept: str = ""
    target_dept: str = ""
    target_dept_name: str = ""
    target_doctor_id: str = ""
    target_doctor_name: str = ""
    event_id: str = ""

    @field_validator("patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("patient_id cannot be empty")
        return v


class ConsultationTransitionRequest(BaseModel):
    """会诊状态转换请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_status: str
    expected_version: int
    note: str = ""
    conclusion: str = ""
    recommendations: str = ""
    rejection_reason: str = ""
    cancellation_reason: str = ""

    @field_validator("target_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        allowed = {
            "accepted",
            "in_progress",
            "completed",
            "rejected",
            "cancelled",
        }
        if v not in allowed:
            raise ValueError(f"target_status must be one of {allowed}")
        return v


class ConsultationRequestDTO(BaseModel):
    """会诊请求响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    consultation_id: str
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
    consultation_type: str = ""
    severity: str = ""
    reason: str = ""
    clinical_summary: str = ""
    key_findings: str = ""
    requester_id: str = ""
    requester_name: str = ""
    requester_dept: str = ""
    target_dept: str = ""
    target_dept_name: str = ""
    target_doctor_id: str = ""
    target_doctor_name: str = ""
    event_id: str = ""
    status: str = ""
    status_label: str = ""
    version: int = 1
    accepted_by: str = ""
    accepted_at: str = ""
    started_at: str = ""
    completed_at: str = ""
    rejected_by: str = ""
    rejected_at: str = ""
    rejection_reason: str = ""
    cancelled_by: str = ""
    cancelled_at: str = ""
    cancellation_reason: str = ""
    conclusion: str = ""
    recommendations: str = ""
    requested_at: str = ""
    elapsed_minutes: int = 0


class ConsultationTimelineEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    status: str
    actor_id: str = ""
    actor_name: str = ""
    timestamp: str
    note: str = ""


class ConsultationStatsDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    active_count: int = 0
    pending_count: int = 0
    accepted_count: int = 0
    in_progress_count: int = 0
    completed_count: int = 0
    rejected_count: int = 0
    cancelled_count: int = 0


class ConsultationListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    consultations: list[ConsultationRequestDTO]
    total_count: int = 0


class ConsultationTimelineResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    consultation_id: str
    entries: list[ConsultationTimelineEntryDTO]
