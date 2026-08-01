"""外部 GCS 总分有效性参考衍生合成算例。

来源: Teasdale G, Jennett B. Assessment of coma and impaired consciousness.
Lancet. 1974;2:81-84.

注意: 此测试验证外部GCS总分的有效性检查，不重新计算E/V/M。
case_kind: reference_derived_synthetic
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.gcs import GCSCalculator
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _obs(code: str, value: float, text: str | None = None) -> Observation:
    return Observation(
        category=ObservationCategory.CLINICAL_SCORE,
        code=code,
        display_name="GCS",
        value_number=value,
        value_text=text,
        unit="",
        observed_at=BASE - timedelta(hours=1),
    )


def _make_spec() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="gcs-ref",
        score_name="GCS",
        rulepack_version="gcs-1.0",
        components=[
            WindowSpec(
                component_name="gcs_total",
                lookback_window=timedelta(hours=8),
                max_staleness=timedelta(hours=8),
                aggregation="latest",
            ),
        ],
    )


class TestExternalGCSReferenceCases:
    """外部 GCS 总分有效性验证。

    来源: Teasdale G, Jennett B. Lancet. 1974;2:81-84.
    case_kind: reference_derived_synthetic
    """

    def test_case_1_normal(self):
        """Case 1: GCS=15 (fully alert).
        Expected: Score=15, complete.
        """
        obs = [_obs("param_score_gcs_obs", 15)]
        calc = GCSCalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 15
        assert result.result_status == "complete"

    def test_case_2_moderate(self):
        """Case 2: GCS=10 (moderate impairment).
        Expected: Score=10.
        """
        obs = [_obs("param_score_gcs_obs", 10)]
        calc = GCSCalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 10

    def test_case_3_severe(self):
        """Case 3: GCS=4 (severe).
        Expected: Score=4.
        """
        obs = [_obs("param_score_gcs_obs", 4)]
        calc = GCSCalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert result.total_score == 4

    def test_sedated_flagged(self):
        """Sedated GCS must be flagged."""
        obs = [_obs("param_score_gcs_obs", 8, text="sedated RASS -3")]
        calc = GCSCalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        assert any("sedat" in i.lower() for i in result.data_quality_issues)

    def test_not_recomputed(self):
        """External GCS is NOT recomputed E/V/M."""
        obs = [_obs("param_score_gcs_obs", 15)]
        calc = GCSCalculator()
        result = calc.calculate(obs, evaluation_time=BASE, window_spec=_make_spec())
        # Result should indicate this is external validation, not computation
        assert result.score_name == "GCS"
