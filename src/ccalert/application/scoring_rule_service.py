"""评分规则管理服务。

职责：
- CRUD 规则版本
- 状态机转换
- 审批记录
- 金标准病例管理
- 内容哈希校验
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.repository import (
    GoldStandardCaseRepository,
    RuleApprovalRepository,
    ScoringRuleRepository,
)
from ..domain.scoring_rule import (
    GoldStandardCase,
    RuleApprovalRecord,
    RuleLifecycleStatus,
    ScoringRuleVersion,
    compute_rule_content_hash,
)


class ScoringRuleService:
    """评分规则管理服务。"""

    def __init__(
        self,
        rule_repo: ScoringRuleRepository,
        approval_repo: RuleApprovalRepository,
        gold_case_repo: GoldStandardCaseRepository,
        clock: Any = None,
    ) -> None:
        self._rule_repo = rule_repo
        self._approval_repo = approval_repo
        self._gold_case_repo = gold_case_repo
        self._clock = clock

    def _now(self) -> datetime:
        if self._clock and hasattr(self._clock, "now"):
            return self._clock.now()
        return datetime.now(UTC)

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    async def create_rule(
        self,
        *,
        organization_id: str,
        rule_name: str,
        rule_type: str,
        score_system: str,
        config_json: dict[str, Any] | None = None,
        description: str = "",
        authority: str = "",
        authority_reference: str = "",
        clinical_evidence: str = "",
        methodology: str = "",
        created_by: str = "",
    ) -> ScoringRuleVersion:
        """创建规则第一版（DRAFT）。"""
        rule_id = f"rule-{uuid_hex()[:12]}"
        content_hash = compute_rule_content_hash(config_json or {})
        now = self._now()

        rule = ScoringRuleVersion(
            rule_id=rule_id,
            version=1,
            rule_name=rule_name,
            rule_type=rule_type,
            score_system=score_system,
            config_json=config_json or {},
            content_hash=content_hash,
            description=description,
            authority=authority,
            authority_reference=authority_reference,
            clinical_evidence=clinical_evidence,
            methodology=methodology,
            organization_id=organization_id,
            lifecycle_status=RuleLifecycleStatus.DRAFT,
            is_active=False,
            created_by=created_by,
            created_at=now,
        )
        await self._rule_repo.save(rule)
        return rule

    async def get_rule(self, rule_id: str, version: int) -> ScoringRuleVersion | None:
        """获取指定版本。"""
        return await self._rule_repo.find_by_id(rule_id, version)

    async def get_active_version(self, rule_id: str) -> ScoringRuleVersion | None:
        """获取当前激活版本。"""
        return await self._rule_repo.find_active_version(rule_id)

    async def list_rules(
        self,
        organization_id: str = "",
        status: str | None = None,
        rule_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ScoringRuleVersion]:
        """列出规则（每个 rule_id 只返回最新版本）。"""
        all_rules = await self._rule_repo.list_rules(
            organization_id=organization_id,
            status=status,
            rule_type=rule_type,
            limit=10000,
        )
        # Deduplicate: keep latest version per rule_id
        seen: dict[str, ScoringRuleVersion] = {}
        for r in all_rules:
            if r.rule_id not in seen or r.version > seen[r.rule_id].version:
                seen[r.rule_id] = r
        results = sorted(seen.values(), key=lambda r: r.created_at, reverse=True)
        return results[offset : offset + limit]

    async def count_rules(
        self,
        organization_id: str = "",
        status: str | None = None,
    ) -> int:
        return await self._rule_repo.count_rules(organization_id, status)

    async def list_versions(self, rule_id: str) -> list[ScoringRuleVersion]:
        """列出规则所有版本。"""
        return await self._rule_repo.list_versions(rule_id)

    # ------------------------------------------------------------------
    # 版本管理
    # ------------------------------------------------------------------

    async def create_new_version(
        self,
        rule_id: str,
        *,
        actor: str,
        config_json: dict[str, Any] | None = None,
        rule_name: str = "",
        description: str = "",
        authority: str = "",
        clinical_evidence: str = "",
    ) -> ScoringRuleVersion:
        """从现有规则创建新版本（DRAFT）。

        修改必须创建新版本，不可原地修改。
        """
        versions = await self._rule_repo.list_versions(rule_id)
        if not versions:
            raise ValueError(f"规则不存在: {rule_id}")

        latest = max(versions, key=lambda v: v.version)
        new_version = latest.version + 1
        content_hash = compute_rule_content_hash(config_json or latest.config_json)
        now = self._now()

        rule = ScoringRuleVersion(
            rule_id=rule_id,
            version=new_version,
            rule_name=rule_name or latest.rule_name,
            rule_type=latest.rule_type,
            score_system=latest.score_system,
            config_json=config_json or latest.config_json,
            content_hash=content_hash,
            description=description or latest.description,
            authority=authority or latest.authority,
            authority_reference=latest.authority_reference,
            clinical_evidence=clinical_evidence or latest.clinical_evidence,
            methodology=latest.methodology,
            organization_id=latest.organization_id,
            facility_ids=latest.facility_ids,
            lifecycle_status=RuleLifecycleStatus.DRAFT,
            is_active=False,
            created_by=actor,
            created_at=now,
        )
        await self._rule_repo.save(rule)

        # 记录审批
        await self._record_approval(rule_id, new_version, "create_version", actor, f"从 v{latest.version} 创建")

        return rule

    # ------------------------------------------------------------------
    # 状态转换
    # ------------------------------------------------------------------

    async def transition_rule(
        self,
        rule_id: str,
        version: int,
        target_status: RuleLifecycleStatus,
        *,
        actor: str,
        comment: str = "",
    ) -> ScoringRuleVersion:
        """执行规则状态转换。"""
        rule = await self._rule_repo.find_by_id(rule_id, version)
        if rule is None:
            raise ValueError(f"规则不存在: {rule_id} v{version}")

        new_rule = rule.transition_to(target_status, actor=actor, comment=comment)
        await self._rule_repo.save(new_rule)

        # 记录审批
        action_name = f"transition_to_{target_status.value}"
        await self._record_approval(rule_id, version, action_name, actor, comment)

        # 如果激活，停用同 rule_id 的其他版本
        if target_status == RuleLifecycleStatus.ACTIVE:
            await self._deactivate_other_versions(rule_id, version)

        return new_rule

    async def _deactivate_other_versions(self, rule_id: str, active_version: int) -> None:
        """停用同规则的其他激活版本。"""
        versions = await self._rule_repo.list_versions(rule_id)
        for v in versions:
            if v.version != active_version and v.is_active:
                deactivated = v.model_copy(update={"is_active": False})
                await self._rule_repo.save(deactivated)

    async def _record_approval(
        self,
        rule_id: str,
        version: int,
        action: str,
        actor: str,
        comment: str = "",
    ) -> None:
        """记录审批操作。"""
        record = RuleApprovalRecord(
            record_id=uuid_hex(),
            rule_id=rule_id,
            version=version,
            action=action,
            actor_id=actor,
            comment=comment,
            timestamp=self._now(),
        )
        await self._approval_repo.save(record)

    # ------------------------------------------------------------------
    # 审批记录
    # ------------------------------------------------------------------

    async def list_approvals(self, rule_id: str, version: int | None = None) -> list[RuleApprovalRecord]:
        """列出规则审批记录。"""
        return await self._approval_repo.list_by_rule(rule_id, version)

    # ------------------------------------------------------------------
    # 金标准病例
    # ------------------------------------------------------------------

    async def create_gold_case(
        self,
        *,
        organization_id: str,
        rule_id: str,
        rule_version: int = 0,
        patient_snapshot: dict[str, Any] | None = None,
        clinical_data: list[dict[str, Any]] | None = None,
        evaluation_time: datetime | None = None,
        expected_score: float = 0.0,
        expected_severity: str = "",
        expected_priority: str = "",
        expected_event_generated: bool = False,
        description: str = "",
        source: str = "",
        created_by: str = "",
    ) -> GoldStandardCase:
        """创建金标准病例。"""
        case = GoldStandardCase(
            case_id=f"gs-{uuid_hex()[:12]}",
            organization_id=organization_id,
            rule_id=rule_id,
            rule_version=rule_version,
            patient_snapshot=patient_snapshot or {},
            clinical_data=clinical_data or [],
            evaluation_time=evaluation_time or self._now(),
            expected_score=expected_score,
            expected_severity=expected_severity,
            expected_priority=expected_priority,
            expected_event_generated=expected_event_generated,
            description=description,
            source=source,
            created_by=created_by,
            created_at=self._now(),
        )
        await self._gold_case_repo.save(case)
        return case

    async def get_gold_case(self, case_id: str) -> GoldStandardCase | None:
        return await self._gold_case_repo.find_by_id(case_id)

    async def list_gold_cases(
        self,
        organization_id: str = "",
        rule_id: str = "",
    ) -> list[GoldStandardCase]:
        if rule_id:
            return await self._gold_case_repo.list_by_rule(rule_id)
        return await self._gold_case_repo.list_all(organization_id)

    async def verify_gold_case(
        self,
        case_id: str,
        *,
        result: str,
        actor: str = "",
    ) -> GoldStandardCase | None:
        """验证金标准病例结果。"""
        case = await self._gold_case_repo.find_by_id(case_id)
        if case is None:
            return None
        updated = case.model_copy(
            update={
                "last_verified_at": self._now(),
                "last_verified_result": result,
            }
        )
        await self._gold_case_repo.save(updated)
        return updated
