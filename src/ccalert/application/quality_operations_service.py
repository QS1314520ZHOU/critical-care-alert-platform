"""M10 质量与运营分析应用服务。

职责：
- 临床质量指标 CRUD
- SLA 监控指标 CRUD
- 规则效果分析 CRUD
- 误报/漏报分析 CRUD
- 科室对比分析 CRUD
- 运营报表 CRUD
- 仪表盘汇总
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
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


class QualityOperationsService:
    """质量与运营分析服务。"""

    def __init__(
        self,
        indicator_repo: Any,
        sla_repo: Any,
        rule_effect_repo: Any,
        false_positive_repo: Any,
        department_comparison_repo: Any,
        report_repo: Any,
    ) -> None:
        self._indicator_repo = indicator_repo
        self._sla_repo = sla_repo
        self._rule_effect_repo = rule_effect_repo
        self._false_positive_repo = false_positive_repo
        self._department_comparison_repo = department_comparison_repo
        self._report_repo = report_repo

    # ------------------------------------------------------------------
    # Quality Indicators
    # ------------------------------------------------------------------

    async def create_indicator(
        self,
        organization_id: str,
        indicator_type: str,
        name: str = "",
        value: float = 0.0,
        target_value: float | None = None,
        unit: str = "",
        period: str = "monthly",
        department_code: str = "",
        facility_id: str = "",
        numerator: int = 0,
        denominator: int = 0,
    ) -> QualityIndicator:
        """创建质量指标。"""
        now = datetime.now(UTC)
        indicator = QualityIndicator(
            indicator_id=f"qi-{uuid_hex()[:12]}",
            organization_id=organization_id,
            indicator_type=QualityIndicatorType(indicator_type),
            name=name,
            value=value,
            target_value=target_value,
            unit=unit,
            period=ReportPeriod(period),
            department_code=department_code,
            facility_id=facility_id,
            numerator=numerator,
            denominator=denominator,
            created_at=now,
            updated_at=now,
        )
        await self._indicator_repo.save(indicator)
        return indicator

    async def get_indicator(self, organization_id: str, indicator_id: str) -> QualityIndicator | None:
        """获取质量指标。"""
        return await self._indicator_repo.find_by_id(organization_id, indicator_id)

    async def list_indicators(
        self,
        organization_id: str,
        indicator_type: str | None = None,
        department_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[QualityIndicator], int]:
        """列出质量指标。"""
        qi_type = QualityIndicatorType(indicator_type) if indicator_type else None
        return await self._indicator_repo.list_by_organization(
            organization_id=organization_id,
            indicator_type=qi_type,
            department_code=department_code,
            limit=limit,
            offset=offset,
        )

    async def update_indicator(
        self,
        organization_id: str,
        indicator_id: str,
        name: str | None = None,
        value: float | None = None,
        target_value: float | None = None,
        unit: str | None = None,
    ) -> QualityIndicator | None:
        """更新质量指标。"""
        existing = await self._indicator_repo.find_by_id(organization_id, indicator_id)
        if existing is None:
            return None
        updated = existing.model_copy(
            update={
                **({"name": name} if name is not None else {}),
                **({"value": value} if value is not None else {}),
                **({"target_value": target_value} if target_value is not None else {}),
                **({"unit": unit} if unit is not None else {}),
                "updated_at": datetime.now(UTC),
            }
        )
        await self._indicator_repo.save(updated)
        return updated

    # ------------------------------------------------------------------
    # SLA Metrics
    # ------------------------------------------------------------------

    async def create_sla_metric(
        self,
        organization_id: str,
        metric_name: str = "",
        sla_target_minutes: float = 30.0,
        department_code: str = "",
    ) -> SlaMetrics:
        """创建 SLA 指标。"""
        metric = SlaMetrics(
            metric_id=f"slam-{uuid_hex()[:12]}",
            organization_id=organization_id,
            metric_name=metric_name,
            sla_target_minutes=sla_target_minutes,
            department_code=department_code,
        )
        await self._sla_repo.save(metric)
        return metric

    async def get_sla_metric(self, organization_id: str, metric_id: str) -> SlaMetrics | None:
        """获取 SLA 指标。"""
        return await self._sla_repo.find_by_id(organization_id, metric_id)

    async def list_sla_metrics(
        self,
        organization_id: str,
        department_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[SlaMetrics], int]:
        """列出 SLA 指标。"""
        return await self._sla_repo.list_by_organization(
            organization_id=organization_id,
            department_code=department_code,
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # Rule Effect Analysis
    # ------------------------------------------------------------------

    async def create_rule_effect(
        self,
        organization_id: str,
        rule_id: str,
        rule_version: str,
        rule_name: str = "",
        total_evaluations: int = 0,
        total_events_generated: int = 0,
        true_positives: int = 0,
        false_positives: int = 0,
        true_negatives: int = 0,
        false_negatives: int = 0,
    ) -> RuleEffectAnalysis:
        """创建规则效果分析。"""
        # Calculate derived metrics
        sensitivity = 0.0
        specificity = 0.0
        ppv = 0.0
        npv = 0.0
        tp_fn = true_positives + false_negatives
        tn_fp = true_negatives + false_positives
        if tp_fn > 0:
            sensitivity = true_positives / tp_fn
        if tn_fp > 0:
            specificity = true_negatives / tn_fp
        tp_fp = true_positives + false_positives
        if tp_fp > 0:
            ppv = true_positives / tp_fp
        tn_fn = true_negatives + false_negatives
        if tn_fn > 0:
            npv = true_negatives / tn_fn

        events_per_eval = 0.0
        if total_evaluations > 0:
            events_per_eval = total_events_generated / total_evaluations

        analysis = RuleEffectAnalysis(
            analysis_id=f"rea-{uuid_hex()[:12]}",
            organization_id=organization_id,
            rule_id=rule_id,
            rule_version=rule_version,
            rule_name=rule_name,
            total_evaluations=total_evaluations,
            total_events_generated=total_events_generated,
            events_per_evaluation=events_per_eval,
            true_positives=true_positives,
            false_positives=false_positives,
            true_negatives=true_negatives,
            false_negatives=false_negatives,
            sensitivity=sensitivity,
            specificity=specificity,
            ppv=ppv,
            npv=npv,
        )
        await self._rule_effect_repo.save(analysis)
        return analysis

    async def list_rule_effects(
        self,
        organization_id: str,
        rule_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[RuleEffectAnalysis], int]:
        """列出规则效果分析。"""
        return await self._rule_effect_repo.list_by_organization(
            organization_id=organization_id,
            rule_id=rule_id,
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # False Positive Analysis
    # ------------------------------------------------------------------

    async def create_false_positive(
        self,
        organization_id: str,
        false_positive_count: int = 0,
        false_positive_rate: float = 0.0,
        missed_event_count: int = 0,
        missed_event_rate: float = 0.0,
        dismissed_as_fp: int = 0,
        cancelled_data_error: int = 0,
        data_error_events: int = 0,
        missing_data_events: int = 0,
        top_fp_reasons: list[dict[str, Any]] | None = None,
        top_missed_reasons: list[dict[str, Any]] | None = None,
    ) -> FalsePositiveAnalysis:
        """创建误报分析。"""
        analysis = FalsePositiveAnalysis(
            analysis_id=f"fpa-{uuid_hex()[:12]}",
            organization_id=organization_id,
            false_positive_count=false_positive_count,
            false_positive_rate=false_positive_rate,
            missed_event_count=missed_event_count,
            missed_event_rate=missed_event_rate,
            dismissed_as_fp=dismissed_as_fp,
            cancelled_data_error=cancelled_data_error,
            data_error_events=data_error_events,
            missing_data_events=missing_data_events,
            top_fp_reasons=top_fp_reasons or [],
            top_missed_reasons=top_missed_reasons or [],
        )
        await self._false_positive_repo.save(analysis)
        return analysis

    async def list_false_positives(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[FalsePositiveAnalysis], int]:
        """列出误报分析。"""
        return await self._false_positive_repo.list_by_organization(
            organization_id=organization_id,
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # Department Comparison
    # ------------------------------------------------------------------

    async def create_department_comparison(
        self,
        organization_id: str,
        departments: list[dict[str, Any]] | None = None,
        sort_by: str = "event_count",
    ) -> DepartmentComparison:
        """创建科室对比。"""
        comparison = DepartmentComparison(
            comparison_id=f"dcm-{uuid_hex()[:12]}",
            organization_id=organization_id,
            departments=departments or [],
            sort_by=sort_by,
        )
        await self._department_comparison_repo.save(comparison)
        return comparison

    async def list_department_comparisons(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DepartmentComparison], int]:
        """列出科室对比。"""
        return await self._department_comparison_repo.list_by_organization(
            organization_id=organization_id,
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # Operation Reports
    # ------------------------------------------------------------------

    async def create_report(
        self,
        organization_id: str,
        report_type: str = "comprehensive",
        period: str = "monthly",
        total_events: int = 0,
        open_events: int = 0,
        resolved_events: int = 0,
        avg_resolution_minutes: float = 0.0,
        sla_compliance_rate: float = 0.0,
    ) -> OperationReport:
        """创建运营报表。"""
        report = OperationReport(
            report_id=f"opr-{uuid_hex()[:12]}",
            organization_id=organization_id,
            report_type=report_type,
            period=ReportPeriod(period),
            total_events=total_events,
            open_events=open_events,
            resolved_events=resolved_events,
            avg_resolution_minutes=avg_resolution_minutes,
            sla_compliance_rate=sla_compliance_rate,
        )
        await self._report_repo.save(report)
        return report

    async def get_report(self, organization_id: str, report_id: str) -> OperationReport | None:
        """获取运营报表。"""
        return await self._report_repo.find_by_id(organization_id, report_id)

    async def list_reports(
        self,
        organization_id: str,
        report_type: str | None = None,
        period: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[OperationReport], int]:
        """列出运营报表。"""
        rp = ReportPeriod(period) if period else None
        return await self._report_repo.list_by_organization(
            organization_id=organization_id,
            report_type=report_type,
            period=rp,
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # Dashboard
    # ------------------------------------------------------------------

    async def get_dashboard(self, organization_id: str) -> dict[str, Any]:
        """获取仪表盘汇总数据。"""
        indicators, indicator_total = await self._indicator_repo.list_by_organization(
            organization_id=organization_id, limit=100
        )
        sla_metrics, sla_total = await self._sla_repo.list_by_organization(organization_id=organization_id, limit=100)
        reports, report_total = await self._report_repo.list_by_organization(organization_id=organization_id, limit=10)

        avg_sla_compliance = 0.0
        if sla_metrics:
            avg_sla_compliance = sum(m.sla_compliance_rate for m in sla_metrics) / len(sla_metrics)

        total_events = sum(r.total_events for r in reports)
        total_resolved = sum(r.resolved_events for r in reports)

        return {
            "total_indicators": indicator_total,
            "total_sla_metrics": sla_total,
            "total_reports": report_total,
            "avg_sla_compliance": avg_sla_compliance,
            "total_events": total_events,
            "total_resolved_events": total_resolved,
            "indicators": [
                {
                    "indicator_id": i.indicator_id,
                    "name": i.name,
                    "type": i.indicator_type.value,
                    "value": i.value,
                    "trend": i.trend,
                }
                for i in indicators[:10]
            ],
        }
