"""TDM API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

# ---------------------------------------------------------------------------


class CreateTdmRecordRequest(BaseModel):
    """创建 TDM 记录请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    drug_name: str
    drug_code: str = ""
    dosage: float = 0.0
    dosage_unit: str = "mg"
    route: str = ""
    notes: str = ""

    @field_validator("patient_id", "encounter_id", "drug_name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class UpdateTdmRecordStatusRequest(BaseModel):
    """更新 TDM 记录状态请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    action: str
    expected_version: int | None = None

    @field_validator("action")
    @classmethod
    def _valid_action(cls, v: str) -> str:
        valid = {"collect", "analyze", "review", "cancel"}
        if v not in valid:
            raise ValueError(f"action 必须是 {valid} 之一")
        return v


class TdmRecordDTO(BaseModel):
    """TDM 记录响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    drug_name: str
    drug_code: str = ""
    dosage: float = 0.0
    dosage_unit: str = "mg"
    route: str = ""
    status: str
    collection_time: str | None = None
    analysis_time: str | None = None
    notes: str = ""
    created_by: str = ""
    created_at: str
    updated_at: str
    version: int


class TdmRecordListDTO(BaseModel):
    """TDM 记录列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[TdmRecordDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateTdmScheduleRequest(BaseModel):
    """创建 TDM 监测计划请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    drug_name: str
    drug_code: str = ""
    frequency: str = "once"
    target_trough: float | None = None
    target_peak: float | None = None
    concentration_unit: str = "mg/L"
    notes: str = ""

    @field_validator("patient_id", "drug_name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("frequency")
    @classmethod
    def _valid_frequency(cls, v: str) -> str:
        valid = {"once", "daily", "every_other_day", "weekly", "custom"}
        if v not in valid:
            raise ValueError(f"frequency 必须是 {valid} 之一")
        return v


class ToggleTdmScheduleRequest(BaseModel):
    """切换 TDM 计划状态请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    activate: bool
    expected_version: int | None = None


class TdmScheduleDTO(BaseModel):
    """TDM 监测计划响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schedule_id: str
    organization_id: str
    patient_id: str
    drug_name: str
    drug_code: str = ""
    frequency: str
    target_trough: float | None = None
    target_peak: float | None = None
    concentration_unit: str = "mg/L"
    is_active: bool
    start_date: str
    end_date: str | None = None
    notes: str = ""
    created_by: str = ""
    created_at: str
    updated_at: str
    version: int


class TdmScheduleListDTO(BaseModel):
    """TDM 监测计划列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[TdmScheduleDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateTdmAlertRequest(BaseModel):
    """创建 TDM 告警请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    record_id: str
    patient_id: str = ""
    drug_name: str
    severity: str
    message: str
    measured_value: float | None = None
    target_range_low: float | None = None
    target_range_high: float | None = None
    concentration_unit: str = "mg/L"

    @field_validator("patient_id", "record_id", "drug_name", "severity", "message")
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
    """确认告警请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    expected_version: int | None = None


class TdmAlertDTO(BaseModel):
    """TDM 告警响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    alert_id: str
    organization_id: str
    patient_id: str
    record_id: str
    patient_id: str = ""
    drug_name: str
    severity: str
    message: str
    measured_value: float | None = None
    target_range_low: float | None = None
    target_range_high: float | None = None
    concentration_unit: str = "mg/L"
    status: str
    acknowledged_by: str = ""
    resolved_by: str = ""
    resolved_at: str | None = None
    created_at: str
    version: int


class TdmAlertListDTO(BaseModel):
    """TDM 告警列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[TdmAlertDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateConcentrationResultRequest(BaseModel):
    """创建浓度检测结果请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    patient_id: str = ""
    drug_name: str
    concentration: float
    concentration_unit: str = "mg/L"
    sample_type: str = ""
    reference_range_low: float | None = None
    reference_range_high: float | None = None
    analysis_method: str = ""

    @field_validator("record_id", "drug_name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class TdmConcentrationResultDTO(BaseModel):
    """浓度检测结果响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    result_id: str
    record_id: str
    organization_id: str
    drug_name: str
    concentration: float
    concentration_unit: str = "mg/L"
    sample_type: str = ""
    reference_range_low: float | None = None
    reference_range_high: float | None = None
    is_within_range: bool | None = None
    analysis_method: str = ""
    created_at: str


class TdmConcentrationResultListDTO(BaseModel):
    """浓度结果列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[TdmConcentrationResultDTO]


# ---------------------------------------------------------------------------


class TdmErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
