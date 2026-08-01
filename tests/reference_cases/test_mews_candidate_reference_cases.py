"""MEWS 候选参考衍生合成算例。

注意: MEWS 版本众多，阈值不统一。当前配置来源未确认权威版本。
以下测试只验证实现与当前配置的一致性，不构成临床验证。
标记为 legacy_mews_candidate，authority_status=unverified。

case_kind: reference_derived_synthetic
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.mews import MEWSCalculator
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
        spec_id="mews-ref",
        score_name="MEWS",
        rulepack_version="mews-candidate-1.0",
        components=[
            WindowSpec(
                component_name="respiratory_rate",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=2),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="temperature",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=2),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="systolic_bp",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=2),
                aggregation="latest",
            ),
            WindowSpec(
                component_name="heart_rate",
                lookback_window=timedelta(hours=4),
                max_staleness=timedelta(hours=2),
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


class TestMEWSCandidateReferenceCases:
    """MEWS 候选实现一致性测试。

    注意: 这些测试只验证代码与当前配置一致，不代表临床有效性。
    MEWS 版本来源未确认，标记为 legacy_mews_candidate。
    """

    def test_case_1_all_normal(self):
        """Case 1: All normal values → 0."""
        obs = [
            _obs("param_resp", 14),
            _obs("param_T", 37.0),
            _obs("param_nibp_s", 120),
            _obs("param_HR", 72),
        ]
        calc = MEWSCalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 0

    def test_case_2_threshold_boundary(self):
        """Case 2: Some values at threshold."""
        obs = [
            _obs("param_resp", 21),
            _obs("param_T", 38.5),
            _obs("param_nibp_s", 100),
            _obs("param_HR", 110),
        ]
        calc = MEWSCalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        # RR=21→2, Temp=38.5→2, SBP=100→1, HR=110→1
        assert result.total_score == 6

    def test_case_3_high_risk(self):
        """Case 3: Multiple abnormal values."""
        obs = [
            _obs("param_resp", 32),
            _obs("param_T", 39.0),
            _obs("param_nibp_s", 65),
            _obs("param_HR", 135),
        ]
        calc = MEWSCalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        # RR=32→3, Temp=39→2, SBP=65→3, HR=135→3
        assert result.total_score == 11
