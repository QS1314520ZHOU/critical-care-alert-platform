"""规则包配置测试。"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from ccalert.domain.scoring.rulepacks import (
    ThresholdDef,
    compute_content_hash,
    load_rulepack,
    validate_thresholds,
)
from ccalert.domain.scoring.rulepacks.aki_rulepack import get_aki_rulepack
from ccalert.domain.scoring.rulepacks.gcs_rulepack import get_gcs_rulepack
from ccalert.domain.scoring.rulepacks.mews_rulepack import get_mews_rulepack
from ccalert.domain.scoring.rulepacks.news2_rulepack import NEWS2_CONFIG, get_news2_rulepack
from ccalert.domain.scoring.rulepacks.qsofa_rulepack import get_qsofa_rulepack
from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack, is_sofa2_ready
from ccalert.domain.scoring.rulepacks.sofa_rulepack import get_classic_sofa_1996_rulepack, get_sofa_rulepack


class TestRulepackLoading:
    def test_news2_loads(self):
        rp = get_news2_rulepack()
        assert rp.score_name == "NEWS2"
        assert rp.lifecycle_status == "experimental"
        assert rp.clinical_approval_status == "not_approved"

    def test_sofa_loads(self):
        rp = get_sofa_rulepack()
        assert rp.score_name == "SOFA"
        assert len(rp.components) == 7  # 6 organs, renal has 2 sub-components

    def test_qsofa_loads(self):
        rp = get_qsofa_rulepack()
        assert rp.score_name == "qSOFA"

    def test_aki_loads(self):
        rp = get_aki_rulepack()
        assert rp.score_name == "AKI"

    def test_gcs_loads(self):
        rp = get_gcs_rulepack()
        assert rp.score_name == "GCS"

    def test_mews_loads(self):
        rp = get_mews_rulepack()
        assert rp.score_name == "MEWS"
        assert rp.authority == "unverified"

    def test_all_experimental(self):
        for getter in [
            get_news2_rulepack,
            get_sofa_rulepack,
            get_qsofa_rulepack,
            get_aki_rulepack,
            get_gcs_rulepack,
            get_mews_rulepack,
        ]:
            rp = getter()
            assert rp.lifecycle_status == "experimental"
            assert rp.clinical_approval_status == "not_approved"


class TestProductionModeRejects:
    def test_rejects_unapproved_in_production(self):
        with pytest.raises(ValueError, match="未获临床审批"):
            load_rulepack(NEWS2_CONFIG, mode="production")

    def test_experimental_mode_accepts(self):
        rp = load_rulepack(NEWS2_CONFIG, mode="experimental")
        assert rp.score_name == "NEWS2"


class TestContentHash:
    def test_hash_stable(self):
        h1 = compute_content_hash({"a": 1, "b": 2})
        h2 = compute_content_hash({"a": 1, "b": 2})
        assert h1 == h2

    def test_hash_order_independent(self):
        h1 = compute_content_hash({"a": 1, "b": 2})
        h2 = compute_content_hash({"b": 2, "a": 1})
        assert h1 == h2

    def test_hash_changes_on_content_change(self):
        h1 = compute_content_hash({"a": 1})
        h2 = compute_content_hash({"a": 2})
        assert h1 != h2

    def test_hash_excludes_content_hash_field(self):
        h1 = compute_content_hash({"a": 1})
        h2 = compute_content_hash({"a": 1, "content_hash": "xxx"})
        assert h1 == h2


class TestThresholdValidation:
    def test_valid_thresholds(self):
        issues = validate_thresholds(
            [
                ThresholdDef(low=0, high=100, score=0),
                ThresholdDef(low=101, high=200, score=1),
            ]
        )
        assert issues == []

    def test_empty_thresholds_allowed(self):
        """Empty thresholds allowed for non-threshold-based components (e.g., AKI, GCS)."""
        issues = validate_thresholds([])
        assert issues == []

    def test_low_greater_than_high(self):
        issues = validate_thresholds([ThresholdDef(low=100, high=50, score=0)])
        assert any("低值大于高值" in i for i in issues)

    def test_score_out_of_range(self):
        issues = validate_thresholds([ThresholdDef(low=0, high=100, score=5)])
        assert any("超出 0-4" in i for i in issues)


class TestRulepackFrozen:
    def test_config_frozen(self):
        rp = get_news2_rulepack()
        with pytest.raises(ValidationError):
            rp.score_name = "changed"  # type: ignore[misc]


class TestSOFA6Organs:
    def test_exactly_6_organ_systems(self):
        """SOFA has 6 organ systems. Renal has 2 sub-components (creatinine + urine)."""
        rp = get_sofa_rulepack()
        assert len(rp.components) == 7
        names = [c.name for c in rp.components]
        assert len(set(names)) == 7
        expected = {
            "respiratory",
            "coagulation",
            "liver",
            "cardiovascular",
            "central_nervous_system",
            "renal_creatinine",
            "renal_urine",
        }
        assert set(names) == expected


class TestClassicSOFA1996Rulepack:
    def test_classic_sofa_loads(self):
        rp = get_classic_sofa_1996_rulepack()
        assert rp.score_name == "SOFA"
        assert rp.score_variant == "classic_sofa_1996"
        assert rp.rulepack_id == "classic-sofa-1996"
        assert rp.reference_year == 1996

    def test_classic_sofa_has_thresholds(self):
        rp = get_classic_sofa_1996_rulepack()
        for comp in rp.components:
            assert len(comp.thresholds) > 0, f"{comp.name} should have thresholds"


class TestSOFA2Rulepack:
    def test_sofa2_loads(self):
        rp = get_sofa2_rulepack()
        assert rp.score_name == "SOFA"
        assert rp.score_variant == "sofa_2_2025"
        assert rp.rulepack_id == "sofa-2-2025"
        assert rp.reference_year == 2025

    def test_sofa2_has_thresholds(self):
        """SOFA-2 thresholds are populated from official Table 2."""
        rp = get_sofa2_rulepack()
        for comp in rp.components:
            assert len(comp.thresholds) > 0, f"{comp.name} should have non-empty thresholds"

    def test_sofa2_is_ready(self):
        assert is_sofa2_ready() is True

    def test_sofa2_different_hash_from_classic(self):
        rp1 = get_classic_sofa_1996_rulepack()
        rp2 = get_sofa2_rulepack()
        assert rp1.content_hash != rp2.content_hash
