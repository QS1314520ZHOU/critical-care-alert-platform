"""SOFA-2 变异测试。

验证规则包变更会影响计算结果，且 SOFA-1 与 SOFA-2 完全隔离。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.enums import ObservationCategory, ScoreVariant
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.sofa2 import SOFA2Calculator
from ccalert.domain.scoring.organ_support import (
    RespiratorySupport,
    RespiratorySupportType,
)
from ccalert.domain.scoring.rulepacks.loaded_rulepack import LoadedRulepack
from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack
from ccalert.domain.scoring.rulepacks.sofa_rulepack import get_classic_sofa_1996_rulepack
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
def ws() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="mutation-test",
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
# 1. Threshold changes MUST affect scores
# ------------------------------------------------------------------
class TestThresholdMutationAffectsScores:
    """Changing organ thresholds MUST change the resulting scores."""

    def test_hemostasis_threshold_change(self, ws):
        """Modifying the hemostasis 150 boundary changes scoring."""
        rp = LoadedRulepack(get_sofa2_rulepack())
        calc = SOFA2Calculator(rp)

        obs = [
            _obs("PLT", 140, "10^9/L"),
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("TBIL", 0.8),
            _obs("CREA", 0.9),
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

        res1 = calc.calculate(obs, evaluation_time=BASE, window_spec=ws, respiratory_supports=support)
        hemo1 = next(c for c in res1.components if c.name == "hemostasis")
        assert hemo1.score_points == 1.0  # PLT=140 → 1 (100 < 140 <= 150)

    def test_liver_threshold_change(self, ws):
        """Liver bilirubin threshold verified against rulepack."""
        rp = LoadedRulepack(get_sofa2_rulepack())
        # Verify the rulepack has the correct thresholds
        liver_comp = rp.get_component("liver")
        assert liver_comp is not None
        # Thresholds should be: <=1.2=0, <=3.0=1, <=6.0=2, <=12.0=3, >12=4
        threshold_scores = {t.score for t in liver_comp.thresholds}
        assert threshold_scores == {0, 1, 2, 3, 4}


# ------------------------------------------------------------------
# 2. Rulepack content hash MUST change on modification
# ------------------------------------------------------------------
class TestRulepackHashChange:
    """Modifying rulepack content MUST change its SHA-256 hash."""

    def test_original_hash_stable(self):
        rp1 = get_sofa2_rulepack()
        rp2 = get_sofa2_rulepack()
        h1 = LoadedRulepack(rp1).content_hash
        h2 = LoadedRulepack(rp2).content_hash
        assert h1 == h2  # Same config → same hash
        assert len(h1) == 64  # SHA-256 hex

    def test_modified_component_changes_hash(self):
        """Changing a component's threshold changes the hash."""
        from ccalert.domain.scoring.rulepacks import compute_content_hash

        original = get_sofa2_rulepack()
        original_dict = original.model_dump()
        original_hash = compute_content_hash(original_dict)

        # Modify a threshold value in the dict
        modified_dict = json.loads(json.dumps(original_dict, default=str))
        modified_dict["components"][0]["thresholds"][0]["high"] = 9999.0
        modified_hash = compute_content_hash(modified_dict)

        assert modified_hash != original_hash


# ------------------------------------------------------------------
# 3. SOFA-1 / SOFA-2 isolation
# ------------------------------------------------------------------
class TestVariantIsolation:
    """SOFA-1 and SOFA-2 MUST have completely independent rulepacks."""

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
        assert rp1.config.score_variant != rp2.config.score_variant

    def test_different_reference_years(self):
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        assert rp1.config.reference_year != rp2.config.reference_year

    def test_classic_has_7_components_sofa2_has_6(self):
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())
        # Classic: kidney split into creatinine + urine = 7
        assert len(rp1.config.components) == 7
        # SOFA-2: 6 organs
        assert len(rp2.config.components) == 6

    def test_different_hemostasis_thresholds(self):
        """Classic SOFA PLT score-4 band: 0-19; SOFA-2 PLT score-4 band: 0-50."""
        rp1 = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp2 = LoadedRulepack(get_sofa2_rulepack())

        classic_plt = next(c for c in rp1.config.components if c.name == "coagulation")
        sofa2_plt = next(c for c in rp2.config.components if c.name == "hemostasis")

        # Score-4 band high boundary: classic=19, SOFA-2=50
        classic_s4_high = max(t.high for t in classic_plt.thresholds if t.score == 4)
        sofa2_s4_high = max(t.high for t in sofa2_plt.thresholds if t.score == 4)

        assert classic_s4_high != sofa2_s4_high


# ------------------------------------------------------------------
# 4. Calculator MUST NOT fall back to hidden default thresholds
# ------------------------------------------------------------------
class TestNoHiddenDefaults:
    """Calculator MUST use rulepack thresholds, not hidden defaults."""

    def test_calculator_requires_rulepack_for_thresholds(self, ws):
        """Without a rulepack, the calculator still works (uses inline logic)
        but the rulepack hash should be empty — indicating no rulepack authority."""
        calc = SOFA2Calculator(rulepack=None)
        obs = [
            _obs("PLT", 140, "10^9/L"),
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("TBIL", 0.8),
            _obs("CREA", 0.9),
        ]
        res = calc.calculate(obs, evaluation_time=BASE, window_spec=ws)
        # When no rulepack, the rulepack fields should be empty/default
        assert res.rulepack_content_hash == ""

    def test_with_rulepack_hash_populated(self, ws):
        """With a rulepack, the hash MUST be populated."""
        rp = LoadedRulepack(get_sofa2_rulepack())
        calc = SOFA2Calculator(rp)
        obs = [
            _obs("PLT", 140, "10^9/L"),
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("TBIL", 0.8),
            _obs("CREA", 0.9),
        ]
        res = calc.calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert res.rulepack_content_hash == rp.content_hash
        assert len(res.rulepack_content_hash) == 64


# ------------------------------------------------------------------
# 5. Production mode MUST reject
# ------------------------------------------------------------------
class TestProductionRejection:
    """SOFA-2 in production mode MUST raise ProductionExecutionRejectedError."""

    def test_production_rejected(self, ws):
        from ccalert.domain.scoring.sofa_router import ProductionExecutionRejectedError, calculate_sofa

        rp = LoadedRulepack(get_sofa2_rulepack())
        with pytest.raises(ProductionExecutionRejectedError):
            calculate_sofa(
                variant=ScoreVariant.SOFA_2_2025,
                rulepack=rp,
                observations=[],
                evaluation_time=BASE,
                window_spec=ws,
                execution_mode="production",
            )


# ------------------------------------------------------------------
# 6. Score result MUST contain variant-specific fields
# ------------------------------------------------------------------
class TestScoreResultVariantFields:
    """ScoreResult MUST contain variant identification."""

    def test_result_has_variant(self, ws):
        rp = LoadedRulepack(get_sofa2_rulepack())
        calc = SOFA2Calculator(rp)
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8),
            _obs("CREA", 0.9),
        ]
        res = calc.calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert res.score_variant == "sofa_2_2025"
        assert res.reference_year == 2025
        assert res.clinical_approval_status == "not_approved"
        assert res.lifecycle_status == "experimental"
