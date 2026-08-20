"""Memory 医保 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.insurance import (
    ClaimStatus,
    CostAnalysis,
    InsuranceClaim,
    InsuranceMapping,
)


class MemoryInsuranceClaimRepository:
    """内存医保结算 Repository。"""

    def __init__(self) -> None:
        self._claims: dict[str, InsuranceClaim] = {}

    async def save(self, claim: InsuranceClaim) -> None:
        key = f"{claim.organization_id}:{claim.claim_id}"
        self._claims[key] = claim

    async def find_by_id(self, organization_id: str, claim_id: str) -> InsuranceClaim | None:
        return self._claims.get(f"{organization_id}:{claim_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: ClaimStatus | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InsuranceClaim], int]:
        items = [
            c
            for c in self._claims.values()
            if c.organization_id == organization_id
            and (status is None or c.status == status)
            and (patient_id is None or c.patient_id == patient_id)
        ]
        items.sort(key=lambda c: c.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, claim_id: str) -> bool:
        key = f"{organization_id}:{claim_id}"
        if key in self._claims:
            del self._claims[key]
            return True
        return False


class MemoryCostAnalysisRepository:
    """内存费用分析 Repository。"""

    def __init__(self) -> None:
        self._analyses: dict[str, CostAnalysis] = {}

    async def save(self, analysis: CostAnalysis) -> None:
        self._analyses[analysis.analysis_id] = analysis

    async def find_by_id(self, analysis_id: str) -> CostAnalysis | None:
        return self._analyses.get(analysis_id)

    async def list_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> Sequence[CostAnalysis]:
        return [
            a
            for a in self._analyses.values()
            if a.organization_id == organization_id and a.encounter_id == encounter_id
        ]


class MemoryInsuranceMappingRepository:
    """内存医保编码映射 Repository。"""

    def __init__(self) -> None:
        self._mappings: dict[str, InsuranceMapping] = {}

    async def save(self, mapping: InsuranceMapping) -> None:
        key = f"{mapping.organization_id}:{mapping.mapping_id}"
        self._mappings[key] = mapping

    async def find_by_id(self, organization_id: str, mapping_id: str) -> InsuranceMapping | None:
        return self._mappings.get(f"{organization_id}:{mapping_id}")

    async def delete(self, organization_id: str, mapping_id: str) -> bool:
        key = f"{organization_id}:{mapping_id}"
        if key in self._mappings:
            del self._mappings[key]
            return True
        return False

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InsuranceMapping], int]:
        items = [m for m in self._mappings.values() if m.organization_id == organization_id]
        items.sort(key=lambda m: m.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total
