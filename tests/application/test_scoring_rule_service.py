"""ScoringRuleService 测试。"""

from __future__ import annotations

import pytest

from ccalert.application.scoring_rule_service import ScoringRuleService
from ccalert.domain.scoring_rule import RuleLifecycleStatus
from ccalert.infra.memory_repository import (
    MemoryGoldStandardCaseRepository,
    MemoryRuleApprovalRepository,
    MemoryScoringRuleRepository,
)


@pytest.fixture
def rule_repo():
    return MemoryScoringRuleRepository()


@pytest.fixture
def approval_repo():
    return MemoryRuleApprovalRepository()


@pytest.fixture
def gold_case_repo():
    return MemoryGoldStandardCaseRepository()


@pytest.fixture
def service(rule_repo, approval_repo, gold_case_repo):
    return ScoringRuleService(rule_repo, approval_repo, gold_case_repo)


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------


class TestCreateRule:
    @pytest.mark.asyncio
    async def test_create_first_version(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="经典 SOFA 1996",
            rule_type="sofa",
            score_system="sofa_classic_1996",
            description="Sepsis-related Organ Failure Assessment",
            created_by="admin",
        )
        assert rule.rule_id.startswith("rule-")
        assert rule.version == 1
        assert rule.lifecycle_status == RuleLifecycleStatus.DRAFT
        assert rule.is_active is False
        assert rule.content_hash != ""

    @pytest.mark.asyncio
    async def test_create_with_config(self, service):
        config = {"components": [{"name": "paO2_FiO2"}], "thresholds": []}
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
            config_json=config,
        )
        assert rule.config_json == config
        assert rule.content_hash != ""

    @pytest.mark.asyncio
    async def test_create_empty_name_rejected(self, service):
        with pytest.raises(ValueError, match="不能为空"):
            await service.create_rule(
                organization_id="org-1",
                rule_name="",
                rule_type="sofa",
                score_system="sofa",
            )


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------


class TestGetRule:
    @pytest.mark.asyncio
    async def test_get_by_version(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        found = await service.get_rule(rule.rule_id, 1)
        assert found is not None
        assert found.rule_id == rule.rule_id

    @pytest.mark.asyncio
    async def test_get_nonexistent_returns_none(self, service):
        found = await service.get_rule("nonexistent", 1)
        assert found is None

    @pytest.mark.asyncio
    async def test_list_rules(self, service):
        await service.create_rule(organization_id="org-1", rule_name="SOFA", rule_type="sofa", score_system="sofa")
        await service.create_rule(organization_id="org-1", rule_name="NEWS2", rule_type="news2", score_system="news2")
        rules = await service.list_rules(organization_id="org-1")
        assert len(rules) == 2

    @pytest.mark.asyncio
    async def test_count_rules(self, service):
        await service.create_rule(organization_id="org-1", rule_name="SOFA", rule_type="sofa", score_system="sofa")
        count = await service.count_rules(organization_id="org-1")
        assert count == 1


# ---------------------------------------------------------------------------
# Versioning
# ---------------------------------------------------------------------------


class TestCreateNewVersion:
    @pytest.mark.asyncio
    async def test_create_v2(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        v2 = await service.create_new_version(rule.rule_id, actor="admin")
        assert v2.version == 2
        assert v2.lifecycle_status == RuleLifecycleStatus.DRAFT
        assert v2.is_active is False

    @pytest.mark.asyncio
    async def test_versions_list(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        await service.create_new_version(rule.rule_id, actor="admin")
        await service.create_new_version(rule.rule_id, actor="admin")
        versions = await service.list_versions(rule.rule_id)
        assert len(versions) == 3
        assert [v.version for v in versions] == [1, 2, 3]

    @pytest.mark.asyncio
    async def test_create_version_nonexistent_raises(self, service):
        with pytest.raises(ValueError, match="不存在"):
            await service.create_new_version("nonexistent", actor="admin")


# ---------------------------------------------------------------------------
# Lifecycle transitions
# ---------------------------------------------------------------------------


class TestTransition:
    @pytest.mark.asyncio
    async def test_happy_path_draft_to_active(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        # DRAFT -> VALIDATING
        r = await service.transition_rule(rule.rule_id, 1, RuleLifecycleStatus.VALIDATING, actor="admin")
        assert r.lifecycle_status == RuleLifecycleStatus.VALIDATING

        # VALIDATING -> VALIDATED
        r = await service.transition_rule(rule.rule_id, 1, RuleLifecycleStatus.VALIDATED, actor="admin")
        assert r.lifecycle_status == RuleLifecycleStatus.VALIDATED

        # VALIDATED -> PENDING_REVIEW
        r = await service.transition_rule(rule.rule_id, 1, RuleLifecycleStatus.PENDING_REVIEW, actor="admin")
        assert r.lifecycle_status == RuleLifecycleStatus.PENDING_REVIEW
        assert r.submitted_by == "admin"

        # PENDING_REVIEW -> APPROVED
        r = await service.transition_rule(
            rule.rule_id, 1, RuleLifecycleStatus.APPROVED, actor="reviewer", comment="通过"
        )
        assert r.lifecycle_status == RuleLifecycleStatus.APPROVED
        assert r.approved_by == "reviewer"
        assert r.review_comment == "通过"

        # APPROVED -> ACTIVE
        r = await service.transition_rule(rule.rule_id, 1, RuleLifecycleStatus.ACTIVE, actor="admin")
        assert r.lifecycle_status == RuleLifecycleStatus.ACTIVE
        assert r.is_active is True

    @pytest.mark.asyncio
    async def test_invalid_transition_raises(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        with pytest.raises(ValueError, match="不允许"):
            await service.transition_rule(rule.rule_id, 1, RuleLifecycleStatus.ACTIVE, actor="admin")

    @pytest.mark.asyncio
    async def test_reject_at_any_stage(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        r = await service.transition_rule(
            rule.rule_id, 1, RuleLifecycleStatus.REJECTED, actor="reviewer", comment="不合格"
        )
        assert r.lifecycle_status == RuleLifecycleStatus.REJECTED
        assert r.rejection_reason == "不合格"

    @pytest.mark.asyncio
    async def test_retire_active(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        # Fast-track to ACTIVE
        for status in [
            RuleLifecycleStatus.VALIDATING,
            RuleLifecycleStatus.VALIDATED,
            RuleLifecycleStatus.PENDING_REVIEW,
            RuleLifecycleStatus.APPROVED,
            RuleLifecycleStatus.ACTIVE,
        ]:
            await service.transition_rule(rule.rule_id, 1, status, actor="admin")

        # RETIRE
        r = await service.transition_rule(rule.rule_id, 1, RuleLifecycleStatus.RETIRED, actor="admin")
        assert r.lifecycle_status == RuleLifecycleStatus.RETIRED
        assert r.is_active is False

    @pytest.mark.asyncio
    async def test_deactivate_other_versions_on_activate(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        # Fast-track v1 to ACTIVE
        for status in [
            RuleLifecycleStatus.VALIDATING,
            RuleLifecycleStatus.VALIDATED,
            RuleLifecycleStatus.PENDING_REVIEW,
            RuleLifecycleStatus.APPROVED,
            RuleLifecycleStatus.ACTIVE,
        ]:
            await service.transition_rule(rule.rule_id, 1, status, actor="admin")

        # Create v2 and activate
        await service.create_new_version(rule.rule_id, actor="admin")
        for status in [
            RuleLifecycleStatus.VALIDATING,
            RuleLifecycleStatus.VALIDATED,
            RuleLifecycleStatus.PENDING_REVIEW,
            RuleLifecycleStatus.APPROVED,
            RuleLifecycleStatus.ACTIVE,
        ]:
            await service.transition_rule(rule.rule_id, 2, status, actor="admin")

        # v1 should be deactivated
        v1 = await service.get_rule(rule.rule_id, 1)
        v2 = await service.get_rule(rule.rule_id, 2)
        assert v1 is not None
        assert v2 is not None
        assert v1.is_active is False
        assert v2.is_active is True

    @pytest.mark.asyncio
    async def test_transition_nonexistent_raises(self, service):
        with pytest.raises(ValueError, match="不存在"):
            await service.transition_rule("nonexistent", 1, RuleLifecycleStatus.ACTIVE, actor="admin")


# ---------------------------------------------------------------------------
# Approvals
# ---------------------------------------------------------------------------


class TestApprovals:
    @pytest.mark.asyncio
    async def test_approvals_recorded(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        await service.transition_rule(rule.rule_id, 1, RuleLifecycleStatus.VALIDATING, actor="admin")
        await service.transition_rule(rule.rule_id, 1, RuleLifecycleStatus.VALIDATED, actor="admin")

        records = await service.list_approvals(rule.rule_id)
        assert len(records) == 2
        assert records[0].action == "transition_to_validating"
        assert records[1].action == "transition_to_validated"

    @pytest.mark.asyncio
    async def test_version_creation_recorded(self, service):
        rule = await service.create_rule(
            organization_id="org-1",
            rule_name="SOFA",
            rule_type="sofa",
            score_system="sofa",
        )
        await service.create_new_version(rule.rule_id, actor="admin")
        records = await service.list_approvals(rule.rule_id, version=2)
        assert len(records) == 1
        assert records[0].action == "create_version"


# ---------------------------------------------------------------------------
# Gold Standard Cases
# ---------------------------------------------------------------------------


class TestGoldStandardCases:
    @pytest.mark.asyncio
    async def test_create_gold_case(self, service):
        case = await service.create_gold_case(
            organization_id="org-1",
            rule_id="rule-001",
            rule_version=1,
            expected_score=12.0,
            expected_severity="critical",
            description="典型脓毒症患者",
        )
        assert case.case_id.startswith("gs-")
        assert case.expected_score == 12.0

    @pytest.mark.asyncio
    async def test_list_gold_cases(self, service):
        await service.create_gold_case(organization_id="org-1", rule_id="rule-001")
        await service.create_gold_case(organization_id="org-1", rule_id="rule-001")
        cases = await service.list_gold_cases(rule_id="rule-001")
        assert len(cases) == 2

    @pytest.mark.asyncio
    async def test_verify_gold_case(self, service):
        case = await service.create_gold_case(
            organization_id="org-1",
            rule_id="rule-001",
            expected_score=12.0,
        )
        verified = await service.verify_gold_case(case.case_id, result="pass", actor="tester")
        assert verified is not None
        assert verified.last_verified_result == "pass"
        assert verified.last_verified_at is not None

    @pytest.mark.asyncio
    async def test_get_gold_case(self, service):
        case = await service.create_gold_case(
            organization_id="org-1",
            rule_id="rule-001",
        )
        found = await service.get_gold_case(case.case_id)
        assert found is not None
        assert found.case_id == case.case_id

    @pytest.mark.asyncio
    async def test_get_nonexistent_gold_case(self, service):
        found = await service.get_gold_case("nonexistent")
        assert found is None


# ---------------------------------------------------------------------------
# Content Hash
# ---------------------------------------------------------------------------


class TestContentHash:
    @pytest.mark.asyncio
    async def test_same_content_same_hash(self, service):
        config = {"components": [{"name": "paO2_FiO2"}]}
        r1 = await service.create_rule(
            organization_id="org-1", rule_name="SOFA", rule_type="sofa", score_system="sofa", config_json=config
        )
        r2 = await service.create_rule(
            organization_id="org-1", rule_name="SOFA2", rule_type="sofa", score_system="sofa", config_json=config
        )
        # Different rule_name but same config_json -> different hash because rule_name is in config
        # Actually config_json doesn't include rule_name, so hashes should match
        assert r1.content_hash == r2.content_hash

    @pytest.mark.asyncio
    async def test_different_content_different_hash(self, service):
        r1 = await service.create_rule(
            organization_id="org-1", rule_name="SOFA", rule_type="sofa", score_system="sofa", config_json={"a": 1}
        )
        r2 = await service.create_rule(
            organization_id="org-1", rule_name="SOFA", rule_type="sofa", score_system="sofa", config_json={"a": 2}
        )
        assert r1.content_hash != r2.content_hash
