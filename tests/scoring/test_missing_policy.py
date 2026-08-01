"""SOFA-2 缺失数据策略隔离测试。

验证四种策略的行为差异，确保 actual normal 与 imputed zero 可区分。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.enums import DataQuality, ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.sofa2 import SOFA2Calculator
from ccalert.domain.scoring.missing_policy import (
    MissingDataPolicy,
    MissingDataPolicyConfig,
    apply_policy,
)
from ccalert.domain.scoring.organ_support import (
    RespiratorySupport,
    RespiratorySupportType,
)
from ccalert.domain.scoring.rulepacks.loaded_rulepack import LoadedRulepack
from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack
from ccalert.domain.scoring.score_result import ScoreComponent
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _obs(code: str, value: float, unit: str = "mg/dL") -> Observation:
    return Observation(
        category=ObservationCategory.LABORATORY,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=BASE - timedelta(hours=1),
    )


@pytest.fixture
def rp() -> LoadedRulepack:
    return LoadedRulepack(get_sofa2_rulepack())


@pytest.fixture
def ws() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="policy-test",
        score_name="SOFA",
        rulepack_version="sofa-2-2025.1",
        components=[
            WindowSpec(
                component_name="brain",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=8),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="respiratory",
                lookback_window=timedelta(hours=24),
                max_staleness=timedelta(hours=4),
                aggregation="worst",
            ),
            WindowSpec(
                component_name="hemostasis",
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
                component_name="kidney",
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
        ],
    )


# ------------------------------------------------------------------
# 1. OFFICIAL_DAY1_NORMAL_IMPUTATION
# ------------------------------------------------------------------
class TestDay1Imputation:
    """Day-1 imputation: missing organs → score 0, marked as imputed."""

    def test_all_missing_imputed_as_zero(self, rp, ws):
        calc = SOFA2Calculator(rp)
        res = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
        )
        assert res.total_score == 0.0
        assert res.result_status == "complete"
        for comp in res.components:
            assert comp.score_points == 0.0
            assert any("imputed" in f for f in comp.data_quality_flags)

    def test_partial_missing_imputed(self, rp, ws):
        """Some organs present, some missing → missing imputed as 0."""
        calc = SOFA2Calculator(rp)
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            # hemostasis, liver, kidney, cardiovascular missing
        ]
        res = calc.calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
        )
        assert res.total_score == 0.0
        assert res.result_status == "complete"
        # brain and respiratory should be actual 0, others imputed 0
        brain = next(c for c in res.components if c.name == "brain")
        assert brain.score_points == 0.0
        assert not any("imputed" in f for f in brain.data_quality_flags)  # actual normal

    def test_actual_normal_not_marked_imputed(self, rp, ws):
        """Actual normal values MUST NOT be marked as imputed."""
        calc = SOFA2Calculator(rp)
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
        ]
        # Add cardiovascular via MAP
        from ccalert.domain.scoring.organ_support import RespiratorySupport

        support = [
            RespiratorySupport(
                support_id="s1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                support_type=RespiratorySupportType.IMV,
                started_at=BASE - timedelta(hours=5),
            )
        ]
        obs_vital = [
            Observation(
                category=ObservationCategory.VITAL_SIGN,
                code="MAP",
                display_name="MAP",
                value_number=80,
                unit="mmHg",
                observed_at=BASE - timedelta(hours=1),
            )
        ]
        res = calc.calculate(
            obs + obs_vital,
            evaluation_time=BASE,
            window_spec=ws,
            respiratory_supports=support,
            missing_policy=MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
        )
        for comp in res.components:
            if not comp.is_missing:
                # Actual values should NOT have imputed flags
                assert not any("imputed_normal_zero" in f for f in comp.data_quality_flags)


# ------------------------------------------------------------------
# 2. STRICT_PARTIAL
# ------------------------------------------------------------------
class TestStrictPartial:
    """Strict partial: any missing → total=None, status=partial."""

    def test_all_present_returns_total(self, rp, ws):
        calc = SOFA2Calculator(rp)
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
        ]
        support = [
            RespiratorySupport(
                support_id="s1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                support_type=RespiratorySupportType.IMV,
                started_at=BASE - timedelta(hours=5),
            )
        ]
        obs_vital = [
            Observation(
                category=ObservationCategory.VITAL_SIGN,
                code="MAP",
                display_name="MAP",
                value_number=80,
                unit="mmHg",
                observed_at=BASE - timedelta(hours=1),
            )
        ]
        res = calc.calculate(
            obs + obs_vital,
            evaluation_time=BASE,
            window_spec=ws,
            respiratory_supports=support,
            missing_policy=MissingDataPolicy.STRICT_PARTIAL,
        )
        assert res.total_score is not None
        assert res.result_status == "complete"

    def test_any_missing_returns_none(self, rp, ws):
        calc = SOFA2Calculator(rp)
        res = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.STRICT_PARTIAL,
        )
        assert res.total_score is None
        assert res.result_status == "partial"


# ------------------------------------------------------------------
# 3. COMPLETE_CASE
# ------------------------------------------------------------------
class TestCompleteCase:
    """Complete case: any missing → total=None, status=insufficient."""

    def test_all_missing_insufficient(self, rp, ws):
        calc = SOFA2Calculator(rp)
        res = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.COMPLETE_CASE,
        )
        assert res.total_score is None
        assert res.result_status == "insufficient"

    def test_one_missing_insufficient(self, rp, ws):
        calc = SOFA2Calculator(rp)
        obs = [_obs("GCS", 15, "score")]  # Only brain present
        res = calc.calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.COMPLETE_CASE,
        )
        assert res.total_score is None
        assert res.result_status == "insufficient"


# ------------------------------------------------------------------
# 4. Policy config identity
# ------------------------------------------------------------------
class TestPolicyConfigIdentity:
    """Policy config MUST produce distinct IDs and hashes."""

    def test_different_policies_different_ids(self):
        for p in MissingDataPolicy:
            cfg = MissingDataPolicyConfig(policy=p)
            assert cfg.policy_id == p.value

    def test_same_policy_same_hash(self):
        cfg1 = MissingDataPolicyConfig(policy=MissingDataPolicy.STRICT_PARTIAL)
        cfg2 = MissingDataPolicyConfig(policy=MissingDataPolicy.STRICT_PARTIAL)
        assert cfg1.policy_hash == cfg2.policy_hash

    def test_different_day_different_hash(self):
        cfg1 = MissingDataPolicyConfig(policy=MissingDataPolicy.STRICT_PARTIAL, day_number=1)
        cfg2 = MissingDataPolicyConfig(policy=MissingDataPolicy.STRICT_PARTIAL, day_number=2)
        assert cfg1.policy_hash != cfg2.policy_hash

    def test_result_contains_policy_id_and_hash(self, rp, ws):
        calc = SOFA2Calculator(rp)
        res = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.STRICT_PARTIAL,
        )
        assert res.missing_data_policy_id == "strict_partial"
        assert len(res.missing_data_policy_hash) == 16


# ------------------------------------------------------------------
# 5. Research vs bedside MUST use different policies
# ------------------------------------------------------------------
class TestResearchVsBedside:
    """Research mode (strict_partial) and bedside mode (day1_imputation)
    MUST produce different results when data is missing."""

    def test_different_results_when_missing(self, rp, ws):
        calc = SOFA2Calculator(rp)

        res_bedside = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
        )
        res_research = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.STRICT_PARTIAL,
        )

        # Bedside: imputed 0, complete
        assert res_bedside.total_score == 0.0
        assert res_bedside.result_status == "complete"

        # Research: None total, partial
        assert res_research.total_score is None
        assert res_research.result_status == "partial"

        # Policy IDs must differ
        assert res_bedside.missing_data_policy_id != res_research.missing_data_policy_id


# ------------------------------------------------------------------
# 6. apply_policy() unit tests
# ------------------------------------------------------------------
class TestApplyPolicyUnit:
    """Unit tests for the apply_policy() function directly."""

    def _make_component(self, name: str, score: float, *, missing: bool = False) -> ScoreComponent:
        return ScoreComponent(
            name=name,
            score_points=score,
            is_missing=missing,
            data_quality=DataQuality.MISSING if missing else DataQuality.VALID,
        )

    def test_day1_imputation_marks_imputed(self):
        comps = [
            self._make_component("brain", 0),
            self._make_component("respiratory", 0, missing=True),
        ]
        final, total, status = apply_policy(
            MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
            comps,
            ["respiratory"],
        )
        assert total == 0.0
        assert status == "complete"
        resp = next(c for c in final if c.name == "respiratory")
        assert resp.is_missing is False
        assert resp.score_points == 0.0
        assert any("imputed" in f for f in resp.data_quality_flags)

    def test_strict_partial_none_when_missing(self):
        comps = [
            self._make_component("brain", 2),
            self._make_component("respiratory", 0, missing=True),
        ]
        final, total, status = apply_policy(
            MissingDataPolicy.STRICT_PARTIAL,
            comps,
            ["respiratory"],
        )
        assert total is None
        assert status == "partial"

    def test_complete_case_insufficient_when_missing(self):
        comps = [
            self._make_component("brain", 2),
            self._make_component("respiratory", 0, missing=True),
        ]
        final, total, status = apply_policy(
            MissingDataPolicy.COMPLETE_CASE,
            comps,
            ["respiratory"],
        )
        assert total is None
        assert status == "insufficient"

    def test_day1_normal_imputation_does_not_apply_after_day1(self):
        comps = [
            self._make_component("brain", 2),
            self._make_component("respiratory", 0, missing=True),
        ]
        final, total, status = apply_policy(
            MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
            comps,
            ["respiratory"],
            day_number=2,
        )
        assert final[1].is_missing is True
        assert total is None
        assert status == "partial"

    def test_sequential_locf_carries_forward_scored_component(self):
        src_time = datetime(2025, 6, 14, 22, 0, 0, tzinfo=UTC)
        comps = [
            self._make_component("brain", 2),
            self._make_component("respiratory", 1, missing=True),
        ]
        final, total, status = apply_policy(
            MissingDataPolicy.SEQUENTIAL_LOCF,
            comps,
            ["respiratory"],
            locf_source_times={"respiratory": src_time},
            locf_components={"respiratory": self._make_component("respiratory", 3)},
        )
        assert final[1].is_missing is False
        assert final[1].score_points == 3
        assert f"locf_source_time:{src_time.isoformat()}" in final[1].data_quality_flags
        assert total == 5
        assert status == "complete"
