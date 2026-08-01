"""NEWS2 参考衍生合成算例。

来源: Royal College of Physicians. National Early Warning Score (NEWS) 2. 2017.
表2: NEWS2 评分系统

注意: 以下案例为依据规则表构造的合成算例，不是文献原始病例。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.news2 import NEWS2Calculator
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
        spec_id="news2-ref",
        score_name="NEWS2",
        rulepack_version="news2-1.0",
        components=[
            WindowSpec(
                component_name="respiratory_rate",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=1),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="spo2",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=1),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="supplemental_oxygen",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=1),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="temperature",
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
                component_name="heart_rate",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=1),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="consciousness",
                lookback_window=timedelta(hours=8),
                max_staleness=timedelta(hours=4),
                aggregation="latest",
            ),
        ],
    )


class TestNEWS2ReferenceCases:
    """NEWS2 参考衍生合成算例。

    来源: Royal College of Physicians. NEWS2. December 2017. Table 2.
    case_kind: reference_derived_synthetic
    """

    def test_case_1_low_risk(self):
        """Case 1: Low risk - all normal values.
        Reference: RCP NEWS2 2017, Table 2, Score 0 row.
        Expected: Total = 0 (all components score 0).
        """
        obs = [
            _obs("param_resp", 16),
            _obs("param_spo2", 97),
            _obs("param_T", 37.0),
            _obs("param_nibp_s", 120),
            _obs("param_HR", 72),
        ]
        calc = NEWS2Calculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 0

    def test_case_2_threshold_boundary(self):
        """Case 2: Threshold boundary - RR=21, SpO2=93, Temp=38.1, SBP=101, HR=91.
        Reference: RCP NEWS2 2017, Table 2.
        RR=21 → 2, SpO2=93 → 2, Temp=38.1 → 1, SBP=101 → 1, HR=91 → 1.
        Expected: 2+2+1+1+1 = 7.
        """
        obs = [
            _obs("param_resp", 21),
            _obs("param_spo2", 93),
            _obs("param_T", 38.1),
            _obs("param_nibp_s", 101),
            _obs("param_HR", 91),
        ]
        calc = NEWS2Calculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 7

    def test_case_3_high_risk(self):
        """Case 3: High risk - multiple critical values.
        Reference: RCP NEWS2 2017, Table 2.
        RR=25 → 3, SpO2=90 → 3, Temp=39.5 → 2, SBP=85 → 3, HR=135 → 3.
        Expected: 3+3+2+3+3 = 14.
        """
        obs = [
            _obs("param_resp", 25),
            _obs("param_spo2", 90),
            _obs("param_T", 39.5),
            _obs("param_nibp_s", 85),
            _obs("param_HR", 135),
        ]
        calc = NEWS2Calculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 14
