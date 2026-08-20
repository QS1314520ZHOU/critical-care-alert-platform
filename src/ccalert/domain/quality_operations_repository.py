"""M10 质量与运营分析 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .quality_operations import (
    DepartmentComparison,
    FalsePositiveAnalysis,
    OperationReport,
    QualityIndicator,
    QualityIndicatorType,
    ReportPeriod,
    RuleEffectAnalysis,
    SlaMetrics,
)


class QualityIndicatorRepository(Protocol):
    """质量指标 Repository 接口。"""

    async def save(self, indicator: QualityIndicator) -> None:
        """保存质量指标。"""
        ...

    async def find_by_id(self, organization_id: str, indicator_id: str) -> QualityIndicator | None:
        """按 ID 查找质量指标。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        indicator_type: QualityIndicatorType | None = None,
        department_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[QualityIndicator], int]:
        """列出组织下的质量指标。返回 (列表, 总数)。"""
        ...


class SlaMetricsRepository(Protocol):
    """SLA 指标 Repository 接口。"""

    async def save(self, metric: SlaMetrics) -> None:
        """保存 SLA 指标。"""
        ...

    async def find_by_id(self, organization_id: str, metric_id: str) -> SlaMetrics | None:
        """按 ID 查找 SLA 指标。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        department_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[SlaMetrics], int]:
        """列出组织下的 SLA 指标。返回 (列表, 总数)。"""
        ...


class RuleEffectAnalysisRepository(Protocol):
    """规则效果分析 Repository 接口。"""

    async def save(self, analysis: RuleEffectAnalysis) -> None:
        """保存规则效果分析。"""
        ...

    async def find_by_id(self, organization_id: str, analysis_id: str) -> RuleEffectAnalysis | None:
        """按 ID 查找规则效果分析。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        rule_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[RuleEffectAnalysis], int]:
        """列出组织下的规则效果分析。返回 (列表, 总数)。"""
        ...


class FalsePositiveAnalysisRepository(Protocol):
    """误报分析 Repository 接口。"""

    async def save(self, analysis: FalsePositiveAnalysis) -> None:
        """保存误报分析。"""
        ...

    async def find_by_id(self, organization_id: str, analysis_id: str) -> FalsePositiveAnalysis | None:
        """按 ID 查找误报分析。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FalsePositiveAnalysis], int]:
        """列出组织下的误报分析。返回 (列表, 总数)。"""
        ...


class DepartmentComparisonRepository(Protocol):
    """科室对比 Repository 接口。"""

    async def save(self, comparison: DepartmentComparison) -> None:
        """保存科室对比。"""
        ...

    async def find_by_id(self, organization_id: str, comparison_id: str) -> DepartmentComparison | None:
        """按 ID 查找科室对比。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DepartmentComparison], int]:
        """列出组织下的科室对比。返回 (列表, 总数)。"""
        ...


class OperationReportRepository(Protocol):
    """运营报表 Repository 接口。"""

    async def save(self, report: OperationReport) -> None:
        """保存运营报表。"""
        ...

    async def find_by_id(self, organization_id: str, report_id: str) -> OperationReport | None:
        """按 ID 查找运营报表。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        report_type: str | None = None,
        period: ReportPeriod | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[OperationReport], int]:
        """列出组织下的运营报表。返回 (列表, 总数)。"""
        ...
