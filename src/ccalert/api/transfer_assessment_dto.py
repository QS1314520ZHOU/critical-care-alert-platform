"""转运评估 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class CreateAssessmentRequest(BaseModel):
    """创建转运评估请求。"""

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
    transfer_type: str = "intra_hospital"
    source_location: str = ""
    destination_location: str = ""
    transfer_reason: str = ""
    vital_signs_score: int = 10
    respiratory_score: int = 10
    circulatory_score: int = 10
    neurological_score: int = 10
    medication_score: int = 10
    equipment_score: int = 10
    required_equipment: list[str] = []
    required_personnel: list[str] = []
    notes: str = ""
    assessor_name: str = ""
    event_id: str = ""
    consultation_id: str = ""

    @field_validator("patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("patient_id cannot be empty")
        return v


class AssessmentTransitionRequest(BaseModel):
    """评估状态转换请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_status: str
    expected_version: int
    note: str = ""
    review_notes: str = ""

    @field_validator("target_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        allowed = {"submitted", "reviewed", "approved", "rejected", "cancelled"}
        if v not in allowed:
            raise ValueError(f"target_status must be one of {allowed}")
        return v


class TransferAssessmentDTO(BaseModel):
    """转运评估响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    assessment_id: str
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
    source_location: str = ""
    destination_location: str = ""
    transfer_reason: str = ""
    vital_signs_score: int = 10
    respiratory_score: int = 10
    circulatory_score: int = 10
    neurological_score: int = 10
    medication_score: int = 10
    equipment_score: int = 10
    total_score: int = 60
    risk_level: str = ""
    risk_level_label: str = ""
    is_transferable: bool = True
    required_equipment: list[str] = []
    required_personnel: list[str] = []
    notes: str = ""
    event_id: str = ""
    consultation_id: str = ""
    assessor_id: str = ""
    assessor_name: str = ""
    assessed_at: str = ""
    reviewer_id: str = ""
    reviewer_name: str = ""
    reviewed_at: str = ""
    review_notes: str = ""
    status: str = ""
    status_label: str = ""
    version: int = 1


class AssessmentTimelineEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    status: str
    actor_id: str = ""
    actor_name: str = ""
    timestamp: str
    note: str = ""


class AssessmentStatsDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    total_count: int = 0
    draft_count: int = 0
    submitted_count: int = 0
    reviewed_count: int = 0
    approved_count: int = 0
    rejected_count: int = 0


class AssessmentListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    assessments: list[TransferAssessmentDTO]
    total_count: int = 0


class AssessmentTimelineResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    assessment_id: str
    entries: list[AssessmentTimelineEntryDTO]
