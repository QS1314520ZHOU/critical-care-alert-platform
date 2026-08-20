"""M10 质量与运营分析 API Router。

端点：
- POST /api/v1/quality/indicators — 创建质量指标
- GET /api/v1/quality/indicators — 质量指标列表
- GET /api/v1/quality/indicators/{indicator_id} — 质量指标详情
- PUT /api/v1/quality/indicators/{indicator_id} — 更新质量指标
- POST /api/v1/quality/sla-metrics — 创建 SLA 指标
- GET /api/v1/quality/sla-metrics — SLA 指标列表
- GET /api/v1/quality/sla-metrics/{metric_id} — SLA 指标详情
- POST /api/v1/quality/rule-effect — 创建规则效果分析
- GET /api/v1/quality/rule-effect — 规则效果分析列表
- POST /api/v1/quality/false-positive — 创建误报分析
- GET /api/v1/quality/false-positive — 误报分析列表
- POST /api/v1/quality/department-comparison — 创建科室对比
- GET /api/v1/quality/department-comparison — 科室对比列表
- POST /api/v1/quality/reports — 创建运营报表
- GET /api/v1/quality/reports — 运营报表列表
- GET /api/v1/quality/reports/{report_id} — 运营报表详情
- GET /api/v1/quality/dashboard — 仪表盘汇总
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.quality_operations_service import QualityOperationsService
from .deps import CurrentActor, get_current_actor
from .quality_operations_dto import (
    CreateDepartmentComparisonRequest,
    CreateFalsePositiveRequest,
    CreateIndicatorRequest,
    CreateReportRequest,
    CreateRuleEffectRequest,
    CreateSlaMetricRequest,
    DashboardSummaryDTO,
    DepartmentComparisonDTO,
    DepartmentComparisonListDTO,
    FalsePositiveAnalysisDTO,
    FalsePositiveAnalysisListDTO,
    OperationReportDTO,
    OperationReportListDTO,
    QualityErrorResponse,
    QualityIndicatorDTO,
    QualityIndicatorListDTO,
    RuleEffectAnalysisDTO,
    RuleEffectAnalysisListDTO,
    SlaMetricsDTO,
    SlaMetricsListDTO,
    UpdateIndicatorRequest,
)

router = APIRouter(prefix="/api/v1/quality")


def _get_service(request: Request) -> QualityOperationsService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.quality_operations_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=QualityErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _indicator_to_dto(i: Any) -> QualityIndicatorDTO:
    return QualityIndicatorDTO(
        indicator_id=i.indicator_id,
        organization_id=i.organization_id,
        indicator_type=i.indicator_type.value,
        name=i.name,
        value=i.value,
        target_value=i.target_value,
        unit=i.unit,
        period=i.period.value,
        department_code=i.department_code,
        facility_id=i.facility_id,
        period_start=i.period_start.isoformat(),
        period_end=i.period_end.isoformat(),
        numerator=i.numerator,
        denominator=i.denominator,
        previous_value=i.previous_value,
        trend=i.trend,
        created_at=i.created_at.isoformat(),
        updated_at=i.updated_at.isoformat(),
    )


def _sla_to_dto(m: Any) -> SlaMetricsDTO:
    return SlaMetricsDTO(
        metric_id=m.metric_id,
        organization_id=m.organization_id,
        metric_name=m.metric_name,
        avg_acknowledge_minutes=m.avg_acknowledge_minutes,
        avg_assessment_minutes=m.avg_assessment_minutes,
        avg_resolution_minutes=m.avg_resolution_minutes,
        p90_acknowledge_minutes=m.p90_acknowledge_minutes,
        p90_assessment_minutes=m.p90_assessment_minutes,
        p90_resolution_minutes=m.p90_resolution_minutes,
        sla_target_minutes=m.sla_target_minutes,
        sla_compliance_rate=m.sla_compliance_rate,
        total_events=m.total_events,
        compliant_events=m.compliant_events,
        breached_events=m.breached_events,
        escalation_count=m.escalation_count,
        escalation_rate=m.escalation_rate,
        period_start=m.period_start.isoformat(),
        period_end=m.period_end.isoformat(),
        department_code=m.department_code,
        created_at=m.created_at.isoformat(),
    )


def _rule_effect_to_dto(a: Any) -> RuleEffectAnalysisDTO:
    return RuleEffectAnalysisDTO(
        analysis_id=a.analysis_id,
        organization_id=a.organization_id,
        rule_id=a.rule_id,
        rule_version=a.rule_version,
        rule_name=a.rule_name,
        total_evaluations=a.total_evaluations,
        total_events_generated=a.total_events_generated,
        events_per_evaluation=a.events_per_evaluation,
        true_positives=a.true_positives,
        false_positives=a.false_positives,
        true_negatives=a.true_negatives,
        false_negatives=a.false_negatives,
        sensitivity=a.sensitivity,
        specificity=a.specificity,
        ppv=a.ppv,
        npv=a.npv,
        gold_standard_pass=a.gold_standard_pass,
        gold_standard_fail=a.gold_standard_fail,
        gold_standard_accuracy=a.gold_standard_accuracy,
        period_start=a.period_start.isoformat(),
        period_end=a.period_end.isoformat(),
        created_at=a.created_at.isoformat(),
    )


def _false_positive_to_dto(a: Any) -> FalsePositiveAnalysisDTO:
    return FalsePositiveAnalysisDTO(
        analysis_id=a.analysis_id,
        organization_id=a.organization_id,
        false_positive_count=a.false_positive_count,
        false_positive_rate=a.false_positive_rate,
        missed_event_count=a.missed_event_count,
        missed_event_rate=a.missed_event_rate,
        dismissed_as_fp=a.dismissed_as_fp,
        cancelled_data_error=a.cancelled_data_error,
        data_error_events=a.data_error_events,
        missing_data_events=a.missing_data_events,
        top_fp_reasons=a.top_fp_reasons,
        top_missed_reasons=a.top_missed_reasons,
        period_start=a.period_start.isoformat(),
        period_end=a.period_end.isoformat(),
        created_at=a.created_at.isoformat(),
    )


def _comparison_to_dto(c: Any) -> DepartmentComparisonDTO:
    return DepartmentComparisonDTO(
        comparison_id=c.comparison_id,
        organization_id=c.organization_id,
        departments=c.departments,
        sort_by=c.sort_by,
        period_start=c.period_start.isoformat(),
        period_end=c.period_end.isoformat(),
        created_at=c.created_at.isoformat(),
    )


def _report_to_dto(r: Any) -> OperationReportDTO:
    return OperationReportDTO(
        report_id=r.report_id,
        organization_id=r.organization_id,
        report_type=r.report_type,
        total_events=r.total_events,
        open_events=r.open_events,
        resolved_events=r.resolved_events,
        avg_resolution_minutes=r.avg_resolution_minutes,
        total_alerts=r.total_alerts,
        acknowledged_alerts=r.acknowledged_alerts,
        escalated_alerts=r.escalated_alerts,
        sla_compliance_rate=r.sla_compliance_rate,
        ai_inference_count=r.ai_inference_count,
        ai_confidence_avg=r.ai_confidence_avg,
        ai_override_rate=r.ai_override_rate,
        period_start=r.period_start.isoformat(),
        period_end=r.period_end.isoformat(),
        period=r.period.value,
        created_at=r.created_at.isoformat(),
    )


# ------------------------------------------------------------------
# Quality Indicators
# ------------------------------------------------------------------


@router.post("/indicators", response_model=QualityIndicatorDTO)
async def create_indicator(
    request: Request,
    body: CreateIndicatorRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> QualityIndicatorDTO | JSONResponse:
    """创建质量指标。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    indicator = await service.create_indicator(
        organization_id=actor.organization_id,
        indicator_type=body.indicator_type,
        name=body.name,
        value=body.value,
        target_value=body.target_value,
        unit=body.unit,
        period=body.period,
        department_code=body.department_code,
        facility_id=body.facility_id,
        numerator=body.numerator,
        denominator=body.denominator,
    )
    return _indicator_to_dto(indicator)


@router.get("/indicators", response_model=QualityIndicatorListDTO)
async def list_indicators(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    indicator_type: str | None = Query(None),
    department_code: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> QualityIndicatorListDTO | JSONResponse:
    """列出质量指标。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    items, total = await service.list_indicators(
        actor.organization_id,
        indicator_type=indicator_type,
        department_code=department_code,
        limit=limit,
        offset=offset,
    )
    return QualityIndicatorListDTO(
        items=[_indicator_to_dto(i) for i in items],
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/indicators/{indicator_id}", response_model=QualityIndicatorDTO)
async def get_indicator(
    indicator_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> QualityIndicatorDTO | JSONResponse:
    """获取质量指标详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    indicator = await service.get_indicator(actor.organization_id, indicator_id)
    if indicator is None:
        return _error(404, "not_found", "质量指标不存在")
    return _indicator_to_dto(indicator)


@router.put("/indicators/{indicator_id}", response_model=QualityIndicatorDTO)
async def update_indicator(
    indicator_id: str,
    request: Request,
    body: UpdateIndicatorRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> QualityIndicatorDTO | JSONResponse:
    """更新质量指标。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    indicator = await service.update_indicator(
        actor.organization_id,
        indicator_id,
        name=body.name,
        value=body.value,
        target_value=body.target_value,
        unit=body.unit,
    )
    if indicator is None:
        return _error(404, "not_found", "质量指标不存在")
    return _indicator_to_dto(indicator)


# ------------------------------------------------------------------
# SLA Metrics
# ------------------------------------------------------------------


@router.post("/sla-metrics", response_model=SlaMetricsDTO)
async def create_sla_metric(
    request: Request,
    body: CreateSlaMetricRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SlaMetricsDTO | JSONResponse:
    """创建 SLA 指标。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    metric = await service.create_sla_metric(
        organization_id=actor.organization_id,
        metric_name=body.metric_name,
        sla_target_minutes=body.sla_target_minutes,
        department_code=body.department_code,
    )
    return _sla_to_dto(metric)


@router.get("/sla-metrics", response_model=SlaMetricsListDTO)
async def list_sla_metrics(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    department_code: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> SlaMetricsListDTO | JSONResponse:
    """列出 SLA 指标。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    items, total = await service.list_sla_metrics(
        actor.organization_id,
        department_code=department_code,
        limit=limit,
        offset=offset,
    )
    return SlaMetricsListDTO(
        items=[_sla_to_dto(m) for m in items],
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/sla-metrics/{metric_id}", response_model=SlaMetricsDTO)
async def get_sla_metric(
    metric_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SlaMetricsDTO | JSONResponse:
    """获取 SLA 指标详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    metric = await service.get_sla_metric(actor.organization_id, metric_id)
    if metric is None:
        return _error(404, "not_found", "SLA 指标不存在")
    return _sla_to_dto(metric)


# ------------------------------------------------------------------
# Rule Effect Analysis
# ------------------------------------------------------------------


@router.post("/rule-effect", response_model=RuleEffectAnalysisDTO)
async def create_rule_effect(
    request: Request,
    body: CreateRuleEffectRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RuleEffectAnalysisDTO | JSONResponse:
    """创建规则效果分析。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    analysis = await service.create_rule_effect(
        organization_id=actor.organization_id,
        rule_id=body.rule_id,
        rule_version=body.rule_version,
        rule_name=body.rule_name,
        total_evaluations=body.total_evaluations,
        total_events_generated=body.total_events_generated,
        true_positives=body.true_positives,
        false_positives=body.false_positives,
        true_negatives=body.true_negatives,
        false_negatives=body.false_negatives,
    )
    return _rule_effect_to_dto(analysis)


@router.get("/rule-effect", response_model=RuleEffectAnalysisListDTO)
async def list_rule_effects(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    rule_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> RuleEffectAnalysisListDTO | JSONResponse:
    """列出规则效果分析。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    items, total = await service.list_rule_effects(
        actor.organization_id,
        rule_id=rule_id,
        limit=limit,
        offset=offset,
    )
    return RuleEffectAnalysisListDTO(
        items=[_rule_effect_to_dto(a) for a in items],
        total_count=total,
        limit=limit,
        offset=offset,
    )


# ------------------------------------------------------------------
# False Positive Analysis
# ------------------------------------------------------------------


@router.post("/false-positive", response_model=FalsePositiveAnalysisDTO)
async def create_false_positive(
    request: Request,
    body: CreateFalsePositiveRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FalsePositiveAnalysisDTO | JSONResponse:
    """创建误报分析。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    analysis = await service.create_false_positive(
        organization_id=actor.organization_id,
        false_positive_count=body.false_positive_count,
        false_positive_rate=body.false_positive_rate,
        missed_event_count=body.missed_event_count,
        missed_event_rate=body.missed_event_rate,
        dismissed_as_fp=body.dismissed_as_fp,
        cancelled_data_error=body.cancelled_data_error,
        data_error_events=body.data_error_events,
        missing_data_events=body.missing_data_events,
        top_fp_reasons=body.top_fp_reasons,
        top_missed_reasons=body.top_missed_reasons,
    )
    return _false_positive_to_dto(analysis)


@router.get("/false-positive", response_model=FalsePositiveAnalysisListDTO)
async def list_false_positives(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> FalsePositiveAnalysisListDTO | JSONResponse:
    """列出误报分析。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    items, total = await service.list_false_positives(
        actor.organization_id,
        limit=limit,
        offset=offset,
    )
    return FalsePositiveAnalysisListDTO(
        items=[_false_positive_to_dto(a) for a in items],
        total_count=total,
        limit=limit,
        offset=offset,
    )


# ------------------------------------------------------------------
# Department Comparison
# ------------------------------------------------------------------


@router.post("/department-comparison", response_model=DepartmentComparisonDTO)
async def create_department_comparison(
    request: Request,
    body: CreateDepartmentComparisonRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DepartmentComparisonDTO | JSONResponse:
    """创建科室对比。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    comparison = await service.create_department_comparison(
        organization_id=actor.organization_id,
        departments=body.departments,
        sort_by=body.sort_by,
    )
    return _comparison_to_dto(comparison)


@router.get("/department-comparison", response_model=DepartmentComparisonListDTO)
async def list_department_comparisons(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> DepartmentComparisonListDTO | JSONResponse:
    """列出科室对比。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    items, total = await service.list_department_comparisons(
        actor.organization_id,
        limit=limit,
        offset=offset,
    )
    return DepartmentComparisonListDTO(
        items=[_comparison_to_dto(c) for c in items],
        total_count=total,
        limit=limit,
        offset=offset,
    )


# ------------------------------------------------------------------
# Operation Reports
# ------------------------------------------------------------------


@router.post("/reports", response_model=OperationReportDTO)
async def create_report(
    request: Request,
    body: CreateReportRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> OperationReportDTO | JSONResponse:
    """创建运营报表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    report = await service.create_report(
        organization_id=actor.organization_id,
        report_type=body.report_type,
        period=body.period,
        total_events=body.total_events,
        open_events=body.open_events,
        resolved_events=body.resolved_events,
        avg_resolution_minutes=body.avg_resolution_minutes,
        sla_compliance_rate=body.sla_compliance_rate,
    )
    return _report_to_dto(report)


@router.get("/reports", response_model=OperationReportListDTO)
async def list_reports(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    report_type: str | None = Query(None),
    period: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> OperationReportListDTO | JSONResponse:
    """列出运营报表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    items, total = await service.list_reports(
        actor.organization_id,
        report_type=report_type,
        period=period,
        limit=limit,
        offset=offset,
    )
    return OperationReportListDTO(
        items=[_report_to_dto(r) for r in items],
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/reports/{report_id}", response_model=OperationReportDTO)
async def get_report(
    report_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> OperationReportDTO | JSONResponse:
    """获取运营报表详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    report = await service.get_report(actor.organization_id, report_id)
    if report is None:
        return _error(404, "not_found", "运营报表不存在")
    return _report_to_dto(report)


# ------------------------------------------------------------------
# Dashboard
# ------------------------------------------------------------------


@router.get("/dashboard", response_model=DashboardSummaryDTO)
async def get_dashboard(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DashboardSummaryDTO | JSONResponse:
    """获取仪表盘汇总。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    data = await service.get_dashboard(actor.organization_id)
    return DashboardSummaryDTO(**data)
