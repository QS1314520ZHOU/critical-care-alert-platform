"""危急会诊 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.consultation import ConsultationRequest, ConsultationTimelineEntry
from .consultation_dto import (
    ConsultationListResponse,
    ConsultationRequestDTO,
    ConsultationStatsDTO,
    ConsultationTimelineEntryDTO,
    ConsultationTimelineResponse,
    ConsultationTransitionRequest,
    CreateConsultationRequest,
)
from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1/consultations")

_STATUS_LABELS = {
    "pending": "待响应",
    "accepted": "已接受",
    "in_progress": "会诊中",
    "completed": "已完成",
    "rejected": "已拒绝",
    "cancelled": "已取消",
}


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _to_dto(req: ConsultationRequest) -> ConsultationRequestDTO:
    return ConsultationRequestDTO(
        consultation_id=req.consultation_id,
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
        consultation_type=req.consultation_type.value,
        severity=req.severity.value,
        reason=req.reason,
        clinical_summary=req.clinical_summary,
        key_findings=req.key_findings,
        requester_id=req.requester_id,
        requester_name=req.requester_name,
        requester_dept=req.requester_dept,
        target_dept=req.target_dept,
        target_dept_name=req.target_dept_name,
        target_doctor_id=req.target_doctor_id,
        target_doctor_name=req.target_doctor_name,
        event_id=req.event_id,
        status=req.status.value,
        status_label=_STATUS_LABELS.get(req.status.value, req.status.value),
        version=req.version,
        accepted_by=req.accepted_by,
        accepted_at=req.accepted_at.isoformat() if req.accepted_at else "",
        started_at=req.started_at.isoformat() if req.started_at else "",
        completed_at=req.completed_at.isoformat() if req.completed_at else "",
        rejected_by=req.rejected_by,
        rejected_at=req.rejected_at.isoformat() if req.rejected_at else "",
        rejection_reason=req.rejection_reason,
        cancelled_by=req.cancelled_by,
        cancelled_at=req.cancelled_at.isoformat() if req.cancelled_at else "",
        cancellation_reason=req.cancellation_reason,
        conclusion=req.conclusion,
        recommendations=req.recommendations,
        requested_at=req.requested_at.isoformat() if req.requested_at else "",
        elapsed_minutes=req.elapsed_minutes,
    )


def _timeline_to_dto(
    entry: ConsultationTimelineEntry,
) -> ConsultationTimelineEntryDTO:
    return ConsultationTimelineEntryDTO(
        entry_id=entry.entry_id,
        status=entry.status.value,
        actor_id=entry.actor_id,
        actor_name=entry.actor_name,
        timestamp=entry.timestamp.isoformat(),
        note=entry.note,
    )


# ---------------------------------------------------------------------------
# 创建会诊请求
# ---------------------------------------------------------------------------


@router.post("", response_model=ConsultationRequestDTO)
async def create_consultation(
    body: CreateConsultationRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ConsultationRequestDTO | JSONResponse:
    """创建危急会诊请求。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "consultation_service") and state.consultation_service is not None
    req = await state.consultation_service.create_request(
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
        consultation_type=body.consultation_type,
        severity=body.severity,
        reason=body.reason,
        clinical_summary=body.clinical_summary,
        key_findings=body.key_findings,
        requester_id=actor.actor_id,
        requester_name=body.requester_name,
        requester_dept=body.requester_dept,
        target_dept=body.target_dept,
        target_dept_name=body.target_dept_name,
        target_doctor_id=body.target_doctor_id,
        target_doctor_name=body.target_doctor_name,
        event_id=body.event_id,
    )
    return _to_dto(req)


# ---------------------------------------------------------------------------
# 查询活跃会诊
# ---------------------------------------------------------------------------


@router.get("", response_model=ConsultationListResponse)
async def list_active_consultations(
    request: Request,
    dept_code: str | None = Query(None),
    target_dept: str | None = Query(None),
    severity: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ConsultationListResponse | JSONResponse:
    """查询活跃的会诊请求列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "consultation_service") and state.consultation_service is not None
    consultations = await state.consultation_service.list_active(
        actor.organization_id,
        dept_code=dept_code,
        target_dept=target_dept,
        severity=severity,
    )
    return ConsultationListResponse(
        consultations=[_to_dto(c) for c in consultations],
        total_count=len(consultations),
    )


# ---------------------------------------------------------------------------
# 获取单个会诊
# ---------------------------------------------------------------------------


@router.get("/{consultation_id}", response_model=ConsultationRequestDTO)
async def get_consultation(
    consultation_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ConsultationRequestDTO | JSONResponse:
    """获取会诊请求详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "consultation_service") and state.consultation_service is not None
    req = await state.consultation_service.get_request(consultation_id, actor.organization_id)
    if req is None:
        return JSONResponse(
            status_code=404,
            content={"error": "not_found", "detail": "会诊请求不存在"},
        )
    return _to_dto(req)


# ---------------------------------------------------------------------------
# 会诊状态转换
# ---------------------------------------------------------------------------


@router.post(
    "/{consultation_id}/transition",
    response_model=ConsultationRequestDTO,
)
async def transition_consultation(
    consultation_id: str,
    body: ConsultationTransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ConsultationRequestDTO | JSONResponse:
    """执行会诊状态转换。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "consultation_service") and state.consultation_service is not None
    try:
        req = await state.consultation_service.transition(
            consultation_id,
            organization_id=actor.organization_id,
            target_status=body.target_status,
            actor_id=actor.actor_id,
            note=body.note,
            expected_version=body.expected_version,
            conclusion=body.conclusion,
            recommendations=body.recommendations,
            rejection_reason=body.rejection_reason,
            cancellation_reason=body.cancellation_reason,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    except Exception as e:
        error_str = str(e)
        if "乐观锁" in error_str:
            return JSONResponse(
                status_code=409,
                content={"error": "version_conflict", "detail": error_str},
            )
        if "非法状态转换" in error_str:
            return JSONResponse(
                status_code=409,
                content={"error": "invalid_transition", "detail": error_str},
            )
        return JSONResponse(
            status_code=500,
            content={"error": "internal_error", "detail": error_str},
        )
    return _to_dto(req)


# ---------------------------------------------------------------------------
# 会诊时间轴
# ---------------------------------------------------------------------------


@router.get(
    "/{consultation_id}/timeline",
    response_model=ConsultationTimelineResponse,
)
async def get_consultation_timeline(
    consultation_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ConsultationTimelineResponse | JSONResponse:
    """获取会诊时间轴。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "consultation_service") and state.consultation_service is not None
    entries = await state.consultation_service.get_timeline(consultation_id)
    return ConsultationTimelineResponse(
        consultation_id=consultation_id,
        entries=[_timeline_to_dto(e) for e in entries],
    )


# ---------------------------------------------------------------------------
# 会诊统计
# ---------------------------------------------------------------------------


@router.get("/stats/summary", response_model=ConsultationStatsDTO)
async def get_consultation_stats(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ConsultationStatsDTO | JSONResponse:
    """获取会诊统计数据。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "consultation_service") and state.consultation_service is not None
    stats = await state.consultation_service.get_stats(actor.organization_id)
    return ConsultationStatsDTO(**stats)
