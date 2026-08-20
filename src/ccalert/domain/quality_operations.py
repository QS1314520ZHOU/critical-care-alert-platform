"""M10 质量与运营分析领域模型。

覆盖：
- QualityIndicator: 临床质量指标
- SlaMetrics: SLA 监控指标
- RuleEffectAnalysis: 规则效果分析
- FalsePositiveAnalysis: 误报/漏报分析
- DepartmentComparison: 科室对比分析
- OperationReport: 运营报表
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class QualityIndicatorType(StrEnum):
    """质量指标类型。"""

    MORTALITY = "mortality"
    ICU_READMISSION = "icu_readmission"
    ALARM_FATIGUE = "alarm_fatigue"
    RESPONSE_TIME = "response_time"
    FALSE_POSITIVE_RATE = "false_positive_rate"
    DATA_QUALITY_SCORE = "data_quality_score"
    SLA_COMPLIANCE = "sla_compliance"
    ALERT_ACKNOWLEDGMENT = "alert_acknowledgment"
    INTERVENTION_TIMELINESS = "intervention_timeliness"
    ESCALATION_RATE = "escalation_rate"


class ReportPeriod(StrEnum):
    """报表周期。"""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


class QualityIndicator(BaseModel):
    """临床质量指标。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    indicator_id: str
    organization_id: str
    indicator_type: QualityIndicatorType
    name: str = ""
    value: float = 0.0
    target_value: float | None = None
    unit: str = ""
    period: ReportPeriod = ReportPeriod.MONTHLY
    department_code: str = ""
    facility_id: str = ""

    # 时间范围
    period_start: datetime = Field(default_factory=lambda: datetime.now(UTC))
    period_end: datetime = Field(default_factory=lambda: datetime.now(UTC))

    # 分母
    numerator: int = 0
    denominator: int = 0

    # 趋势
    previous_value: float | None = None
    trend: str = ""  # improving, stable, declining

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("indicator_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class SlaMetrics(BaseModel):
    """SLA 监控指标。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    metric_id: str
    organization_id: str
    metric_name: str = ""

    # 响应时间
    avg_acknowledge_minutes: float = 0.0
    avg_assessment_minutes: float = 0.0
    avg_resolution_minutes: float = 0.0
    p90_acknowledge_minutes: float = 0.0
    p90_assessment_minutes: float = 0.0
    p90_resolution_minutes: float = 0.0

    # SLA 达标率
    sla_target_minutes: float = 30.0
    sla_compliance_rate: float = 0.0
    total_events: int = 0
    compliant_events: int = 0
    breached_events: int = 0

    # 超时升级
    escalation_count: int = 0
    escalation_rate: float = 0.0

    # 时间范围
    period_start: datetime = Field(default_factory=lambda: datetime.now(UTC))
    period_end: datetime = Field(default_factory=lambda: datetime.now(UTC))

    # 分部门
    department_code: str = ""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("metric_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class RuleEffectAnalysis(BaseModel):
    """规则效果分析。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    analysis_id: str
    organization_id: str
    rule_id: str
    rule_version: str
    rule_name: str = ""

    # 生成统计
    total_evaluations: int = 0
    total_events_generated: int = 0
    events_per_evaluation: float = 0.0

    # 灵敏度分析
    true_positives: int = 0
    false_positives: int = 0
    true_negatives: int = 0
    false_negatives: int = 0
    sensitivity: float = 0.0
    specificity: float = 0.0
    ppv: float = 0.0  # positive predictive value
    npv: float = 0.0  # negative predictive value

    # 金标准对比
    gold_standard_pass: int = 0
    gold_standard_fail: int = 0
    gold_standard_accuracy: float = 0.0

    # 时间范围
    period_start: datetime = Field(default_factory=lambda: datetime.now(UTC))
    period_end: datetime = Field(default_factory=lambda: datetime.now(UTC))

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("analysis_id", "organization_id", "rule_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class FalsePositiveAnalysis(BaseModel):
    """误报/漏报分析。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    analysis_id: str
    organization_id: str

    # 误报
    false_positive_count: int = 0
    false_positive_rate: float = 0.0
    top_fp_reasons: list[dict[str, Any]] = Field(default_factory=list)

    # 漏报
    missed_event_count: int = 0
    missed_event_rate: float = 0.0
    top_missed_reasons: list[dict[str, Any]] = Field(default_factory=list)

    # 关键误报场景
    dismissed_as_fp: int = 0
    cancelled_data_error: int = 0

    # 数据质量导致
    data_error_events: int = 0
    missing_data_events: int = 0

    # 时间范围
    period_start: datetime = Field(default_factory=lambda: datetime.now(UTC))
    period_end: datetime = Field(default_factory=lambda: datetime.now(UTC))

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("analysis_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class DepartmentComparison(BaseModel):
    """科室对比分析。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    comparison_id: str
    organization_id: str

    # 科室列表
    departments: list[dict[str, Any]] = Field(default_factory=list)
    # 每个科室: {code, name, event_count, avg_response_min, sla_rate, false_positive_rate}

    # 排序字段
    sort_by: str = "event_count"

    # 时间范围
    period_start: datetime = Field(default_factory=lambda: datetime.now(UTC))
    period_end: datetime = Field(default_factory=lambda: datetime.now(UTC))

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("comparison_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class OperationReport(BaseModel):
    """运营报表汇总。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    report_id: str
    organization_id: str
    report_type: str = "comprehensive"  # comprehensive, sla, quality, rule_effect

    # 事件统计
    total_events: int = 0
    open_events: int = 0
    resolved_events: int = 0
    avg_resolution_minutes: float = 0.0

    # 告警统计
    total_alerts: int = 0
    acknowledged_alerts: int = 0
    escalated_alerts: int = 0

    # SLA
    sla_compliance_rate: float = 0.0

    # 质量指标
    quality_indicators: list[dict[str, Any]] = Field(default_factory=list)

    # AI 统计
    ai_inference_count: int = 0
    ai_confidence_avg: float = 0.0
    ai_override_rate: float = 0.0

    # 时间范围
    period_start: datetime = Field(default_factory=lambda: datetime.now(UTC))
    period_end: datetime = Field(default_factory=lambda: datetime.now(UTC))
    period: ReportPeriod = ReportPeriod.MONTHLY

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("report_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v
