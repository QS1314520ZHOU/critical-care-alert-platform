"""评分计算器测试。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.aki import AKICalculator
from ccalert.domain.scoring.calculators.gcs import GCSCalculator
from ccalert.domain.scoring.calculators.news2 import NEWS2Calculator
from ccalert.domain.scoring.calculators.qsofa import qSOFACalculator
from ccalert.domain.scoring.calculators.sofa import SOFACalculator
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE_TIME = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _make_window_spec(score_name: str, components: list[WindowSpec]) -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id=f"{score_name}-spec-1",
        score_name=score_name,
        rulepack_version="1.0",
        components=components,
    )


def _obs(code: str, value: float, hours_ago: float = 1.0, unit: str = "") -> Observation:
    return Observation(
        category=ObservationCategory.VITAL_SIGN,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=BASE_TIME - timedelta(hours=hours_ago),
    )


class TestNEWS2:
    def test_normal_values(self):
        calc = NEWS2Calculator()
        obs = [
            _obs("param_resp", 16),
            _obs("param_spo2", 97),
            _obs("param_T", 37.0),
            _obs("param_nibp_s", 120),
            _obs("param_HR", 72),
        ]
        spec = _make_window_spec(
            "NEWS2",
            [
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
                    component_name="oxygen",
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
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=spec)
        assert result.total_score == 0
        assert result.result_status == "partial"  # consciousness missing

    def test_high_rr_scores(self):
        calc = NEWS2Calculator()
        obs = [_obs("param_resp", 25)]
        spec = _make_window_spec(
            "NEWS2",
            [
                WindowSpec(
                    component_name="respiratory_rate",
                    lookback_window=timedelta(hours=4),
                    max_staleness=timedelta(hours=1),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=spec)
        assert result.total_score == 3

    def test_frozen_result(self):
        from pydantic import ValidationError

        calc = NEWS2Calculator()
        spec = _make_window_spec(
            "NEWS2",
            [
                WindowSpec(
                    component_name="respiratory_rate",
                    lookback_window=timedelta(hours=4),
                    max_staleness=timedelta(hours=1),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate([], evaluation_time=BASE_TIME, window_spec=spec)
        with pytest.raises(ValidationError):
            result.total_score = 999  # type: ignore[misc]

    def test_evaluation_time_excludes_future_data(self):
        calc = NEWS2Calculator()
        future_obs = Observation(
            category=ObservationCategory.VITAL_SIGN,
            code="param_resp",
            display_name="RR",
            value_number=16,
            unit="/min",
            observed_at=BASE_TIME + timedelta(hours=1),  # 未来
        )
        spec = _make_window_spec(
            "NEWS2",
            [
                WindowSpec(
                    component_name="respiratory_rate",
                    lookback_window=timedelta(hours=4),
                    max_staleness=timedelta(hours=1),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate([future_obs], evaluation_time=BASE_TIME, window_spec=spec)
        assert result.result_status == "insufficient"


class TestqSOFA:
    def test_all_high_scores(self):
        calc = qSOFACalculator()
        obs = [_obs("param_resp", 24), _obs("param_nibp_s", 90), _obs("param_score_gcs_obs", 13)]
        spec = _make_window_spec(
            "qSOFA",
            [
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
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=spec)
        assert result.total_score == 3

    def test_all_normal(self):
        calc = qSOFACalculator()
        obs = [_obs("param_resp", 16), _obs("param_nibp_s", 120), _obs("param_score_gcs_obs", 15)]
        spec = _make_window_spec(
            "qSOFA",
            [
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
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=spec)
        assert result.total_score == 0


class TestGCS:
    def test_normal_gcs(self):
        calc = GCSCalculator()
        obs = [_obs("param_score_gcs_obs", 15)]
        spec = _make_window_spec(
            "GCS",
            [
                WindowSpec(
                    component_name="gcs_total",
                    lookback_window=timedelta(hours=8),
                    max_staleness=timedelta(hours=8),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=spec)
        assert result.total_score == 15
        assert result.result_status == "complete"

    def test_sedated_gcs_flagged(self):
        calc = GCSCalculator()
        obs = [
            Observation(
                category=ObservationCategory.CLINICAL_SCORE,
                code="param_score_gcs_obs",
                display_name="GCS",
                value_number=8,
                unit="",
                observed_at=BASE_TIME - timedelta(hours=1),
                value_text="sedated RASS -3",
            )
        ]
        spec = _make_window_spec(
            "GCS",
            [
                WindowSpec(
                    component_name="gcs_total",
                    lookback_window=timedelta(hours=8),
                    max_staleness=timedelta(hours=8),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=spec)
        assert any("sedat" in issue.lower() for issue in result.data_quality_issues)


class TestSOFA:
    def _make_sofa_spec(self):
        return _make_window_spec(
            "SOFA",
            [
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

    def test_sofa_6_organs(self):
        calc = SOFACalculator()
        obs = [
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
            _obs("CREA", 80),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        assert len(result.components) == 6
        assert result.total_score == 0

    def test_sofa_respiratory_score(self):
        calc = SOFACalculator()
        obs = [_obs("param_PaO2", 150), _obs("param_FiO2", 0.5)]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        resp = [c for c in result.components if c.name == "respiratory"][0]
        assert resp.score_points == 1  # 150/0.5=300 → ratio>=300 → score 1

    def test_sofa_coagulation_score(self):
        calc = SOFACalculator()
        obs = [
            _obs("PLT", 80),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
            _obs("CREA", 80),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        coag = [c for c in result.components if c.name == "coagulation"][0]
        assert coag.score_points == 2

    def test_sofa_liver_score(self):
        calc = SOFACalculator()
        obs = [
            _obs("TBIL", 50),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("param_score_gcs_obs", 15),
            _obs("CREA", 80),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        liv = [c for c in result.components if c.name == "liver"][0]
        assert liv.score_points == 2

    def test_sofa_cns_score(self):
        calc = SOFACalculator()
        obs = [
            _obs("param_score_gcs_obs", 10),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("CREA", 80),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        cns = [c for c in result.components if c.name == "central_nervous_system"][0]
        assert cns.score_points == 2

    def test_sofa_renal_creatinine_score(self):
        calc = SOFACalculator()
        obs = [
            _obs("CREA", 200),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 2

    def test_sofa_renal_urine_below_200(self):
        calc = SOFACalculator()
        obs = [
            _obs("urine_output", 150),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 4  # <200 mL/24h → 4

    def test_sofa_renal_urine_between_200_500(self):
        calc = SOFACalculator()
        obs = [
            _obs("urine_output", 350),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 3  # 200-499 mL/24h → 3

    def test_sofa_renal_urine_normal(self):
        calc = SOFACalculator()
        obs = [
            _obs("urine_output", 800),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 0  # ≥500 mL/24h → 0

    def test_sofa_renal_both_paths_worse_wins(self):
        calc = SOFACalculator()
        obs = [
            _obs("CREA", 80),  # crea → 0
            _obs("urine_output", 150),  # urine <200 → 4
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 4  # worse of 0 and 4

    def test_sofa_renal_crea1_urine_normal(self):
        """Creatinine score 1, urine normal → 1."""
        calc = SOFACalculator()
        obs = [
            _obs("CREA", 150),
            _obs("urine_output", 800),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 1  # worse of 1 and 0

    def test_sofa_renal_crea3_urine4(self):
        """Creatinine 3, urine 4 → 4."""
        calc = SOFACalculator()
        obs = [
            _obs("CREA", 400),
            _obs("urine_output", 100),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 4

    def test_sofa_renal_crea4_urine3(self):
        """Creatinine 4, urine 3 → 4."""
        calc = SOFACalculator()
        obs = [
            _obs("CREA", 500),
            _obs("urine_output", 300),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 4

    def test_sofa_renal_only_creatinine(self):
        """Only creatinine available."""
        calc = SOFACalculator()
        obs = [
            _obs("CREA", 200),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 2
        assert any("Urine" in dq for dq in result.data_quality_issues)

    def test_sofa_renal_only_urine(self):
        """Only urine available."""
        calc = SOFACalculator()
        obs = [
            _obs("urine_output", 150),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 4
        assert any("Creatinine" in dq for dq in result.data_quality_issues)

    def test_sofa_renal_both_missing(self):
        """Both paths missing → renal missing."""
        calc = SOFACalculator()
        obs = [
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        assert "renal" in result.missing_items

    def test_sofa_renal_weight_not_needed(self):
        """SOFA daily urine does NOT depend on weight."""
        calc = SOFACalculator()
        obs = [
            _obs("urine_output", 150),
            _obs("param_PaO2", 400),
            _obs("param_FiO2", 1.0),
            _obs("PLT", 200),
            _obs("TBIL", 10),
            _obs("param_score_gcs_obs", 15),
        ]
        # No weight_kg passed
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        renal = [c for c in result.components if c.name == "renal"][0]
        assert renal.score_points == 4  # <200 mL/24h -> 4, weight not needed

    def test_sofa_exactly_6_organs(self):
        calc = SOFACalculator()
        result = calc.calculate([], evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        assert len(result.components) == 6
        names = [c.name for c in result.components]
        assert len(set(names)) == 6

    def test_sofa_partial_data(self):
        calc = SOFACalculator()
        obs = [_obs("PLT", 200)]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        # 1/6 = 0.167 < 0.5 → insufficient
        assert result.result_status == "insufficient"
        assert result.total_score is None

    def test_sofa_pao2_fio2_pair_too_far_apart(self):
        calc = SOFACalculator()
        obs = [
            Observation(
                category=ObservationCategory.LABORATORY,
                code="param_PaO2",
                display_name="PaO2",
                value_number=80,
                unit="mmHg",
                observed_at=BASE_TIME - timedelta(hours=2),
            ),
            Observation(
                category=ObservationCategory.DEVICE_PARAMETER,
                code="param_FiO2",
                display_name="FiO2",
                value_number=0.4,
                unit="fraction",
                observed_at=BASE_TIME - timedelta(minutes=5),
            ),
        ]
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=self._make_sofa_spec())
        assert "respiratory" in result.missing_items


class TestAKI:
    def test_aki_no_baseline(self):
        calc = AKICalculator()
        obs = [_obs("CREA", 150)]
        spec = _make_window_spec(
            "AKI",
            [
                WindowSpec(
                    component_name="creatinine",
                    lookback_window=timedelta(hours=24),
                    max_staleness=timedelta(hours=12),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=spec, baseline_creatinine=None)
        assert "baseline_creatinine" in result.missing_items

    def test_aki_stage1(self):
        calc = AKICalculator()
        obs = [_obs("CREA", 150)]
        spec = _make_window_spec(
            "AKI",
            [
                WindowSpec(
                    component_name="creatinine",
                    lookback_window=timedelta(hours=24),
                    max_staleness=timedelta(hours=12),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate(obs, evaluation_time=BASE_TIME, window_spec=spec, baseline_creatinine=100)
        assert result.total_score == 1  # 150/100 = 1.5


class TestScoreResultContract:
    def test_result_is_frozen(self):
        from pydantic import ValidationError

        calc = NEWS2Calculator()
        spec = _make_window_spec(
            "NEWS2",
            [
                WindowSpec(
                    component_name="respiratory_rate",
                    lookback_window=timedelta(hours=4),
                    max_staleness=timedelta(hours=1),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate([], evaluation_time=BASE_TIME, window_spec=spec)
        with pytest.raises(ValidationError):
            result.score_name = "changed"  # type: ignore[misc]

    def test_result_json_roundtrip(self):
        calc = NEWS2Calculator()
        spec = _make_window_spec(
            "NEWS2",
            [
                WindowSpec(
                    component_name="respiratory_rate",
                    lookback_window=timedelta(hours=4),
                    max_staleness=timedelta(hours=1),
                    aggregation="latest",
                ),
            ],
        )
        result = calc.calculate([_obs("param_resp", 16)], evaluation_time=BASE_TIME, window_spec=spec)
        data = result.model_dump_json()
        from ccalert.domain.scoring.score_result import ScoreResult

        restored = ScoreResult.model_validate_json(data)
        assert restored.score_name == result.score_name
        assert restored.total_score == result.total_score
