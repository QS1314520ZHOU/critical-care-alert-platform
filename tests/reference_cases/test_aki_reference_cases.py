"""AKI 参考衍生合成算例。

来源: KDIGO Clinical Practice Guideline for Acute Kidney Injury.
Kidney International Supplements. 2012;2:1-138.

注意: 以下案例为依据规则表构造的合成算例，不是文献原始病例。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.aki import AKICalculator
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _obs(code: str, value: float, unit: str = "") -> Observation:
    return Observation(
        category=ObservationCategory.LABORATORY,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=BASE - timedelta(hours=1),
    )


def _make_spec() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="aki-ref",
        score_name="AKI",
        rulepack_version="aki-1.0",
        components=[
            WindowSpec(
                component_name="creatinine",
                lookback_window=timedelta(hours=168),
                max_staleness=timedelta(hours=24),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="urine_output",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=6),
                aggregation="sum",
            ),
        ],
    )


class TestAKIReferenceCases:
    """AKI 参考衍生合成算例。

    来源: KDIGO 2012. Kidney Int Suppl. 2012;2:1-138.
    case_kind: reference_derived_synthetic
    """

    def test_case_1_no_aki(self):
        """Case 1: No AKI - creatinine at baseline.
        Baseline=80, Current=85, ratio=1.06 → Stage 0.
        """
        obs = [_obs("CREA", 85)]
        calc = AKICalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec(), baseline_creatinine=80)
        assert result.total_score == 0

    def test_case_2_stage1_boundary(self):
        """Case 2: Stage 1 - 1.5x baseline.
        Baseline=80, Current=120, ratio=1.5 → Stage 1.
        Reference: KDIGO 2012, Table 2: 1.5-1.9x baseline.
        """
        obs = [_obs("CREA", 120)]
        calc = AKICalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec(), baseline_creatinine=80)
        assert result.total_score == 1

    def test_case_3_stage2(self):
        """Case 3: Stage 2 - 2.0x baseline.
        Baseline=80, Current=160, ratio=2.0 → Stage 2.
        Reference: KDIGO 2012, Table 2: 2.0-2.9x baseline.
        """
        obs = [_obs("CREA", 160)]
        calc = AKICalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec(), baseline_creatinine=80)
        assert result.total_score == 2

    def test_case_4_stage3(self):
        """Case 4: Stage 3 - 3.0x baseline.
        Baseline=80, Current=240, ratio=3.0 → Stage 3.
        Reference: KDIGO 2012, Table 2: 3.0x baseline or ≥353.6 μmol/L.
        """
        obs = [_obs("CREA", 240)]
        calc = AKICalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec(), baseline_creatinine=80)
        assert result.total_score == 3

    def test_case_5_no_baseline(self):
        """Case 5: No baseline creatinine → cannot stage."""
        obs = [_obs("CREA", 150)]
        calc = AKICalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec(), baseline_creatinine=None)
        assert "baseline_creatinine" in result.missing_items
