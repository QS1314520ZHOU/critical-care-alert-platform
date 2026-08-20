"""抢救记录 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..domain.rescue_record import RescueRecord, RescueTeamMember, RescueTimelineEntry
from .deps import CurrentActor, get_current_actor
from .rescue_record_dto import (
    AddTeamMemberRequest,
    AddTimelineEntryRequest,
    EndRescueRequest,
    RescueListResponse,
    RescueRecordDTO,
    RescueTeamMemberDTO,
    RescueTeamResponse,
    RescueTimelineEntryDTO,
    RescueTimelineResponse,
    StartRescueRequest,
)

router = APIRouter(prefix="/api/v1/rescue-records")

_STATUS_LABELS = {
    "in_progress": "抢救中",
    "rosc": "自主循环恢复",
    "terminated": "终止抢救",
    "transferred": "已转运",
}


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _to_dto(r: RescueRecord) -> RescueRecordDTO:
    return RescueRecordDTO(
        rescue_id=r.rescue_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        patient_name=r.patient_name,
        patient_age=r.patient_age,
        patient_gender=r.patient_gender,
        bed_code=r.bed_code,
        dept_code=r.dept_code,
        dept_name=r.dept_name,
        diagnosis=r.diagnosis,
        rescue_type=r.rescue_type,
        trigger_reason=r.trigger_reason,
        status=r.status.value,
        status_label=_STATUS_LABELS.get(r.status.value, r.status.value),
        event_id=r.event_id,
        rrt_call_id=r.rrt_call_id,
        started_at=r.started_at.isoformat() if r.started_at else "",
        ended_at=r.ended_at.isoformat() if r.ended_at else "",
        duration_seconds=r.duration_seconds,
        cpr_start_at=r.cpr_start_at.isoformat() if r.cpr_start_at else "",
        cpr_duration_seconds=r.cpr_duration_seconds,
        defibrillation_count=r.defibrillation_count,
        intubation_at=r.intubation_at.isoformat() if r.intubation_at else "",
        team_leader_id=r.team_leader_id,
        team_leader_name=r.team_leader_name,
        outcome=r.outcome,
        outcome_notes=r.outcome_notes,
        version=r.version,
    )


def _timeline_to_dto(e: RescueTimelineEntry) -> RescueTimelineEntryDTO:
    return RescueTimelineEntryDTO(
        entry_id=e.entry_id,
        event_type=e.event_type.value,
        timestamp=e.timestamp.isoformat(),
        title=e.title,
        description=e.description,
        actor_id=e.actor_id,
        actor_name=e.actor_name,
        heart_rate=e.heart_rate,
        blood_pressure_systolic=e.blood_pressure_systolic,
        blood_pressure_diastolic=e.blood_pressure_diastolic,
        spo2=e.spo2,
        respiratory_rate=e.respiratory_rate,
        temperature=e.temperature,
        drug_name=e.drug_name,
        drug_dose=e.drug_dose,
        drug_route=e.drug_route,
        is_acls_action=e.is_acls_action,
    )


def _team_to_dto(m: RescueTeamMember) -> RescueTeamMemberDTO:
    return RescueTeamMemberDTO(
        member_id=m.member_id,
        actor_id=m.actor_id,
        actor_name=m.actor_name,
        role=m.role,
        joined_at=m.joined_at.isoformat() if m.joined_at else "",
    )


@router.post("", response_model=RescueRecordDTO)
async def start_rescue(
    body: StartRescueRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RescueRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "rescue_record_service") and state.rescue_record_service is not None
    record = await state.rescue_record_service.start_rescue(
        organization_id=actor.organization_id,
        facility_id=actor.facility_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        patient_name=body.patient_name,
        patient_age=body.patient_age,
        patient_gender=body.patient_gender,
        bed_code=body.bed_code,
        dept_code=body.dept_code,
        dept_name=body.dept_name,
        diagnosis=body.diagnosis,
        rescue_type=body.rescue_type,
        trigger_reason=body.trigger_reason,
        event_id=body.event_id,
        rrt_call_id=body.rrt_call_id,
        team_leader_id=actor.actor_id,
        team_leader_name=body.team_leader_name,
    )
    return _to_dto(record)


@router.get("/active", response_model=RescueListResponse)
async def list_active_rescues(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RescueListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "rescue_record_service") and state.rescue_record_service is not None
    records = await state.rescue_record_service.list_active(actor.organization_id)
    return RescueListResponse(records=[_to_dto(r) for r in records], total_count=len(records))


@router.get("/{rescue_id}", response_model=RescueRecordDTO)
async def get_rescue_record(
    rescue_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RescueRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "rescue_record_service") and state.rescue_record_service is not None
    record = await state.rescue_record_service.get_record(rescue_id, actor.organization_id)
    if record is None:
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": "抢救记录不存在"})
    return _to_dto(record)


@router.post("/{rescue_id}/timeline", response_model=RescueTimelineEntryDTO)
async def add_timeline_entry(
    rescue_id: str,
    body: AddTimelineEntryRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RescueTimelineEntryDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "rescue_record_service") and state.rescue_record_service is not None
    try:
        entry = await state.rescue_record_service.add_timeline_entry(
            rescue_id,
            organization_id=actor.organization_id,
            event_type=body.event_type,
            title=body.title,
            description=body.description,
            actor_id=actor.actor_id,
            actor_name=body.actor_name,
            heart_rate=body.heart_rate,
            blood_pressure_systolic=body.blood_pressure_systolic,
            blood_pressure_diastolic=body.blood_pressure_diastolic,
            spo2=body.spo2,
            respiratory_rate=body.respiratory_rate,
            temperature=body.temperature,
            drug_name=body.drug_name,
            drug_dose=body.drug_dose,
            drug_route=body.drug_route,
            is_acls_action=body.is_acls_action,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _timeline_to_dto(entry)


@router.get("/{rescue_id}/timeline", response_model=RescueTimelineResponse)
async def get_rescue_timeline(
    rescue_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RescueTimelineResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "rescue_record_service") and state.rescue_record_service is not None
    entries = await state.rescue_record_service.get_timeline(rescue_id)
    return RescueTimelineResponse(
        rescue_id=rescue_id,
        entries=[_timeline_to_dto(e) for e in entries],
    )


@router.post("/{rescue_id}/team", response_model=RescueTeamMemberDTO)
async def add_team_member(
    rescue_id: str,
    body: AddTeamMemberRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RescueTeamMemberDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "rescue_record_service") and state.rescue_record_service is not None
    try:
        member = await state.rescue_record_service.add_team_member(
            rescue_id,
            organization_id=actor.organization_id,
            actor_id=body.actor_id,
            actor_name=body.actor_name,
            role=body.role,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _team_to_dto(member)


@router.get("/{rescue_id}/team", response_model=RescueTeamResponse)
async def get_rescue_team(
    rescue_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RescueTeamResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "rescue_record_service") and state.rescue_record_service is not None
    members = await state.rescue_record_service.get_team(rescue_id)
    return RescueTeamResponse(
        rescue_id=rescue_id,
        members=[_team_to_dto(m) for m in members],
    )


@router.post("/{rescue_id}/end", response_model=RescueRecordDTO)
async def end_rescue(
    rescue_id: str,
    body: EndRescueRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RescueRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "rescue_record_service") and state.rescue_record_service is not None
    try:
        record = await state.rescue_record_service.end_rescue(
            rescue_id,
            organization_id=actor.organization_id,
            outcome=body.outcome,
            outcome_notes=body.outcome_notes,
            actor_id=actor.actor_id,
            actor_name="",
            expected_version=body.expected_version,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _to_dto(record)
