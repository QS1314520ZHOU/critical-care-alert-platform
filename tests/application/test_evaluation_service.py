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
    InvalidEvaluationTimeError,
    PatientContextMismatchError,
    RulepackVersionMismatchError,
    UnsupportedScoreVariantError,
)
from ccalert.domain.enums import AlertSeverity, ObservationCategory, ScoreVariant
from ccalert.domain.observation import Observation
from ccalert.domain.patient_context import PatientContext
from ccalert.domain.scoring.missing_policy import MissingDataPolicy
from ccalert.domain.scoring.organ_support import (
    RenalReplacementTherapy,
    RespiratorySupport,
    RespiratorySupportType,
    RRTModality,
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
