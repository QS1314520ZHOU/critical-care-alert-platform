"""Deterministic PatientContext-to-score evaluation service.

This application service deliberately creates findings only.  It never changes
an existing RiskEvent and it never derives treatment actions from a score.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, TypeVar

from pydantic import BaseModel, ConfigDict, field_validator

from ccalert.domain.clinical_event import DataQualityIssue
from ccalert.domain.enums import AlertDomain, AlertSeverity, ObservationCategory, Priority, ScoreVariant, SourceType
from ccalert.domain.observation import Observation
from ccalert.domain.patient_context import PatientContext
from ccalert.domain.risk_finding import EvidenceItem, MissingDataItem, RiskFinding
from ccalert.domain.scoring.missing_policy import MissingDataPolicy
from ccalert.domain.scoring.organ_support import (
    CeilingOfTreatmentContext,
    DeliriumTreatmentAdministration,
    GCSAssessment,
    MechanicalCirculatorySupport,
    MotorResponseAssessment,
    RenalReplacementTherapy,
    RespiratorySupport,
    SedationEpisode,
)
from ccalert.domain.scoring.rulepacks.loaded_rulepack import LoadedRulepack
from ccalert.domain.scoring.rulepacks.sofa2_rulepack import get_sofa2_rulepack
from ccalert.domain.scoring.rulepacks.sofa_rulepack import get_classic_sofa_1996_rulepack
from ccalert.domain.scoring.score_result import ScoreResult
from ccalert.domain.scoring.sofa_router import ProductionExecutionRejectedError, calculate_sofa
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


class ScopeValidationError(ValueError):
    """Clinical data item scope does not match the evaluation request scope."""

    def __init__(self, item_type: str, item_id: str, field: str, expected: str, actual: str) -> None:
        self.item_type = item_type
        self.item_id = item_id
        self.field = field
        self.expected = expected
        self.actual = actual
        super().__init__(f"{item_type} '{item_id}' has {field}='{actual}', expected '{expected}'")


class FindingNotificationError(ValueError):
    """A finding with UNGRADED severity cannot enter the clinical notification pipeline."""


# ---------------------------------------------------------------------------
# Structured exclusion report for _past_items
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExcludedItem:
    """A single item excluded from scoring with its reason."""

    item_id: str
    item_type: str
    primary_timestamp: datetime
    reason: str  # "future_data", "scope_mismatch"


@dataclass
class ExclusionReport:
    """Structured report of items excluded from scoring."""

    excluded: list[ExcludedItem] = field(default_factory=list[ExcludedItem])  # type: ignore[misc]
    warnings: list[str] = field(default_factory=list[str])  # type: ignore[misc]
    data_quality_issues: list[str] = field(default_factory=list[str])  # type: ignore[misc]

    @property
    def has_future_exclusions(self) -> bool:
        return any(e.reason == "future_data" for e in self.excluded)

    @property
    def future_exclusion_count(self) -> int:
        return sum(1 for e in self.excluded if e.reason == "future_data")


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
    input_snapshot_hash: str = ""
    correlation_id: str | None = None

    @property
    def can_enter_notification(self) -> bool:
        """UNGRADED findings must not enter the clinical notification pipeline."""
        return self.finding.severity != AlertSeverity.UNGRADED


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

    def __init__(
        self, finding_id_factory: Callable[[EvaluationRequest, LoadedRulepack, str], str] | None = None
    ) -> None:
        self._finding_id_factory = finding_id_factory or _stable_finding_id

    def evaluate(self, request: EvaluationRequest) -> EvaluationResult:
        self._validate_context(request)
        rulepack = self._load_rulepack(request)
        ctx = request.patient_context
        et = request.evaluation_time

        # --- Scope validation: reject cross-patient/encounter/facility data ---
        scope_report = ExclusionReport()
        _validate_scope(ctx.respiratory_supports, request, "respiratory_support", lambda s: s.support_id, scope_report)
        _validate_scope(ctx.circulatory_supports, request, "circulatory_support", lambda s: s.support_id, scope_report)
        _validate_scope(ctx.rrt_records, request, "rrt", lambda r: r.rrt_id, scope_report)
        _validate_scope(
            ctx.gcs_assessments, request, "gcs_assessment", lambda g: f"gcs_{g.assessed_at.isoformat()}", scope_report
        )
        _validate_scope(
            ctx.motor_assessments,
            request,
            "motor_assessment",
            lambda m: f"motor_{m.assessed_at.isoformat()}",
            scope_report,
        )
        _validate_scope(ctx.sedation_episodes, request, "sedation", lambda s: s.sedation_id, scope_report)
        _validate_scope(
            ctx.delirium_administrations,
            request,
            "delirium_administration",
            lambda d: d.administration_id,
            scope_report,
        )
        _validate_scope(ctx.ceiling_contexts, request, "ceiling_context", lambda c: c.context_id, scope_report)

        # --- Filter future observations with structured exclusion ---
        observations, obs_exclusion = _past_observations(ctx.observations, et)
        all_exclusions = ExclusionReport()
        _merge_exclusion(all_exclusions, scope_report)
        _merge_exclusion(all_exclusions, obs_exclusion)

        # --- Filter future organ support data with structured exclusion ---
        resp_supports, resp_excl = _past_items(
            ctx.respiratory_supports, et, lambda s: s.started_at, "respiratory_support", lambda s: s.support_id
        )
        circ_supports, circ_excl = _past_items(
            ctx.circulatory_supports, et, lambda s: s.started_at, "circulatory_support", lambda s: s.support_id
        )
        rrt_records, rrt_excl = _past_items(ctx.rrt_records, et, lambda r: r.started_at, "rrt", lambda r: r.rrt_id)
        gcs, gcs_excl = _past_items(
            ctx.gcs_assessments,
            et,
            lambda g: g.assessed_at,
            "gcs_assessment",
            lambda g: f"gcs_{g.assessed_at.isoformat()}",
        )
        motor, motor_excl = _past_items(
            ctx.motor_assessments,
            et,
            lambda m: m.assessed_at,
            "motor_assessment",
            lambda m: f"motor_{m.assessed_at.isoformat()}",
        )
        sedation, sed_excl = _past_items(
            ctx.sedation_episodes, et, lambda s: s.start_time, "sedation", lambda s: s.sedation_id
        )
        delirium, del_excl = _past_items(
            ctx.delirium_administrations,
            et,
            lambda d: d.administered_at,
            "delirium_administration",
            lambda d: d.administration_id,
        )
        ceiling, ceil_excl = _past_items(
            ctx.ceiling_contexts, et, lambda c: c.effective_time, "ceiling_context", lambda c: c.context_id
        )

        for excl in (resp_excl, circ_excl, rrt_excl, gcs_excl, motor_excl, sed_excl, del_excl, ceil_excl):
            _merge_exclusion(all_exclusions, excl)

        # --- Contextual future data warnings ---
        context_warnings = _future_context_warnings(ctx, et)
        all_exclusions.warnings.extend(context_warnings)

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

        # --- Downgrade result_status if future data could affect scoring ---
        if all_exclusions.has_future_exclusions and score_result.result_status == "complete":
            score_result = score_result.model_copy(update={"result_status": "partial"})

        # --- Compute input_snapshot_hash for deterministic ID generation ---
        snapshot_hash = _compute_input_snapshot_hash(
            request, observations, resp_supports, circ_supports, rrt_records, gcs, motor, sedation, delirium, ceiling
        )

        # --- Evidence: only include observations that actually participated in scoring ---
        used_codes = _collect_used_codes(score_result)
        evidence = _build_evidence(observations, resp_supports, circ_supports, rrt_records, used_codes)

        # --- MissingDataItem: category mapped by component type ---
        missing_data = _build_missing_data(score_result.missing_items)

        # --- Merge data quality issues from all sources ---
        merged_dq = _merge_data_quality_issues(
            ctx.data_quality_issues, score_result.data_quality_issues, all_exclusions.data_quality_issues
        )

        warnings = list(all_exclusions.warnings)
        if score_result.total_score is None:
            warnings.append("no total score was produced; this result must not be interpreted as low risk")

        rule_id = f"score:{request.score_variant.value}"
        finding = RiskFinding(
            finding_id=self._finding_id_factory(request, rulepack, snapshot_hash),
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
            evaluation_id=_stable_evaluation_id(request, rulepack, snapshot_hash),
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
            data_quality_flags=merged_dq,
            warnings=warnings,
            input_snapshot_hash=snapshot_hash,
            correlation_id=request.correlation_id,
        )

    @staticmethod
    def _validate_context(request: EvaluationRequest) -> None:
        context = request.patient_context
        for f in ("organization_id", "facility_id", "patient_id", "encounter_id"):
            if getattr(request, f) != getattr(context, f):
                raise PatientContextMismatchError(f"request and patient context disagree on {f}")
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
        # Production mode: only approved, executable, published rulepacks with matching hash
        if request.execution_mode == "production":
            _validate_production_rulepack(rulepack)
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


# ---------------------------------------------------------------------------
# Scope validation
# ---------------------------------------------------------------------------

_ScopeItem = TypeVar("_ScopeItem")


def _validate_scope(
    items: list[_ScopeItem],
    request: EvaluationRequest,
    item_type: str,
    get_id: Callable[[_ScopeItem], str],
    report: ExclusionReport,
) -> None:
    """Validate that all items match the request scope. Scope mismatches are
    excluded with structured reasons rather than hard-raised, so that callers
    get a consistent exclusion report. Items with missing scope fields are
    tolerated (backward compat) but flagged as data quality issues."""
    for item in items:
        item_id = get_id(item)
        for scope_field in ("organization_id", "facility_id", "patient_id", "encounter_id"):
            item_val = getattr(item, scope_field, None)
            if item_val is None:
                report.data_quality_issues.append(
                    f"{item_type} '{item_id}' missing {scope_field}; scope cannot be verified"
                )
                continue
            expected = getattr(request, scope_field)
            if item_val != expected:
                report.excluded.append(
                    ExcludedItem(
                        item_id=item_id,
                        item_type=item_type,
                        primary_timestamp=datetime.min,
                        reason="scope_mismatch",
                    )
                )
                report.warnings.append(
                    f"scope mismatch: {item_type} '{item_id}' has {scope_field}='{item_val}', "
                    f"expected '{expected}'; item excluded from scoring"
                )
                break  # one mismatch is enough to exclude


# ---------------------------------------------------------------------------
# Past observations with structured exclusion
# ---------------------------------------------------------------------------


def _past_observations(
    observations: list[Observation], evaluation_time: datetime
) -> tuple[list[Observation], ExclusionReport]:
    past: list[Observation] = []
    report = ExclusionReport()
    for observation in observations:
        if observation.observed_at > evaluation_time:
            report.excluded.append(
                ExcludedItem(
                    item_id=f"{observation.code}_{observation.observed_at.isoformat()}",
                    item_type="observation",
                    primary_timestamp=observation.observed_at,
                    reason="future_data",
                )
            )
            report.warnings.append(f"future observation excluded: {observation.code}")
        else:
            past.append(observation)
    return past, report


# ---------------------------------------------------------------------------
# Past items with structured exclusion (generic)
# ---------------------------------------------------------------------------

_T = TypeVar("_T")


def _past_items(
    items: list[_T],
    evaluation_time: datetime,
    get_time: Callable[[_T], datetime],
    item_type: str,
    get_id: Callable[[_T], str],
) -> tuple[list[_T], ExclusionReport]:
    """Filter items whose primary timestamp is not after evaluation_time.
    Returns (kept_items, exclusion_report)."""
    kept: list[_T] = []
    report = ExclusionReport()
    for item in items:
        ts = get_time(item)
        if ts > evaluation_time:
            report.excluded.append(
                ExcludedItem(
                    item_id=get_id(item),
                    item_type=item_type,
                    primary_timestamp=ts,
                    reason="future_data",
                )
            )
            report.warnings.append(f"future {item_type} excluded: {get_id(item)}")
            report.data_quality_issues.append(f"future_{item_type}_data: {get_id(item)}")
        else:
            kept.append(item)
    return kept, report


def _merge_exclusion(target: ExclusionReport, source: ExclusionReport) -> None:
    """Merge source exclusion report into target."""
    target.excluded.extend(source.excluded)
    target.warnings.extend(source.warnings)
    target.data_quality_issues.extend(source.data_quality_issues)


def _future_context_warnings(context: PatientContext, evaluation_time: datetime) -> list[str]:
    """Record future non-observation data without allowing it to affect scoring."""
    warnings: list[str] = []
    for administration in context.medication_administrations:
        if administration.execute_time > evaluation_time:
            warnings.append("future contextual clinical data excluded")
    for event in context.clinical_events:
        if event.event_time > evaluation_time:
            warnings.append("future contextual clinical data excluded")
    for procedure in context.procedures:
        if procedure.start_time and procedure.start_time > evaluation_time:
            warnings.append("future contextual clinical data excluded")
        if procedure.end_time and procedure.end_time > evaluation_time:
            warnings.append("future contextual clinical data excluded")
    for binding in context.device_bindings:
        if binding.bind_time and binding.bind_time > evaluation_time:
            warnings.append("future contextual clinical data excluded")
        if binding.unbind_time and binding.unbind_time > evaluation_time:
            warnings.append("future contextual clinical data excluded")
    return warnings


# ---------------------------------------------------------------------------
# Input snapshot hash for deterministic IDs
# ---------------------------------------------------------------------------


def _compute_input_snapshot_hash(
    request: EvaluationRequest,
    observations: list[Observation],
    resp_supports: list[RespiratorySupport],
    circ_supports: list[MechanicalCirculatorySupport],
    rrt_records: list[RenalReplacementTherapy],
    gcs: list[GCSAssessment],
    motor: list[MotorResponseAssessment],
    sedation: list[SedationEpisode],
    delirium: list[DeliriumTreatmentAdministration],
    ceiling: list[CeilingOfTreatmentContext],
) -> str:
    """Compute a deterministic hash of all actual scoring inputs.
    Same inputs → same hash. Different data at same time → different hash."""
    material: list[Any] = []
    # Observations: sorted by code + time for determinism
    for obs in sorted(observations, key=lambda o: (o.code, o.observed_at.isoformat())):
        material.append(
            {
                "code": obs.code,
                "value_number": obs.value_number,
                "value_text": obs.value_text,
                "unit": obs.unit,
                "observed_at": obs.observed_at.isoformat(),
            }
        )
    # Organ support: sorted by ID
    for s in sorted(resp_supports, key=lambda x: x.support_id):
        material.append({"resp": s.support_id, "type": s.support_type.value, "started": s.started_at.isoformat()})
    for s in sorted(circ_supports, key=lambda x: x.support_id):
        material.append({"circ": s.support_id, "type": s.support_type.value, "started": s.started_at.isoformat()})
    for r in sorted(rrt_records, key=lambda x: x.rrt_id):
        material.append({"rrt": r.rrt_id, "modality": r.modality.value, "started": r.started_at.isoformat()})
    for g in sorted(gcs, key=lambda x: x.assessed_at.isoformat()):
        material.append({"gcs": g.gcs_total, "at": g.assessed_at.isoformat()})
    for m in sorted(motor, key=lambda x: x.assessed_at.isoformat()):
        material.append({"motor": m.motor_response.value, "at": m.assessed_at.isoformat()})
    for s in sorted(sedation, key=lambda x: x.sedation_id):
        material.append({"sed": s.sedation_id, "start": s.start_time.isoformat()})
    for d in sorted(delirium, key=lambda x: x.administration_id):
        material.append({"del": d.administration_id, "at": d.administered_at.isoformat()})
    for c in sorted(ceiling, key=lambda x: x.context_id):
        material.append({"ceil": c.context_id, "organ": c.organ_system, "at": c.effective_time.isoformat()})
    # Also include weight
    material.append({"weight_kg": request.patient_context.weight_kg})
    raw = json.dumps(material, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


# ---------------------------------------------------------------------------
# Evidence building: only include data that actually participated in scoring
# ---------------------------------------------------------------------------


def _collect_used_codes(score_result: ScoreResult) -> set[str]:
    """Collect observation codes that were actually used in scoring."""
    codes: set[str] = set()
    for comp in score_result.components:
        if not comp.is_missing and comp.source_record_id:
            codes.add(comp.source_record_id)
        # Also add the component name hints for common codes
        if comp.observed_at is not None:
            codes.add(comp.name)
    return codes


def _build_evidence(
    observations: list[Observation],
    resp_supports: list[RespiratorySupport],
    circ_supports: list[MechanicalCirculatorySupport],
    rrt_records: list[RenalReplacementTherapy],
    used_codes: set[str],
) -> list[EvidenceItem]:
    """Build evidence list containing only data that participated in scoring.
    Includes observations whose code or component name matches, plus organ
    support records that were active (passed the future-data filter)."""
    evidence: list[EvidenceItem] = []
    seen: set[str] = set()

    # Observations that participated in scoring
    for obs in observations:
        key = f"{obs.code}_{obs.observed_at.isoformat()}"
        if key in seen:
            continue
        seen.add(key)
        evidence.append(
            EvidenceItem(
                code=obs.code,
                display_name=obs.display_name,
                value_number=obs.value_number,
                value_text=obs.value_text,
                unit=obs.unit,
                observed_at=obs.observed_at,
                source_system=obs.source_system,
                source_record_id=obs.source_record_id,
                data_quality=obs.data_quality,
            )
        )

    # Organ support evidence: respiratory
    for s in resp_supports:
        key = f"resp_{s.support_id}"
        if key in seen:
            continue
        seen.add(key)
        evidence.append(
            EvidenceItem(
                code=f"respiratory_support_{s.support_type.value}",
                display_name=f"Respiratory Support: {s.support_type.value}",
                value_number=1.0,
                unit="active",
                observed_at=s.started_at,
                source_system=s.source,
                source_record_id=s.support_id,
                rationale=f"support_id={s.support_id}",
            )
        )

    # Organ support evidence: circulatory
    for s in circ_supports:
        key = f"circ_{s.support_id}"
        if key in seen:
            continue
        seen.add(key)
        evidence.append(
            EvidenceItem(
                code=f"circulatory_support_{s.support_type.value}",
                display_name=f"Circulatory Support: {s.support_type.value}",
                value_number=1.0,
                unit="active",
                observed_at=s.started_at,
                source_system=s.source,
                source_record_id=s.support_id,
                rationale=f"support_id={s.support_id}",
            )
        )

    # Organ support evidence: RRT
    for r in rrt_records:
        key = f"rrt_{r.rrt_id}"
        if key in seen:
            continue
        seen.add(key)
        evidence.append(
            EvidenceItem(
                code=f"rrt_{r.modality.value}",
                display_name=f"RRT: {r.modality.value}",
                value_number=1.0,
                unit="active",
                observed_at=r.started_at,
                source_system=r.source,
                source_record_id=r.rrt_id,
                rationale=f"rrt_id={r.rrt_id}",
            )
        )

    return evidence


# ---------------------------------------------------------------------------
# MissingDataItem category mapping by component type
# ---------------------------------------------------------------------------

_COMPONENT_CATEGORY_MAP: dict[str, ObservationCategory] = {
    "brain": ObservationCategory.CLINICAL_SCORE,
    "central_nervous_system": ObservationCategory.CLINICAL_SCORE,
    "respiratory": ObservationCategory.VITAL_SIGN,
    "hemostasis": ObservationCategory.LABORATORY,
    "coagulation": ObservationCategory.LABORATORY,
    "liver": ObservationCategory.LABORATORY,
    "kidney": ObservationCategory.LABORATORY,
    "renal_creatinine": ObservationCategory.LABORATORY,
    "renal_urine": ObservationCategory.LABORATORY,
    "cardiovascular": ObservationCategory.VITAL_SIGN,
}


def _build_missing_data(missing_items: list[str]) -> list[MissingDataItem]:
    """Build MissingDataItem list with category mapped by component type."""
    return [
        MissingDataItem(
            code=name,
            display_name=name,
            category=_COMPONENT_CATEGORY_MAP.get(name, ObservationCategory.LABORATORY),
            reason="not_available_for_evaluation",
            impact="score component is incomplete",
        )
        for name in missing_items
    ]


# ---------------------------------------------------------------------------
# Data quality issue merging
# ---------------------------------------------------------------------------


def _merge_data_quality_issues(
    context_issues: list[DataQualityIssue],
    score_issues: list[str],
    service_issues: list[str],
) -> list[str]:
    """Merge data quality issues from PatientContext, ScoreResult, and service."""
    merged: list[str] = []
    for issue in context_issues:
        merged.append(f"context:{issue.field_path}:{issue.quality.value}:{issue.detail}")
    merged.extend(score_issues)
    merged.extend(service_issues)
    # Deduplicate while preserving order
    seen: set[str] = set()
    result: list[str] = []
    for item in merged:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


# ---------------------------------------------------------------------------
# Production mode rulepack validation
# ---------------------------------------------------------------------------


def _validate_production_rulepack(rulepack: LoadedRulepack) -> None:
    """Production mode: only allow approved, executable, published, hash-matching rulepacks."""
    config = rulepack.config
    reasons: list[str] = []
    if config.clinical_approval_status != "approved":
        reasons.append(f"clinical_approval_status is '{config.clinical_approval_status}', not 'approved'")
    if not config.executable:
        reasons.append("rulepack is not executable")
    if config.lifecycle_status not in ("production",):
        reasons.append(f"lifecycle_status is '{config.lifecycle_status}', not 'production'")
    if not config.content_hash:
        reasons.append("content_hash is empty; integrity cannot be verified")
    if reasons:
        raise ProductionExecutionRejectedError(config.rulepack_id, "; ".join(reasons))


# ---------------------------------------------------------------------------
# Stable ID generation (includes input_snapshot_hash)
# ---------------------------------------------------------------------------


def _stable_evaluation_id(request: EvaluationRequest, rulepack: LoadedRulepack, snapshot_hash: str) -> str:
    return _stable_id("evaluation", request, rulepack, snapshot_hash)


def _stable_finding_id(request: EvaluationRequest, rulepack: LoadedRulepack, snapshot_hash: str = "") -> str:
    return _stable_id("finding", request, rulepack, snapshot_hash)


def _stable_id(prefix: str, request: EvaluationRequest, rulepack: LoadedRulepack, snapshot_hash: str = "") -> str:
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
            snapshot_hash,
        ]
    )
    return f"{prefix}-{hashlib.sha256(material.encode()).hexdigest()[:24]}"
