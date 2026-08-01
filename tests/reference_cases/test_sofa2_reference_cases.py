"""SOFA-2 参考衍生合成算例。

来源: Leisman DE, et al. JAMA. 2025;334(23):2090-2103. DOI: 10.1001/jama.2025.20516.

注意: 以下案例为依据 JAMA 2025 Table 2 及脚注 a-q 构造的合成算例，
      不是文献原始病例。期望值由人工对照规则表计算，不得从 calculator 输出反推。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.scoring.calculators.sofa2 import SOFA2Calculator
from ccalert.domain.scoring.missing_policy import MissingDataPolicy
from ccalert.domain.scoring.organ_support import (
    CeilingOfTreatmentContext,
    CirculatorySupportType,
    DeliriumTreatmentAdministration,
    GCSAssessment,
    MechanicalCirculatorySupport,
    MedicationAdministration,
    MotorResponseAssessment,
    MotorResponseCategory,
    NorepinephrineSaltForm,
    RenalReplacementTherapy,
    RespiratorySupport,
    RespiratorySupportType,
    RRTModality,
    SedationEpisode,
    SupportIndication,
)
from ccalert.domain.scoring.rulepacks.loaded_rulepack import LoadedRulepack
from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _obs(code: str, value: float, unit: str = "mg/dL", *, at: datetime | None = None) -> Observation:
    return Observation(
        category=ObservationCategory.LABORATORY,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=at or (BASE - timedelta(hours=1)),
    )


def _vital(code: str, value: float, unit: str = "mmHg", *, at: datetime | None = None) -> Observation:
    return Observation(
        category=ObservationCategory.VITAL_SIGN,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=at or (BASE - timedelta(hours=1)),
    )


@pytest.fixture
def rp() -> LoadedRulepack:
    return LoadedRulepack(get_sofa2_rulepack())


@pytest.fixture
def ws() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="sofa2-ref",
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


def _calc(rp: LoadedRulepack) -> SOFA2Calculator:
    return SOFA2Calculator(rp)


def _get(res, name: str):
    return next(c for c in res.components if c.name == name)


# ------------------------------------------------------------------
# Case 1: All normal
# ------------------------------------------------------------------
class TestCase1AllNormal:
    """All organs score 0. Total = 0."""

    def test_total(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert res.total_score == 0.0
        assert res.result_status == "complete"
        assert all(c.score_points == 0.0 for c in res.components if not c.is_missing)


# ------------------------------------------------------------------
# Case 2: Each organ at score-1 boundary
# ------------------------------------------------------------------
class TestCase2ScoreOneBoundary:
    """Each organ exactly at the score=1 threshold. Total = 6."""

    def test_total(self, rp, ws):
        obs = [
            _obs("GCS", 14, "score"),  # brain=1
            _obs("PaO2", 260, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),  # PF=260, with support → 1
            _obs("PLT", 120, "10^9/L"),  # hemostasis=1
            _obs("TBIL", 2.0, "mg/dL"),  # liver=1
            _obs("CREA", 1.5, "mg/dL"),  # kidney=1
            _vital("MAP", 65, "mmHg"),  # cardiovascular=1 (no pressors, MAP<70)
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
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws, respiratory_supports=support)
        assert res.total_score == 6.0
        for comp in res.components:
            assert comp.score_points == 1.0


# ------------------------------------------------------------------
# Case 3: Maximum severity
# ------------------------------------------------------------------
class TestCase3MaxSeverity:
    """All organs at maximum (4 each). Total = 24."""

    def test_total(self, rp, ws):
        obs = [
            _obs("GCS", 3, "score"),  # brain=4
            _obs("PaO2", 50, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),  # PF=50 + IMV → 4
            _obs("PLT", 30, "10^9/L"),  # hemostasis=4
            _obs("TBIL", 15.0, "mg/dL"),  # liver=4
            _obs("CREA", 5.0, "mg/dL"),  # kidney=3 (creatinine path)
            _vital("MAP", 50, "mmHg"),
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
        # RRT active → kidney=4
        rrt = [
            RenalReplacementTherapy(
                rrt_id="r1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                modality=RRTModality.CRRT,
                indication=SupportIndication.RENAL_DYSFUNCTION,
                started_at=BASE - timedelta(hours=10),
            )
        ]
        # NE > 0.4 → cardiovascular=4
        meds = [
            MedicationAdministration(
                medication_id="m1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="norepinephrine",
                dose=0.5,
                salt_form=NorepinephrineSaltForm.BASE,
                start_time=BASE - timedelta(hours=3),
            )
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            respiratory_supports=support,
            rrt_records=rrt,
            medications=meds,
        )
        assert res.total_score == 24.0


# ------------------------------------------------------------------
# Case 4: Mixed scores
# ------------------------------------------------------------------
class TestCase4MixedScores:
    """Brain=2, Resp=0, Hemo=3, Liver=1, Kidney=4, CV=2. Total = 12."""

    def test_total(self, rp, ws):
        obs = [
            _obs("GCS", 10, "score"),  # brain=2
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),  # PF=400 → 0
            _obs("PLT", 60, "10^9/L"),  # hemostasis=3
            _obs("TBIL", 2.5, "mg/dL"),  # liver=1
            _obs("CREA", 0.9, "mg/dL"),  # kidney=0 (but RRT active → 4)
            _vital("MAP", 80, "mmHg"),
        ]
        rrt = [
            RenalReplacementTherapy(
                rrt_id="r1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                modality=RRTModality.CRRT,
                indication=SupportIndication.RENAL_DYSFUNCTION,
                started_at=BASE - timedelta(hours=10),
            )
        ]
        # Other pressor only → cardiovascular=2
        meds = [
            MedicationAdministration(
                medication_id="m1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="vasopressin",
                dose=0.04,
                start_time=BASE - timedelta(hours=3),
            )
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            rrt_records=rrt,
            medications=meds,
        )
        assert res.total_score == 12.0


# ------------------------------------------------------------------
# Case 5: Partial (brain missing)
# ------------------------------------------------------------------
class TestCase5PartialBrainMissing:
    """Brain data missing, others present. strict_partial → total=None."""

    def test_strict_partial(self, rp, ws):
        obs = [
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            missing_policy=MissingDataPolicy.STRICT_PARTIAL,
        )
        assert res.total_score is None
        assert res.result_status == "partial"
        assert "brain" in res.missing_items


# ------------------------------------------------------------------
# Case 6: Day-1 imputation
# ------------------------------------------------------------------
class TestCase6Day1Imputation:
    """All missing on Day 1 → imputed as 0, status=complete."""

    def test_day1_imputation(self, rp, ws):
        res = _calc(rp).calculate(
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


# ------------------------------------------------------------------
# Case 7: Time-window exclusion
# ------------------------------------------------------------------
class TestCase7TimeWindowExclusion:
    """Data outside 24h window must not affect score."""

    def test_old_data_excluded(self, rp, ws):
        old_time = BASE - timedelta(hours=25)  # Outside 24h window
        recent_time = BASE - timedelta(hours=1)
        obs = [
            _obs("GCS", 3, "score", at=old_time),  # Old severe → should be excluded
            _obs("GCS", 15, "score", at=recent_time),  # Recent normal → should be used
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        brain = _get(res, "brain")
        assert brain.score_points == 0.0  # Recent GCS=15 used, not old GCS=3


# ------------------------------------------------------------------
# Case 8: Duration — NE < 1 hour excluded
# ------------------------------------------------------------------
class TestCase8DurationExclusion:
    """NE infusion < 1 hour must be excluded from cardiovascular scoring."""

    def test_short_ne_excluded(self, rp, ws):
        meds = [
            MedicationAdministration(
                medication_id="m1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="norepinephrine",
                dose=0.5,
                salt_form=NorepinephrineSaltForm.BASE,
                infusion_type="continuous",
                duration_minutes=45.0,  # < 60 min → excluded
                start_time=BASE - timedelta(minutes=45),
            )
        ]
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            medications=meds,
        )
        cv = _get(res, "cardiovascular")
        assert cv.score_points == 0.0  # Short NE excluded, MAP >= 70 → 0


# ------------------------------------------------------------------
# Case 9: ECMO respiratory indication
# ------------------------------------------------------------------
class TestCase9ECMORespiratory:
    """Respiratory ECMO → respiratory=4, cardiovascular unaffected."""

    def test_resp_ecmo(self, rp, ws):
        support = [
            RespiratorySupport(
                support_id="s1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                support_type=RespiratorySupportType.ECMO,
                indication=SupportIndication.RESPIRATORY_FAILURE,
                started_at=BASE - timedelta(hours=5),
            )
        ]
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            respiratory_supports=support,
        )
        assert _get(res, "respiratory").score_points == 4.0
        # CV has MAP data (80 >= 70, no pressors) → score 0
        assert _get(res, "cardiovascular").score_points == 0.0


# ------------------------------------------------------------------
# Case 10: ECMO cardiovascular indication
# ------------------------------------------------------------------
class TestCase10ECMOCardiovascular:
    """VA-ECMO for cardiovascular → respiratory=4 AND cardiovascular=4."""

    def test_cv_ecmo(self, rp, ws):
        resp_support = [
            RespiratorySupport(
                support_id="s1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                support_type=RespiratorySupportType.ECMO,
                indication=SupportIndication.CARDIOVASCULAR,
                started_at=BASE - timedelta(hours=5),
            )
        ]
        cv_support = [
            MechanicalCirculatorySupport(
                support_id="cs1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                support_type=CirculatorySupportType.VA_ECMO,
                indication=SupportIndication.CARDIOVASCULAR,
                started_at=BASE - timedelta(hours=5),
            )
        ]
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            respiratory_supports=resp_support,
            circulatory_supports=cv_support,
        )
        assert _get(res, "respiratory").score_points == 4.0
        assert _get(res, "cardiovascular").score_points == 4.0


# ------------------------------------------------------------------
# Case 11: RRT criteria fulfilled
# ------------------------------------------------------------------
class TestCase11RRTCriteriaFulfilled:
    """Creatinine > 1.2 AND K >= 6.0 → kidney=4 without active RRT."""

    def test_rrt_criteria(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 2.5, "mg/dL"),
            _obs("K", 6.5, "mmol/L"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws, rrt_records=[])
        assert _get(res, "kidney").score_points == 4.0


# ------------------------------------------------------------------
# Case 12: SpO2 >= 98 blocks S/F path
# ------------------------------------------------------------------
class TestCase12SpO2BlocksSF:
    """SpO2 >= 98% must block SpO2/FiO2 alternative path."""

    def test_spo2_98_blocks(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("SpO2", 98.0, "%"),
            _obs("FiO2", 0.5, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        resp = _get(res, "respiratory")
        # No PaO2 available, SpO2=98 blocks S/F → respiratory should be missing
        assert resp.is_missing is True


# ------------------------------------------------------------------
# Case 13: No advanced support → respiratory max 2
# ------------------------------------------------------------------
class TestCase13NoSupportMax2:
    """Without advanced respiratory support, respiratory score caps at 2."""

    def test_no_support_cap(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 50, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),  # PF=50 → would be 4 with support
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws, respiratory_supports=[])
        assert _get(res, "respiratory").score_points == 2.0


# ------------------------------------------------------------------
# Case 14: Ceiling exception allows 3/4
# ------------------------------------------------------------------
class TestCase14CeilingException:
    """Ceiling of treatment allows respiratory 3/4 without active support."""

    def test_ceiling_allows_high_score(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 50, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),  # PF=50
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        ceilings = [
            CeilingOfTreatmentContext(
                context_id="c1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                organ_system="respiratory",
                support_precluded=True,
                effective_time=BASE - timedelta(hours=1),
            )
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            ceiling_contexts=ceilings,
        )
        assert _get(res, "respiratory").score_points == 4.0


# ------------------------------------------------------------------
# Case 15: Delirium medication → brain min 1
# ------------------------------------------------------------------
class TestCase15DeliriumMin1:
    """Delirium treatment medication floors brain score at 1."""

    def test_delirium_floors_at_1(self, rp, ws):
        gcs = [GCSAssessment(gcs_total=15, assessed_at=BASE)]
        delirium = [
            DeliriumTreatmentAdministration(
                administration_id="d1",
                medication="haloperidol",
                administered_at=BASE,
                explicit_delirium_indication=True,
            )
        ]
        obs = [
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            gcs_assessments=gcs,
            delirium_administrations=delirium,
        )
        assert _get(res, "brain").score_points == 1.0


# ------------------------------------------------------------------
# Case 16: Sedation pre-GCS unknown → imputed 0
# ------------------------------------------------------------------
class TestCase16SedationUnknown:
    """Pre-sedation GCS unknown → official 0 with imputed tag."""

    def test_sedation_unknown(self, rp, ws):
        sedation = [
            SedationEpisode(
                sedation_id="s1",
                start_time=BASE - timedelta(hours=2),
                pre_sedation_gcs_unknown=True,
            )
        ]
        obs = [
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            sedation_episodes=sedation,
        )
        brain = _get(res, "brain")
        assert brain.score_points == 0.0
        assert any("imputed" in f for f in brain.data_quality_flags)


# ------------------------------------------------------------------
# Case 17: Motor response fallback
# ------------------------------------------------------------------
class TestCase17MotorFallback:
    """Motor response assessment used when full GCS unavailable."""

    def test_motor_fallback(self, rp, ws):
        motor = [
            MotorResponseAssessment(
                motor_response=MotorResponseCategory.FLEXION_PAIN,
                assessed_at=BASE,
            )
        ]
        obs = [
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            motor_assessments=motor,
        )
        assert _get(res, "brain").score_points == 3.0  # flexion_to_pain = 3


# ------------------------------------------------------------------
# Case 18: Dopamine standalone boundaries
# ------------------------------------------------------------------
class TestCase18DopamineStandalone:
    """Dopamine alone: <=20→2, >20→3, >40→4."""

    def test_dopamine_20(self, rp, ws):
        meds = [
            MedicationAdministration(
                medication_id="m1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="dopamine",
                dose=20.0,
                start_time=BASE - timedelta(hours=2),
            )
        ]
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws, medications=meds)
        assert _get(res, "cardiovascular").score_points == 2.0

    def test_dopamine_30(self, rp, ws):
        meds = [
            MedicationAdministration(
                medication_id="m1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="dopamine",
                dose=30.0,
                start_time=BASE - timedelta(hours=2),
            )
        ]
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws, medications=meds)
        assert _get(res, "cardiovascular").score_points == 3.0

    def test_dopamine_50(self, rp, ws):
        meds = [
            MedicationAdministration(
                medication_id="m1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="dopamine",
                dose=50.0,
                start_time=BASE - timedelta(hours=2),
            )
        ]
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws, medications=meds)
        assert _get(res, "cardiovascular").score_points == 4.0


# ------------------------------------------------------------------
# Case 19: NE salt form conversion
# ------------------------------------------------------------------
class TestCase19NESaltConversion:
    """NE bitartrate monohydrate 0.4 mg = 0.2 mg base → score 2."""

    def test_bitartrate_conversion(self, rp, ws):
        meds = [
            MedicationAdministration(
                medication_id="m1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="norepinephrine",
                dose=0.4,
                salt_form=NorepinephrineSaltForm.BITARTRATE_MONOHYDRATE,
                start_time=BASE - timedelta(hours=2),
            )
        ]
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws, medications=meds)
        cv = _get(res, "cardiovascular")
        assert cv.score_points == 2.0  # 0.4 * 0.5 = 0.2 base → 2 pts


# ------------------------------------------------------------------
# Case 20: MAP alternative path (ceiling)
# ------------------------------------------------------------------
class TestCase20MAPAlternativePath:
    """MAP alternative path when pressors precluded by ceiling of treatment."""

    def test_map_ceiling_55(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 55, "mmHg"),
        ]
        ceilings = [
            CeilingOfTreatmentContext(
                context_id="c1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                organ_system="cardiovascular",
                support_precluded=True,
                effective_time=BASE - timedelta(hours=1),
            )
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            ceiling_contexts=ceilings,
        )
        assert _get(res, "cardiovascular").score_points == 2.0  # MAP 50-59 → 2

    def test_map_ceiling_45(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 45, "mmHg"),
        ]
        ceilings = [
            CeilingOfTreatmentContext(
                context_id="c1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                organ_system="cardiovascular",
                support_precluded=True,
                effective_time=BASE - timedelta(hours=1),
            )
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            ceiling_contexts=ceilings,
        )
        assert _get(res, "cardiovascular").score_points == 3.0  # MAP 40-49 → 3

    def test_map_ceiling_35(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 35, "mmHg"),
        ]
        ceilings = [
            CeilingOfTreatmentContext(
                context_id="c1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                organ_system="cardiovascular",
                support_precluded=True,
                effective_time=BASE - timedelta(hours=1),
            )
        ]
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            ceiling_contexts=ceilings,
        )
        assert _get(res, "cardiovascular").score_points == 4.0  # MAP < 40 → 4


# ------------------------------------------------------------------
# Case 21: Hemostasis exact boundaries
# ------------------------------------------------------------------
class TestCase21HemostasisExactBoundaries:
    """Hemostasis: 150→1, 80→3, 50→4 exact boundaries."""

    def test_150_exact(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 150, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert _get(res, "hemostasis").score_points == 1.0

    def test_80_exact(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 80, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert _get(res, "hemostasis").score_points == 3.0

    def test_50_exact(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 50, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert _get(res, "hemostasis").score_points == 4.0


# ------------------------------------------------------------------
# Case 22: Liver SI unit boundaries
# ------------------------------------------------------------------
class TestCase22LiverSIBoundaries:
    """Liver bilirubin SI unit boundaries.

    The calculator converts μmol/L → mg/dL (÷17.104) then applies mg/dL thresholds.
    SI boundaries in the spec (20.6, 51.3, 102.6, 205) are approximate conversions;
    the canonical thresholds are in mg/dL (1.20, 3.0, 6.0, 12.0).
    """

    def test_si_just_below_boundary(self, rp, ws):
        """20.0 μmol/L / 17.104 = 1.17 mg/dL → ≤1.20 → score 0."""
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 20.0, "μmol/L"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert _get(res, "liver").score_points == 0.0

    def test_si_just_above_boundary(self, rp, ws):
        """21.0 μmol/L / 17.104 = 1.23 mg/dL → >1.20 → score 1."""
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 21.0, "μmol/L"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert _get(res, "liver").score_points == 1.0

    def test_si_51_3_exact(self, rp, ws):
        """51.3 μmol/L / 17.104 = 3.0 mg/dL → ≤3.0 → score 1."""
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 51.3, "μmol/L"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert _get(res, "liver").score_points == 1.0


# ------------------------------------------------------------------
# Case 23: Kidney creatinine SI boundaries
# ------------------------------------------------------------------
class TestCase23KidneyCreatinineSI:
    """Kidney creatinine SI unit boundaries.

    The calculator converts μmol/L → mg/dL (÷88.4) then applies mg/dL thresholds.
    110 μmol/L / 88.4 = 1.244 mg/dL → >1.20 → score 1 (known SI rounding).
    """

    def test_si_106_boundary(self, rp, ws):
        """106 μmol/L / 88.4 ≈ 1.20 mg/dL → ≤1.20 → score 0."""
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 106, "μmol/L"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert _get(res, "kidney").score_points == 0.0

    def test_si_110_above_boundary(self, rp, ws):
        """110 μmol/L / 88.4 = 1.244 mg/dL → >1.20 → score 1."""
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 110, "μmol/L"),
            _vital("MAP", 80, "mmHg"),
        ]
        res = _calc(rp).calculate(obs, evaluation_time=BASE, window_spec=ws)
        assert _get(res, "kidney").score_points == 1.0


# ------------------------------------------------------------------
# Case 24: S/F ratio path
# ------------------------------------------------------------------
class TestCase24SFRatioPath:
    """SpO2/FiO2 alternative path when PaO2 unavailable and SpO2 < 98."""

    def test_sf_path(self, rp, ws):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("SpO2", 90, "%"),
            _obs("FiO2", 0.5, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8, "mg/dL"),
            _obs("CREA", 0.9, "mg/dL"),
            _vital("MAP", 80, "mmHg"),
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
        res = _calc(rp).calculate(
            obs,
            evaluation_time=BASE,
            window_spec=ws,
            respiratory_supports=support,
        )
        # SF = 90/0.5 = 180 → with support: SF > 120 → 3
        assert _get(res, "respiratory").score_points == 3.0
