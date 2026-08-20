"""PostgreSQL Quality Operations repositories (M10)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from ..domain.quality_operations import (
    DepartmentComparison,
    FalsePositiveAnalysis,
    OperationReport,
    QualityIndicator,
    QualityIndicatorType,
    ReportPeriod,
    RuleEffectAnalysis,
    SlaMetrics,
)


class _Base10(DeclarativeBase):
    pass


class QualityIndicatorRow(_Base10):
    __tablename__ = "quality_indicators"
    indicator_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    indicator_type: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(256), default="")
    value: Mapped[float] = mapped_column(Float, default=0.0)
    target_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(32), default="")
    period: Mapped[str] = mapped_column(String(16), default="monthly")
    department_code: Mapped[str] = mapped_column(String(64), default="")
    facility_id: Mapped[str] = mapped_column(String(64), default="")
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    numerator: Mapped[int] = mapped_column(Integer, default=0)
    denominator: Mapped[int] = mapped_column(Integer, default=0)
    previous_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    trend: Mapped[str] = mapped_column(String(16), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SlaMetricsRow(_Base10):
    __tablename__ = "sla_metrics"
    metric_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    metric_name: Mapped[str] = mapped_column(String(256), default="")
    avg_acknowledge_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    avg_assessment_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    avg_resolution_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    p90_acknowledge_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    p90_assessment_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    p90_resolution_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    sla_target_minutes: Mapped[float] = mapped_column(Float, default=30.0)
    sla_compliance_rate: Mapped[float] = mapped_column(Float, default=0.0)
    total_events: Mapped[int] = mapped_column(Integer, default=0)
    compliant_events: Mapped[int] = mapped_column(Integer, default=0)
    breached_events: Mapped[int] = mapped_column(Integer, default=0)
    escalation_count: Mapped[int] = mapped_column(Integer, default=0)
    escalation_rate: Mapped[float] = mapped_column(Float, default=0.0)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    department_code: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RuleEffectAnalysisRow(_Base10):
    __tablename__ = "rule_effect_analyses"
    analysis_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rule_version: Mapped[str] = mapped_column(String(32), default="")
    rule_name: Mapped[str] = mapped_column(String(256), default="")
    total_evaluations: Mapped[int] = mapped_column(Integer, default=0)
    total_events_generated: Mapped[int] = mapped_column(Integer, default=0)
    events_per_evaluation: Mapped[float] = mapped_column(Float, default=0.0)
    true_positives: Mapped[int] = mapped_column(Integer, default=0)
    false_positives: Mapped[int] = mapped_column(Integer, default=0)
    true_negatives: Mapped[int] = mapped_column(Integer, default=0)
    false_negatives: Mapped[int] = mapped_column(Integer, default=0)
    sensitivity: Mapped[float] = mapped_column(Float, default=0.0)
    specificity: Mapped[float] = mapped_column(Float, default=0.0)
    ppv: Mapped[float] = mapped_column(Float, default=0.0)
    npv: Mapped[float] = mapped_column(Float, default=0.0)
    gold_standard_pass: Mapped[int] = mapped_column(Integer, default=0)
    gold_standard_fail: Mapped[int] = mapped_column(Integer, default=0)
    gold_standard_accuracy: Mapped[float] = mapped_column(Float, default=0.0)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FalsePositiveAnalysisRow(_Base10):
    __tablename__ = "false_positive_analyses"
    analysis_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    false_positive_count: Mapped[int] = mapped_column(Integer, default=0)
    false_positive_rate: Mapped[float] = mapped_column(Float, default=0.0)
    top_fp_reasons: Mapped[list] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    missed_event_count: Mapped[int] = mapped_column(Integer, default=0)
    missed_event_rate: Mapped[float] = mapped_column(Float, default=0.0)
    top_missed_reasons: Mapped[list] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    dismissed_as_fp: Mapped[int] = mapped_column(Integer, default=0)
    cancelled_data_error: Mapped[int] = mapped_column(Integer, default=0)
    data_error_events: Mapped[int] = mapped_column(Integer, default=0)
    missing_data_events: Mapped[int] = mapped_column(Integer, default=0)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DepartmentComparisonRow(_Base10):
    __tablename__ = "department_comparisons"
    comparison_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    departments: Mapped[list] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    sort_by: Mapped[str] = mapped_column(String(64), default="event_count")
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OperationReportRow(_Base10):
    __tablename__ = "operation_reports"
    report_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    report_type: Mapped[str] = mapped_column(String(32), default="comprehensive")
    total_events: Mapped[int] = mapped_column(Integer, default=0)
    open_events: Mapped[int] = mapped_column(Integer, default=0)
    resolved_events: Mapped[int] = mapped_column(Integer, default=0)
    avg_resolution_minutes: Mapped[float] = mapped_column(Float, default=0.0)
    total_alerts: Mapped[int] = mapped_column(Integer, default=0)
    acknowledged_alerts: Mapped[int] = mapped_column(Integer, default=0)
    escalated_alerts: Mapped[int] = mapped_column(Integer, default=0)
    sla_compliance_rate: Mapped[float] = mapped_column(Float, default=0.0)
    quality_indicators: Mapped[list] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    ai_inference_count: Mapped[int] = mapped_column(Integer, default=0)
    ai_confidence_avg: Mapped[float] = mapped_column(Float, default=0.0)
    ai_override_rate: Mapped[float] = mapped_column(Float, default=0.0)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period: Mapped[str] = mapped_column(String(16), default="monthly")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------------------
# Converters
# ---------------------------------------------------------------------------


def _r_to_indicator(r: QualityIndicatorRow) -> QualityIndicator:
    return QualityIndicator(
        indicator_id=r.indicator_id,
        organization_id=r.organization_id,
        indicator_type=QualityIndicatorType(r.indicator_type),
        name=r.name,
        value=r.value,
        target_value=r.target_value,
        unit=r.unit,
        period=ReportPeriod(r.period),
        department_code=r.department_code,
        facility_id=r.facility_id,
        period_start=r.period_start,
        period_end=r.period_end,
        numerator=r.numerator,
        denominator=r.denominator,
        previous_value=r.previous_value,
        trend=r.trend,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


def _indicator_to_r(m: QualityIndicator) -> QualityIndicatorRow:
    return QualityIndicatorRow(
        indicator_id=m.indicator_id,
        organization_id=m.organization_id,
        indicator_type=m.indicator_type.value,
        name=m.name,
        value=m.value,
        target_value=m.target_value,
        unit=m.unit,
        period=m.period.value,
        department_code=m.department_code,
        facility_id=m.facility_id,
        period_start=m.period_start,
        period_end=m.period_end,
        numerator=m.numerator,
        denominator=m.denominator,
        previous_value=m.previous_value,
        trend=m.trend,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _r_to_sla(r: SlaMetricsRow) -> SlaMetrics:
    return SlaMetrics(
        metric_id=r.metric_id,
        organization_id=r.organization_id,
        metric_name=r.metric_name,
        avg_acknowledge_minutes=r.avg_acknowledge_minutes,
        avg_assessment_minutes=r.avg_assessment_minutes,
        avg_resolution_minutes=r.avg_resolution_minutes,
        p90_acknowledge_minutes=r.p90_acknowledge_minutes,
        p90_assessment_minutes=r.p90_assessment_minutes,
        p90_resolution_minutes=r.p90_resolution_minutes,
        sla_target_minutes=r.sla_target_minutes,
        sla_compliance_rate=r.sla_compliance_rate,
        total_events=r.total_events,
        compliant_events=r.compliant_events,
        breached_events=r.breached_events,
        escalation_count=r.escalation_count,
        escalation_rate=r.escalation_rate,
        period_start=r.period_start,
        period_end=r.period_end,
        department_code=r.department_code,
        created_at=r.created_at,
    )


def _sla_to_r(m: SlaMetrics) -> SlaMetricsRow:
    return SlaMetricsRow(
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
        period_start=m.period_start,
        period_end=m.period_end,
        department_code=m.department_code,
        created_at=m.created_at,
    )


def _r_to_rule_effect(r: RuleEffectAnalysisRow) -> RuleEffectAnalysis:
    return RuleEffectAnalysis(
        analysis_id=r.analysis_id,
        organization_id=r.organization_id,
        rule_id=r.rule_id,
        rule_version=r.rule_version,
        rule_name=r.rule_name,
        total_evaluations=r.total_evaluations,
        total_events_generated=r.total_events_generated,
        events_per_evaluation=r.events_per_evaluation,
        true_positives=r.true_positives,
        false_positives=r.false_positives,
        true_negatives=r.true_negatives,
        false_negatives=r.false_negatives,
        sensitivity=r.sensitivity,
        specificity=r.specificity,
        ppv=r.ppv,
        npv=r.npv,
        gold_standard_pass=r.gold_standard_pass,
        gold_standard_fail=r.gold_standard_fail,
        gold_standard_accuracy=r.gold_standard_accuracy,
        period_start=r.period_start,
        period_end=r.period_end,
        created_at=r.created_at,
    )


def _rule_effect_to_r(m: RuleEffectAnalysis) -> RuleEffectAnalysisRow:
    return RuleEffectAnalysisRow(
        analysis_id=m.analysis_id,
        organization_id=m.organization_id,
        rule_id=m.rule_id,
        rule_version=m.rule_version,
        rule_name=m.rule_name,
        total_evaluations=m.total_evaluations,
        total_events_generated=m.total_events_generated,
        events_per_evaluation=m.events_per_evaluation,
        true_positives=m.true_positives,
        false_positives=m.false_positives,
        true_negatives=m.true_negatives,
        false_negatives=m.false_negatives,
        sensitivity=m.sensitivity,
        specificity=m.specificity,
        ppv=m.ppv,
        npv=m.npv,
        gold_standard_pass=m.gold_standard_pass,
        gold_standard_fail=m.gold_standard_fail,
        gold_standard_accuracy=m.gold_standard_accuracy,
        period_start=m.period_start,
        period_end=m.period_end,
        created_at=m.created_at,
    )


def _r_to_fp(r: FalsePositiveAnalysisRow) -> FalsePositiveAnalysis:
    return FalsePositiveAnalysis(
        analysis_id=r.analysis_id,
        organization_id=r.organization_id,
        false_positive_count=r.false_positive_count,
        false_positive_rate=r.false_positive_rate,
        top_fp_reasons=r.top_fp_reasons,
        missed_event_count=r.missed_event_count,
        missed_event_rate=r.missed_event_rate,
        top_missed_reasons=r.top_missed_reasons,
        dismissed_as_fp=r.dismissed_as_fp,
        cancelled_data_error=r.cancelled_data_error,
        data_error_events=r.data_error_events,
        missing_data_events=r.missing_data_events,
        period_start=r.period_start,
        period_end=r.period_end,
        created_at=r.created_at,
    )


def _fp_to_r(m: FalsePositiveAnalysis) -> FalsePositiveAnalysisRow:
    return FalsePositiveAnalysisRow(
        analysis_id=m.analysis_id,
        organization_id=m.organization_id,
        false_positive_count=m.false_positive_count,
        false_positive_rate=m.false_positive_rate,
        top_fp_reasons=m.top_fp_reasons,
        missed_event_count=m.missed_event_count,
        missed_event_rate=m.missed_event_rate,
        top_missed_reasons=m.top_missed_reasons,
        dismissed_as_fp=m.dismissed_as_fp,
        cancelled_data_error=m.cancelled_data_error,
        data_error_events=m.data_error_events,
        missing_data_events=m.missing_data_events,
        period_start=m.period_start,
        period_end=m.period_end,
        created_at=m.created_at,
    )


def _r_to_dept(r: DepartmentComparisonRow) -> DepartmentComparison:
    return DepartmentComparison(
        comparison_id=r.comparison_id,
        organization_id=r.organization_id,
        departments=r.departments,
        sort_by=r.sort_by,
        period_start=r.period_start,
        period_end=r.period_end,
        created_at=r.created_at,
    )


def _dept_to_r(m: DepartmentComparison) -> DepartmentComparisonRow:
    return DepartmentComparisonRow(
        comparison_id=m.comparison_id,
        organization_id=m.organization_id,
        departments=m.departments,
        sort_by=m.sort_by,
        period_start=m.period_start,
        period_end=m.period_end,
        created_at=m.created_at,
    )


def _r_to_report(r: OperationReportRow) -> OperationReport:
    return OperationReport(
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
        quality_indicators=r.quality_indicators,
        ai_inference_count=r.ai_inference_count,
        ai_confidence_avg=r.ai_confidence_avg,
        ai_override_rate=r.ai_override_rate,
        period_start=r.period_start,
        period_end=r.period_end,
        period=ReportPeriod(r.period),
        created_at=r.created_at,
    )


def _report_to_r(m: OperationReport) -> OperationReportRow:
    return OperationReportRow(
        report_id=m.report_id,
        organization_id=m.organization_id,
        report_type=m.report_type,
        total_events=m.total_events,
        open_events=m.open_events,
        resolved_events=m.resolved_events,
        avg_resolution_minutes=m.avg_resolution_minutes,
        total_alerts=m.total_alerts,
        acknowledged_alerts=m.acknowledged_alerts,
        escalated_alerts=m.escalated_alerts,
        sla_compliance_rate=m.sla_compliance_rate,
        quality_indicators=m.quality_indicators,
        ai_inference_count=m.ai_inference_count,
        ai_confidence_avg=m.ai_confidence_avg,
        ai_override_rate=m.ai_override_rate,
        period_start=m.period_start,
        period_end=m.period_end,
        period=m.period.value,
        created_at=m.created_at,
    )


# ---------------------------------------------------------------------------
# Repositories
# ---------------------------------------------------------------------------


class PGQualityIndicatorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, indicator: QualityIndicator) -> None:
        existing = await self._session.get(QualityIndicatorRow, indicator.indicator_id)
        if existing:
            for k, v in _indicator_to_r(indicator).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_indicator_to_r(indicator))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, indicator_id: str) -> QualityIndicator | None:
        row = await self._session.get(QualityIndicatorRow, indicator_id)
        return _r_to_indicator(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, indicator_type: QualityIndicatorType | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[QualityIndicator], int]:
        base = select(QualityIndicatorRow).where(QualityIndicatorRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(QualityIndicatorRow)
            .where(QualityIndicatorRow.organization_id == organization_id)
        )
        if indicator_type:
            base = base.where(QualityIndicatorRow.indicator_type == indicator_type.value)
            cnt = cnt.where(QualityIndicatorRow.indicator_type == indicator_type.value)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(QualityIndicatorRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_r_to_indicator(r) for r in res.scalars().all()], total


class PGSlaMetricsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, metric: SlaMetrics) -> None:
        existing = await self._session.get(SlaMetricsRow, metric.metric_id)
        if existing:
            for k, v in _sla_to_r(metric).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_sla_to_r(metric))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, metric_id: str) -> SlaMetrics | None:
        row = await self._session.get(SlaMetricsRow, metric_id)
        return _r_to_sla(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, department_code: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[SlaMetrics], int]:
        base = select(SlaMetricsRow).where(SlaMetricsRow.organization_id == organization_id)
        cnt = select(func.count()).select_from(SlaMetricsRow).where(SlaMetricsRow.organization_id == organization_id)
        if department_code:
            base = base.where(SlaMetricsRow.department_code == department_code)
            cnt = cnt.where(SlaMetricsRow.department_code == department_code)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(SlaMetricsRow.created_at.desc()).offset(offset).limit(limit))
        return [_r_to_sla(r) for r in res.scalars().all()], total


class PGRuleEffectAnalysisRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, analysis: RuleEffectAnalysis) -> None:
        existing = await self._session.get(RuleEffectAnalysisRow, analysis.analysis_id)
        if existing:
            for k, v in _rule_effect_to_r(analysis).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_rule_effect_to_r(analysis))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, analysis_id: str) -> RuleEffectAnalysis | None:
        row = await self._session.get(RuleEffectAnalysisRow, analysis_id)
        return _r_to_rule_effect(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, rule_id: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[RuleEffectAnalysis], int]:
        base = select(RuleEffectAnalysisRow).where(RuleEffectAnalysisRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(RuleEffectAnalysisRow)
            .where(RuleEffectAnalysisRow.organization_id == organization_id)
        )
        if rule_id:
            base = base.where(RuleEffectAnalysisRow.rule_id == rule_id)
            cnt = cnt.where(RuleEffectAnalysisRow.rule_id == rule_id)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(RuleEffectAnalysisRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_r_to_rule_effect(r) for r in res.scalars().all()], total


class PGFalsePositiveAnalysisRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, analysis: FalsePositiveAnalysis) -> None:
        existing = await self._session.get(FalsePositiveAnalysisRow, analysis.analysis_id)
        if existing:
            for k, v in _fp_to_r(analysis).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_fp_to_r(analysis))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, analysis_id: str) -> FalsePositiveAnalysis | None:
        row = await self._session.get(FalsePositiveAnalysisRow, analysis_id)
        return _r_to_fp(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[FalsePositiveAnalysis], int]:
        base = select(FalsePositiveAnalysisRow).where(FalsePositiveAnalysisRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(FalsePositiveAnalysisRow)
            .where(FalsePositiveAnalysisRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(FalsePositiveAnalysisRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_r_to_fp(r) for r in res.scalars().all()], total


class PGDepartmentComparisonRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, comparison: DepartmentComparison) -> None:
        existing = await self._session.get(DepartmentComparisonRow, comparison.comparison_id)
        if existing:
            for k, v in _dept_to_r(comparison).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_dept_to_r(comparison))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, comparison_id: str) -> DepartmentComparison | None:
        row = await self._session.get(DepartmentComparisonRow, comparison_id)
        return _r_to_dept(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[DepartmentComparison], int]:
        base = select(DepartmentComparisonRow).where(DepartmentComparisonRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(DepartmentComparisonRow)
            .where(DepartmentComparisonRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(DepartmentComparisonRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_r_to_dept(r) for r in res.scalars().all()], total


class PGOperationReportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, report: OperationReport) -> None:
        existing = await self._session.get(OperationReportRow, report.report_id)
        if existing:
            for k, v in _report_to_r(report).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_report_to_r(report))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, report_id: str) -> OperationReport | None:
        row = await self._session.get(OperationReportRow, report_id)
        return _r_to_report(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, report_type: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[OperationReport], int]:
        base = select(OperationReportRow).where(OperationReportRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(OperationReportRow)
            .where(OperationReportRow.organization_id == organization_id)
        )
        if report_type:
            base = base.where(OperationReportRow.report_type == report_type)
            cnt = cnt.where(OperationReportRow.report_type == report_type)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(OperationReportRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_r_to_report(r) for r in res.scalars().all()], total
