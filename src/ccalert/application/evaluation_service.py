"""Deterministic PatientContext-to-score evaluation service.

This application service deliberately creates findings only.  It never changes
an existing RiskEvent and it never derives treatment actions from a score.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import TypeVar

from pydantic import BaseModel, ConfigDict, field_validator

from ccalert.domain.enums import AlertDomain, AlertSeverity, ObservationCategory, Priority, ScoreVariant, SourceType
from ccalert.domain.observation import Observation
from ccalert.domain.patient_context import PatientContext
from ccalert.domain.risk_finding import EvidenceItem, MissingDataItem, RiskFinding
from ccalert.domain.scoring.missing_policy import MissingDataPolicy
from ccalert.domain.scoring.rulepacks.loaded_rulepack import LoadedRulepack
from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack
from ccalert.domain.scoring.rulepacks.sofa_rulepack import get_classic_sofa_1996_rulepack
from ccalert.domain.scoring.score_result import ScoreResult
from ccalert.domain.scoring.sofa_router import calculate_sofa
from ccalert.domain.scoring.window_spec import ScoreWindowSpec, WindowSpec


class UnsupportedScoreVariantError(ValueError):
    """The application registry has no deterministic evaluator for a variant."""


class RulepackVersionMismatchError(ValueError):
    """The explicit request rulepack identity differs from the registered pack."""


class InvalidEvaluationTimeError(ValueError):
    """The supplied clinical evaluation time is not usable."""


class PatientContextMismatchError(ValueError):
    """Request scope and PatientContext scope do not identify the same encounter."""


class EvaluationConfigurationError(ValueError):
    """The requested evaluation configuration is internally inconsistent."""


class EvaluationRequest(BaseModel):
    """Immutable, replayable input for one clinical score evaluation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    dept_code: str | None = None
    bed_code: str | None = None
    score_variant: ScoreVariant
    evaluation_time: datetime
    patient_context: PatientContext
    missing_data_policy: MissingDataPolicy
    rulepack_id: str | None = None
    rulepack_version: str | None = None
    correlation_id: str | None = None
    execution_mode: str = "experimental"

    @field_validator("organization_id", "facility_id", "patient_id", "encounter_id")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("identifier must not be empty")
        return value

    @field_validator("evaluation_time")
    @classmethod
    def _tz_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("evaluation_time must be timezone-aware")
        return value


class EvaluationResult(BaseModel):
    """Auditable output of a deterministic score evaluation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evaluation_id: str
    evaluation_time: datetime
    score_variant: ScoreVariant
    score_result: ScoreResult
    finding: RiskFinding
    result_status: str
    rule_id: str
    rule_version: str
    rulepack_hash: str
    missing_data_policy: MissingDataPolicy
    evidence: list[EvidenceItem]
    missing_data: list[MissingDataItem]
    data_quality_flags: list[str]
    warnings: list[str]
    correlation_id: str | None = None


RulepackLoader = Callable[[], LoadedRulepack]


def _classic_loader() -> LoadedRulepack:
    return LoadedRulepack(get_classic_sofa_1996_rulepack())


def _sofa2_loader() -> LoadedRulepack:
    return LoadedRulepack(get_sofa2_rulepack())


RULEPACK_REGISTRY: dict[ScoreVariant, RulepackLoader] = {
    ScoreVariant.CLASSIC_SOFA_1996: _classic_loader,
    ScoreVariant.SOFA_2_2025: _sofa2_loader,
}


class EvaluationService:
    """Connect PatientContext, registered rulepacks, scores, and findings."""

    def __init__(self, finding_id_factory: Callable[[EvaluationRequest, LoadedRulepack], str] | None = None) -> None:
        self._finding_id_factory = finding_id_factory or _stable_finding_id

    def evaluate(self, request: EvaluationRequest) -> EvaluationResult:
        self._validate_context(request)
        rulepack = self._load_rulepack(request)
        ctx = request.patient_context
        et = request.evaluation_time

        # Filter future observations
        observations, future_warnings = _past_observations(ctx.observations, et)
        future_warnings.extend(_future_context_warnings(ctx, et))

        # Filter future organ support data
        resp_supports = _past_items(ctx.respiratory_supports, et, lambda s: s.started_at)
        circ_supports = _past_items(ctx.circulatory_supports, et, lambda s: s.started_at)
        rrt_records = _past_items(ctx.rrt_records, et, lambda r: r.started_at)
        gcs = _past_items(ctx.gcs_assessments, et, lambda g: g.assessed_at)
        motor = _past_items(ctx.motor_assessments, et, lambda m: m.assessed_at)
        sedation = _past_items(ctx.sedation_episodes, et, lambda s: s.start_time)
        delirium = _past_items(ctx.delirium_administrations, et, lambda d: d.administered_at)
        ceiling = _past_items(ctx.ceiling_contexts, et, lambda c: c.effective_time)

        score_result = calculate_sofa(
            variant=request.score_variant,
            rulepack=rulepack,
            observations=observations,
            evaluation_time=et,
            window_spec=_window_spec(rulepack),
            respiratory_supports=resp_supports or None,
            circulatory_supports=circ_supports or None,
            rrt_records=rrt_records or None,
            medications=None,  # domain MedAdmin != scoring MedAdmin; passed separately if needed
            ceiling_contexts=ceiling or None,
            gcs_assessments=gcs or None,
            motor_assessments=motor or None,
            sedation_episodes=sedation or None,
            delirium_administrations=delirium or None,
            patient_weight_kg=ctx.weight_kg,
            missing_policy=request.missing_data_policy,
            execution_mode=request.execution_mode,
        )
        if score_result.score_variant != request.score_variant.value:
            raise EvaluationConfigurationError("calculator returned a different score variant")

        if future_warnings and score_result.result_status == "complete":
            score_result = score_result.model_copy(update={"result_status": "partial"})

        evidence = [_evidence_item(obs) for obs in observations]
        missing_data = [
            MissingDataItem(
                code=name,
                display_name=name,
                category=ObservationCategory.LABORATORY,
                reason="not_available_for_evaluation",
                impact="score component is incomplete",
            )
            for name in score_result.missing_items
        ]
        warnings = list(future_warnings)
        if score_result.total_score is None:
            warnings.append("no total score was produced; this result must not be interpreted as low risk")

        rule_id = f"score:{request.score_variant.value}"
        finding = RiskFinding(
            finding_id=self._finding_id_factory(request, rulepack),
            rule_id=rule_id,
            rule_version=rulepack.rulepack_version,
            scanner_name="deterministic-score-evaluator",
            scanner_version="1.0",
            event_type="clinical_score_evaluation",
            event_domain=AlertDomain.CLINICAL_RISK,
            severity=AlertSeverity.UNGRADED,
            priority=Priority.P3,
            score_value=score_result.total_score,
            score_name=score_result.score_name,
            risk_window_hours=0.0,
            evidence=evidence,
            missing_data=missing_data,
            source_type=SourceType.RULE,
            generated_at=et,
        )
        return EvaluationResult(
            evaluation_id=_stable_evaluation_id(request, rulepack),
            evaluation_time=et,
            score_variant=request.score_variant,
            score_result=score_result,
            finding=finding,
            result_status=score_result.result_status,
            rule_id=rule_id,
            rule_version=rulepack.rulepack_version,
            rulepack_hash=rulepack.content_hash,
            missing_data_policy=request.missing_data_policy,
            evidence=evidence,
            missing_data=missing_data,
            data_quality_flags=list(score_result.data_quality_issues),
            warnings=warnings,
            correlation_id=request.correlation_id,
        )

    @staticmethod
    def _validate_context(request: EvaluationRequest) -> None:
        context = request.patient_context
        for field in ("organization_id", "facility_id", "patient_id", "encounter_id"):
            if getattr(request, field) != getattr(context, field):
                raise PatientContextMismatchError(f"request and patient context disagree on {field}")
        if request.evaluation_time.tzinfo is None:
            raise InvalidEvaluationTimeError("evaluation_time must be timezone-aware")
        if request.execution_mode not in {"experimental", "production"}:
            raise EvaluationConfigurationError("execution_mode must be experimental or production")

    @staticmethod
    def _load_rulepack(request: EvaluationRequest) -> LoadedRulepack:
        loader = RULEPACK_REGISTRY.get(request.score_variant)
        if loader is None:
            raise UnsupportedScoreVariantError(f"no evaluator is registered for {request.score_variant.value}")
        rulepack = loader()
        if request.rulepack_id is not None and request.rulepack_id != rulepack.config.rulepack_id:
            raise RulepackVersionMismatchError("requested rulepack_id does not match registered rulepack")
        if request.rulepack_version is not None and request.rulepack_version != rulepack.rulepack_version:
            raise RulepackVersionMismatchError("requested rulepack_version does not match registered rulepack")
        if rulepack.config.score_variant != request.score_variant.value:
            raise RulepackVersionMismatchError("registered rulepack variant does not match request")
        return rulepack


def _window_spec(rulepack: LoadedRulepack) -> ScoreWindowSpec:
    return ScoreWindowSpec(
        spec_id=f"{rulepack.config.rulepack_id}-derived-window",
        score_name=rulepack.score_name,
        rulepack_version=rulepack.rulepack_version,
        components=[
            WindowSpec(
                component_name=component.name,
                lookback_window=timedelta(hours=component.lookback_hours),
                max_staleness=timedelta(hours=component.max_staleness_hours),
                aggregation=component.aggregation,
                required_unit=component.required_unit,
            )
            for component in rulepack.config.components
        ],
    )


def _past_observations(
    observations: list[Observation], evaluation_time: datetime
) -> tuple[list[Observation], list[str]]:
    past: list[Observation] = []
    warnings: list[str] = []
    for observation in observations:
        if observation.observed_at > evaluation_time:
            warnings.append(f"future observation excluded: {observation.code}")
        else:
            past.append(observation)
    return past, warnings


_T = TypeVar("_T")


def _past_items(items: list[_T], evaluation_time: datetime, get_time: Callable[[_T], datetime]) -> list[_T]:
    """Filter items whose primary timestamp is not after evaluation_time."""
    return [item for item in items if get_time(item) <= evaluation_time]


def _future_context_warnings(context: PatientContext, evaluation_time: datetime) -> list[str]:
    """Record future non-observation data without allowing it to affect scoring."""
    timestamps = [
        *(administration.execute_time for administration in context.medication_administrations),
        *(event.event_time for event in context.clinical_events),
        *(time for procedure in context.procedures for time in (procedure.start_time, procedure.end_time) if time),
        *(time for binding in context.device_bindings for time in (binding.bind_time, binding.unbind_time) if time),
    ]
    return ["future contextual clinical data excluded" for timestamp in timestamps if timestamp > evaluation_time]


def _evidence_item(observation: Observation) -> EvidenceItem:
    return EvidenceItem(
        code=observation.code,
        display_name=observation.display_name,
        value_number=observation.value_number,
        value_text=observation.value_text,
        unit=observation.unit,
        observed_at=observation.observed_at,
        source_system=observation.source_system,
        source_record_id=observation.source_record_id,
        data_quality=observation.data_quality,
    )


def _stable_evaluation_id(request: EvaluationRequest, rulepack: LoadedRulepack) -> str:
    return _stable_id("evaluation", request, rulepack)


def _stable_finding_id(request: EvaluationRequest, rulepack: LoadedRulepack) -> str:
    return _stable_id("finding", request, rulepack)


def _stable_id(prefix: str, request: EvaluationRequest, rulepack: LoadedRulepack) -> str:
    material = "|".join(
        [
            prefix,
            request.organization_id,
            request.facility_id,
            request.patient_id,
            request.encounter_id,
            request.score_variant.value,
            request.evaluation_time.isoformat(),
            rulepack.content_hash,
            request.missing_data_policy.value,
        ]
    )
    return f"{prefix}-{hashlib.sha256(material.encode()).hexdigest()[:24]}"
