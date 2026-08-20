"""Hospital Infection API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

# ---------------------------------------------------------------------------


class CreateInfectionCaseRequest(BaseModel):
    """创建感染病例请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    infection_type: str
    infection_site: str = ""
    pathogen: str = ""
    pathogen_code: str = ""
    is_multiresistant: bool = False
    notes: str = ""

    @field_validator("patient_id", "encounter_id", "infection_type")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("infection_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        valid = {
            "nosocomial",
            "community",
            "device_related",
            "surgical_site",
            "bloodstream",
            "urinary_tract",
            "respiratory",
            "other",
        }
        if v not in valid:
            raise ValueError(f"infection_type 必须是 {valid} 之一")
        return v


class UpdateInfectionCaseStatusRequest(BaseModel):
    """更新感染病例状态请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    action: str
    expected_version: int | None = None

    @field_validator("action")
    @classmethod
    def _valid_action(cls, v: str) -> str:
        valid = {"confirm", "start_treatment", "resolve", "rule_out"}
        if v not in valid:
            raise ValueError(f"action 必须是 {valid} 之一")
        return v


class InfectionCaseDTO(BaseModel):
    """感染病例响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    infection_type: str
    infection_site: str = ""
    pathogen: str = ""
    pathogen_code: str = ""
    is_multiresistant: bool = False
    status: str
    onset_time: str | None = None
    confirmed_time: str | None = None
    resolved_time: str | None = None
    notes: str = ""
    created_by: str = ""
    created_at: str
    updated_at: str
    version: int


class InfectionCaseListDTO(BaseModel):
    """感染病例列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[InfectionCaseDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateInfectionAlertRequest(BaseModel):
    """创建感染告警请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    case_id: str
    severity: str
    message: str

    @field_validator("patient_id", "case_id", "severity", "message")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("severity")
    @classmethod
    def _valid_severity(cls, v: str) -> str:
        valid = {"info", "warning", "critical"}
        if v not in valid:
            raise ValueError(f"severity 必须是 {valid} 之一")
        return v


class AcknowledgeAlertRequest(BaseModel):
    """确认/解决告警请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    expected_version: int | None = None


class InfectionAlertDTO(BaseModel):
    """感染告警响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    alert_id: str
    organization_id: str
    patient_id: str
    case_id: str
    severity: str
    message: str
    status: str
    acknowledged_by: str = ""
    resolved_by: str = ""
    resolved_at: str | None = None
    created_at: str
    version: int


class InfectionAlertListDTO(BaseModel):
    """感染告警列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[InfectionAlertDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateAntibioticRecordRequest(BaseModel):
    """创建抗菌药物记录请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    drug_name: str
    drug_code: str = ""
    dose: float = 0.0
    dose_unit: str = "mg"
    route: str = "iv"
    frequency: str = ""
    is_prophylactic: bool = False
    reason: str = ""
    case_id: str = ""

    @field_validator("patient_id", "encounter_id", "drug_name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("route")
    @classmethod
    def _valid_route(cls, v: str) -> str:
        valid = {"oral", "iv", "im", "topical", "other"}
        if v not in valid:
            raise ValueError(f"route 必须是 {valid} 之一")
        return v


class AntibioticRecordDTO(BaseModel):
    """抗菌药物记录响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    antibiotic_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    case_id: str = ""
    drug_name: str
    drug_code: str = ""
    dose: float = 0.0
    dose_unit: str = "mg"
    route: str
    frequency: str = ""
    start_time: str
    end_time: str | None = None
    is_prophylactic: bool = False
    reason: str = ""
    culture_result: str = ""
    de_escalated: bool = False
    notes: str = ""
    prescribed_by: str = ""
    created_at: str
    updated_at: str
    version: int


class AntibioticRecordListDTO(BaseModel):
    """抗菌药物记录列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[AntibioticRecordDTO]
    total_count: int


# ---------------------------------------------------------------------------


class InfectionErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
