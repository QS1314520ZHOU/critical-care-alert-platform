"""API router for the clinical risk workbench.

All endpoints are read-only or lifecycle-command based.
No direct mutation of RiskEvent fields from API input.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.lifecycle_service import InvalidTransitionError, OptimisticLockError
from ..demo.scenarios import SCENARIOS, load_scenario
from ..domain.alert_state_machine import AlertStateMachine
from ..domain.commands import uuid_hex
from ..domain.enums import RiskEventStatus
from ..domain.risk_event import RiskEvent
from .deps import AppState, CurrentActor, get_current_actor
from .dto import (
    AcknowledgeRequest,
    CancelDataErrorRequest,
    DismissFalsePositiveRequest,
    ErrorResponse,
    EscalateRequest,
    EventHistoryResponse,
    EventListResponse,
    EvidenceItemDTO,
    HealthResponse,
    HistoryEntryDTO,
    MissingDataItemDTO,
    PatientListResponse,
    PatientRiskSummaryDTO,
    RecordActionRequest,
    ReopenRequest,
    ReplayReportDTO,
    ReplayStepDTO,
    ResolveRequest,
    RiskEventDTO,
    ScheduleReviewRequest,
    StartAssessmentRequest,
)

router = APIRouter(prefix="/api/v1")

# Map target RiskEventStatus → lifecycle command name
_STATUS_TO_ACTION: dict[RiskEventStatus, str] = {
    RiskEventStatus.ACKNOWLEDGED: "acknowledge",
    RiskEventStatus.ASSESSING: "start_assessment",
    RiskEventStatus.ACTION_IN_PROGRESS: "record_action",
    RiskEventStatus.PENDING_REVIEW: "schedule_review",
    RiskEventStatus.RESOLVED: "resolve",
}

def _compute_allowed_actions(status: RiskEventStatus) -> list[str]:
    """Compute allowed lifecycle actions from the domain state machine.

    Reuses AlertStateMachine.allowed_transitions() — no separate state table.
    """
    allowed_targets = AlertStateMachine.allowed_transitions(status)
    actions: list[str] = []
    for target in allowed_targets:
        action = _STATUS_TO_ACTION.get(target)
        if action is not None:
            actions.append(action)
    return sorted(actions)

def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]

def _event_to_dto(event: RiskEvent) -> RiskEventDTO:
    """Convert a RiskEvent to a RiskEventDTO."""
    return RiskEventDTO(
        event_id=event.event_id,
        schema_version=event.schema_version,
        organization_id=event.organization_id,
        facility_id=event.facility_id,
        patient_id=event.patient_id,
        encounter_id=event.encounter_id,
        dept_code=event.dept_code,
        bed_code=event.bed_code,
        deduplication_key=event.deduplication_key,
        episode_key=event.episode_key,
        source_finding_id=event.source_finding_id,
        event_type=event.event_type,
        event_domain=event.event_domain.value,
        severity=event.severity.value,
        priority=event.priority.value,
        status=event.status.value,
        risk_score=event.risk_score,
        risk_window_hours=event.risk_window_hours,
        confidence=event.confidence,
        first_detected_at=event.first_detected_at.isoformat(),
        last_evaluated_at=event.last_evaluated_at.isoformat(),
        next_review_at=event.next_review_at.isoformat() if event.next_review_at else None,
        rule_id=event.rule_id,
        rule_version=event.rule_version,
        assigned_roles=list(event.assigned_roles),
        version=event.version,
        evidence=[
            EvidenceItemDTO(
                code=ev.code,
                display_name=ev.display_name,
                value_number=ev.value_number,
                value_text=ev.value_text,
                unit=ev.unit,
                observed_at=ev.observed_at.isoformat(),
                data_quality=ev.data_quality.value,
                rationale=ev.rationale,
            )
            for ev in event.evidence
        ],
        missing_data=[
            MissingDataItemDTO(
                code=md.code,
                display_name=md.display_name,
                category=md.category.value,
                reason=md.reason,
                impact=md.impact,
            )
            for md in event.missing_data
        ],
        allowed_actions=_compute_allowed_actions(event.status),
        created_at=event.created_at.isoformat(),
        updated_at=event.updated_at.isoformat(),
    )

def _error_response(
    status_code: int,
    error: str,
    detail: str = "",
    code: str = "",
    current_status: str = "",
    requested_action: str = "",
) -> JSONResponse:
    """Return a safe error response without stack traces."""
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(
            error=error,
            detail=detail,
            code=code,
            current_status=current_status,
            requested_action=requested_action,
        ).model_dump(),
    )

# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse()

# ---------------------------------------------------------------------------
# Demo: Timeline Replay
# ---------------------------------------------------------------------------

@router.post("/demo/timelines/{scenario}/replay", response_model=ReplayReportDTO)
async def replay_demo_timeline(scenario: str, request: Request) -> ReplayReportDTO | JSONResponse:
    """Execute a demo timeline replay for the given scenario."""
    state = _get_state(request)

    if scenario not in SCENARIOS:
        return _error_response(
            422,
            "unknown_scenario",
            f"Unknown scenario: {scenario}. Available: {list(SCENARIOS.keys())}",
        )

    try:
        timeline = load_scenario(scenario)
    except Exception:
        return _error_response(500, "scenario_load_error", "Failed to load demo scenario")

    from ..application.timeline_replay_models import ReplayCommand

    command = ReplayCommand(
        timeline=timeline,
        replay_id=uuid_hex(),
        score_variant="sofa_2_2025",
        execution_mode="experimental",
    )

    try:
        assert state.timeline_replay_service is not None
        report = await state.timeline_replay_service.replay(command)
    except Exception:
        return _error_response(500, "replay_error", "Timeline replay failed")

    steps = [
        ReplayStepDTO(
            evaluation_time=s.evaluation_time.isoformat(),
            score_total=s.score_total,
            event_action=s.event_action.value if s.event_action else None,
            event_reason=s.event_reason.value if s.event_reason else None,
            event_id=s.event_id,
            deduplication_key=s.deduplication_key,
            episode_key=s.episode_key,
            event_version=s.event_version,
            idempotent_replay=s.idempotent_replay,
            data_quality_flags=s.data_quality_flags,
            warnings=s.warnings,
            error_category=s.error_category,
        )
        for s in report.steps
    ]

    return ReplayReportDTO(
        replay_id=report.replay_id,
        timeline_id=report.timeline_id,
        organization_id=report.organization_id,
        facility_id=report.facility_id,
        patient_id=report.patient_id,
        encounter_id=report.encounter_id,
        started_at=report.started_at.isoformat(),
        completed_at=report.completed_at.isoformat(),
        result_status=report.result_status,
        total_steps=report.total_steps,
        created_event_count=len(report.created_event_ids),
        episode_keys=report.episode_keys,
        action_counts=report.action_counts,
        steps=steps,
        replay_hash=report.replay_hash,
    )

@router.get("/demo/scenarios")
async def list_demo_scenarios() -> dict[str, str]:
    """List available demo scenarios."""
    return SCENARIOS

# ---------------------------------------------------------------------------
# Risk Patients (risk summaries only — NOT patient records)
# ---------------------------------------------------------------------------

@router.get("/risk-patients", response_model=PatientListResponse)
async def list_risk_patients(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    facility_id: str | None = Query(None, description="Facility ID filter"),
    event_status: str | None = Query(None, description="Event status filter"),
    minimum_severity: str | None = Query(None, description="Minimum severity filter"),
    limit: int = Query(50, ge=1, le=100, description="Max results"),
    cursor: str | None = Query(None, description="Pagination cursor"),
) -> PatientListResponse | JSONResponse:
    """List patient risk summaries (from risk events, not patient records)."""
    state = _get_state(request)

    try:
        assert state.patient_query is not None
        summaries = await state.patient_query.list_patients(
            organization_id=actor.organization_id,
            facility_id=facility_id,
            event_status=event_status,
            minimum_severity=minimum_severity,
            limit=limit,
            cursor=cursor,
        )
    except Exception:
        return _error_response(500, "query_error", "Failed to query patients")

    dtos = [
        PatientRiskSummaryDTO(
            organization_id=s.organization_id,
            facility_id=s.facility_id,
            patient_id=s.patient_id,
            encounter_id=s.encounter_id,
            active_event_count=s.active_event_count,
            highest_severity=s.highest_severity,
            highest_priority=s.highest_priority,
            latest_event_at=s.latest_event_at.isoformat() if s.latest_event_at else None,
            data_quality_status=s.data_quality_status,
        )
        for s in summaries
    ]

    next_cursor = dtos[-1].patient_id if len(dtos) == limit and len(summaries) > limit else None

    return PatientListResponse(
        patients=dtos,
        next_cursor=next_cursor,
        total_count=len(summaries),
    )

# ---------------------------------------------------------------------------
# Patient Events
# ---------------------------------------------------------------------------

@router.get("/patients/{patient_id}/events", response_model=EventListResponse)
async def list_patient_events(
    patient_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    encounter_id: str = Query(..., description="Encounter ID (required)"),
) -> EventListResponse | JSONResponse:
    """List events for a specific patient encounter."""
    state = _get_state(request)

    try:
        assert state.event_query is not None
        events = await state.event_query.get_events_for_patient(
            organization_id=actor.organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
        )
    except Exception:
        return _error_response(500, "query_error", "Failed to query patient events")

    return EventListResponse(
        events=[_event_to_dto(e) for e in events],
        total_count=len(events),
    )

# ---------------------------------------------------------------------------
# Risk Events
# ---------------------------------------------------------------------------

@router.get("/risk-events", response_model=EventListResponse)
async def list_risk_events(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    facility_id: str | None = Query(None),
    patient_id: str | None = Query(None),
    encounter_id: str | None = Query(None),
    status: str | None = Query(None),
    severity: str | None = Query(None),
    priority: str | None = Query(None),
    rule_id: str | None = Query(None),
    episode_key: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    cursor: str | None = Query(None),
) -> EventListResponse | JSONResponse:
    """List risk events with filtering."""
    state = _get_state(request)

    try:
        assert state.event_query is not None
        result = await state.event_query.list_events(
            organization_id=actor.organization_id,
            facility_id=facility_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            status=status,
            severity=severity,
            priority=priority,
            rule_id=rule_id,
            episode_key=episode_key,
            limit=limit,
            cursor=cursor,
        )
    except Exception:
        return _error_response(500, "query_error", "Failed to query risk events")

    return EventListResponse(
        events=[_event_to_dto(e) for e in result.events],
        next_cursor=result.next_cursor,
        total_count=result.total_count,
    )

@router.get("/risk-events/{event_id}", response_model=RiskEventDTO)
async def get_risk_event(
    event_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Get a single risk event by ID."""
    state = _get_state(request)

    assert state.event_query is not None
    event = await state.event_query.get_event(event_id=event_id, organization_id=actor.organization_id)
    if event is None:
        return _error_response(404, "not_found", "Event not found")

    return _event_to_dto(event)

# ---------------------------------------------------------------------------
# Event History
# ---------------------------------------------------------------------------

@router.get("/risk-events/{event_id}/history", response_model=EventHistoryResponse)
async def get_event_history(
    event_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EventHistoryResponse | JSONResponse:
    """Get lifecycle history for a risk event."""
    state = _get_state(request)

    # Verify event exists and belongs to the org
    assert state.event_query is not None
    event = await state.event_query.get_event(event_id=event_id, organization_id=actor.organization_id)
    if event is None:
        return _error_response(404, "not_found", "Event not found")

    assert state.history_query is not None
    entries = await state.history_query.get_history(event_id)

    return EventHistoryResponse(
        event_id=event_id,
        entries=[
            HistoryEntryDTO(
                record_type=e.record_type,
                timestamp=e.timestamp.isoformat(),
                actor=e.actor,
                detail=e.detail,
            )
            for e in entries
        ],
    )

# ---------------------------------------------------------------------------
# Lifecycle Commands (via ClinicalWorkflowService)
# ---------------------------------------------------------------------------

async def _execute_workflow(
    state: AppState,
    action: str,
    event_id: str,
    *,
    actor: str,
    organization_id: str,
    expected_version: int,
    note: str = "",
    action_type: str = "",
    description: str = "",
    command_id: str | None = None,
    to_priority: str = "",
) -> RiskEventDTO | JSONResponse:
    """Execute a lifecycle action via ClinicalWorkflowService."""
    try:
        assert state.workflow_service is not None
        result = await state.workflow_service.execute_lifecycle_action(
            action=action,
            event_id=event_id,
            actor=actor,
            organization_id=actor.organization_id,
            expected_version=expected_version,
            note=note,
            action_type=action_type,
            description=description,
            command_id=command_id,
            to_priority=to_priority,
        )
    except OptimisticLockError:
        return _error_response(
            409,
            "version_conflict",
            "该事件已被其他用户更新，页面将重新加载最新状态。",
            code="optimistic_lock_conflict",
        )
    except InvalidTransitionError as e:
        return _error_response(
            409,
            "invalid_transition",
            f"当前状态不允许执行该操作: {e.current.value} → {e.target.value}",
            code="invalid_lifecycle_transition",
            current_status=e.current.value,
            requested_action=e.target.value,
        )
    except ValueError as e:
        return _error_response(422, "invalid_input", str(e))

    return _event_to_dto(result.event)

@router.post("/risk-events/{event_id}/acknowledge", response_model=RiskEventDTO)
async def acknowledge_event(
    event_id: str,
    body: AcknowledgeRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Acknowledge a risk event."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "acknowledge",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        note=body.note,
        command_id=body.correlation_id or None,
    )

@router.post("/risk-events/{event_id}/start-assessment", response_model=RiskEventDTO)
async def start_assessment(
    event_id: str,
    body: StartAssessmentRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Start assessment of a risk event."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "start_assessment",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        command_id=body.correlation_id or None,
    )

@router.post("/risk-events/{event_id}/actions", response_model=RiskEventDTO)
async def record_action(
    event_id: str,
    body: RecordActionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Record an intervention action on a risk event."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "record_action",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        action_type=body.action_type,
        description=body.description,
        command_id=body.correlation_id or None,
    )

@router.post("/risk-events/{event_id}/schedule-review", response_model=RiskEventDTO)
async def schedule_review(
    event_id: str,
    body: ScheduleReviewRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Schedule a review for a risk event."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "schedule_review",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        command_id=body.correlation_id or None,
    )

@router.post("/risk-events/{event_id}/resolve", response_model=RiskEventDTO)
async def resolve_event(
    event_id: str,
    body: ResolveRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Resolve a risk event."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "resolve",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        note=body.note,
        command_id=body.correlation_id or None,
    )

@router.post("/risk-events/{event_id}/dismiss", response_model=RiskEventDTO)
async def dismiss_false_positive(
    event_id: str,
    body: DismissFalsePositiveRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Dismiss a risk event as false positive."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "dismiss_false_positive",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        note=body.note,
        command_id=body.correlation_id or None,
    )

@router.post("/risk-events/{event_id}/cancel", response_model=RiskEventDTO)
async def cancel_data_error(
    event_id: str,
    body: CancelDataErrorRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Cancel a risk event due to data error."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "cancel_data_error",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        note=body.note,
        command_id=body.correlation_id or None,
    )

@router.post("/risk-events/{event_id}/reopen", response_model=RiskEventDTO)
async def reopen_event(
    event_id: str,
    body: ReopenRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Reopen a resolved risk event."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "reopen",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        note=body.reason,
        command_id=body.correlation_id or None,
    )

@router.post("/risk-events/{event_id}/escalate", response_model=RiskEventDTO)
async def escalate_event(
    event_id: str,
    body: EscalateRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RiskEventDTO | JSONResponse:
    """Escalate a risk event priority."""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    return await _execute_workflow(
        _get_state(request),
        "escalate",
        event_id,
        actor=actor.actor_id,
        organization_id=actor.organization_id,
        expected_version=body.expected_version,
        note=body.reason,
        to_priority=body.to_priority,
        command_id=body.correlation_id or None,
    )


