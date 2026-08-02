"""M7 API 请求/响应 DTO。

患者管理、临床数据录入、批量导入、趋势查询、风险评估。
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Import from parent dto module
from .dto import EvidenceItemDTO, MissingDataItemDTO

# ---------------------------------------------------------------------------
# Patient Record
# ---------------------------------------------------------------------------


class CreatePatientRequest(BaseModel):
    """创建患者请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str
    metadata: dict[str, str] = {}

    @field_validator("organization_id", "facility_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class PatientRecordDTO(BaseModel):
    """患者记录响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str
    patient_id: str
    status: str
    created_at: str
    archived_at: str | None = None
    metadata: dict[str, str] = {}


class PatientListDTO(BaseModel):
    """患者列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patients: list[PatientRecordDTO]
    total_count: int
    next_cursor: str | None = None


# ---------------------------------------------------------------------------
# Encounter Record
# ---------------------------------------------------------------------------


class CreateEncounterRequest(BaseModel):
    """创建住院记录请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str
    care_unit_code: str = ""
    admitted_at: datetime | None = None

    @field_validator("organization_id", "facility_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("admitted_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


class EncounterRecordDTO(BaseModel):
    """住院记录响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    status: str
    admitted_at: str
    discharged_at: str | None = None
    care_unit_code: str = ""
    created_at: str
    version: int


class EncounterListDTO(BaseModel):
    """住院记录列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    encounters: list[EncounterRecordDTO]
    total_count: int


class DischargeRequest(BaseModel):
    """出院请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    discharged_at: datetime | None = None

    @field_validator("organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("discharged_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


# ---------------------------------------------------------------------------
# Clinical Data
# ---------------------------------------------------------------------------


class ClinicalDataEntry(BaseModel):
    """单条临床数据录入。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    value: float | str
    unit: str = ""
    clinical_time: datetime
    source_code: str = "manual"

    @field_validator("code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("code 不能为空")
        return v

    @field_validator("clinical_time")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("clinical_time 必须为 timezone-aware")
        return v


class ClinicalDataRequest(BaseModel):
    """临床数据录入请求（支持单条和批量）。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    items: list[ClinicalDataEntry]

    @field_validator("organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("organization_id 不能为空")
        return v

    @field_validator("items")
    @classmethod
    def _non_empty_items(cls, v: list[ClinicalDataEntry]) -> list[ClinicalDataEntry]:
        if not v:
            raise ValueError("items 不能为空")
        return v


class ClinicalDataItemDTO(BaseModel):
    """临床数据记录响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    item_type: str
    code: str
    display_name: str
    value: float | str
    unit: str
    clinical_time: str
    available_at: str
    revision: int
    supersedes_item_id: str | None = None
    source_code: str
    data_quality: str


class ClinicalDataListDTO(BaseModel):
    """临床数据列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[ClinicalDataItemDTO]
    total_count: int


# ---------------------------------------------------------------------------
# Trends
# ---------------------------------------------------------------------------


class TrendPointDTO(BaseModel):
    """趋势数据点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    clinical_time: str
    available_at: str
    value: float | str
    unit: str
    data_quality: str
    revision: int


class TrendSeriesDTO(BaseModel):
    """单个指标的趋势序列。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    display_name: str
    unit: str
    points: list[TrendPointDTO]


class TrendsResponse(BaseModel):
    """趋势查询响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    encounter_id: str
    series: list[TrendSeriesDTO]


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------


class EvaluateRequest(BaseModel):
    """风险评估请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    evaluation_time: datetime
    score_variant: str = "sofa_2_2025"
    correlation_id: str = ""

    @field_validator("organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("organization_id 不能为空")
        return v

    @field_validator("evaluation_time")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("evaluation_time 必须为 timezone-aware")
        return v


class ScoreComponentDTO(BaseModel):
    """评分子项。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    score: float | None = None
    max_score: float | None = None
    is_missing: bool = False
    observed_at: str | None = None
    value: float | None = None
    unit: str = ""


class EvaluationResponseDTO(BaseModel):
    """风险评估响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evaluation_id: str
    finding_id: str
    input_snapshot_hash: str
    score_total: float | None = None
    score_name: str = ""
    score_components: list[ScoreComponentDTO] = Field(default_factory=list[ScoreComponentDTO])
    severity: str
    result_status: str
    exclusion_reasons: list[str] = Field(default_factory=list[str])
    data_quality_flags: list[str] = Field(default_factory=list[str])
    evidence: list[EvidenceItemDTO] = Field(default_factory=list[EvidenceItemDTO])
    missing_data: list[MissingDataItemDTO] = Field(default_factory=list[MissingDataItemDTO])
    event_id: str = ""
    event_action: str = ""
    event_reason: str = ""
    deduplication_key: str = ""
    episode_key: str = ""
    event_version: int | None = None
    generated_task_id: str = ""
    warnings: list[str] = Field(default_factory=list[str])


# ---------------------------------------------------------------------------
# Import
# ---------------------------------------------------------------------------


class ImportPreviewResponse(BaseModel):
    """导入预览响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    import_id: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    duplicate_rows: int
    excluded_rows: int
    row_errors: list[str] = Field(default_factory=list[str])
    normalized_preview: list[dict[str, object]] = Field(default_factory=list[dict[str, object]])
    content_hash: str


class ImportConfirmRequest(BaseModel):
    """导入确认请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str

    @field_validator("organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("organization_id 不能为空")
        return v


class ImportConfirmResponse(BaseModel):
    """导入确认响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    import_id: str
    written_count: int
    skipped_count: int
    message: str


# ---------------------------------------------------------------------------
# Common
# ---------------------------------------------------------------------------


class M7ErrorResponse(BaseModel):
    """M7 错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
    line_number: int | None = None
