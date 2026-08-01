"""评分结果模型。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from ..enums import DataQuality


class ScoreComponent(BaseModel):
    """单个分项结果。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    raw_value: float | None = None
    raw_unit: str = ""
    canonical_value: float | None = None
    canonical_unit: str = ""
    observed_at: datetime | None = None
    source_record_id: str = ""
    score_points: float = 0.0
    is_missing: bool = False
    is_stale: bool = False
    unit_source: str = ""  # reported, configured
    conversion_rule_id: str = ""
    data_quality: DataQuality = DataQuality.VALID

    @field_validator("observed_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


class ScoreResult(BaseModel):
    """评分结果。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    score_name: str
    rulepack_version: str
    window_spec_id: str
    evaluation_time: datetime
    total_score: float | None = None
    result_status: str  # complete, partial, insufficient
    completeness: float  # 0.0 ~ 1.0
    components: list[ScoreComponent]
    missing_items: list[str] = []
    data_quality_issues: list[str] = []
    schema_version: str = "1.0"
    is_estimated: bool = False  # FiO2 等是否为估算值
    confidence: str = "high"  # high, medium, low

    @field_validator("evaluation_time")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("evaluation_time 必须为 timezone-aware")
        return v

    @field_validator("completeness")
    @classmethod
    def _range(cls, v: float) -> float:
        if not (0.0 <= v <= 1.0):
            raise ValueError("completeness 必须在 0~1 范围内")
        return v

    @field_validator("result_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        if v not in {"complete", "partial", "insufficient"}:
            raise ValueError("result_status 必须是 complete/partial/insufficient")
        return v
