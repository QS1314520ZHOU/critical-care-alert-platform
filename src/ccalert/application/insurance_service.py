"""医保与费用应用服务。

职责：
- 医保结算 CRUD 和状态流转
- 费用分析
- 医保编码映射
- 权限和租户范围验证
"""

from __future__ import annotations

from typing import Any

from ..domain.commands import uuid_hex
from ..domain.insurance import (
    ClaimItem,
    ClaimStatus,
    CostAnalysis,
    CostCategory,
    InsuranceClaim,
    InsuranceMapping,
)


class InsuranceService:
    """医保与费用服务。"""

    def __init__(
        self,
        claim_repo: Any,
        analysis_repo: Any,
        mapping_repo: Any,
    ) -> None:
        self._claim_repo = claim_repo
        self._analysis_repo = analysis_repo
        self._mapping_repo = mapping_repo

    async def create_claim(
        self,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        insurance_code: str,
        insurance_name: str = "",
        claim_amount: float = 0.0,
    ) -> InsuranceClaim:
        """创建医保结算记录。"""
        claim = InsuranceClaim(
            claim_id=f"clm-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            insurance_code=insurance_code,
            insurance_name=insurance_name,
            claim_amount=claim_amount,
        )
        await self._claim_repo.save(claim)
        return claim

    async def get_claim(
        self,
        organization_id: str,
        claim_id: str,
    ) -> InsuranceClaim | None:
        """获取结算详情。"""
        return await self._claim_repo.find_by_id(organization_id, claim_id)

    async def list_claims(
        self,
        organization_id: str,
        status: str | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[InsuranceClaim], int]:
        """列出结算。"""
        claim_status = ClaimStatus(status) if status else None
        items, total = await self._claim_repo.list_by_organization(
            organization_id,
            status=claim_status,
            patient_id=patient_id,
            limit=limit,
            offset=offset,
        )
        return list(items), total

    async def submit_claim(
        self,
        organization_id: str,
        claim_id: str,
    ) -> InsuranceClaim:
        """提交结算。"""
        claim = await self._get_existing_claim(organization_id, claim_id)
        updated = claim.submit()
        await self._claim_repo.save(updated)
        return updated

    async def start_processing_claim(
        self,
        organization_id: str,
        claim_id: str,
    ) -> InsuranceClaim:
        """开始处理结算。"""
        claim = await self._get_existing_claim(organization_id, claim_id)
        updated = claim.start_processing()
        await self._claim_repo.save(updated)
        return updated

    async def approve_claim(
        self,
        organization_id: str,
        claim_id: str,
        approved_amount: float,
    ) -> InsuranceClaim:
        """审批通过。"""
        claim = await self._get_existing_claim(organization_id, claim_id)
        updated = claim.approve(approved_amount)
        await self._claim_repo.save(updated)
        return updated

    async def reject_claim(
        self,
        organization_id: str,
        claim_id: str,
    ) -> InsuranceClaim:
        """拒绝结算。"""
        claim = await self._get_existing_claim(organization_id, claim_id)
        updated = claim.reject()
        await self._claim_repo.save(updated)
        return updated

    async def pay_claim(
        self,
        organization_id: str,
        claim_id: str,
    ) -> InsuranceClaim:
        """标记已支付。"""
        claim = await self._get_existing_claim(organization_id, claim_id)
        updated = claim.pay()
        await self._claim_repo.save(updated)
        return updated

    async def cancel_claim(
        self,
        organization_id: str,
        claim_id: str,
    ) -> InsuranceClaim:
        """取消结算。"""
        claim = await self._get_existing_claim(organization_id, claim_id)
        updated = claim.cancel()
        await self._claim_repo.save(updated)
        return updated

    async def add_claim_item(
        self,
        organization_id: str,
        claim_id: str,
        name: str,
        category: str,
        unit_price: float = 0.0,
        quantity: int = 1,
        insurance_covered: bool = True,
    ) -> InsuranceClaim:
        """向结算记录添加项目。"""
        claim = await self._get_existing_claim(organization_id, claim_id)
        item = ClaimItem(
            item_id=f"cli-{uuid_hex()[:12]}",
            name=name,
            category=CostCategory(category),
            unit_price=unit_price,
            quantity=quantity,
            total_price=unit_price * quantity,
            insurance_covered=insurance_covered,
        )
        updated = claim.model_copy(
            update={
                "items": (*claim.items, item),
                "claim_amount": claim.claim_amount + item.total_price,
                "updated_at": claim.updated_at,
                "version": claim.version + 1,
            }
        )
        await self._claim_repo.save(updated)
        return updated

    async def create_cost_analysis(
        self,
        organization_id: str,
        encounter_id: str,
        patient_id: str,
        total_cost: float = 0.0,
        insurance_covered: float = 0.0,
        cost_by_category: dict[str, float] | None = None,
    ) -> CostAnalysis:
        """创建费用分析。"""
        analysis = CostAnalysis(
            analysis_id=f"ca-{uuid_hex()[:12]}",
            organization_id=organization_id,
            encounter_id=encounter_id,
            patient_id=patient_id,
            total_cost=total_cost,
            insurance_covered=insurance_covered,
            self_pay=total_cost - insurance_covered,
            cost_by_category=cost_by_category or {},
        )
        await self._analysis_repo.save(analysis)
        return analysis

    async def get_cost_analysis(self, analysis_id: str) -> CostAnalysis | None:
        """获取费用分析。"""
        return await self._analysis_repo.find_by_id(analysis_id)

    async def list_cost_analyses(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> list[CostAnalysis]:
        """列出费用分析。"""
        items = await self._analysis_repo.list_by_encounter(organization_id, encounter_id)
        return list(items)

    async def create_mapping(
        self,
        organization_id: str,
        internal_code: str,
        insurance_code: str,
        insurance_name: str = "",
        category: str = "other",
        coverage_rate: float = 1.0,
    ) -> InsuranceMapping:
        """创建医保编码映射。"""
        mapping = InsuranceMapping(
            mapping_id=f"imap-{uuid_hex()[:12]}",
            organization_id=organization_id,
            internal_code=internal_code,
            insurance_code=insurance_code,
            insurance_name=insurance_name,
            category=CostCategory(category),
            coverage_rate=coverage_rate,
        )
        await self._mapping_repo.save(mapping)
        return mapping

    async def get_mapping(
        self,
        organization_id: str,
        mapping_id: str,
    ) -> InsuranceMapping | None:
        """获取映射详情。"""
        return await self._mapping_repo.find_by_id(organization_id, mapping_id)

    async def list_mappings(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[InsuranceMapping], int]:
        """列出映射。"""
        items, total = await self._mapping_repo.list_by_organization(
            organization_id,
            limit=limit,
            offset=offset,
        )
        return list(items), total

    async def delete_mapping(
        self,
        organization_id: str,
        mapping_id: str,
    ) -> bool:
        """删除映射。"""
        mapping = await self._mapping_repo.find_by_id(organization_id, mapping_id)
        if mapping is None:
            return False
        return await self._mapping_repo.delete(organization_id, mapping_id)

    async def _get_existing_claim(
        self,
        organization_id: str,
        claim_id: str,
    ) -> InsuranceClaim:
        claim = await self._claim_repo.find_by_id(organization_id, claim_id)
        if claim is None:
            raise ValueError(f"结算记录 {claim_id} 不存在")
        return claim
