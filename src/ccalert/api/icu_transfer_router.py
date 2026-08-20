"""ICU 转入协同 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.icu_transfer import IcuTransferRequest, IcuTransferTimelineEntry
from .deps import CurrentActor, get_current_actor
from .icu_transfer_dto import (
    CreateIcuTransferRequest,
    IcuTransferListResponse,
    IcuTransferRequestDTO,
    IcuTransferStatsDTO,
    IcuTransferTimelineEntryDTO,
    IcuTransferTimelineResponse,
    IcuTransferTransitionRequest,
)

router = APIRouter(prefix="/api/v1/icu-transfers")

_STATUS_LABELS = {
    "requested": "已申请",
    "approved": "已批准",
    "preparing": "准备中",
    "transferring": "转运中",
    "arrived": "已到达",
    "admitted": "已入科",
    "rejected": "已拒绝",
    "cancelled": "已取消",
}


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _to_dto(req: IcuTransferRequest) -> IcuTransferRequestDTO:
    return IcuTransferRequestDTO(
        transfer_id=req.transfer_id,
        organization_id=req.organization_id,
        patient_id=req.patient_id,
        encounter_id=req.encounter_id,
        patient_name=req.patient_name,
        patient_age=req.patient_age,
        patient_gender=req.patient_gender,
        bed_code=req.bed_code,
        dept_code=req.dept_code,
        dept_name=req.dept_name,
        diagnosis=req.diagnosis,
        transfer_type=req.transfer_type.value,
        reason=req.reason,
        clinical_summary=req.clinical_summary,
        priority=req.priority,
        target_icu_code=req.target_icu_code,
        target_icu_name=req.target_icu_name,
        target_bed_code=req.target_bed_code,
        requester_id=req.requester_id,
        requester_name=req.requester_name,
        requester_dept=req.requester_dept,
        event_id=req.event_id,
        consultation_id=req.consultation_id,
        status=req.status.value,
        status_label=_STATUS_LABELS.get(req.status.value, req.status.value),
        version=req.version,
        approved_by=req.approved_by,
        approved_at=req.approved_at.isoformat() if req.approved_at else "",
        transfer_team=req.transfer_team,
        started_at=req.started_at.isoformat() if req.started_at else "",
        arrived_at=req.arrived_at.isoformat() if req.arrived_at else "",
        admitted_at=req.admitted_at.isoformat() if req.admitted_at else "",
        rejected_by=req.rejected_by,
        rejected_at=req.rejected_at.isoformat() if req.rejected_at else "",
        rejection_reason=req.rejection_reason,
        cancelled_by=req.cancelled_by,
        cancelled_at=req.cancelled_at.isoformat() if req.cancelled_at else "",
        cancellation_reason=req.cancellation_reason,
        requested_at=req.requested_at.isoformat() if req.requested_at else "",
        elapsed_minutes=req.elapsed_minutes,
    )


def _timeline_to_dto(entry: IcuTransferTimelineEntry) -> IcuTransferTimelineEntryDTO:
    return IcuTransferTimelineEntryDTO(
        entry_id=entry.entry_id,
        status=entry.status.value,
        actor_id=entry.actor_id,
        actor_name=entry.actor_name,
        timestamp=entry.timestamp.isoformat(),
        note=entry.note,
    )


@router.post("", response_model=IcuTransferRequestDTO)
async def create_icu_transfer(
    body: CreateIcuTransferRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuTransferRequestDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_transfer_service") and state.icu_transfer_service is not None
    req = await state.icu_transfer_service.create_request(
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
        transfer_type=body.transfer_type,
        reason=body.reason,
        clinical_summary=body.clinical_summary,
        priority=body.priority,
        target_icu_code=body.target_icu_code,
        target_icu_name=body.target_icu_name,
        target_bed_code=body.target_bed_code,
        requester_id=actor.actor_id,
        requester_name=body.requester_name,
        requester_dept=body.requester_dept,
        event_id=body.event_id,
        consultation_id=body.consultation_id,
    )
    return _to_dto(req)


@router.get("", response_model=IcuTransferListResponse)
async def list_active_icu_transfers(
    request: Request,
    dept_code: str | None = Query(None),
    target_icu_code: str | None = Query(None),
    transfer_type: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuTransferListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_transfer_service") and state.icu_transfer_service is not None
    transfers = await state.icu_transfer_service.list_active(
        actor.organization_id,
        dept_code=dept_code,
        target_icu_code=target_icu_code,
        transfer_type=transfer_type,
    )
    return IcuTransferListResponse(
        transfers=[_to_dto(t) for t in transfers],
        total_count=len(transfers),
    )


@router.get("/{transfer_id}", response_model=IcuTransferRequestDTO)
async def get_icu_transfer(
    transfer_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuTransferRequestDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_transfer_service") and state.icu_transfer_service is not None
    req = await state.icu_transfer_service.get_request(transfer_id, actor.organization_id)
    if req is None:
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": "ICU 转入请求不存在"})
    return _to_dto(req)


@router.post("/{transfer_id}/transition", response_model=IcuTransferRequestDTO)
async def transition_icu_transfer(
    transfer_id: str,
    body: IcuTransferTransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuTransferRequestDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_transfer_service") and state.icu_transfer_service is not None
    try:
        req = await state.icu_transfer_service.transition(
            transfer_id,
            organization_id=actor.organization_id,
            target_status=body.target_status,
            actor_id=actor.actor_id,
            note=body.note,
            expected_version=body.expected_version,
            rejection_reason=body.rejection_reason,
            cancellation_reason=body.cancellation_reason,
            transfer_team=body.transfer_team,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    except Exception as e:
        error_str = str(e)
        if "乐观锁" in error_str:
            return JSONResponse(status_code=409, content={"error": "version_conflict", "detail": error_str})
        if "非法状态转换" in error_str:
            return JSONResponse(status_code=409, content={"error": "invalid_transition", "detail": error_str})
        return JSONResponse(status_code=500, content={"error": "internal_error", "detail": error_str})
    return _to_dto(req)


@router.get("/{transfer_id}/timeline", response_model=IcuTransferTimelineResponse)
async def get_icu_transfer_timeline(
    transfer_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuTransferTimelineResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_transfer_service") and state.icu_transfer_service is not None
    entries = await state.icu_transfer_service.get_timeline(transfer_id)
    return IcuTransferTimelineResponse(
        transfer_id=transfer_id,
        entries=[_timeline_to_dto(e) for e in entries],
    )


@router.get("/stats/summary", response_model=IcuTransferStatsDTO)
async def get_icu_transfer_stats(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuTransferStatsDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_transfer_service") and state.icu_transfer_service is not None
    stats = await state.icu_transfer_service.get_stats(actor.organization_id)
    return IcuTransferStatsDTO(**stats)
