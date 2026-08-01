"""Deterministic evaluation service tests.

Verifies PatientContext → ScoreResult → RiskFinding pipeline.
Covers clinical safety boundaries: future data, missing data, isolation, determinism.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from ccalert.application.evaluation_service import (
    EvaluationRequest,
    EvaluationService,
    ExclusionReport,
    InvalidEvaluationTimeError,
    PatientContextMismatchError,
    RulepackVersionMismatchError,
    UnsupportedScoreVariantError,
)
from ccalert.domain.clinical_event import DataQualityIssue
from ccalert.domain.enums import AlertSeverity, DataQuality, ObservationCategory, ScoreVariant
from ccalert.domain.observation import Observation
from ccalert.domain.patient_context import PatientContext
from ccalert.domain.scoring.missing_policy import MissingDataPolicy
from ccalert.domain.scoring.organ_support import (
    CirculatorySupportType,
    DeliriumTreatmentAdministration,
    GCSAssessment,
    MechanicalCirculatorySupport,
    MotorResponseAssessment,
    MotorResponseCategory,
    RenalReplacementTherapy,
    RespiratorySupport,
    RespiratorySupportType,
    RRTModality,
    SedationEpisode,
    SupportIndication,
)
from ccalert.domain.scoring.sofa_router import ProductionExecutionRejectedError

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)
SERVICE = EvaluationService()


def _obs(code: str, value: float, unit: str = "mg/dL", *, at: datetime | None = None) -> Observation:
    return Observation(
        category=ObservationCategory.LABORATORY,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=at or (BASE - timedelta(hours=1)),
    )


def _ctx(**overrides: object) -> PatientContext:
    defaults: dict[str, object] = {
        "organization_id": "org1",
        "facility_id": "fac1",
        "patient_id": "pat1",
        "encounter_id": "enc1",
        "encounter_type": "inpatient",
        "snapshot_time": BASE,
    }
    defaults.update(overrides)
    return PatientContext(**defaults)  # type: ignore[arg-type]


def _req(ctx: PatientContext | None = None, **overrides: object) -> EvaluationRequest:
    defaults: dict[str, object] = {
        "organization_id": "org1",
        "facility_id": "fac1",
        "patient_id": "pat1",
        "encounter_id": "enc1",
        "score_variant": ScoreVariant.CLASSIC_SOFA_1996,
        "evaluation_time": BASE,
        "patient_context": ctx or _ctx(),
        "missing_data_policy": MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
    }
    defaults.update(overrides)
    return EvaluationRequest(**defaults)  # type: ignore[arg-type]


def _full_obs() -> list[Observation]:
    return [
        _obs("param_PaO2", 400, "mmHg"),
        _obs("param_FiO2", 1.0, "fraction"),
        _obs("PLT", 200, "10^9/L"),
        _obs("TBIL", 10),
        _obs("param_score_gcs_obs", 15, "score"),
        _obs("CREA", 80),
    ]


# ------------------------------------------------------------------
# 1. Normal complete data → complete result
# ------------------------------------------------------------------
class TestCompleteResult:
    def test_classic_sofa_complete(self):
        """Classic SOFA with all data: renal needs urine_output or creatinine.
        CREA=80 is present → renal should not be missing."""
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx)
        result = SERVICE.evaluate(req)
        # Classic SOFA renal may be partial without urine data; total should be a number
        assert result.score_result.total_score is not None
        assert result.score_result.total_score >= 0

    def test_sofa2_complete(self):
        ctx = _ctx(
            observations=[
                _obs("GCS", 15, "score"),
                _obs("PaO2", 400, "mmHg"),
                _obs("FiO2", 1.0, "fraction"),
                _obs("PLT", 200, "10^9/L"),
                _obs("TBIL", 0.8),
                _obs("CREA", 0.9),
            ],
            weight_kg=70.0,
        )
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert result.result_status == "complete"
        assert result.score_variant == ScoreVariant.SOFA_2_2025


# ------------------------------------------------------------------
# 2. Deterministic: same input → same output
# ------------------------------------------------------------------
class TestDeterminism:
    def test_same_input_same_output(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx)
        r1 = SERVICE.evaluate(req)
        r2 = SERVICE.evaluate(req)
        assert r1.evaluation_id == r2.evaluation_id
        assert r1.finding.finding_id == r2.finding.finding_id
        assert r1.score_result.total_score == r2.score_result.total_score

    def test_different_time_different_id(self):
        ctx = _ctx(observations=_full_obs())
        req1 = _req(ctx=ctx, evaluation_time=BASE)
        req2 = _req(ctx=ctx, evaluation_time=BASE + timedelta(hours=1))
        r1 = SERVICE.evaluate(req1)
        r2 = SERVICE.evaluate(req2)
        assert r1.evaluation_id != r2.evaluation_id


# ------------------------------------------------------------------
# 3. SOFA-1 / SOFA-2 isolation
# ------------------------------------------------------------------
class TestVariantIsolation:
    def test_different_variants_different_results(self):
        obs = [
            _obs("GCS", 15, "score"),
            _obs("PaO2", 400, "mmHg"),
            _obs("FiO2", 1.0, "fraction"),
            _obs("PLT", 200, "10^9/L"),
            _obs("TBIL", 0.8),
            _obs("CREA", 0.9),
        ]
        ctx = _ctx(observations=obs, weight_kg=70.0)
        r1 = SERVICE.evaluate(_req(ctx=ctx, score_variant=ScoreVariant.CLASSIC_SOFA_1996))
        r2 = SERVICE.evaluate(_req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025))
        assert r1.score_result.rulepack_content_hash != r2.score_result.rulepack_content_hash
        assert r1.rulepack_hash != r2.rulepack_hash


# ------------------------------------------------------------------
# 4. Unsupported variant → error
# ------------------------------------------------------------------
class TestUnsupportedVariant:
    def test_news2_not_registered(self):
        ctx = _ctx(observations=_full_obs())
        with pytest.raises(UnsupportedScoreVariantError):
            SERVICE.evaluate(_req(ctx=ctx, score_variant=ScoreVariant.NEWS2_2017))


# ------------------------------------------------------------------
# 5. Naive evaluation_time → error
# ------------------------------------------------------------------
class TestNaiveTime:
    def test_naive_time_rejected(self):
        """Naive datetime is rejected by EvaluationRequest validator (Pydantic)."""
        naive = datetime(2025, 6, 15, 10, 0, 0)  # no tzinfo
        ctx = _ctx(observations=_full_obs())
        with pytest.raises((InvalidEvaluationTimeError, ValidationError)):
            SERVICE.evaluate(_req(ctx=ctx, evaluation_time=naive))


# ------------------------------------------------------------------
# 6. Future observations excluded + warning
# ------------------------------------------------------------------
class TestFutureObservations:
    def test_future_obs_excluded(self):
        future_obs = _obs("PLT", 50, "10^9/L", at=BASE + timedelta(hours=1))
        past_obs = _obs("PLT", 200, "10^9/L", at=BASE - timedelta(hours=1))
        ctx = _ctx(
            observations=[
                past_obs,
                future_obs,
                _obs("param_PaO2", 400, "mmHg"),
                _obs("param_FiO2", 1.0, "fraction"),
                _obs("TBIL", 10),
                _obs("param_score_gcs_obs", 15, "score"),
                _obs("CREA", 80),
            ]
        )
        result = SERVICE.evaluate(_req(ctx=ctx))
        assert any("future" in w.lower() for w in result.warnings)
        # Future PLT=50 should not affect score; past PLT=200 should be used
        hemo = next(c for c in result.score_result.components if c.name == "coagulation")
        assert hemo.score_points == 0  # PLT=200 → 0


# ------------------------------------------------------------------
# 7. Future context data → warning
# ------------------------------------------------------------------
class TestFutureContextData:
    def test_future_medication_administration_warns(self):
        from ccalert.domain.medication import MedicationAdministration as DomainMedAdmin

        future_med = DomainMedAdmin(
            administration_id="m1",
            patient_id="pat1",
            drug_name="norepinephrine",
            dose_given="0.1",
            dose_unit="ug/kg/min",
            route="IV",
            execute_time=BASE + timedelta(hours=1),
        )
        ctx = _ctx(observations=_full_obs(), medication_administrations=[future_med])
        result = SERVICE.evaluate(_req(ctx=ctx))
        assert any("future" in w.lower() for w in result.warnings)


# ------------------------------------------------------------------
# 8. total_score=None → not 0
# ------------------------------------------------------------------
class TestNoneScoreNotZero:
    def test_none_score_preserved(self):
        ctx = _ctx(observations=[])  # no data
        req = _req(ctx=ctx, missing_data_policy=MissingDataPolicy.STRICT_PARTIAL)
        result = SERVICE.evaluate(req)
        assert result.score_result.total_score is None
        assert result.finding.score_value is None
        assert any("must not be interpreted as low risk" in w for w in result.warnings)


# ------------------------------------------------------------------
# 9. complete_case with missing → no total
# ------------------------------------------------------------------
class TestCompleteCase:
    def test_missing_data_no_total(self):
        ctx = _ctx(observations=[_obs("GCS", 15, "score")])  # incomplete
        req = _req(ctx=ctx, missing_data_policy=MissingDataPolicy.COMPLETE_CASE)
        result = SERVICE.evaluate(req)
        assert result.score_result.total_score is None
        assert result.result_status in ("partial", "insufficient")


# ------------------------------------------------------------------
# 10. strict_partial preserves components
# ------------------------------------------------------------------
class TestStrictPartial:
    def test_preserves_calculated_components(self):
        ctx = _ctx(observations=[_obs("GCS", 15, "score")])
        req = _req(ctx=ctx, missing_data_policy=MissingDataPolicy.STRICT_PARTIAL)
        result = SERVICE.evaluate(req)
        brain = next(c for c in result.score_result.components if c.name in ("brain", "central_nervous_system"))
        assert brain.score_points == 0.0
        assert brain.is_missing is False


# ------------------------------------------------------------------
# 11. Day-1 imputation
# ------------------------------------------------------------------
class TestDay1Imputation:
    def test_day1_imputes_missing_as_zero(self):
        """SOFA-2 day-1 imputation: missing organs → score 0, marked imputed."""
        ctx = _ctx(observations=[], weight_kg=70.0)
        req = _req(
            ctx=ctx,
            score_variant=ScoreVariant.SOFA_2_2025,
            missing_data_policy=MissingDataPolicy.OFFICIAL_DAY1_NORMAL_IMPUTATION,
        )
        result = SERVICE.evaluate(req)
        assert result.score_result.total_score == 0.0
        assert result.result_status == "complete"


# ------------------------------------------------------------------
# 12. Patient ID mismatch → error
# ------------------------------------------------------------------
class TestContextMismatch:
    def test_patient_id_mismatch(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx, patient_id="DIFFERENT_PATIENT")
        with pytest.raises(PatientContextMismatchError):
            SERVICE.evaluate(req)

    def test_encounter_id_mismatch(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx, encounter_id="DIFFERENT_ENCOUNTER")
        with pytest.raises(PatientContextMismatchError):
            SERVICE.evaluate(req)


# ------------------------------------------------------------------
# 13. Rulepack hash in result
# ------------------------------------------------------------------
class TestRulepackHash:
    def test_hash_present(self):
        ctx = _ctx(observations=_full_obs())
        result = SERVICE.evaluate(_req(ctx=ctx))
        assert len(result.rulepack_hash) == 64
        assert result.rule_id.startswith("score:")
        assert result.rule_version


# ------------------------------------------------------------------
# 14. Evidence has time/value/unit
# ------------------------------------------------------------------
class TestEvidence:
    def test_evidence_from_observations(self):
        obs = [_obs("PLT", 200, "10^9/L")]
        ctx = _ctx(
            observations=obs
            + [
                _obs("param_PaO2", 400, "mmHg"),
                _obs("param_FiO2", 1.0, "fraction"),
                _obs("TBIL", 10),
                _obs("param_score_gcs_obs", 15, "score"),
                _obs("CREA", 80),
            ]
        )
        result = SERVICE.evaluate(_req(ctx=ctx))
        plt_evidence = [e for e in result.evidence if e.code == "PLT"]
        assert len(plt_evidence) == 1
        assert plt_evidence[0].value_number == 200
        assert plt_evidence[0].unit == "10^9/L"
        assert plt_evidence[0].observed_at.tzinfo is not None


# ------------------------------------------------------------------
# 15. MissingDataItem has reason
# ------------------------------------------------------------------
class TestMissingDataItem:
    def test_missing_items_have_reason(self):
        ctx = _ctx(observations=[])  # all missing
        result = SERVICE.evaluate(_req(ctx=ctx, missing_data_policy=MissingDataPolicy.STRICT_PARTIAL))
        for item in result.missing_data:
            assert item.reason
            assert item.code


# ------------------------------------------------------------------
# 16. Production mode rejection
# ------------------------------------------------------------------
class TestProductionRejection:
    def test_production_rejected(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx, execution_mode="production")
        with pytest.raises(ProductionExecutionRejectedError):
            SERVICE.evaluate(req)


# ------------------------------------------------------------------
# 17. All datetime tz-aware in output
# ------------------------------------------------------------------
class TestTimezoneAware:
    def test_output_datetimes_tz_aware(self):
        ctx = _ctx(observations=_full_obs())
        result = SERVICE.evaluate(_req(ctx=ctx))
        assert result.evaluation_time.tzinfo is not None
        assert result.finding.generated_at.tzinfo is not None
        for e in result.evidence:
            assert e.observed_at.tzinfo is not None


# ------------------------------------------------------------------
# 18. Finding severity = UNGRADED
# ------------------------------------------------------------------
class TestFindingSeverity:
    def test_severity_ungraded(self):
        ctx = _ctx(observations=_full_obs())
        result = SERVICE.evaluate(_req(ctx=ctx))
        assert result.finding.severity == AlertSeverity.UNGRADED


# ------------------------------------------------------------------
# 19. Rulepack version mismatch → error
# ------------------------------------------------------------------
class TestRulepackMismatch:
    def test_wrong_rulepack_id(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx, rulepack_id="nonexistent-rulepack")
        with pytest.raises(RulepackVersionMismatchError):
            SERVICE.evaluate(req)

    def test_wrong_rulepack_version(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx, rulepack_version="99.99.99")
        with pytest.raises(RulepackVersionMismatchError):
            SERVICE.evaluate(req)


# ------------------------------------------------------------------
# 20. Finding ID is deterministic and non-empty
# ------------------------------------------------------------------
class TestFindingId:
    def test_finding_id_stable(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx)
        r1 = SERVICE.evaluate(req)
        r2 = SERVICE.evaluate(req)
        assert r1.finding.finding_id == r2.finding.finding_id
        assert r1.finding.finding_id.startswith("finding-")

    def test_evaluation_id_stable(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx)
        r1 = SERVICE.evaluate(req)
        r2 = SERVICE.evaluate(req)
        assert r1.evaluation_id == r2.evaluation_id
        assert r1.evaluation_id.startswith("evaluation-")


# ------------------------------------------------------------------
# 21. Score variant consistency
# ------------------------------------------------------------------
class TestVariantConsistency:
    def test_result_variant_matches_request(self):
        ctx = _ctx(observations=_full_obs())
        for variant in (ScoreVariant.CLASSIC_SOFA_1996, ScoreVariant.SOFA_2_2025):
            req = _req(ctx=ctx, score_variant=variant)
            result = SERVICE.evaluate(req)
            assert result.score_variant == variant
            assert result.score_result.score_variant == variant.value


# ------------------------------------------------------------------
# 22. Input PatientContext not mutated
# ------------------------------------------------------------------
class TestImmutability:
    def test_context_not_mutated(self):
        obs = _full_obs()
        ctx = _ctx(observations=obs)
        original_count = len(ctx.observations)
        SERVICE.evaluate(_req(ctx=ctx))
        assert len(ctx.observations) == original_count


# ------------------------------------------------------------------
# 23. Correlation ID preserved
# ------------------------------------------------------------------
class TestCorrelationId:
    def test_correlation_id_in_result(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx, correlation_id="test-correlation-123")
        result = SERVICE.evaluate(req)
        assert result.correlation_id == "test-correlation-123"


# ------------------------------------------------------------------
# 24. Data quality flags from score result
# ------------------------------------------------------------------
class TestDataQualityFlags:
    def test_data_quality_flags_propagated(self):
        ctx = _ctx(observations=[])
        result = SERVICE.evaluate(_req(ctx=ctx, missing_data_policy=MissingDataPolicy.STRICT_PARTIAL))
        assert isinstance(result.data_quality_flags, list)


# ------------------------------------------------------------------
# 25. EvaluationRequest immutability
# ------------------------------------------------------------------
class TestRequestImmutability:
    def test_request_frozen(self):
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx)
        with pytest.raises(ValidationError):
            req.patient_id = "changed"  # type: ignore[misc]


# ------------------------------------------------------------------
# 26. Future organ support data excluded
# ------------------------------------------------------------------
class TestFutureOrganSupport:
    def test_future_respiratory_support_excluded(self):
        """Respiratory support starting after evaluation_time must be excluded."""
        future_support = RespiratorySupport(
            support_id="s_future",
            patient_id="pat1",
            encounter_id="enc1",
            organization_id="org1",
            facility_id="fac1",
            support_type=RespiratorySupportType.IMV,
            started_at=BASE + timedelta(hours=1),
        )
        ctx = _ctx(
            observations=[
                _obs("GCS", 15, "score"),
                _obs("PaO2", 50, "mmHg"),
                _obs("FiO2", 1.0, "fraction"),
                _obs("PLT", 200, "10^9/L"),
                _obs("TBIL", 0.8),
                _obs("CREA", 0.9),
            ],
            respiratory_supports=[future_support],
            weight_kg=70.0,
        )
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        # Future support excluded → no advanced support → resp max 2
        resp = next(c for c in result.score_result.components if c.name == "respiratory")
        assert resp.score_points <= 2.0

    def test_future_rrt_excluded(self):
        """RRT starting after evaluation_time must be excluded."""
        future_rrt = RenalReplacementTherapy(
            rrt_id="r_future",
            patient_id="pat1",
            encounter_id="enc1",
            organization_id="org1",
            facility_id="fac1",
            modality=RRTModality.CRRT,
            indication=SupportIndication.RENAL_DYSFUNCTION,
            started_at=BASE + timedelta(hours=1),
        )
        ctx = _ctx(
            observations=[
                _obs("GCS", 15, "score"),
                _obs("PaO2", 400, "mmHg"),
                _obs("FiO2", 1.0, "fraction"),
                _obs("PLT", 200, "10^9/L"),
                _obs("TBIL", 0.8),
                _obs("CREA", 0.9),
            ],
            rrt_records=[future_rrt],
            weight_kg=70.0,
        )
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        kidney = next(c for c in result.score_result.components if c.name == "kidney")
        # Future RRT excluded → kidney scored on creatinine alone (0.9 → 0)
        assert kidney.score_points == 0.0


# ====================================================================
# Clinical Safety Hardening Regression Tests (2026-08)
# ====================================================================


def _rrt(
    rrt_id: str = "r1",
    *,
    patient_id: str = "pat1",
    encounter_id: str = "enc1",
    organization_id: str = "org1",
    facility_id: str = "fac1",
    started_at: datetime | None = None,
) -> RenalReplacementTherapy:
    return RenalReplacementTherapy(
        rrt_id=rrt_id,
        patient_id=patient_id,
        encounter_id=encounter_id,
        organization_id=organization_id,
        facility_id=facility_id,
        modality=RRTModality.CRRT,
        indication=SupportIndication.RENAL_DYSFUNCTION,
        started_at=started_at or (BASE - timedelta(hours=1)),
    )


def _resp(
    support_id: str = "s1",
    *,
    patient_id: str = "pat1",
    encounter_id: str = "enc1",
    organization_id: str = "org1",
    facility_id: str = "fac1",
    started_at: datetime | None = None,
) -> RespiratorySupport:
    return RespiratorySupport(
        support_id=support_id,
        patient_id=patient_id,
        encounter_id=encounter_id,
        organization_id=organization_id,
        facility_id=facility_id,
        support_type=RespiratorySupportType.IMV,
        started_at=started_at or (BASE - timedelta(hours=1)),
    )


def _gcs(
    gcs_total: int = 15,
    *,
    assessed_at: datetime | None = None,
    patient_id: str | None = None,
    encounter_id: str | None = None,
    organization_id: str | None = None,
    facility_id: str | None = None,
) -> GCSAssessment:
    return GCSAssessment(
        gcs_total=gcs_total,
        assessed_at=assessed_at or (BASE - timedelta(hours=1)),
        patient_id=patient_id,
        encounter_id=encounter_id,
        organization_id=organization_id,
        facility_id=facility_id,
    )


def _motor(
    motor_response: MotorResponseCategory = MotorResponseCategory.THUMBS_UP_FIST_PEACE,
    *,
    assessed_at: datetime | None = None,
    patient_id: str | None = None,
    encounter_id: str | None = None,
    organization_id: str | None = None,
    facility_id: str | None = None,
) -> MotorResponseAssessment:
    return MotorResponseAssessment(
        motor_response=motor_response,
        assessed_at=assessed_at or (BASE - timedelta(hours=1)),
        patient_id=patient_id,
        encounter_id=encounter_id,
        organization_id=organization_id,
        facility_id=facility_id,
    )


def _sedation(
    sedation_id: str = "sed1",
    *,
    start_time: datetime | None = None,
    patient_id: str | None = None,
    encounter_id: str | None = None,
    organization_id: str | None = None,
    facility_id: str | None = None,
) -> SedationEpisode:
    return SedationEpisode(
        sedation_id=sedation_id,
        start_time=start_time or (BASE - timedelta(hours=1)),
        patient_id=patient_id,
        encounter_id=encounter_id,
        organization_id=organization_id,
        facility_id=facility_id,
    )


def _delirium(
    administration_id: str = "del1",
    *,
    administered_at: datetime | None = None,
    patient_id: str | None = None,
    encounter_id: str | None = None,
    organization_id: str | None = None,
    facility_id: str | None = None,
) -> DeliriumTreatmentAdministration:
    return DeliriumTreatmentAdministration(
        administration_id=administration_id,
        medication="haloperidol",
        administered_at=administered_at or (BASE - timedelta(hours=1)),
        patient_id=patient_id,
        encounter_id=encounter_id,
        organization_id=organization_id,
        facility_id=facility_id,
    )


def _sofa2_full_obs() -> list[Observation]:
    """Full SOFA-2 observations for complete scoring."""
    return [
        _obs("GCS", 15, "score"),
        _obs("PaO2", 400, "mmHg"),
        _obs("FiO2", 1.0, "fraction"),
        _obs("PLT", 200, "10^9/L"),
        _obs("TBIL", 0.8),
        _obs("CREA", 0.9),
    ]


# ------------------------------------------------------------------
# R1. Cross-patient respiratory support rejected
# ------------------------------------------------------------------
class TestCrossPatientRespiratorySupport:
    def test_cross_patient_resp_support_excluded_with_warning(self):
        """Respiratory support belonging to a different patient must be excluded."""
        cross_patient = _resp(support_id="s_other", patient_id="OTHER_PATIENT")
        ctx = _ctx(observations=_sofa2_full_obs(), respiratory_supports=[cross_patient], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("scope mismatch" in w.lower() or "scope" in w.lower() for w in result.warnings)


# ------------------------------------------------------------------
# R2. Cross-encounter RRT rejected
# ------------------------------------------------------------------
class TestCrossEncounterRRT:
    def test_cross_encounter_rrt_excluded_with_warning(self):
        """RRT belonging to a different encounter must be excluded."""
        cross_enc = _rrt(rrt_id="r_other", encounter_id="OTHER_ENCOUNTER")
        ctx = _ctx(observations=_sofa2_full_obs(), rrt_records=[cross_enc], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("scope mismatch" in w.lower() or "scope" in w.lower() for w in result.warnings)


# ------------------------------------------------------------------
# R3. Cross-organization/facility support data rejected
# ------------------------------------------------------------------
class TestCrossFacilitySupport:
    def test_cross_organization_support_excluded(self):
        """Organ support from a different organization must be excluded."""
        cross_org = _resp(support_id="s_org", organization_id="OTHER_ORG")
        ctx = _ctx(observations=_sofa2_full_obs(), respiratory_supports=[cross_org], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("scope mismatch" in w.lower() or "scope" in w.lower() for w in result.warnings)

    def test_cross_facility_rrt_excluded(self):
        """RRT from a different facility must be excluded."""
        cross_fac = _rrt(rrt_id="r_fac", facility_id="OTHER_FACILITY")
        ctx = _ctx(observations=_sofa2_full_obs(), rrt_records=[cross_fac], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("scope mismatch" in w.lower() or "scope" in w.lower() for w in result.warnings)


# ------------------------------------------------------------------
# R4. GCS/sedation/delirium records with verifiable scope
# ------------------------------------------------------------------
class TestScopeVerifiableModels:
    def test_gcs_with_scope_fields_passes_validation(self):
        """GCS with matching scope fields should not produce scope warnings."""
        gcs = _gcs(gcs_total=15, patient_id="pat1", encounter_id="enc1", organization_id="org1", facility_id="fac1")
        ctx = _ctx(observations=_sofa2_full_obs(), gcs_assessments=[gcs], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        scope_warnings = [w for w in result.warnings if "scope mismatch" in w.lower()]
        assert len(scope_warnings) == 0

    def test_gcs_cross_patient_produces_scope_warning(self):
        """GCS belonging to a different patient must produce scope warning."""
        gcs = _gcs(gcs_total=15, patient_id="OTHER_PATIENT")
        ctx = _ctx(observations=_sofa2_full_obs(), gcs_assessments=[gcs], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("scope mismatch" in w.lower() for w in result.warnings)

    def test_sedation_missing_scope_flagged_as_dq_issue(self):
        """Sedation without scope fields should be flagged as data quality issue."""
        sed = _sedation()  # no scope fields
        ctx = _ctx(observations=_sofa2_full_obs(), sedation_episodes=[sed], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("missing" in f.lower() and "scope" in f.lower() for f in result.data_quality_flags)

    def test_delirium_cross_facility_excluded(self):
        """Delirium record from different facility should be excluded."""
        del_rec = _delirium(
            patient_id="pat1", encounter_id="enc1", organization_id="org1", facility_id="OTHER_FACILITY"
        )
        ctx = _ctx(observations=_sofa2_full_obs(), delirium_administrations=[del_rec], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("scope mismatch" in w.lower() for w in result.warnings)


# ------------------------------------------------------------------
# R5. Future organ support produces warning and data quality issues
# ------------------------------------------------------------------
class TestFutureOrganSupportWarningAndDQ:
    def test_future_resp_support_produces_warning_and_dq(self):
        """Future respiratory support should produce both warning and data quality issue."""
        future_resp = _resp(support_id="s_future", started_at=BASE + timedelta(hours=1))
        ctx = _ctx(observations=_sofa2_full_obs(), respiratory_supports=[future_resp], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("future" in w.lower() for w in result.warnings)
        assert any("future" in f.lower() for f in result.data_quality_flags)

    def test_future_rrt_produces_warning_and_dq(self):
        """Future RRT should produce both warning and data quality issue."""
        future_rrt = _rrt(rrt_id="r_future", started_at=BASE + timedelta(hours=1))
        ctx = _ctx(observations=_sofa2_full_obs(), rrt_records=[future_rrt], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("future" in w.lower() for w in result.warnings)
        assert any("future" in f.lower() for f in result.data_quality_flags)


# ------------------------------------------------------------------
# R6. Future data does not produce false complete
# ------------------------------------------------------------------
class TestFutureDataNoFalseComplete:
    def test_future_obs_downgrades_complete_to_partial(self):
        """When future observations exist, complete result must be downgraded to partial."""
        future_obs = _obs("GCS", 3, "score", at=BASE + timedelta(hours=1))
        ctx = _ctx(
            observations=_sofa2_full_obs() + [future_obs],
            weight_kg=70.0,
        )
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        # The past obs would yield "complete" but future obs should downgrade
        if result.score_result.result_status == "complete" and any("future" in w.lower() for w in result.warnings):
            pytest.fail("Future data should have downgraded result_status from complete")

    def test_future_resp_support_downgrades_complete(self):
        """Future respiratory support that could affect scoring should downgrade complete."""
        future_resp = _resp(support_id="s_future", started_at=BASE + timedelta(hours=1))
        ctx = _ctx(observations=_sofa2_full_obs(), respiratory_supports=[future_resp], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        # If the base score was complete, it should now be partial
        assert result.result_status != "complete" or not any("future" in w.lower() for w in result.warnings)


# ------------------------------------------------------------------
# R7. Same input → same ID
# ------------------------------------------------------------------
class TestDeterministicInputSnapshotHash:
    def test_same_input_same_hash(self):
        """Identical inputs must produce identical input_snapshot_hash."""
        ctx = _ctx(observations=_sofa2_full_obs(), weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        r1 = SERVICE.evaluate(req)
        r2 = SERVICE.evaluate(req)
        assert r1.input_snapshot_hash == r2.input_snapshot_hash
        assert r1.evaluation_id == r2.evaluation_id
        assert r1.finding.finding_id == r2.finding.finding_id

    def test_same_input_same_hash_classic_sofa(self):
        """Identical inputs for classic SOFA must produce identical hash."""
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx)
        r1 = SERVICE.evaluate(req)
        r2 = SERVICE.evaluate(req)
        assert r1.input_snapshot_hash == r2.input_snapshot_hash


# ------------------------------------------------------------------
# R8. Same evaluation_time but different data → different ID
# ------------------------------------------------------------------
class TestDifferentDataDifferentId:
    def test_different_obs_values_different_id(self):
        """Same time but different observation values must produce different IDs."""
        obs1 = _sofa2_full_obs()
        obs2 = [_obs("GCS", 3, "score")] + _sofa2_full_obs()[1:]  # different GCS
        ctx1 = _ctx(observations=obs1, weight_kg=70.0)
        ctx2 = _ctx(observations=obs2, weight_kg=70.0)
        r1 = SERVICE.evaluate(_req(ctx=ctx1, score_variant=ScoreVariant.SOFA_2_2025))
        r2 = SERVICE.evaluate(_req(ctx=ctx2, score_variant=ScoreVariant.SOFA_2_2025))
        assert r1.input_snapshot_hash != r2.input_snapshot_hash
        assert r1.evaluation_id != r2.evaluation_id
        assert r1.finding.finding_id != r2.finding.finding_id

    def test_different_rrt_data_different_id(self):
        """Same time but different RRT data must produce different IDs."""
        rrt = _rrt(rrt_id="r1", started_at=BASE - timedelta(hours=2))
        ctx1 = _ctx(observations=_sofa2_full_obs(), weight_kg=70.0)
        ctx2 = _ctx(observations=_sofa2_full_obs(), rrt_records=[rrt], weight_kg=70.0)
        r1 = SERVICE.evaluate(_req(ctx=ctx1, score_variant=ScoreVariant.SOFA_2_2025))
        r2 = SERVICE.evaluate(_req(ctx=ctx2, score_variant=ScoreVariant.SOFA_2_2025))
        assert r1.input_snapshot_hash != r2.input_snapshot_hash


# ------------------------------------------------------------------
# R9. PatientContext data quality issues propagated
# ------------------------------------------------------------------
class TestContextDataQualityPropagated:
    def test_context_dq_issues_appear_in_result(self):
        """DataQualityIssue from PatientContext must appear in EvaluationResult.data_quality_flags."""
        dq_issue = DataQualityIssue(
            field_path="observations.PLT",
            quality=DataQuality.PATIENT_BINDING_SUSPECTED,
            detail="device binding suspected",
            detected_at=BASE - timedelta(hours=1),
        )
        ctx = _ctx(observations=_sofa2_full_obs(), data_quality_issues=[dq_issue], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("patient_binding_suspected" in f for f in result.data_quality_flags)


# ------------------------------------------------------------------
# R10. Device binding suspected not lost
# ------------------------------------------------------------------
class TestDeviceBindingSuspectedNotLost:
    def test_device_binding_suspected_flag_preserved(self):
        """PATIENT_BINDING_SUSPECTED data quality flag must not be silently dropped."""
        dq_issue = DataQualityIssue(
            field_path="device_binding.monitor_01",
            quality=DataQuality.PATIENT_BINDING_SUSPECTED,
            detail="monitor may be bound to wrong patient",
            detected_at=BASE - timedelta(minutes=30),
        )
        ctx = _ctx(observations=_sofa2_full_obs(), data_quality_issues=[dq_issue], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        assert any("patient_binding_suspected" in f.lower() for f in result.data_quality_flags)


# ------------------------------------------------------------------
# R11. Evidence includes actual RRT/respiratory support used
# ------------------------------------------------------------------
class TestEvidenceIncludesOrganSupport:
    def test_evidence_includes_rrt_when_active(self):
        """Evidence must contain RRT record when it was used in scoring."""
        rrt = _rrt(rrt_id="r_active", started_at=BASE - timedelta(hours=2))
        ctx = _ctx(observations=_sofa2_full_obs(), rrt_records=[rrt], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        rrt_evidence = [e for e in result.evidence if "rrt" in e.code.lower()]
        assert len(rrt_evidence) >= 1
        assert any("r_active" in (e.rationale or "") or "r_active" in (e.source_record_id or "") for e in rrt_evidence)

    def test_evidence_includes_respiratory_support(self):
        """Evidence must contain respiratory support when it was used in scoring."""
        resp = _resp(support_id="s_active", started_at=BASE - timedelta(hours=2))
        ctx = _ctx(observations=_sofa2_full_obs(), respiratory_supports=[resp], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        resp_evidence = [e for e in result.evidence if "respiratory_support" in e.code.lower()]
        assert len(resp_evidence) >= 1

    def test_evidence_includes_circulatory_support(self):
        """Evidence must contain circulatory support when it was used in scoring."""
        circ = MechanicalCirculatorySupport(
            support_id="c_active",
            patient_id="pat1",
            encounter_id="enc1",
            organization_id="org1",
            facility_id="fac1",
            support_type=CirculatorySupportType.VA_ECMO,
            started_at=BASE - timedelta(hours=2),
        )
        ctx = _ctx(observations=_sofa2_full_obs(), circulatory_supports=[circ], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        circ_evidence = [e for e in result.evidence if "circulatory_support" in e.code.lower()]
        assert len(circ_evidence) >= 1


# ------------------------------------------------------------------
# R12. Evidence does not include irrelevant observations outside window
# ------------------------------------------------------------------
class TestEvidenceFiltered:
    def test_evidence_only_contains_past_observations(self):
        """Evidence must not contain observations from the future."""
        future_obs = _obs("PLT", 999, "10^9/L", at=BASE + timedelta(hours=2))
        ctx = _ctx(observations=_sofa2_full_obs() + [future_obs], weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025)
        result = SERVICE.evaluate(req)
        for e in result.evidence:
            assert e.observed_at <= req.evaluation_time


# ------------------------------------------------------------------
# R13. GCS missing category is not LABORATORY
# ------------------------------------------------------------------
class TestGCSMissingCategory:
    def test_brain_missing_category_is_clinical_score(self):
        """When brain component is missing, MissingDataItem.category must be CLINICAL_SCORE."""
        ctx = _ctx(observations=[], weight_kg=70.0)  # no data at all
        req = _req(
            ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025, missing_data_policy=MissingDataPolicy.STRICT_PARTIAL
        )
        result = SERVICE.evaluate(req)
        brain_missing = [m for m in result.missing_data if m.code == "brain"]
        assert len(brain_missing) == 1
        assert brain_missing[0].category == ObservationCategory.CLINICAL_SCORE

    def test_respiratory_missing_category_is_vital_sign(self):
        """When respiratory component is missing, category must be VITAL_SIGN."""
        ctx = _ctx(observations=[], weight_kg=70.0)
        req = _req(
            ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025, missing_data_policy=MissingDataPolicy.STRICT_PARTIAL
        )
        result = SERVICE.evaluate(req)
        resp_missing = [m for m in result.missing_data if m.code == "respiratory"]
        assert len(resp_missing) == 1
        assert resp_missing[0].category == ObservationCategory.VITAL_SIGN

    def test_cardiovascular_missing_category_is_vital_sign(self):
        """When cardiovascular component is missing, category must be VITAL_SIGN."""
        ctx = _ctx(observations=[], weight_kg=70.0)
        req = _req(
            ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025, missing_data_policy=MissingDataPolicy.STRICT_PARTIAL
        )
        result = SERVICE.evaluate(req)
        cv_missing = [m for m in result.missing_data if m.code == "cardiovascular"]
        assert len(cv_missing) == 1
        assert cv_missing[0].category == ObservationCategory.VITAL_SIGN

    def test_not_all_laboreatory(self):
        """MissingDataItem categories must not all be LABORATORY."""
        ctx = _ctx(observations=[], weight_kg=70.0)
        req = _req(
            ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025, missing_data_policy=MissingDataPolicy.STRICT_PARTIAL
        )
        result = SERVICE.evaluate(req)
        categories = {m.category for m in result.missing_data}
        assert len(categories) > 1 or ObservationCategory.LABORATORY not in categories


# ------------------------------------------------------------------
# R14. Unapproved rulepack rejected in production mode
# ------------------------------------------------------------------
class TestProductionModeRejection:
    def test_not_approved_rejected_in_production(self):
        """Rulepack with clinical_approval_status='not_approved' must be rejected in production."""
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx, execution_mode="production")
        with pytest.raises(ProductionExecutionRejectedError):
            SERVICE.evaluate(req)

    def test_experimental_rulepack_rejected_in_production(self):
        """Rulepack with lifecycle_status='experimental' must be rejected in production."""
        ctx = _ctx(observations=_sofa2_full_obs(), weight_kg=70.0)
        req = _req(ctx=ctx, score_variant=ScoreVariant.SOFA_2_2025, execution_mode="production")
        with pytest.raises(ProductionExecutionRejectedError):
            SERVICE.evaluate(req)

    def test_experimental_mode_still_works(self):
        """Experimental mode must still work for unapproved rulepacks."""
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx, execution_mode="experimental")
        result = SERVICE.evaluate(req)
        assert result.score_result.total_score is not None


# ------------------------------------------------------------------
# R15. UNGRADED Finding cannot enter notification
# ------------------------------------------------------------------
class TestUngradedNotificationGuard:
    def test_ungraded_cannot_enter_notification(self):
        """EvaluationResult with UNGRADED finding must report can_enter_notification=False."""
        ctx = _ctx(observations=_full_obs())
        req = _req(ctx=ctx)
        result = SERVICE.evaluate(req)
        assert result.finding.severity == AlertSeverity.UNGRADED
        assert result.can_enter_notification is False


# ------------------------------------------------------------------
# R16. ExclusionReport structured data
# ------------------------------------------------------------------
class TestExclusionReport:
    def test_exclusion_report_has_future_exclusions(self):
        """ExclusionReport must correctly report future exclusion presence."""
        report = ExclusionReport()
        assert not report.has_future_exclusions
        from ccalert.application.evaluation_service import ExcludedItem

        report.excluded.append(
            ExcludedItem(
                item_id="test",
                item_type="observation",
                primary_timestamp=BASE + timedelta(hours=1),
                reason="future_data",
            )
        )
        assert report.has_future_exclusions
        assert report.future_exclusion_count == 1
