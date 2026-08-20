"""科研支持领域模型。

覆盖：
- ResearchTopic: 研究课题
- ResearchRecommendation: 科研推荐
- LiteratureReference: 文献引用
- ResearchStatus: 研究状态枚举
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ResearchStatus(StrEnum):
    """研究状态。"""

    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class RecommendationType(StrEnum):
    """推荐类型。"""

    TOPIC = "topic"
    METHOD = "method"
    ANALYSIS = "analysis"
    LITERATURE = "literature"
    COLLABORATION = "collaboration"


class LiteratureReference(BaseModel):
    """文献引用。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reference_id: str
    title: str
    authors: tuple[str, ...] = ()
    journal: str = ""
    year: int | None = None
    doi: str = ""
    pmid: str = ""
    abstract: str = ""
    relevance_score: float = 0.0
    tags: tuple[str, ...] = ()

    @field_validator("title")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title 不能为空")
        return v


class ResearchTopic(BaseModel):
    """研究课题聚合根。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    topic_id: str
    organization_id: str
    title: str
    description: str = ""
    status: ResearchStatus = ResearchStatus.DRAFT
    tags: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    patient_criteria: dict[str, Any] = Field(default_factory=dict)
    data_requirements: tuple[str, ...] = ()
    related_references: tuple[LiteratureReference, ...] = ()
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("title")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title 不能为空")
        return v

    @field_validator("organization_id")
    @classmethod
    def _org_non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("organization_id 不能为空")
        return v

    @field_validator("created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def activate(self) -> ResearchTopic:
        """激活课题。"""
        if self.status not in (ResearchStatus.DRAFT,):
            raise ValueError(f"当前状态 {self.status} 不允许激活")
        return self.model_copy(
            update={
                "status": ResearchStatus.ACTIVE,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def complete(self) -> ResearchTopic:
        """完成课题。"""
        if self.status != ResearchStatus.ACTIVE:
            raise ValueError(f"当前状态 {self.status} 不允许完成")
        return self.model_copy(
            update={
                "status": ResearchStatus.COMPLETED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def archive(self) -> ResearchTopic:
        """归档课题。"""
        if self.status not in (ResearchStatus.COMPLETED, ResearchStatus.ACTIVE):
            raise ValueError(f"当前状态 {self.status} 不允许归档")
        return self.model_copy(
            update={
                "status": ResearchStatus.ARCHIVED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


class ResearchRecommendation(BaseModel):
    """科研推荐。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    recommendation_id: str
    organization_id: str
    topic_id: str
    recommendation_type: RecommendationType
    title: str
    description: str = ""
    confidence: float = 0.0
    evidence: tuple[LiteratureReference, ...] = ()
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("title")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title 不能为空")
        return v

    @field_validator("confidence")
    @classmethod
    def _valid_confidence(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("confidence 必须在 0.0 到 1.0 之间")
        return v
