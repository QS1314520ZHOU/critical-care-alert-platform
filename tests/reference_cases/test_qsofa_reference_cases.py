"""qSOFA 参考衍生合成算例。

来源: Singer M, et al. The Third International Consensus Definitions for Sepsis
and Septic Shock (Sepsis-3). JAMA. 2016;315(8):801-810.

注意: 以下案例为依据规则表构造的合成算例，不是文献原始病例。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.qsofa import qSOFACalculator
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _obs(code: str, value: float, unit: str = "") -> Observation:
    return Observation(
        category=ObservationCategory.VITAL_SIGN,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=BASE - timedelta(hours=1),
    )


def _make_spec() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="qsofa-ref",
        score_name="qSOFA",
        rulepack_version="qsofa-1.0",
        components=[
            WindowSpec(
                component_name="respiratory_rate",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=1),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="systolic_bp",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=1),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="consciousness",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=2),
                aggregation="latest",
            ),
        ],
    )


class TestqSOFAReferenceCases:
    """qSOFA 参考衍生合成算例。

    来源: Singer M et al. JAMA. 2016;315(8):801-810.
    case_kind: reference_derived_synthetic
    """

    def test_case_1_low_risk(self):
        """Case 1: All normal - RR<22, SBP>100, GCS=15.
        Expected: Total = 0.
        """
        obs = [_obs("param_resp", 16), _obs("param_nibp_s", 120), _obs("param_score_gcs_obs", 15)]
        calc = qSOFACalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 0

    def test_case_2_threshold_boundary_rr(self):
        """Case 2: RR exactly at threshold - RR=22.
        Reference: JAMA 2016, qSOFA criteria: RR ≥22.
        Expected: respiratory_rate = 1.
        """
        obs = [_obs("param_resp", 22), _obs("param_nibp_s", 120), _obs("param_score_gcs_obs", 15)]
        calc = qSOFACalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 1

    def test_case_3_high_risk(self):
        """Case 3: All criteria met - RR=24, SBP=85, GCS=13.
        Expected: Total = 3.
        """
        obs = [_obs("param_resp", 24), _obs("param_nibp_s", 85), _obs("param_score_gcs_obs", 13)]
        calc = qSOFACalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 3
