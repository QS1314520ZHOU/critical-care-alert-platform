"""院前急救衔接 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

# ------------------------------------------------------------------
# Request DTOs
# ------------------------------------------------------------------


class CreatePrehospitalCaseRequest(BaseModel):
    """创建院前急救病例请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_name: str
    chief_complaint: str
    ambulance_plate: str = ""
    ambulance_type: str = "basic"
    distance_km: float = 0.0
    eta_minutes: int = 0
    diagnosis: str = ""
    vital_signs: dict[str, object] = {}
    ecg_findings: str = ""
    medications_given: list[str] = []
    interventions: list[str] = []
    target_dept: str = ""
    patient_id: str = ""
    patient_age: int = 0
    patient_gender: str = ""

    @field_validator("patient_name", "chief_complaint")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class AddAlertRequest(BaseModel):
    """添加院前预警请求。"""

    model_config = ConfigDict(extra="forbid")

    severity: str  # info / warning / critical
    title: str
    detail: str = ""
    source: str = ""

    @field_validator("severity", "title")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class TransitionCaseRequest(BaseModel):
    """病例状态转换请求。"""

    model_config = ConfigDict(extra="forbid")

    target_status: str
    expected_version: int

    @field_validator("target_status")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class CheckItemRequest(BaseModel):
    """勾选转运清单项请求。"""

    model_config = ConfigDict(extra="forbid")

    item_id: str

    @field_validator("item_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


# ------------------------------------------------------------------
# Response DTOs
# ------------------------------------------------------------------


class ChecklistItemDTO(BaseModel):
    """清单项 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    item_id: str
    label: str
    status: str
    checked_by: str


class TransferChecklistDTO(BaseModel):
    """转运清单 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    checklist_id: str
    case_id: str
    items: list[ChecklistItemDTO]


class PrehospitalAlertDTO(BaseModel):
    """院前预警 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    alert_id: str
    case_id: str
    severity: str
    title: str
    detail: str
    source: str


class PrehospitalCaseDTO(BaseModel):
    """院前急救病例响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    case_id: str
    organization_id: str
    patient_id: str
    patient_name: str
    patient_age: int
    patient_gender: str
    chief_complaint: str
    ambulance_plate: str
    ambulance_type: str
    distance_km: float
    eta_minutes: int
    diagnosis: str
    vital_signs: dict[str, object]
    ecg_findings: str
    medications_given: list[str]
    interventions: list[str]
    target_dept: str
    target_bed: str
    status: str
    version: int
    alerts: list[PrehospitalAlertDTO]
    checklist: TransferChecklistDTO | None
    rrt_call_id: str


class PrehospitalStatsDTO(BaseModel):
    """统计数据 DTO。"""

    active_count: int
    arriving_soon: int


class PrehospitalCaseListResponse(BaseModel):
    """病例列表响应。"""

    items: list[PrehospitalCaseDTO]
