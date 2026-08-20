"""Memory 质量与运营分析 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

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


class MemoryQualityIndicatorRepository:
    """内存质量指标 Repository。"""

    def __init__(self) -> None:
        self._indicators: dict[str, QualityIndicator] = {}  # key: f"{org}:{id}"

    async def save(self, indicator: QualityIndicator) -> None:
        key = f"{indicator.organization_id}:{indicator.indicator_id}"
        self._indicators[key] = indicator

    async def find_by_id(self, organization_id: str, indicator_id: str) -> QualityIndicator | None:
        return self._indicators.get(f"{organization_id}:{indicator_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        indicator_type: QualityIndicatorType | None = None,
        department_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[QualityIndicator], int]:
        items = [
            i
            for i in self._indicators.values()
            if i.organization_id == organization_id
            and (indicator_type is None or i.indicator_type == indicator_type)
            and (department_code is None or i.department_code == department_code)
        ]
        items.sort(key=lambda i: i.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total


class MemorySlaMetricsRepository:
    """内存 SLA 指标 Repository。"""

    def __init__(self) -> None:
        self._metrics: dict[str, SlaMetrics] = {}  # key: f"{org}:{id}"

    async def save(self, metric: SlaMetrics) -> None:
        key = f"{metric.organization_id}:{metric.metric_id}"
        self._metrics[key] = metric

    async def find_by_id(self, organization_id: str, metric_id: str) -> SlaMetrics | None:
        return self._metrics.get(f"{organization_id}:{metric_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        department_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[SlaMetrics], int]:
        items = [
            m
            for m in self._metrics.values()
            if m.organization_id == organization_id
            and (department_code is None or m.department_code == department_code)
        ]
        items.sort(key=lambda m: m.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total


class MemoryRuleEffectAnalysisRepository:
    """内存规则效果分析 Repository。"""

    def __init__(self) -> None:
        self._analyses: dict[str, RuleEffectAnalysis] = {}  # key: f"{org}:{id}"

    async def save(self, analysis: RuleEffectAnalysis) -> None:
        key = f"{analysis.organization_id}:{analysis.analysis_id}"
        self._analyses[key] = analysis

    async def find_by_id(self, organization_id: str, analysis_id: str) -> RuleEffectAnalysis | None:
        return self._analyses.get(f"{organization_id}:{analysis_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        rule_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[RuleEffectAnalysis], int]:
        items = [
            a
            for a in self._analyses.values()
            if a.organization_id == organization_id and (rule_id is None or a.rule_id == rule_id)
        ]
        items.sort(key=lambda a: a.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total


class MemoryFalsePositiveAnalysisRepository:
    """内存误报分析 Repository。"""

    def __init__(self) -> None:
        self._analyses: dict[str, FalsePositiveAnalysis] = {}  # key: f"{org}:{id}"

    async def save(self, analysis: FalsePositiveAnalysis) -> None:
        key = f"{analysis.organization_id}:{analysis.analysis_id}"
        self._analyses[key] = analysis

    async def find_by_id(self, organization_id: str, analysis_id: str) -> FalsePositiveAnalysis | None:
        return self._analyses.get(f"{organization_id}:{analysis_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FalsePositiveAnalysis], int]:
        items = [a for a in self._analyses.values() if a.organization_id == organization_id]
        items.sort(key=lambda a: a.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total


class MemoryDepartmentComparisonRepository:
    """内存科室对比 Repository。"""

    def __init__(self) -> None:
        self._comparisons: dict[str, DepartmentComparison] = {}  # key: f"{org}:{id}"

    async def save(self, comparison: DepartmentComparison) -> None:
        key = f"{comparison.organization_id}:{comparison.comparison_id}"
        self._comparisons[key] = comparison

    async def find_by_id(self, organization_id: str, comparison_id: str) -> DepartmentComparison | None:
        return self._comparisons.get(f"{organization_id}:{comparison_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DepartmentComparison], int]:
        items = [c for c in self._comparisons.values() if c.organization_id == organization_id]
        items.sort(key=lambda c: c.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total


class MemoryOperationReportRepository:
    """内存运营报表 Repository。"""

    def __init__(self) -> None:
        self._reports: dict[str, OperationReport] = {}  # key: f"{org}:{id}"

    async def save(self, report: OperationReport) -> None:
        key = f"{report.organization_id}:{report.report_id}"
        self._reports[key] = report

    async def find_by_id(self, organization_id: str, report_id: str) -> OperationReport | None:
        return self._reports.get(f"{organization_id}:{report_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        report_type: str | None = None,
        period: ReportPeriod | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[OperationReport], int]:
        items = [
            r
            for r in self._reports.values()
            if r.organization_id == organization_id
            and (report_type is None or r.report_type == report_type)
            and (period is None or r.period == period)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total
