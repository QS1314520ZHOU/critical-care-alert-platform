"""经典 SOFA 1996 完整测试。

来源: Vincent JL et al. Intensive Care Med. 1996;22:707-710.
case_kind: reference_derived_synthetic
score_variant: classic_sofa_1996
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.enums import ObservationCategory, ScoreVariant
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.sofa import SOFACalculator
from ccalert.domain.scoring.rulepacks.loaded_rulepack import LoadedRulepack
from ccalert.domain.scoring.rulepacks.sofa_rulepack import get_classic_sofa_1996_rulepack
from ccalert.domain.scoring.sofa_router import (
    ProductionExecutionRejectedError,
    SOFAVersionMismatchError,
    calculate_sofa,
)
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _obs(code: str, value: float, unit: str = "", hours_ago: float = 1.0) -> Observation:
    return Observation(
        category=ObservationCategory.LABORATORY,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=BASE - timedelta(hours=hours_ago),
    )


def _make_spec() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="classic-sofa-1996-spec",
        score_name="SOFA",
        rulepack_version="classic-sofa-1996.1",
        components=[
            WindowSpec(
                component_name="respiratory",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=4),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="coagulation",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=12),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="liver",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=12),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="cardiovascular",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=1),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="central_nervous_system",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=8),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="renal",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=12),
                aggregation="worst",
            ),
        ],
    )


@pytest.fixture
def rulepack() -> LoadedRulepack:
    return LoadedRulepack(get_classic_sofa_1996_rulepack())


class TestClassicSOFARespiratory:
    """经典 SOFA 呼吸分项完整边界测试。

    来源: Vincent JL et al. Intensive Care Med. 1996;22:707-710, Table 1.
    PaO2/FiO2 阈值: ≥400→0, <400→1, <300→2, <200→3, <100→4
    分值 3 和 4 需要机械通气条件（当前计算器不验证此条件）。
    """

    def test_score_0(self, rulepack):
        obs = [_obs("param_PaO2", 500), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 0  # 500/1.0=500 >= 400

    def test_score_0_exact_boundary(self, rulepack):
        """PaO2/FiO2 = 400 exactly → score 0."""
        obs = [_obs("param_PaO2", 400), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 0

    def test_score_0_high_ratio(self, rulepack):
        """PaO2/FiO2 = 600 → score 0."""
        obs = [_obs("param_PaO2", 300), _obs("param_FiO2", 0.5)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 0

    def test_score_1(self, rulepack):
        obs = [_obs("param_PaO2", 350), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 1  # 350/1.0=350, 300-399

    def test_score_1_exact_300(self, rulepack):
        """PaO2/FiO2 = 300 exactly → score 1 (ratio >= 300)."""
        obs = [_obs("param_PaO2", 150), _obs("param_FiO2", 0.5)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 1

    def test_score_1_just_below_400(self, rulepack):
        """PaO2/FiO2 = 399 → score 1."""
        obs = [_obs("param_PaO2", 399), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 1

    def test_score_2(self, rulepack):
        obs = [_obs("param_PaO2", 250), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 2  # 250/1.0=250, 200-299

    def test_score_2_exact_200(self, rulepack):
        """PaO2/FiO2 = 200 exactly → score 2 (ratio >= 200)."""
        obs = [_obs("param_PaO2", 100), _obs("param_FiO2", 0.5)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 2

    def test_score_2_just_below_300(self, rulepack):
        """PaO2/FiO2 = 299 → score 2."""
        obs = [_obs("param_PaO2", 299), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 2

    def test_score_3(self, rulepack):
        obs = [_obs("param_PaO2", 150), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 3  # 150/1.0=150, 100-199

    def test_score_3_exact_100(self, rulepack):
        """PaO2/FiO2 = 100 exactly → score 3 (ratio >= 100)."""
        obs = [_obs("param_PaO2", 50), _obs("param_FiO2", 0.5)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 3

    def test_score_3_just_below_200(self, rulepack):
        """PaO2/FiO2 = 199 → score 3."""
        obs = [_obs("param_PaO2", 199), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 3

    def test_score_3_requires_mechanical_ventilation_documented(self, rulepack):
        """Score 3 requires mechanical ventilation per Vincent 1996.

        Current calculator does NOT verify ventilation status.
        This test documents the clinical requirement.
        """
        obs = [_obs("param_PaO2", 150), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 3
        # Note: clinical requirement for mechanical ventilation not enforced

    def test_score_4(self, rulepack):
        obs = [_obs("param_PaO2", 80), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 4  # 80/1.0=80, <100

    def test_score_4_just_below_100(self, rulepack):
        """PaO2/FiO2 = 99 → score 4."""
        obs = [_obs("param_PaO2", 99), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 4

    def test_score_4_very_low(self, rulepack):
        """PaO2/FiO2 = 50 → score 4."""
        obs = [_obs("param_PaO2", 50), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 4

    def test_score_4_requires_mechanical_ventilation_documented(self, rulepack):
        """Score 4 requires mechanical ventilation per Vincent 1996.

        Current calculator does NOT verify ventilation status.
        This test documents the clinical requirement.
        """
        obs = [_obs("param_PaO2", 80), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        assert resp.score_points == 4
        # Note: clinical requirement for mechanical ventilation not enforced

    def test_pair_time_too_far(self, rulepack):
        obs = [
            Observation(
                category=ObservationCategory.LABORATORY,
                code="param_PaO2",
                display_name="PaO2",
                value_number=200,
                unit="mmHg",
                observed_at=BASE - timedelta(hours=2),
            ),
            Observation(
                category=ObservationCategory.DEVICE_PARAMETER,
                code="param_FiO2",
                display_name="FiO2",
                value_number=0.5,
                unit="fraction",
                observed_at=BASE - timedelta(minutes=5),
            ),
        ]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert "respiratory" in r.missing_items

    def test_pair_time_exactly_30min(self, rulepack):
        """PaO2 and FiO2 exactly 30 minutes apart → still valid."""
        obs = [
            Observation(
                category=ObservationCategory.LABORATORY,
                code="param_PaO2",
                display_name="PaO2",
                value_number=200,
                unit="mmHg",
                observed_at=BASE - timedelta(minutes=35),
            ),
            Observation(
                category=ObservationCategory.DEVICE_PARAMETER,
                code="param_FiO2",
                display_name="FiO2",
                value_number=0.5,
                unit="fraction",
                observed_at=BASE - timedelta(minutes=5),
            ),
        ]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        # 200/0.5=400 → ratio >= 400 → score 0
        assert resp.score_points == 0

    def test_pair_time_just_over_30min(self, rulepack):
        """PaO2 and FiO2 31 minutes apart → rejected."""
        obs = [
            Observation(
                category=ObservationCategory.LABORATORY,
                code="param_PaO2",
                display_name="PaO2",
                value_number=200,
                unit="mmHg",
                observed_at=BASE - timedelta(minutes=36),
            ),
            Observation(
                category=ObservationCategory.DEVICE_PARAMETER,
                code="param_FiO2",
                display_name="FiO2",
                value_number=0.5,
                unit="fraction",
                observed_at=BASE - timedelta(minutes=5),
            ),
        ]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert "respiratory" in r.missing_items

    def test_fio2_as_air_21_percent(self, rulepack):
        """FiO2 as 0.21 (room air) → valid calculation."""
        obs = [_obs("param_PaO2", 100), _obs("param_FiO2", 0.21)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        resp = [c for c in r.components if c.name == "respiratory"][0]
        # 100/0.21 ≈ 476 → score 0
        assert resp.score_points == 0

    def test_missing_pao2(self, rulepack):
        """Missing PaO2 → respiratory missing."""
        obs = [_obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert "respiratory" in r.missing_items

    def test_missing_fio2(self, rulepack):
        """Missing FiO2 → respiratory missing."""
        obs = [_obs("param_PaO2", 200)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert "respiratory" in r.missing_items


class TestClassicSOFAUrine:
    """经典 SOFA 尿量路径测试。

    尿量路径阈值: <200 mL/24h → 4, 200-499 → 3, ≥500 → 0
    无分值 1 和 2。
    """

    def test_urine_below_200_score_4(self, rulepack):
        obs = [_obs("urine_output", 150)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 4

    def test_urine_200_score_3(self, rulepack):
        obs = [_obs("urine_output", 200)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 3

    def test_urine_499_score_3(self, rulepack):
        obs = [_obs("urine_output", 499)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 3

    def test_urine_500_score_0(self, rulepack):
        obs = [_obs("urine_output", 500)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 0

    def test_urine_199_99_score_4(self, rulepack):
        obs = [_obs("urine_output", 199.99)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 4

    def test_urine_499_99_score_3(self, rulepack):
        obs = [_obs("urine_output", 499.99)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 3

    def test_weight_not_needed(self, rulepack):
        obs = [_obs("urine_output", 150)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 4  # works without weight


class TestClassicSOFARenalCombination:
    """经典 SOFA 肾脏两路径组合测试。

    renal_score = max(creatinine_path_score, urine_path_score)
    因此尿量 ≥500（尿量路径 0）不代表整个肾脏分项为 0。
    """

    def test_urine_0_crea_1(self, rulepack):
        """尿量 0 分、肌酐 1 分 → max(0,1) = 1."""
        obs = [_obs("CREA", 150), _obs("urine_output", 800)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 1

    def test_urine_0_crea_2(self, rulepack):
        """尿量 0 分、肌酐 2 分 → max(0,2) = 2."""
        obs = [_obs("CREA", 200), _obs("urine_output", 800)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 2

    def test_urine_3_crea_1(self, rulepack):
        """尿量 3 分、肌酐 1 分 → max(3,1) = 3."""
        obs = [_obs("CREA", 150), _obs("urine_output", 300)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 3

    def test_urine_3_crea_4(self, rulepack):
        """尿量 3 分、肌酐 4 分 → max(3,4) = 4."""
        obs = [_obs("CREA", 500), _obs("urine_output", 300)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 4

    def test_urine_4_crea_3(self, rulepack):
        """尿量 4 分、肌酐 3 分 → max(4,3) = 4."""
        obs = [_obs("CREA", 400), _obs("urine_output", 100)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 4

    def test_urine_0_crea_0(self, rulepack):
        """尿量 0 分、肌酐 0 分 → 0."""
        obs = [_obs("CREA", 80), _obs("urine_output", 800)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 0

    def test_only_creatinine(self, rulepack):
        """仅肌酐路径 → 使用肌酐分值。"""
        obs = [_obs("CREA", 200)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 2
        assert any("Urine" in dq for dq in r.data_quality_issues)

    def test_only_urine(self, rulepack):
        """仅尿量路径 → 使用尿量分值。"""
        obs = [_obs("urine_output", 150)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 4
        assert any("Creatinine" in dq for dq in r.data_quality_issues)

    def test_both_missing(self, rulepack):
        """两者均缺失 → renal 缺失。"""
        obs = [_obs("param_PaO2", 400), _obs("param_FiO2", 1.0)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert "renal" in r.missing_items

    def test_urine_500_does_not_zero_renal_when_crea_high(self, rulepack):
        """尿量 ≥500（尿量路径 0）不代表肾脏分项为 0。"""
        obs = [_obs("CREA", 200), _obs("urine_output", 1000)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        renal = [c for c in r.components if c.name == "renal"][0]
        assert renal.score_points == 2  # max(2, 0) = 2, NOT 0


class TestClassicSOFARulepackDriven:
    def test_rulepack_loaded(self, rulepack):
        assert rulepack.score_name == "SOFA"
        assert rulepack.config.score_variant == "classic_sofa_1996"
        assert rulepack.config.reference_year == 1996

    def test_content_hash_64_chars(self, rulepack):
        assert len(rulepack.content_hash) == 64

    def test_result_contains_variant(self, rulepack):
        obs = [
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
            _obs("CREA", 80),
        ]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert r.score_variant == "classic_sofa_1996"
        assert r.rulepack_id == "classic-sofa-1996"

    def test_variant_mismatch_rejected(self, rulepack):
        with pytest.raises(SOFAVersionMismatchError):
            calculate_sofa(
                variant=ScoreVariant.SOFA_2_2025,
                rulepack=rulepack,
                observations=[],
                evaluation_time=BASE,
                window_spec=_make_spec(),
            )

    def test_sofa2_production_rejected(self):
        from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack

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


class TestClassicSOFAcoagulation:
    """经典 SOFA 凝血（血小板）分项边界测试。

    来源: Vincent JL et al. 1996, Table 1.
    PLT 阈值: ≥150→0, <150→1, <100→2, <50→3, <20→4
    单位: ×10³/μL
    """

    def test_plt_200_score_0(self, rulepack):
        obs = [_obs("PLT", 200)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 0

    def test_plt_150_exact_score_0(self, rulepack):
        """PLT=150 → ≥150 → score 0."""
        obs = [_obs("PLT", 150)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 0

    def test_plt_149_score_1(self, rulepack):
        """PLT=149 → <150 → score 1."""
        obs = [_obs("PLT", 149)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 1

    def test_plt_100_exact_score_1(self, rulepack):
        """PLT=100 → ≥100 → score 1."""
        obs = [_obs("PLT", 100)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 1

    def test_plt_99_score_2(self, rulepack):
        """PLT=99 → <100 → score 2."""
        obs = [_obs("PLT", 99)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 2

    def test_plt_50_exact_score_2(self, rulepack):
        """PLT=50 → ≥50 → score 2."""
        obs = [_obs("PLT", 50)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 2

    def test_plt_49_score_3(self, rulepack):
        """PLT=49 → <50 → score 3."""
        obs = [_obs("PLT", 49)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 3

    def test_plt_20_exact_score_3(self, rulepack):
        """PLT=20 → ≥20 → score 3."""
        obs = [_obs("PLT", 20)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 3

    def test_plt_19_score_4(self, rulepack):
        """PLT=19 → <20 → score 4."""
        obs = [_obs("PLT", 19)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "coagulation"][0]
        assert comp.score_points == 4


class TestClassicSOFALiver:
    """经典 SOFA 肝脏（总胆红素）分项边界测试。

    来源: Vincent JL et al. 1996, Table 1.
    TBIL 阈值 (μmol/L): <20→0, 20-33→1, 33.1-102→2, 102.1-204→3, ≥204→4
    """

    def test_bili_10_score_0(self, rulepack):
        obs = [_obs("TBIL", 10)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 0

    def test_bili_19_score_0(self, rulepack):
        """TBIL=19 μmol/L → <20 → score 0."""
        obs = [_obs("TBIL", 19)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 0

    def test_bili_20_score_1(self, rulepack):
        """TBIL=20 μmol/L → ≥20 → score 1."""
        obs = [_obs("TBIL", 20)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 1

    def test_bili_33_score_2(self, rulepack):
        """TBIL=33 μmol/L → NOT <33 → score 2 (strict < boundary)."""
        obs = [_obs("TBIL", 33)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 2

    def test_bili_32_score_1(self, rulepack):
        """TBIL=32 μmol/L → <33 → score 1."""
        obs = [_obs("TBIL", 32)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 1

    def test_bili_102_score_3(self, rulepack):
        """TBIL=102 μmol/L → NOT <102 → score 3 (strict < boundary)."""
        obs = [_obs("TBIL", 102)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 3

    def test_bili_101_score_2(self, rulepack):
        """TBIL=101 μmol/L → <102 → score 2."""
        obs = [_obs("TBIL", 101)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 2

    def test_bili_204_score_4(self, rulepack):
        """TBIL=204 μmol/L → ≥204 → score 4 (strict < boundary)."""
        obs = [_obs("TBIL", 204)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 4

    def test_bili_203_score_3(self, rulepack):
        """TBIL=203 μmol/L → <204 → score 3."""
        obs = [_obs("TBIL", 203)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 3

    def test_bili_205_score_4(self, rulepack):
        """TBIL=205 μmol/L → >204 → score 4."""
        obs = [_obs("TBIL", 205)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        comp = [c for c in r.components if c.name == "liver"][0]
        assert comp.score_points == 4


class TestClassicSOFACardiovascular:
    """经典 SOFA 心血管分项边界测试。

    来源: Vincent JL et al. 1996, Table 1.
    经典 SOFA 使用单一剂量阈值（不分 NE/Epi）。
    dose=0→0, dose<0.1→1, dose<0.2→2, dose<0.5→3, dose≥0.5→4
    无血管活性药时默认 score=0（不是 missing）。
    """

    def test_no_pressors_score_0(self, rulepack):
        """无血管活性药 → score 0（不是 missing）。"""
        obs = [
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("CREA", 80),
            _obs("param_score_gcs_obs", 15),
        ]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cv = [c for c in r.components if c.name == "cardiovascular"][0]
        assert cv.score_points == 0

    def test_dose_0_05_score_1(self, rulepack):
        """dose=0.05 → <0.1 → score 1."""
        obs = [_obs("vasopressor_dose", 0.05)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cv = [c for c in r.components if c.name == "cardiovascular"][0]
        assert cv.score_points == 1

    def test_dose_0_1_score_2(self, rulepack):
        """dose=0.1 → ≥0.1, <0.2 → score 2."""
        obs = [_obs("vasopressor_dose", 0.1)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cv = [c for c in r.components if c.name == "cardiovascular"][0]
        assert cv.score_points == 2

    def test_dose_0_2_score_3(self, rulepack):
        """dose=0.2 → ≥0.2, <0.5 → score 3."""
        obs = [_obs("vasopressor_dose", 0.2)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cv = [c for c in r.components if c.name == "cardiovascular"][0]
        assert cv.score_points == 3

    def test_dose_0_5_score_4(self, rulepack):
        """dose=0.5 → ≥0.5 → score 4."""
        obs = [_obs("vasopressor_dose", 0.5)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cv = [c for c in r.components if c.name == "cardiovascular"][0]
        assert cv.score_points == 4


class TestClassicSOFACNS:
    """经典 SOFA 中枢神经系统（GCS）分项边界测试。

    来源: Vincent JL et al. 1996, Table 1.
    GCS 阈值: 15→0, 13-14→1, 10-12→2, 6-9→3, <6→4
    """

    def test_gcs_15_score_0(self, rulepack):
        obs = [_obs("param_score_gcs_obs", 15)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cns = [c for c in r.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 0

    def test_gcs_14_score_1(self, rulepack):
        obs = [_obs("param_score_gcs_obs", 14)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cns = [c for c in r.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 1

    def test_gcs_13_score_1(self, rulepack):
        obs = [_obs("param_score_gcs_obs", 13)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cns = [c for c in r.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 1

    def test_gcs_12_score_2(self, rulepack):
        obs = [_obs("param_score_gcs_obs", 12)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cns = [c for c in r.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 2

    def test_gcs_10_score_2(self, rulepack):
        obs = [_obs("param_score_gcs_obs", 10)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cns = [c for c in r.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 2

    def test_gcs_9_score_3(self, rulepack):
        obs = [_obs("param_score_gcs_obs", 9)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cns = [c for c in r.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 3

    def test_gcs_6_score_3(self, rulepack):
        obs = [_obs("param_score_gcs_obs", 6)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cns = [c for c in r.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 3

    def test_gcs_5_score_4(self, rulepack):
        obs = [_obs("param_score_gcs_obs", 5)]
        calc = SOFACalculator(rulepack=rulepack)
        r = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        cns = [c for c in r.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 4
