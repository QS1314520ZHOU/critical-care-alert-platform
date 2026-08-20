"""M12 科研推荐 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


class CreateTopicRequest(BaseModel):
    """创建研究课题请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    title: str
    description: str = ""
    tags: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()

    @field_validator("title")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("title 不能为空")
        return v


class CreateRecommendationRequest(BaseModel):
    """创建科研推荐请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    topic_id: str
    recommendation_type: str
    title: str
    description: str = ""
    confidence: float = 0.0

    @field_validator("topic_id", "title")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("recommendation_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        valid = {"topic", "method", "analysis", "literature", "collaboration"}
        if v not in valid:
            raise ValueError(f"recommendation_type 必须是 {valid} 之一")
        return v

    @field_validator("confidence")
    @classmethod
    def _valid_confidence(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("confidence 必须在 0.0 到 1.0 之间")
        return v


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------


class LiteratureReferenceDTO(BaseModel):
    """文献引用 DTO。"""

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


class ResearchTopicDTO(BaseModel):
    """研究课题 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    topic_id: str
    organization_id: str
    title: str
    description: str
    status: str
    tags: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    created_at: str
    updated_at: str
    version: int


class ResearchTopicListDTO(BaseModel):
    """课题列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[ResearchTopicDTO, ...]
    total_count: int
    limit: int
    offset: int


class ResearchRecommendationDTO(BaseModel):
    """科研推荐 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    recommendation_id: str
    organization_id: str
    topic_id: str
    recommendation_type: str
    title: str
    description: str
    confidence: float
    evidence: tuple[LiteratureReferenceDTO, ...] = ()
    created_at: str


class RecommendationListDTO(BaseModel):
    """推荐列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[ResearchRecommendationDTO, ...]
    total_count: int


class ResearchErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
