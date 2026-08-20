"""围术期与手麻协同 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

# ------------------------------------------------------------------
# Request DTOs
# ------------------------------------------------------------------


class ScheduleSurgeryRequest(BaseModel):
    """排程手术请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_id: str
    encounter_id: str = ""
    surgery_name: str
    or_room: str
    scheduled_start: str  # ISO datetime
    scheduled_end: str  # ISO datetime
    anesthesia_type: str = "general"
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    surgery_type: str = ""
    surgeon_id: str = ""
    surgeon_name: str = ""
    anesthesiologist_id: str = ""
    anesthesiologist_name: str = ""
    bleeding_risk: str = "low"
    risk_notes: str = ""

    @field_validator("patient_id", "surgery_name", "or_room", "scheduled_start", "scheduled_end")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class CreatePreOpAssessmentRequest(BaseModel):
    """创建术前评估请求。"""

    model_config = ConfigDict(extra="forbid")

    asa_grade: str  # I-VI
    cardiac_function: str = ""
    lee_score: int = 0
    lee_risk: str = "low"
    mallampati: str = ""
    mouth_opening: str = ""
    neck_mobility: str = ""
    difficult_airway_risk: str = "low"
    platelet_count: int | None = None
    pt: float | None = None
    aptt: float | None = None
    bleeding_risk: str = "low"
    checklist: dict[str, bool] = {}

    @field_validator("asa_grade")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class AddTeamMemberRequest(BaseModel):
    """添加团队成员请求。"""

    model_config = ConfigDict(extra="forbid")

    actor_id: str
    name: str
    role: str

    @field_validator("actor_id", "name", "role")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class TransitionSurgeryRequest(BaseModel):
    """手术状态转换请求。"""

    model_config = ConfigDict(extra="forbid")

    target_status: str
    expected_version: int

    @field_validator("target_status")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class AddVitalSignsRequest(BaseModel):
    """添加术中生命体征请求。"""

    model_config = ConfigDict(extra="forbid")

    recorded_at: str
    heart_rate: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    spo2: int | None = None
    temperature: float | None = None
    etco2: int | None = None

    @field_validator("recorded_at")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class AdvancePhaseRequest(BaseModel):
    """推进术后转归阶段请求。"""

    model_config = ConfigDict(extra="forbid")

    target_phase: str
    aldrete_score: int | None = None
    consciousness: str = ""
    respiratory_rate: int | None = None
    pain_score: int | None = None
    oxygen_therapy: str = ""
    extubation_status: str = ""

    @field_validator("target_phase")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


# ------------------------------------------------------------------
# Response DTOs
# ------------------------------------------------------------------


class SurgeryTeamMemberDTO(BaseModel):
    """团队成员 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    actor_id: str
    name: str
    role: str


class SurgeryDTO(BaseModel):
    """手术响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    surgery_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    patient_name: str
    patient_age: int
    patient_gender: str
    bed_code: str
    surgery_name: str
    surgery_type: str
    or_room: str
    scheduled_start: str | None
    scheduled_end: str | None
    actual_start: str | None
    actual_end: str | None
    anesthesia_type: str
    status: str
    version: int
    surgeon_id: str
    surgeon_name: str
    anesthesiologist_id: str
    anesthesiologist_name: str
    team_members: list[SurgeryTeamMemberDTO]
    bleeding_risk: str
    risk_notes: str


class PreOpAssessmentDTO(BaseModel):
    """术前评估响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    assessment_id: str
    surgery_id: str
    asa_grade: str
    cardiac_function: str
    lee_score: int
    lee_risk: str
    mallampati: str
    mouth_opening: str
    neck_mobility: str
    difficult_airway_risk: str
    platelet_count: int | None
    pt: float | None
    aptt: float | None
    bleeding_risk: str
    checklist: dict[str, bool]
    assessed_by: str
    assessed_at: str | None


class IntraOpVitalSignDTO(BaseModel):
    """术中生命体征 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    recorded_at: str
    heart_rate: int | None
    systolic_bp: int | None
    diastolic_bp: int | None
    spo2: int | None
    temperature: float | None
    etco2: int | None


class IntraOpRecordDTO(BaseModel):
    """术中记录响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    record_id: str
    surgery_id: str
    anesthesia_start: str | None
    anesthesia_end: str | None
    anesthesia_notes: str
    surgery_start: str | None
    surgery_end: str | None
    surgery_notes: str
    vital_signs: list[IntraOpVitalSignDTO]
    blood_loss_ml: int
    urine_output_ml: int
    medications: list[str]


class PostOpRecoveryDTO(BaseModel):
    """术后转归响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    recovery_id: str
    surgery_id: str
    current_phase: str
    phases: list[str]
    aldrete_score: int | None
    consciousness: str
    respiratory_rate: int | None
    pain_score: int | None
    oxygen_therapy: str
    extubation_status: str
    target_unit: str
    transfer_reason: str


class SurgeryListResponse(BaseModel):
    """手术列表响应。"""

    items: list[SurgeryDTO]
