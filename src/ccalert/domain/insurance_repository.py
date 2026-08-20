"""医保 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .insurance import ClaimStatus, CostAnalysis, InsuranceClaim, InsuranceMapping


class InsuranceClaimRepository(Protocol):
    """医保结算 Repository 接口。"""

    async def save(self, claim: InsuranceClaim) -> None:
        """保存结算记录。"""
        ...

    async def find_by_id(self, organization_id: str, claim_id: str) -> InsuranceClaim | None:
        """按 ID 查找结算。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: ClaimStatus | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InsuranceClaim], int]:
        """列出组织下的结算。返回 (列表, 总数)。"""
        ...

    async def delete(self, organization_id: str, claim_id: str) -> bool:
        """删除结算。"""
        ...


class CostAnalysisRepository(Protocol):
    """费用分析 Repository 接口。"""

    async def save(self, analysis: CostAnalysis) -> None:
        """保存费用分析。"""
        ...

    async def find_by_id(self, analysis_id: str) -> CostAnalysis | None:
        """按 ID 查找分析。"""
        ...

    async def list_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> Sequence[CostAnalysis]:
        """列出就诊的费用分析。"""
        ...


class InsuranceMappingRepository(Protocol):
    """医保编码映射 Repository 接口。"""

    async def save(self, mapping: InsuranceMapping) -> None:
        """保存映射。"""
        ...

    async def find_by_id(self, organization_id: str, mapping_id: str) -> InsuranceMapping | None:
        """按 ID 查找映射。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InsuranceMapping], int]:
        """列出组织下的映射。"""
        ...
