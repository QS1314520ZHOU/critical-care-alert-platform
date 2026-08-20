"""RRT/MET 快速反应团队 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.rrt import RrtCall, RrtTimelineEntry
from .deps import AppState, CurrentActor, get_current_actor
from .rrt_dto import (
    CreateRrtCallRequest,
    RrtCallDTO,
    RrtCallListResponse,
    RrtStatsDTO,
    RrtTeamMemberDTO,
    RrtTimelineEntryDTO,
    RrtTimelineResponse,
    RrtTransitionRequest,
)

router = APIRouter(prefix="/api/v1/rrt")

_STATUS_LABELS = {
    "pending": "待接受",
    "accepted": "已接受",
    "en_route": "前往中",
    "on_scene": "已到达",
    "intervention": "处理中",
    "completed": "已完成",
    "cancelled": "已取消",
    "timeout_escalted": "超时升级",
}


def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _call_to_dto(call: RrtCall) -> RrtCallDTO:
    return RrtCallDTO(
        call_id=call.call_id,
        organization_id=call.organization_id,
        patient_id=call.patient_id,
        encounter_id=call.encounter_id,
        event_id=call.event_id,
        patient_name=call.patient_name,
        patient_age=call.patient_age,
        patient_gender=call.patient_gender,
        bed_code=call.bed_code,
        dept_code=call.dept_code,
        dept_name=call.dept_name,
        trigger_type=call.trigger_type.value if call.trigger_type else "",
        trigger_reason=call.trigger_reason,
        severity=call.severity,
        event_type=call.event_type,
        status=call.status.value,
        status_label=_STATUS_LABELS.get(call.status.value, call.status.value),
        version=call.version,
        team_leader_id=call.team_leader_id,
        team_members=[
            RrtTeamMemberDTO(actor_id=m.actor_id, name=m.name, role=m.role, department=m.department)
            for m in call.team_members
        ],
        called_at=call.called_at.isoformat() if call.called_at else "",
        accepted_at=call.accepted_at.isoformat() if call.accepted_at else "",
        en_route_at=call.en_route_at.isoformat() if call.en_route_at else "",
        on_scene_at=call.on_scene_at.isoformat() if call.on_scene_at else "",
        intervention_at=call.intervention_at.isoformat() if call.intervention_at else "",
        completed_at=call.completed_at.isoformat() if call.completed_at else "",
        elapsed_seconds=call.elapsed_seconds,
        estimated_arrival_seconds=call.estimated_arrival_seconds,
    )


def _timeline_to_dto(entry: RrtTimelineEntry) -> RrtTimelineEntryDTO:
    return RrtTimelineEntryDTO(
        entry_id=entry.entry_id,
        status=entry.status.value,
        actor_id=entry.actor_id,
        actor_name=entry.actor_name,
        timestamp=entry.timestamp.isoformat(),
        note=entry.note,
    )


# ---------------------------------------------------------------------------
# 创建 RRT 呼叫
# ---------------------------------------------------------------------------


@router.post("/calls", response_model=RrtCallDTO)
async def create_rrt_call(
    body: CreateRrtCallRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RrtCallDTO | JSONResponse:
    """创建 RRT/MET 呼叫。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert state.rrt_service is not None
    call = await state.rrt_service.create_call(
        organization_id=actor.organization_id,
        facility_id=actor.facility_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        event_id=body.event_id,
        patient_name=body.patient_name,
        patient_age=body.patient_age,
        patient_gender=body.patient_gender,
        bed_code=body.bed_code,
        dept_code=body.dept_code,
        dept_name=body.dept_name,
        trigger_type=body.trigger_type,
        trigger_reason=body.trigger_reason,
        severity=body.severity,
        event_type=body.event_type,
    )
    return _call_to_dto(call)


# ---------------------------------------------------------------------------
# 查询活跃 RRT 呼叫
# ---------------------------------------------------------------------------


@router.get("/calls", response_model=RrtCallListResponse)
async def list_active_rrt_calls(
    request: Request,
    dept_code: str | None = Query(None),
    severity: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RrtCallListResponse | JSONResponse:
    """查询活跃的 RRT 呼叫列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert state.rrt_service is not None
    calls = await state.rrt_service.list_active(actor.organization_id, dept_code=dept_code, severity=severity)
    return RrtCallListResponse(
        calls=[_call_to_dto(c) for c in calls],
        total_count=len(calls),
    )


# ---------------------------------------------------------------------------
# 获取单个 RRT 呼叫
# ---------------------------------------------------------------------------


@router.get("/calls/{call_id}", response_model=RrtCallDTO)
async def get_rrt_call(
    call_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RrtCallDTO | JSONResponse:
    """获取 RRT 呼叫详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert state.rrt_service is not None
    call = await state.rrt_service.get_call(call_id, actor.organization_id)
    if call is None:
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": "RRT 呼叫不存在"})
    return _call_to_dto(call)


# ---------------------------------------------------------------------------
# RRT 状态转换
# ---------------------------------------------------------------------------


@router.post("/calls/{call_id}/transition", response_model=RrtCallDTO)
async def transition_rrt_call(
    call_id: str,
    body: RrtTransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RrtCallDTO | JSONResponse:
    """执行 RRT 状态转换。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert state.rrt_service is not None
    try:
        team_members = [m.model_dump() for m in body.team_members] if body.team_members else None
        call = await state.rrt_service.transition(
            call_id,
            organization_id=actor.organization_id,
            target_status=body.target_status,
            actor_id=actor.actor_id,
            note=body.note,
            expected_version=body.expected_version,
            team_leader_id=body.team_leader_id,
            team_members=team_members,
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
    return _call_to_dto(call)


# ---------------------------------------------------------------------------
# RRT 时间轴
# ---------------------------------------------------------------------------


@router.get("/calls/{call_id}/timeline", response_model=RrtTimelineResponse)
async def get_rrt_timeline(
    call_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RrtTimelineResponse | JSONResponse:
    """获取 RRT 呼叫时间轴。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert state.rrt_service is not None
    entries = await state.rrt_service.get_timeline(call_id)
    return RrtTimelineResponse(
        call_id=call_id,
        entries=[_timeline_to_dto(e) for e in entries],
    )


# ---------------------------------------------------------------------------
# RRT 统计
# ---------------------------------------------------------------------------


@router.get("/stats", response_model=RrtStatsDTO)
async def get_rrt_stats(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RrtStatsDTO | JSONResponse:
    """获取 RRT 统计数据。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert state.rrt_service is not None
    stats = await state.rrt_service.get_stats(actor.organization_id)
    return RrtStatsDTO(**stats)
