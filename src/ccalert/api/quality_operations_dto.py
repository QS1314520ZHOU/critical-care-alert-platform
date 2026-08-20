"""M10 质量与运营分析 API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Quality Indicator
# ---------------------------------------------------------------------------


class CreateIndicatorRequest(BaseModel):
    """创建质量指标请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    indicator_type: str
    name: str = ""
    value: float = 0.0
    target_value: float | None = None
    unit: str = ""
    period: str = "monthly"
    department_code: str = ""
    facility_id: str = ""
    numerator: int = 0
    denominator: int = 0

    @field_validator("indicator_type")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class UpdateIndicatorRequest(BaseModel):
    """更新质量指标请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str | None = None
    value: float | None = None
    target_value: float | None = None
    unit: str | None = None


class QualityIndicatorDTO(BaseModel):
    """质量指标响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    indicator_id: str
    organization_id: str
    indicator_type: str
    name: str
    value: float
    target_value: float | None = None
    unit: str
    period: str
    department_code: str
    facility_id: str
    period_start: str
    period_end: str
    numerator: int
    denominator: int
    previous_value: float | None = None
    trend: str
    created_at: str
    updated_at: str


class QualityIndicatorListDTO(BaseModel):
    """质量指标列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[QualityIndicatorDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# SLA Metrics
# ---------------------------------------------------------------------------


class CreateSlaMetricRequest(BaseModel):
    """创建 SLA 指标请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    metric_name: str = ""
    sla_target_minutes: float = 30.0
    department_code: str = ""


class SlaMetricsDTO(BaseModel):
    """SLA 指标响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    metric_id: str
    organization_id: str
    metric_name: str
    avg_acknowledge_minutes: float
    avg_assessment_minutes: float
    avg_resolution_minutes: float
    p90_acknowledge_minutes: float
    p90_assessment_minutes: float
    p90_resolution_minutes: float
    sla_target_minutes: float
    sla_compliance_rate: float
    total_events: int
    compliant_events: int
    breached_events: int
    escalation_count: int
    escalation_rate: float
    period_start: str
    period_end: str
    department_code: str
    created_at: str


class SlaMetricsListDTO(BaseModel):
    """SLA 指标列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[SlaMetricsDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Rule Effect Analysis
# ---------------------------------------------------------------------------


class CreateRuleEffectRequest(BaseModel):
    """创建规则效果分析请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    rule_version: str
    rule_name: str = ""
    total_evaluations: int = 0
    total_events_generated: int = 0
    true_positives: int = 0
    false_positives: int = 0
    true_negatives: int = 0
    false_negatives: int = 0

    @field_validator("rule_id", "rule_version")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class RuleEffectAnalysisDTO(BaseModel):
    """规则效果分析响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    analysis_id: str
    organization_id: str
    rule_id: str
    rule_version: str
    rule_name: str
    total_evaluations: int
    total_events_generated: int
    events_per_evaluation: float
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    sensitivity: float
    specificity: float
    ppv: float
    npv: float
    gold_standard_pass: int
    gold_standard_fail: int
    gold_standard_accuracy: float
    period_start: str
    period_end: str
    created_at: str


class RuleEffectAnalysisListDTO(BaseModel):
    """规则效果分析列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[RuleEffectAnalysisDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# False Positive Analysis
# ---------------------------------------------------------------------------


class CreateFalsePositiveRequest(BaseModel):
    """创建误报分析请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    false_positive_count: int = 0
    false_positive_rate: float = 0.0
    missed_event_count: int = 0
    missed_event_rate: float = 0.0
    dismissed_as_fp: int = 0
    cancelled_data_error: int = 0
    data_error_events: int = 0
    missing_data_events: int = 0
    top_fp_reasons: list[dict[str, Any]] = Field(default_factory=list)
    top_missed_reasons: list[dict[str, Any]] = Field(default_factory=list)


class FalsePositiveAnalysisDTO(BaseModel):
    """误报分析响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    analysis_id: str
    organization_id: str
    false_positive_count: int
    false_positive_rate: float
    missed_event_count: int
    missed_event_rate: float
    dismissed_as_fp: int
    cancelled_data_error: int
    data_error_events: int
    missing_data_events: int
    top_fp_reasons: list[dict[str, Any]]
    top_missed_reasons: list[dict[str, Any]]
    period_start: str
    period_end: str
    created_at: str


class FalsePositiveAnalysisListDTO(BaseModel):
    """误报分析列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[FalsePositiveAnalysisDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Department Comparison
# ---------------------------------------------------------------------------


class CreateDepartmentComparisonRequest(BaseModel):
    """创建科室对比请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    departments: list[dict[str, Any]] = Field(default_factory=list)
    sort_by: str = "event_count"


class DepartmentComparisonDTO(BaseModel):
    """科室对比响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    comparison_id: str
    organization_id: str
    departments: list[dict[str, Any]]
    sort_by: str
    period_start: str
    period_end: str
    created_at: str


class DepartmentComparisonListDTO(BaseModel):
    """科室对比列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[DepartmentComparisonDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Operation Report
# ---------------------------------------------------------------------------


class CreateReportRequest(BaseModel):
    """创建运营报表请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    report_type: str = "comprehensive"
    period: str = "monthly"
    total_events: int = 0
    open_events: int = 0
    resolved_events: int = 0
    avg_resolution_minutes: float = 0.0
    sla_compliance_rate: float = 0.0


class OperationReportDTO(BaseModel):
    """运营报表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    report_id: str
    organization_id: str
    report_type: str
    total_events: int
    open_events: int
    resolved_events: int
    avg_resolution_minutes: float
    total_alerts: int
    acknowledged_alerts: int
    escalated_alerts: int
    sla_compliance_rate: float
    ai_inference_count: int
    ai_confidence_avg: float
    ai_override_rate: float
    period_start: str
    period_end: str
    period: str
    created_at: str


class OperationReportListDTO(BaseModel):
    """运营报表列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[OperationReportDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


class DashboardSummaryDTO(BaseModel):
    """仪表盘汇总响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_indicators: int = 0
    total_sla_metrics: int = 0
    total_reports: int = 0
    avg_sla_compliance: float = 0.0
    total_events: int = 0
    total_resolved_events: int = 0
    indicators: list[dict[str, Any]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------


class QualityErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
