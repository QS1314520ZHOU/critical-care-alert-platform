"""Timeline replay service.

Orchestrates historical patient timeline replay through the evaluation
and event generation pipeline. Does NOT re-implement clinical scoring,
deduplication, or state machine logic.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from ..domain.enums import ScoreVariant
from ..domain.timeline.models import PatientTimeline
from ..domain.timeline.ordering import build_point_in_time_context, sort_timeline_items
from .evaluation_service import EvaluationRequest, EvaluationService, MissingDataPolicy
from .event_generation_models import EventGenerationCommand
from .event_generation_service import RiskEventService
from .lifecycle_service import Clock, RiskEventLifecycleService, SystemClock
from .timeline_replay_models import (
    ReplayCommand,
    ReplayFailurePolicy,
    ReplayStepResult,
    TimelineReplayReport,
)


class TimelineReplayService:
    """Orchestrates historical patient timeline replay.

    Responsibilities:
    - Validate timeline scope
    - Normalize sorting
    - Build point-in-time PatientContext
    - Call EvaluationService
    - Pass Finding to RiskEventService
    - Collect ReplayStepResults
    - Return TimelineReplayReport

    Does NOT re-implement:
    - Clinical scoring algorithms
    - Severity mapping
    - Deduplication keys
    - Episode keys
    - RiskEvent decision table
    - Receipt idempotency
    - Lifecycle state machine
    """

    def __init__(
        self,
        evaluation_service: EvaluationService,
        event_service: RiskEventService,
        lifecycle_service: RiskEventLifecycleService | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._evaluation_service = evaluation_service
        self._event_service = event_service
        self._lifecycle_service = lifecycle_service
        self._clock = clock or SystemClock()

    async def replay(self, command: ReplayCommand) -> TimelineReplayReport:
        """Execute a historical timeline replay."""
        timeline = command.timeline
        started_at = self._clock.now()

        # Validate scope consistency
        scope_errors = self._validate_scope(timeline)
        if scope_errors:
            return TimelineReplayReport(
                replay_id=command.replay_id,
                timeline_id=timeline.timeline_id,
                organization_id=timeline.organization_id,
                facility_id=timeline.facility_id,
                patient_id=timeline.patient_id,
                encounter_id=timeline.encounter_id,
                started_at=started_at,
                completed_at=self._clock.now(),
                result_status="scope_error",
                failures=scope_errors,
                replay_hash=_compute_replay_hash(command, []),
            )

        # Generate evaluation points
        eval_points = self._generate_evaluation_points(
            timeline, command.start_at, command.end_at, command.evaluation_interval_minutes
        )

        if not eval_points:
            return TimelineReplayReport(
                replay_id=command.replay_id,
                timeline_id=timeline.timeline_id,
                organization_id=timeline.organization_id,
                facility_id=timeline.facility_id,
                patient_id=timeline.patient_id,
                encounter_id=timeline.encounter_id,
                started_at=started_at,
                completed_at=self._clock.now(),
                result_status="empty",
                replay_hash=_compute_replay_hash(command, []),
            )

        # Execute replay
        steps: list[ReplayStepResult] = []
        failures: list[str] = []
        retryable_failures: list[str] = []

        for eval_time in eval_points:
            step = await self._replay_step(
                timeline=timeline,
                evaluation_time=eval_time,
                score_variant=command.score_variant,
                execution_mode=command.execution_mode,
                correlation_id=command.correlation_id,
            )
            steps.append(step)

            # Handle failures
            if step.error_category:
                if step.retryable:
                    retryable_failures.append(f"{eval_time.isoformat()}: {step.error_category}")
                    if command.failure_policy == ReplayFailurePolicy.FAIL_FAST:
                        break
                else:
                    failures.append(f"{eval_time.isoformat()}: {step.error_category}")
                    if command.failure_policy == ReplayFailurePolicy.FAIL_FAST:
                        break

        completed_at = self._clock.now()

        # Build summary
        action_counts: dict[str, int] = {}
        created_event_ids: list[str] = []
        episode_keys: list[str] = []
        exclusion_summary: dict[str, int] = {}
        dq_summary: dict[str, int] = {}

        for step in steps:
            if step.event_action:
                action_counts[step.event_action.value] = action_counts.get(step.event_action.value, 0) + 1
            if (
                step.event_id
                and step.event_action
                and step.event_action.value != "ignore"
                and step.event_id not in created_event_ids
            ):
                created_event_ids.append(step.event_id)
            if step.episode_key and step.episode_key not in episode_keys:
                episode_keys.append(step.episode_key)
            for reason in step.exclusion_reasons:
                exclusion_summary[reason] = exclusion_summary.get(reason, 0) + 1
            for flag in step.data_quality_flags:
                dq_summary[flag] = dq_summary.get(flag, 0) + 1

        result_status = "success"
        if failures:
            result_status = "failed"
        elif retryable_failures:
            result_status = "retryable"

        return TimelineReplayReport(
            replay_id=command.replay_id,
            timeline_id=timeline.timeline_id,
            organization_id=timeline.organization_id,
            facility_id=timeline.facility_id,
            patient_id=timeline.patient_id,
            encounter_id=timeline.encounter_id,
            started_at=started_at,
            completed_at=completed_at,
            result_status=result_status,
            steps=steps,
            created_event_ids=created_event_ids,
            episode_keys=episode_keys,
            action_counts=action_counts,
            exclusion_summary=exclusion_summary,
            data_quality_summary=dq_summary,
            failures=failures,
            retryable_failures=retryable_failures,
            replay_hash=_compute_replay_hash(command, steps),
        )

    async def _replay_step(
        self,
        timeline: PatientTimeline,
        evaluation_time: datetime,
        score_variant: str,
        execution_mode: str,
        correlation_id: str | None,
    ) -> ReplayStepResult:
        """Execute a single evaluation point."""
        # Build point-in-time context
        weight_kg = float(timeline.metadata.get("weight_kg", "0")) or None
        context, excluded_ids, _ordering_warnings = build_point_in_time_context(
            timeline, evaluation_time, weight_kg=weight_kg
        )

        # Track input items
        input_ids = [
            item.item_id
            for item in timeline.items
            if item.clinical_time <= evaluation_time and item.available_at <= evaluation_time
        ]

        # Create evaluation request
        try:
            sv = ScoreVariant(score_variant)
        except ValueError:
            return ReplayStepResult(
                evaluation_time=evaluation_time,
                input_item_ids=input_ids,
                excluded_item_ids=excluded_ids,
                error_category="invalid_score_variant",
                correlation_id=correlation_id,
            )

        request = EvaluationRequest(
            organization_id=timeline.organization_id,
            facility_id=timeline.facility_id,
            patient_id=timeline.patient_id,
            encounter_id=timeline.encounter_id,
            score_variant=sv,
            evaluation_time=evaluation_time,
            patient_context=context,
            missing_data_policy=MissingDataPolicy.STRICT_PARTIAL,
            execution_mode=execution_mode,
            correlation_id=correlation_id,
        )

        # Evaluate
        try:
            eval_result = self._evaluation_service.evaluate(request)
        except Exception as e:
            return ReplayStepResult(
                evaluation_time=evaluation_time,
                input_item_ids=input_ids,
                excluded_item_ids=excluded_ids,
                error_category=f"evaluation_error:{type(e).__name__}",
                warnings=[str(e)[:200]],
                correlation_id=correlation_id,
            )

        # Generate event
        command = EventGenerationCommand(
            finding=eval_result.finding,
            evaluation_result_status=eval_result.result_status,
            organization_id=timeline.organization_id,
            facility_id=timeline.facility_id,
            patient_id=timeline.patient_id,
            encounter_id=timeline.encounter_id,
            evaluation_time=evaluation_time,
            input_snapshot_hash=eval_result.input_snapshot_hash,
            rulepack_hash=eval_result.rulepack_hash,
            execution_mode=execution_mode,
            correlation_id=correlation_id,
        )

        try:
            event_result = await self._event_service.generate(command)
        except Exception as e:
            return ReplayStepResult(
                evaluation_time=evaluation_time,
                input_item_ids=input_ids,
                excluded_item_ids=excluded_ids,
                evaluation_id=eval_result.evaluation_id,
                finding_id=eval_result.finding.finding_id,
                result_status=eval_result.result_status,
                score_total=eval_result.score_result.total_score,
                input_snapshot_hash=eval_result.input_snapshot_hash,
                data_quality_flags=eval_result.data_quality_flags,
                error_category=f"event_generation_error:{type(e).__name__}",
                retryable="optimistic_lock" in type(e).__name__.lower(),
                warnings=[str(e)[:200]],
                correlation_id=correlation_id,
            )

        return ReplayStepResult(
            evaluation_time=evaluation_time,
            input_item_ids=input_ids,
            excluded_item_ids=excluded_ids,
            evaluation_id=eval_result.evaluation_id,
            finding_id=eval_result.finding.finding_id,
            result_status=eval_result.result_status,
            score_total=eval_result.score_result.total_score,
            event_action=event_result.action,
            event_reason=event_result.reason_code,
            event_id=event_result.event.event_id if event_result.event else "",
            deduplication_key=event_result.deduplication_key,
            episode_key=event_result.episode_key,
            event_version=event_result.current_event_version,
            idempotent_replay=event_result.idempotent_replay,
            data_quality_flags=eval_result.data_quality_flags,
            warnings=eval_result.warnings,
            retryable=event_result.retryable,
            input_snapshot_hash=eval_result.input_snapshot_hash,
            correlation_id=correlation_id,
        )

    def _validate_scope(self, timeline: PatientTimeline) -> list[str]:
        """Validate that all items match timeline scope."""
        errors: list[str] = []
        scope_fields = ("organization_id", "facility_id", "patient_id", "encounter_id")

        for item in timeline.items:
            # Check organ support items with scope fields
            support_items = [
                item.respiratory_support,
                item.circulatory_support,
                item.rrt,
                item.gcs,
                item.motor,
                item.sedation,
                item.delirium,
                item.ceiling,
            ]
            for obj in support_items:
                if obj is None:
                    continue
                for scope_field in scope_fields:
                    item_val = getattr(obj, scope_field, None)
                    if item_val is None:
                        continue  # Missing scope is tolerated
                    expected = getattr(timeline, scope_field)
                    if item_val != expected:
                        errors.append(
                            f"{item.item_type.value} '{item.item_id}' has "
                            f"{scope_field}='{item_val}', expected '{expected}'"
                        )
                        break
        return errors

    def _generate_evaluation_points(
        self,
        timeline: PatientTimeline,
        start_at: datetime | None,
        end_at: datetime | None,
        interval_minutes: int,
    ) -> list[datetime]:
        """Generate evaluation points for the timeline."""
        # Use explicit evaluation_points if provided
        if timeline.evaluation_points:
            points = sorted(timeline.evaluation_points)
            if start_at:
                points = [p for p in points if p >= start_at]
            if end_at:
                points = [p for p in points if p <= end_at]
            return points

        # Generate from item timestamps
        if not timeline.items:
            return []

        sorted_items = sort_timeline_items(timeline.items)
        first_time = sorted_items[0].clinical_time
        last_time = sorted_items[-1].clinical_time

        if start_at:
            first_time = max(first_time, start_at)
        if end_at:
            last_time = min(last_time, end_at)

        points: list[datetime] = []
        current = first_time
        while current <= last_time:
            points.append(current)
            current += timedelta(minutes=interval_minutes)

        return points


def _normalize_datetime(dt: datetime) -> str:
    """Normalize datetime to timezone-aware ISO 8601 UTC string."""
    if dt.tzinfo is None:
        return dt.isoformat() + "+00:00"
    return dt.isoformat()


def _normalize_step(step: ReplayStepResult) -> dict[str, object]:
    """Normalize a replay step for deterministic hashing.

    Excludes event_id (uuid-based, non-deterministic).
    Includes deduplication_key/episode_key (deterministic from scope+finding).
    """
    return {
        "evaluation_time": _normalize_datetime(step.evaluation_time),
        "input_item_ids": sorted(step.input_item_ids),
        "excluded_item_ids": sorted(step.excluded_item_ids),
        "evaluation_id": step.evaluation_id,
        "finding_id": step.finding_id,
        "result_status": step.result_status,
        "score_total": step.score_total,
        "event_action": step.event_action.value if step.event_action else None,
        "event_reason": step.event_reason.value if step.event_reason else None,
        "deduplication_key": step.deduplication_key,
        "episode_key": step.episode_key,
        "event_version": step.event_version,
        "exclusion_reasons": sorted(step.exclusion_reasons),
        "data_quality_flags": sorted(step.data_quality_flags),
        "retryable": step.retryable,
        "error_category": step.error_category,
        "input_snapshot_hash": step.input_snapshot_hash,
    }


def _compute_replay_hash(command: ReplayCommand, steps: list[ReplayStepResult]) -> str:
    """Compute deterministic hash of replay content and results.

    replay_hash is the content-addressable integrity hash of the replay.
    It does NOT vary with replay_id, correlation_id, or timestamps.

    Excludes:
    - replay_id (execution identity, not content)
    - correlation_id (routing, not content)
    - started_at / completed_at (runtime timestamps)
    - event_id (uuid-based, non-deterministic per run)

    Includes:
    - Scope: organization_id, facility_id, patient_id, encounter_id
    - Timeline: timeline_id
    - Policy: failure_policy, score_variant, evaluation_interval_minutes, execution_mode
    - Evaluation points (sorted)
    - Per-step normalized details (sorted by evaluation_time)
    - deduplication_key, episode_key (deterministic from scope + finding)
    """
    material = {
        "timeline_id": command.timeline.timeline_id,
        "organization_id": command.timeline.organization_id,
        "facility_id": command.timeline.facility_id,
        "patient_id": command.timeline.patient_id,
        "encounter_id": command.timeline.encounter_id,
        "failure_policy": command.failure_policy.value,
        "score_variant": command.score_variant,
        "evaluation_interval_minutes": command.evaluation_interval_minutes,
        "execution_mode": command.execution_mode,
        "evaluation_points": sorted([_normalize_datetime(p) for p in command.timeline.evaluation_points]),
        "steps": sorted(
            [_normalize_step(s) for s in steps],
            key=lambda s: str(s["evaluation_time"]),
        ),
    }
    raw = json.dumps(material, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
