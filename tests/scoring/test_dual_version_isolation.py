"""双版本隔离测试。

验证 classic-sofa-1996 和 sofa-2-2025 的结果、缓存键、去重键完全隔离。
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.enums import ScoreVariant
from ccalert.domain.scoring.rulepacks.loaded_rulepack import LoadedRulepack
from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack
from ccalert.domain.scoring.rulepacks.sofa_rulepack import get_classic_sofa_1996_rulepack
from ccalert.domain.scoring.sofa_router import (
    ProductionExecutionRejectedError,
    SOFAVersionMismatchError,
    calculate_sofa,
)
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _make_spec() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="sofa-spec",
        score_name="SOFA",
        rulepack_version="test",
        components=[
            WindowSpec(
                component_name="respiratory",
                lookback_window=__import__("datetime").timedelta(hours=24),
                max_staleness=__import__("datetime").timedelta(hours=4),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="coagulation",
                lookback_window=__import__("datetime").timedelta(hours=24),
                max_staleness=__import__("datetime").timedelta(hours=12),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="liver",
                lookback_window=__import__("datetime").timedelta(hours=24),
                max_staleness=__import__("datetime").timedelta(hours=12),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="cardiovascular",
                lookback_window=__import__("datetime").timedelta(hours=24),
                max_staleness=__import__("datetime").timedelta(hours=1),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="central_nervous_system",
                lookback_window=__import__("datetime").timedelta(hours=24),
                max_staleness=__import__("datetime").timedelta(hours=8),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="renal",
                lookback_window=__import__("datetime").timedelta(hours=24),
                max_staleness=__import__("datetime").timedelta(hours=12),
                aggregation="worst",
            ),
        ],
    )


class TestDualVersionIsolation:
    def test_different_rulepack_ids(self):
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        assert rp1.config.rulepack_id != rp2.config.rulepack_id

    def test_different_content_hashes(self):
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        assert rp1.content_hash != rp2.content_hash

    def test_different_score_variants(self):
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        assert rp1.config.score_variant == "classic_sofa_1996"
        assert rp2.config.score_variant == "sofa_2_2025"

    def test_different_reference_years(self):
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        assert rp1.config.reference_year == 1996
        assert rp2.config.reference_year == 2025

    def test_classic_has_thresholds(self):
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        for comp in rp1.config.components:
            assert len(comp.thresholds) > 0, f"{comp.name} should have thresholds"

    def test_sofa2_has_complete_thresholds(self):
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        for comp in rp2.config.components:
            assert comp.thresholds, f"{comp.name} should have executable thresholds"

    def test_variant_enum_values(self):
        assert ScoreVariant.CLASSIC_SOFA_1996 == "classic_sofa_1996"
        assert ScoreVariant.SOFA_2_2025 == "sofa_2_2025"

    def test_classic_and_sofa2_executable_in_experimental_mode(self):
        """经典 SOFA 和完成技术验证的 SOFA-2 均可在实验环境执行。"""
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        assert rp1.config.executable is True
        assert rp2.config.executable is True

    def test_classic_verified_sofa2_technical_verified(self):
        """SOFA-2 具有技术验证状态但尚未获得临床批准。"""
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        assert rp1.config.verification_status == "verified"
        assert rp2.config.verification_status == "technical_verified"
        assert rp2.config.clinical_approval_status == "not_approved"

    def test_sofa2_production_rejects_calculation(self):
        """未临床批准的 SOFA-2 禁止在 production 环境运行。"""
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        with pytest.raises(ProductionExecutionRejectedError):
            calculate_sofa(
                variant=ScoreVariant.SOFA_2_2025,
                rulepack=rp2,
                observations=[],
                evaluation_time=BASE,
                window_spec=_make_spec(),
                execution_mode="production",
            )

    def test_variant_mismatch_rejected(self):
        """variant 与 rulepack 不匹配时拒绝计算。"""
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        with pytest.raises(SOFAVersionMismatchError):
            calculate_sofa(
                variant=ScoreVariant.SOFA_2_2025,
                rulepack=rp1,
                observations=[],
                evaluation_time=BASE,
                window_spec=_make_spec(),
            )
