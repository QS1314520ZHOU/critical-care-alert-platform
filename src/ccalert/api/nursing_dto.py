"""护理评估与记录 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

# ------------------------------------------------------------------
# Request DTOs
# ------------------------------------------------------------------


class CreateAssessmentRequest(BaseModel):
    """创建护理评估请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_id: str
    encounter_id: str = ""
    # admission / adl / fall_risk / braden / nrs_pain / nrs_nutrition / psychological / barthel / gcs
    assessment_type: str
    patient_name: str = ""
    bed_code: str = ""
    dept_code: str = ""
    score: float | None = None
    risk_level: str | None = None  # low / medium / high / very_high
    details: dict[str, object] = {}

    @field_validator("patient_id", "assessment_type")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class RecordVitalSignsRequest(BaseModel):
    """记录生命体征请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_id: str
    encounter_id: str = ""
    observed_at: str  # ISO format datetime
    heart_rate: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    spo2: int | None = None
    respiratory_rate: int | None = None
    temperature: float | None = None
    recorded_by_name: str = ""
    note: str = ""

    @field_validator("patient_id", "observed_at")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class RecordIntakeOutputRequest(BaseModel):
    """记录出入量请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_id: str
    encounter_id: str = ""
    observed_at: str
    intake_total_ml: int
    output_total_ml: int
    intake_details: dict[str, int] = {}
    output_details: dict[str, int] = {}
    recorded_by_name: str = ""
    note: str = ""

    @field_validator("patient_id", "observed_at", "intake_total_ml", "output_total_ml")
    @classmethod
    def _non_empty(cls, v: object) -> object:
        if isinstance(v, str) and not v.strip():
            raise ValueError("字段不能为空")
        return v


class RecordGCSRequest(BaseModel):
    """记录 GCS 评分请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_id: str
    encounter_id: str = ""
    observed_at: str
    gcs_eye: int
    gcs_verbal: int
    gcs_motor: int
    recorded_by_name: str = ""
    note: str = ""

    @field_validator("patient_id", "observed_at")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("gcs_eye")
    @classmethod
    def _eye_range(cls, v: int) -> int:
        if not 1 <= v <= 4:
            raise ValueError("gcs_eye 必须在 1-4 之间")
        return v

    @field_validator("gcs_verbal")
    @classmethod
    def _verbal_range(cls, v: int) -> int:
        if not 1 <= v <= 5:
            raise ValueError("gcs_verbal 必须在 1-5 之间")
        return v

    @field_validator("gcs_motor")
    @classmethod
    def _motor_range(cls, v: int) -> int:
        if not 1 <= v <= 6:
            raise ValueError("gcs_motor 必须在 1-6 之间")
        return v


class RecordMeasureRequest(BaseModel):
    """记录护理措施请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_id: str
    encounter_id: str = ""
    category: str  # position_skin / oral_care / turning / nutrition / airway / safety / other
    items: list[str]
    performed_by_name: str = ""

    @field_validator("patient_id", "category")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("items")
    @classmethod
    def _non_empty_items(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("items 不能为空")
        return v


# ------------------------------------------------------------------
# Response DTOs
# ------------------------------------------------------------------


class NursingAssessmentDTO(BaseModel):
    """护理评估响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    assessment_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    patient_name: str
    bed_code: str
    dept_code: str
    assessment_type: str
    status: str
    score: float | None
    risk_level: str | None
    details: dict[str, object]
    assessed_by: str
    assessed_by_name: str
    assessed_at: str | None
    version: int


class NursingObservationDTO(BaseModel):
    """护理观察响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    observation_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    observation_type: str
    observed_at: str
    # 生命体征
    heart_rate: int | None
    systolic_bp: int | None
    diastolic_bp: int | None
    spo2: int | None
    respiratory_rate: int | None
    temperature: float | None
    # 出入量
    intake_total_ml: int | None
    output_total_ml: int | None
    intake_details: dict[str, int]
    output_details: dict[str, int]
    # 引流
    drainage_type: str
    drainage_ml: int | None
    drainage_character: str
    # GCS
    gcs_eye: int | None
    gcs_verbal: int | None
    gcs_motor: int | None
    gcs_total: int | None
    # 通用
    note: str
    recorded_by: str
    recorded_by_name: str


class NursingMeasureDTO(BaseModel):
    """护理措施响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    measure_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    category: str
    items: list[str]
    performed_at: str | None
    performed_by: str
    performed_by_name: str


class AssessmentListResponse(BaseModel):
    """评估列表响应。"""

    items: list[NursingAssessmentDTO]


class ObservationListResponse(BaseModel):
    """观察记录列表响应。"""

    items: list[NursingObservationDTO]


class MeasureListResponse(BaseModel):
    """护理措施列表响应。"""

    items: list[NursingMeasureDTO]
