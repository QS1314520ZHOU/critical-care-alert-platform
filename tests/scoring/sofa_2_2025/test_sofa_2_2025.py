"""SOFA-2 2025 官方规则引擎完整测试。

根据 2025 年 JAMA 主论文 Table 2 及 Footnotes a-q 验证 SOFA-2 6 个器官系统。
包含边界测试、变异测试、缺失策略隔离与 SOFA-1 隔离测试。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.enums import ObservationCategory, ScoreVariant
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
from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack, is_sofa2_ready
from ccalert.domain.scoring.sofa_router import (
    ProductionExecutionRejectedError,
    calculate_sofa,
)
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


def _observation(**values: object) -> Observation:
    """Create a fully specified synthetic observation for scoring cases."""
    values.setdefault("category", ObservationCategory.LABORATORY)
    values.setdefault("display_name", str(values["code"]))
    return Observation(**values)  # type: ignore[arg-type]


# 正确 DOI 列表
CORRECT_DOIS = [
    "10.1001/jama.2025.20516",
    "10.1001/jamanetworkopen.2025.45040",
]


@pytest.fixture
def sofa2_rulepack() -> LoadedRulepack:
    return LoadedRulepack(get_sofa2_rulepack())


@pytest.fixture
def default_window_spec() -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id="sofa-2-test-window",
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


class TestSOFA2RulepackReady:
    def test_loads_and_is_ready(self, sofa2_rulepack):
        assert sofa2_rulepack.score_name == "SOFA"
        assert sofa2_rulepack.config.score_variant == "sofa_2_2025"
        assert sofa2_rulepack.config.reference_year == 2025
        assert is_sofa2_ready() is True

    def test_executable_is_true(self, sofa2_rulepack):
        assert sofa2_rulepack.config.executable is True
        assert sofa2_rulepack.config.verification_status == "technical_verified"
        assert sofa2_rulepack.config.rulepack_completeness == 1.0

    def test_components_have_thresholds(self, sofa2_rulepack):
        assert len(sofa2_rulepack.config.components) == 6
        for comp in sofa2_rulepack.config.components:
            assert len(comp.thresholds) > 0, f"{comp.name} thresholds should not be empty"

    def test_doi_correctness(self, sofa2_rulepack):
        assert sofa2_rulepack.config.authority_doi == "10.1001/jama.2025.20516"
        assert sofa2_rulepack.config.methodology_doi == "10.1001/jamanetworkopen.2025.45040"


class TestBrainScoring:
    def test_gcs_boundaries(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        for gcs_val, expected in [(15, 0), (14, 1), (13, 1), (12, 2), (9, 2), (8, 3), (6, 3), (5, 4), (3, 4)]:
            gcs_assessments = [GCSAssessment(gcs_total=gcs_val, assessed_at=BASE)]
            res = calc.calculate(
                [], evaluation_time=BASE, window_spec=default_window_spec, gcs_assessments=gcs_assessments
            )
            brain_comp = next(c for c in res.components if c.name == "brain")
            assert brain_comp.score_points == expected, (
                f"GCS {gcs_val} expected {expected}, got {brain_comp.score_points}"
            )

    def test_delirium_meds_score_1_minimum(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        gcs_assessments = [GCSAssessment(gcs_total=15, assessed_at=BASE)]
        delirium_adm = [
            DeliriumTreatmentAdministration(
                administration_id="d1",
                medication="haloperidol",
                administered_at=BASE,
                explicit_delirium_indication=True,
            )
        ]

        res = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=default_window_spec,
            gcs_assessments=gcs_assessments,
            delirium_administrations=delirium_adm,
        )
        brain_comp = next(c for c in res.components if c.name == "brain")
        assert brain_comp.score_points == 1.0

    def test_sedation_pre_gcs_and_unknown_handling(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        # Pre-sedation GCS known = 8 -> 3 pts
        s1 = [SedationEpisode(sedation_id="s1", start_time=BASE - timedelta(hours=2), pre_sedation_gcs=8)]
        res1 = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, sedation_episodes=s1)
        b1 = next(c for c in res1.components if c.name == "brain")
        assert b1.score_points == 3.0

        # Pre-sedation GCS unknown -> official 0 pt with imputed tag
        s2 = [SedationEpisode(sedation_id="s2", start_time=BASE - timedelta(hours=2), pre_sedation_gcs_unknown=True)]
        res2 = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, sedation_episodes=s2)
        b2 = next(c for c in res2.components if c.name == "brain")
        assert b2.score_points == 0.0
        assert any("imputed" in flag for flag in b2.data_quality_flags)

    def test_motor_response_fallback(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        for cat, expected in [
            (MotorResponseCategory.THUMBS_UP_FIST_PEACE, 0),
            (MotorResponseCategory.LOCALIZING_PAIN, 1),
            (MotorResponseCategory.WITHDRAWAL_PAIN, 2),
            (MotorResponseCategory.FLEXION_PAIN, 3),
            (MotorResponseCategory.EXTENSION_NO_RESPONSE_MYOCLONUS, 4),
        ]:
            motor = [MotorResponseAssessment(motor_response=cat, assessed_at=BASE)]
            res = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, motor_assessments=motor)
            b = next(c for c in res.components if c.name == "brain")
            assert b.score_points == expected


class TestRespiratoryScoring:
    def test_pao2_fio2_boundaries(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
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

        for pf_ratio, expected in [(350, 0), (280, 1), (200, 2), (120, 3), (50, 4)]:
            obs = [
                _observation(code="PaO2", value_number=pf_ratio * 0.5, unit="mmHg", observed_at=BASE),
                _observation(code="FiO2", value_number=0.5, unit="fraction", observed_at=BASE),
            ]
            res = calc.calculate(
                obs, evaluation_time=BASE, window_spec=default_window_spec, respiratory_supports=support
            )
            r = next(c for c in res.components if c.name == "respiratory")
            assert r.score_points == expected, f"PF {pf_ratio} expected {expected}, got {r.score_points}"

    def test_no_advanced_support_max_2_pts(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        obs = [
            _observation(code="PaO2", value_number=50, unit="mmHg", observed_at=BASE),
            _observation(code="FiO2", value_number=1.0, unit="fraction", observed_at=BASE),
        ]  # PF = 50 (would be 4 with support)

        res = calc.calculate(obs, evaluation_time=BASE, window_spec=default_window_spec, respiratory_supports=[])
        r = next(c for c in res.components if c.name == "respiratory")
        assert r.score_points == 2.0  # Max 2 without support

    def test_ceiling_exception_allows_3_and_4_pts(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        obs = [
            _observation(code="PaO2", value_number=50, unit="mmHg", observed_at=BASE),
            _observation(code="FiO2", value_number=1.0, unit="fraction", observed_at=BASE),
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

        res = calc.calculate(obs, evaluation_time=BASE, window_spec=default_window_spec, ceiling_contexts=ceilings)
        r = next(c for c in res.components if c.name == "respiratory")
        assert r.score_points == 4.0  # Ceiling allows full severity score

    def test_ecmo_indications(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        # Respiratory ECMO -> Resp 4, CV unaffected
        r_support = [
            RespiratorySupport(
                support_id="s1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                support_type=RespiratorySupportType.ECMO,
                indication=SupportIndication.RESPIRATORY_FAILURE,
                started_at=BASE,
            )
        ]
        res1 = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, respiratory_supports=r_support)
        r1 = next(c for c in res1.components if c.name == "respiratory")
        cv1 = next(c for c in res1.components if c.name == "cardiovascular")
        assert r1.score_points == 4.0
        assert cv1.is_missing is True

        # Cardiovascular ECMO (VA-ECMO) -> Resp 4 AND CV 4
        cv_support = [
            MechanicalCirculatorySupport(
                support_id="cs1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                support_type=CirculatorySupportType.VA_ECMO,
                indication=SupportIndication.CARDIOVASCULAR,
                started_at=BASE,
            )
        ]
        res2 = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=default_window_spec,
            respiratory_supports=r_support,
            circulatory_supports=cv_support,
        )
        r2 = next(c for c in res2.components if c.name == "respiratory")
        cv2 = next(c for c in res2.components if c.name == "cardiovascular")
        assert r2.score_points == 4.0
        assert cv2.score_points == 4.0


class TestHemostasisScoring:
    def test_platelet_boundaries(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        for plt_val, expected in [(160, 0), (150, 1), (120, 1), (100, 2), (90, 2), (80, 3), (60, 3), (50, 4), (20, 4)]:
            obs = [_observation(code="PLT", value_number=float(plt_val), unit="10^9/L", observed_at=BASE)]
            res = calc.calculate(obs, evaluation_time=BASE, window_spec=default_window_spec)
            h = next(c for c in res.components if c.name == "hemostasis")
            assert h.score_points == expected, f"Platelets {plt_val} expected {expected}, got {h.score_points}"


class TestLiverScoring:
    def test_bilirubin_boundaries(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        for bili_mg, expected in [
            (1.0, 0),
            (1.20, 0),
            (2.0, 1),
            (3.0, 1),
            (5.0, 2),
            (6.0, 2),
            (10.0, 3),
            (12.0, 3),
            (15.0, 4),
        ]:
            obs = [_observation(code="TBIL", value_number=bili_mg, unit="mg/dL", observed_at=BASE)]
            res = calc.calculate(obs, evaluation_time=BASE, window_spec=default_window_spec)
            liver_component = next(c for c in res.components if c.name == "liver")
            assert liver_component.score_points == expected, (
                f"Bilirubin {bili_mg} expected {expected}, got {liver_component.score_points}"
            )

    def test_si_unit_conversion(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        # 102.6 umol/L / 17.104 = 6.0 mg/dL -> 2 pts
        obs = [_observation(code="TBIL", value_number=102.6, unit="μmol/L", observed_at=BASE)]
        res = calc.calculate(obs, evaluation_time=BASE, window_spec=default_window_spec)
        liver_component = next(c for c in res.components if c.name == "liver")
        assert liver_component.score_points == 2.0


class TestKidneyScoring:
    def test_creatinine_boundaries(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        for cr_mg, expected in [(1.0, 0), (1.20, 0), (1.5, 1), (2.0, 1), (3.0, 2), (3.50, 2), (4.0, 3)]:
            obs = [_observation(code="CREA", value_number=cr_mg, unit="mg/dL", observed_at=BASE)]
            res = calc.calculate(obs, evaluation_time=BASE, window_spec=default_window_spec)
            k = next(c for c in res.components if c.name == "kidney")
            assert k.score_points == expected, f"Creatinine {cr_mg} expected {expected}, got {k.score_points}"

    def test_rrt_active_scores_4(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        rrt = [
            RenalReplacementTherapy(
                rrt_id="r1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                modality=RRTModality.CRRT,
                indication=SupportIndication.RENAL_DYSFUNCTION,
                started_at=BASE - timedelta(hours=5),
            )
        ]

        res = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, rrt_records=rrt)
        k = next(c for c in res.components if c.name == "kidney")
        assert k.score_points == 4.0

    def test_non_renal_rrt_does_not_score_4(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        rrt = [
            RenalReplacementTherapy(
                rrt_id="r1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                modality=RRTModality.CRRT,
                indication=SupportIndication.NON_RENAL,
                started_at=BASE - timedelta(hours=5),
            )
        ]

        res = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, rrt_records=rrt)
        k = next(c for c in res.components if c.name == "kidney")
        assert k.score_points != 4.0

    def test_rrt_criteria_fulfilled_scores_4(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        obs = [
            _observation(code="CREA", value_number=2.5, unit="mg/dL", observed_at=BASE),
            _observation(code="K", value_number=6.5, unit="mmol/L", observed_at=BASE),
        ]  # Cr > 1.2 and K >= 6.0

        res = calc.calculate(obs, evaluation_time=BASE, window_spec=default_window_spec, rrt_records=[])
        k = next(c for c in res.components if c.name == "kidney")
        assert k.score_points == 4.0


class TestCardiovascularScoring:
    def test_map_no_pressors(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        obs1 = [_observation(code="MAP", value_number=75, unit="mmHg", observed_at=BASE)]
        res1 = calc.calculate(obs1, evaluation_time=BASE, window_spec=default_window_spec)
        assert next(c for c in res1.components if c.name == "cardiovascular").score_points == 0.0

        obs2 = [_observation(code="MAP", value_number=65, unit="mmHg", observed_at=BASE)]
        res2 = calc.calculate(obs2, evaluation_time=BASE, window_spec=default_window_spec)
        assert next(c for c in res2.components if c.name == "cardiovascular").score_points == 1.0

    def test_ne_base_dose_conversion(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        # 0.4 mg bitartrate monohydrate = 0.2 mg base -> <= 0.2 -> 2 pts
        med1 = [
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
        res1 = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, medications=med1)
        assert next(c for c in res1.components if c.name == "cardiovascular").score_points == 2.0

        # 0.6 mg base -> > 0.4 -> 4 pts
        med2 = [
            MedicationAdministration(
                medication_id="m2",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="norepinephrine",
                dose=0.6,
                salt_form=NorepinephrineSaltForm.BASE,
                start_time=BASE - timedelta(hours=2),
            )
        ]
        res2 = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, medications=med2)
        assert next(c for c in res2.components if c.name == "cardiovascular").score_points == 4.0

    def test_dopamine_standalone_boundaries(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)

        for dop_dose, expected in [(15.0, 2), (20.0, 2), (30.0, 3), (40.0, 3), (50.0, 4)]:
            med = [
                MedicationAdministration(
                    medication_id="m1",
                    patient_id="p1",
                    encounter_id="e1",
                    organization_id="o1",
                    facility_id="f1",
                    medication="dopamine",
                    dose=dop_dose,
                    start_time=BASE - timedelta(hours=2),
                )
            ]
            res = calc.calculate([], evaluation_time=BASE, window_spec=default_window_spec, medications=med)
            cv = next(c for c in res.components if c.name == "cardiovascular")
            assert cv.score_points == expected, f"Dopamine {dop_dose} expected {expected}, got {cv.score_points}"

    def test_short_infusion_excluded(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        # Bolus / short infusion < 60 min
        med = [
            MedicationAdministration(
                medication_id="m1",
                patient_id="p1",
                encounter_id="e1",
                organization_id="o1",
                facility_id="f1",
                medication="norepinephrine",
                infusion_type="bolus",
                duration_minutes=15.0,
                dose=0.5,
                start_time=BASE - timedelta(minutes=30),
            )
        ]
        obs = [
            Observation(
                category=ObservationCategory.VITAL_SIGN,
                code="MAP",
                display_name="Mean arterial pressure",
                value_number=80,
                unit="mmHg",
                observed_at=BASE,
            )
        ]

        res = calc.calculate(obs, evaluation_time=BASE, window_spec=default_window_spec, medications=med)
        cv = next(c for c in res.components if c.name == "cardiovascular")
        assert cv.score_points == 0.0  # Excluded pressor, MAP >= 70 -> 0 pt


class TestTotalScoreAndPolicies:
    def test_missing_data_policy_day1_imputation(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        # Empty observations
        res = calc.calculate(
            [],
            evaluation_time=BASE,
            window_spec=default_window_spec,
            missing_policy=MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
        )
        assert res.total_score == 0.0
        assert res.result_status == "complete"
        assert all(c.score_points == 0.0 for c in res.components)

    def test_missing_data_policy_strict_partial(self, sofa2_rulepack, default_window_spec):
        calc = SOFA2Calculator(sofa2_rulepack)
        res = calc.calculate(
            [], evaluation_time=BASE, window_spec=default_window_spec, missing_policy=MissingDataPolicy.STRICT_PARTIAL
        )
        assert res.total_score is None
        assert res.result_status == "partial"


class TestIsolationAndProductionRejection:
    def test_production_mode_execution_rejected(self, sofa2_rulepack, default_window_spec):
        with pytest.raises(ProductionExecutionRejectedError):
            calculate_sofa(
                variant=ScoreVariant.SOFA_2_2025,
                rulepack=sofa2_rulepack,
                observations=[],
                evaluation_time=BASE,
                window_spec=default_window_spec,
                execution_mode="production",
            )

    def test_classic_sofa_1996_isolation(self):
        from ccalert.domain.scoring.rulepacks.sofa_rulepack import get_classic_sofa_1996_rulepack

        rp_classic = LoadedRulepack(get_classic_sofa_1996_rulepack())
        rp_sofa2 = LoadedRulepack(get_sofa2_rulepack())

        assert rp_classic.config.score_variant == "classic_sofa_1996"
        assert rp_sofa2.config.score_variant == "sofa_2_2025"
        assert rp_classic.content_hash != rp_sofa2.content_hash
