"""循证与科研支持领域模型。

覆盖：
- EvidenceRecord: 循证记录
- ResearchDataset: 科研数据集
- DataExportRequest: 数据导出请求
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EvidenceSource(StrEnum):
    """循证来源。"""

    GUIDELINE = "guideline"
    LITERATURE = "literature"
    CLINICAL_TOOL = "clinical_tool"
    LOCAL_DATA = "local_data"
    EXPERT_OPINION = "expert_opinion"
    OTHER = "other"


class EvidenceRecordStatus(StrEnum):
    """循证记录状态。"""

    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class ResearchDatasetStatus(StrEnum):
    """科研数据集状态。"""

    PREPARING = "preparing"
    READY = "ready"
    EXPORTING = "exporting"
    COMPLETED = "completed"
    FAILED = "failed"


class DataExportFormat(StrEnum):
    """数据导出格式。"""

    CSV = "csv"
    XLSX = "xlsx"
    JSON = "json"
    FHIR = "fhir"
    REDCAP = "redcap"


class DataExportStatus(StrEnum):
    """数据导出状态。"""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# EvidenceRecord
# ---------------------------------------------------------------------------


class EvidenceRecord(BaseModel):
    """循证记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_id: str
    organization_id: str
    title: str
    source_type: EvidenceSource
    source_ref: str = ""
    clinical_question: str = ""
    recommendation: str = ""
    strength_of_evidence: str = ""
    applicable_drugs: list[str] = Field(default_factory=list)
    applicable_conditions: list[str] = Field(default_factory=list)
    status: EvidenceRecordStatus = EvidenceRecordStatus.DRAFT
    version: str = "1.0"
    created_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version_num: int = 1

    @field_validator("evidence_id", "organization_id", "title")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def publish(self) -> EvidenceRecord:
        """发布。"""
        if self.status == EvidenceRecordStatus.PUBLISHED:
            return self
        return self.model_copy(
            update={
                "status": EvidenceRecordStatus.PUBLISHED,
                "updated_at": datetime.now(UTC),
                "version_num": self.version_num + 1,
            }
        )

    def archive(self) -> EvidenceRecord:
        """归档。"""
        if self.status == EvidenceRecordStatus.ARCHIVED:
            return self
        return self.model_copy(
            update={
                "status": EvidenceRecordStatus.ARCHIVED,
                "updated_at": datetime.now(UTC),
                "version_num": self.version_num + 1,
            }
        )

    def update_content(
        self,
        title: str | None = None,
        clinical_question: str | None = None,
        recommendation: str | None = None,
        strength_of_evidence: str | None = None,
    ) -> EvidenceRecord:
        """更新内容（仅 DRAFT 状态）。"""
        if self.status != EvidenceRecordStatus.DRAFT:
            raise ValueError("只有 DRAFT 状态可以更新内容")
        updates: dict[str, Any] = {"updated_at": datetime.now(UTC), "version_num": self.version_num + 1}
        if title is not None:
            updates["title"] = title
        if clinical_question is not None:
            updates["clinical_question"] = clinical_question
        if recommendation is not None:
            updates["recommendation"] = recommendation
        if strength_of_evidence is not None:
            updates["strength_of_evidence"] = strength_of_evidence
        return self.model_copy(update=updates)


# ---------------------------------------------------------------------------
# ResearchDataset
# ---------------------------------------------------------------------------


class ResearchDataset(BaseModel):
    """科研数据集。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    dataset_id: str
    organization_id: str
    name: str
    description: str = ""
    criteria: dict[str, Any] = Field(default_factory=dict)
    patient_count: int = 0
    status: ResearchDatasetStatus = ResearchDatasetStatus.PREPARING
    created_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("dataset_id", "organization_id", "name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def mark_ready(self, patient_count: int) -> ResearchDataset:
        """标记为就绪。"""
        return self.model_copy(
            update={
                "status": ResearchDatasetStatus.READY,
                "patient_count": patient_count,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def mark_exporting(self) -> ResearchDataset:
        """标记为导出中。"""
        return self.model_copy(
            update={
                "status": ResearchDatasetStatus.EXPORTING,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def mark_completed(self) -> ResearchDataset:
        """标记为完成。"""
        return self.model_copy(
            update={
                "status": ResearchDatasetStatus.COMPLETED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def mark_failed(self) -> ResearchDataset:
        """标记为失败。"""
        return self.model_copy(
            update={
                "status": ResearchDatasetStatus.FAILED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


# ---------------------------------------------------------------------------
# DataExportRequest
# ---------------------------------------------------------------------------


class DataExportRequest(BaseModel):
    """数据导出请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    export_id: str
    organization_id: str
    dataset_id: str
    format: DataExportFormat
    include_fields: list[str] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)
    status: DataExportStatus = DataExportStatus.PENDING
    file_path: str = ""
    file_size: int = 0
    error_message: str = ""
    requested_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
    version: int = 1

    @field_validator("export_id", "organization_id", "dataset_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "completed_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def start_processing(self) -> DataExportRequest:
        """开始处理。"""
        return self.model_copy(
            update={
                "status": DataExportStatus.PROCESSING,
                "version": self.version + 1,
            }
        )

    def complete(self, file_path: str, file_size: int) -> DataExportRequest:
        """完成导出。"""
        return self.model_copy(
            update={
                "status": DataExportStatus.COMPLETED,
                "file_path": file_path,
                "file_size": file_size,
                "completed_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def fail(self, error_message: str) -> DataExportRequest:
        """标记失败。"""
        return self.model_copy(
            update={
                "status": DataExportStatus.FAILED,
                "error_message": error_message,
                "completed_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )
