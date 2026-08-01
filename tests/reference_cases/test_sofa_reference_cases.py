"""SOFA 参考衍生合成算例。

来源: Vincent JL, et al. The SOFA (Sepsis-related Organ Failure Assessment)
score to describe organ dysfunction/failure. Intensive Care Med. 1996;22:707-710.

注意: 以下案例为依据规则表构造的合成算例，不是文献原始病例。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.sofa import SOFACalculator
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
        spec_id="sofa-ref",
        score_name="SOFA",
        rulepack_version="sofa-1.0",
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


class TestSOFAReferenceCases:
    """SOFA 参考衍生合成算例。

    来源: Vincent JL et al. Intensive Care Med. 1996;22:707-710.
    case_kind: reference_derived_synthetic
    """

    def test_case_1_all_normal(self):
        """Case 1: All organs normal.
        PaO2/FiO2=500 → 0, PLT=200 → 0, TBIL=10 → 0, no vasopressor → 0, GCS=15 → 0, CREA=80 → 0.
        Expected: Total = 0.
        """
        obs = [
            _obs("param_PaO2", 500),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
            _obs("CREA", 80),
        ]
        calc = SOFACalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 0
        assert result.result_status == "complete"

    def test_case_2_threshold_boundary(self):
        """Case 2: Each organ at score 1 boundary.
        PaO2/FiO2=300 → 1, PLT=140 → 1, TBIL=25 → 1, GCS=14 → 1, CREA=150 → 1.
        Expected: Total = 5.
        """
        obs = [
            _obs("param_PaO2", 300),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 140),
            _obs("TBIL", 25),
            _obs("param_score_gcs_obs", 14),
            _obs("CREA", 150),
        ]
        calc = SOFACalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 5

    def test_case_3_severe(self):
        """Case 3: Severe organ failure.
        PaO2/FiO2=80 → 4, PLT=15 → 4, TBIL=250 → 4, GCS=4 → 4, CREA=500 → 4.
        Expected: Total = 20.
        """
        obs = [
            _obs("param_PaO2", 80),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 15),
            _obs("TBIL", 250),
            _obs("param_score_gcs_obs", 4),
            _obs("CREA", 500),
        ]
        calc = SOFACalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 20
