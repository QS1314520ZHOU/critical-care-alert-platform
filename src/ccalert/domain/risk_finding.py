"""风险发现：扫描器的纯计算输出。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .enums import AlertDomain, AlertSeverity, DataQuality, ObservationCategory, Priority, SourceType


class EvidenceItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    display_name: str
    value_number: float | None = None
    value_text: str | None = None
    unit: str = ""
    observed_at: datetime
    source_system: str = ""
    source_record_id: str = ""
    data_quality: DataQuality = DataQuality.VALID
    threshold_operator: str | None = None
    threshold_value: float | None = None
    rationale: str = ""

    @field_validator("observed_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("observed_at 必须为 timezone-aware datetime")
        return v


class MissingDataItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    display_name: str
    category: ObservationCategory
    reason: str = "missing"
    expected_within_hours: float | None = None
    impact: str = ""


class RiskFinding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    # 标识
    finding_id: str
    schema_version: str = "1.0"

    # 规则标识
    rule_id: str
    rule_version: str

    # 扫描器来源
    scanner_name: str
    scanner_version: str = ""

    # 事件分类
    event_type: str
    event_domain: AlertDomain

    # 严重度与优先级
    severity: AlertSeverity
    priority: Priority

    # 概率/评分（可选，确定性阈值规则不伪造）
    probability: float | None = None
    score_value: float | None = None
    score_name: str | None = None
    score_scale_min: float | None = None
    score_scale_max: float | None = None
    confidence: float | None = None

    # 风险窗口
    risk_window_hours: float

    # 证据
    evidence: list[EvidenceItem] = []
    missing_data: list[MissingDataItem] = []
    recommended_assessments: list[str] = []
    recommended_actions: list[str] = []

    # 来源
    source_type: SourceType = SourceType.RULE

    # 时间
    generated_at: datetime

    @field_validator("finding_id", "rule_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("probability", "confidence")
    @classmethod
    def _range_0_1(cls, v: float | None) -> float | None:
        if v is not None and not (0.0 <= v <= 1.0):
            raise ValueError("probability/confidence 必须在 0~1 范围内")
        return v

    @field_validator("generated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("generated_at 必须为 timezone-aware datetime")
        return v
