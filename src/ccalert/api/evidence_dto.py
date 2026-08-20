"""Evidence & Research API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------


class CreateEvidenceRecordRequest(BaseModel):
    """创建循证记录请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str
    source_type: str
    source_ref: str = ""
    clinical_question: str = ""
    recommendation: str = ""
    strength_of_evidence: str = ""

    @field_validator("title")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title 不能为空")
        return v

    @field_validator("source_type")
    @classmethod
    def _valid_source_type(cls, v: str) -> str:
        valid = {"guideline", "literature", "clinical_tool", "local_data", "expert_opinion", "other"}
        if v not in valid:
            raise ValueError(f"source_type 必须是 {valid} 之一")
        return v


class UpdateEvidenceRecordRequest(BaseModel):
    """更新循证记录请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str | None = None
    clinical_question: str | None = None
    recommendation: str | None = None
    strength_of_evidence: str | None = None
    expected_version: int | None = None


class EvidenceRecordDTO(BaseModel):
    """循证记录响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    organization_id: str
    title: str
    source_type: str
    source_ref: str = ""
    clinical_question: str = ""
    recommendation: str = ""
    strength_of_evidence: str = ""
    applicable_drugs: list[str] = Field(default_factory=list)
    applicable_conditions: list[str] = Field(default_factory=list)
    status: str
    version: str
    created_by: str = ""
    created_at: str
    updated_at: str
    version_num: int


class EvidenceRecordListDTO(BaseModel):
    """循证记录列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[EvidenceRecordDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateDatasetRequest(BaseModel):
    """创建科研数据集请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    description: str = ""
    criteria: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name 不能为空")
        return v


class PrepareDatasetRequest(BaseModel):
    """准备数据集请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_count: int = 0


class ResearchDatasetDTO(BaseModel):
    """科研数据集响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    dataset_id: str
    organization_id: str
    name: str
    description: str = ""
    criteria: dict[str, Any] = Field(default_factory=dict)
    patient_count: int = 0
    status: str
    created_by: str = ""
    created_at: str
    updated_at: str
    version: int


class ResearchDatasetListDTO(BaseModel):
    """科研数据集列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[ResearchDatasetDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateExportRequest(BaseModel):
    """创建数据导出请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    dataset_id: str
    format: str
    include_fields: list[str] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("dataset_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("dataset_id 不能为空")
        return v

    @field_validator("format")
    @classmethod
    def _valid_format(cls, v: str) -> str:
        valid = {"csv", "xlsx", "json", "fhir", "redcap"}
        if v not in valid:
            raise ValueError(f"format 必须是 {valid} 之一")
        return v


class DataExportRequestDTO(BaseModel):
    """数据导出请求响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    export_id: str
    organization_id: str
    dataset_id: str
    format: str
    include_fields: list[str] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)
    status: str
    file_path: str = ""
    file_size: int = 0
    error_message: str = ""
    requested_by: str = ""
    created_at: str
    completed_at: str | None = None
    version: int


class DataExportRequestListDTO(BaseModel):
    """数据导出请求列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[DataExportRequestDTO]
    total_count: int


# ---------------------------------------------------------------------------


class EvidenceErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
