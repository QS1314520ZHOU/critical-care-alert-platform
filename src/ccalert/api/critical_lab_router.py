"""检验危急值 API Router。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from .critical_lab_dto import (
    CancelRequest,
    CreateCriticalLabRequest,
    CriticalLabListResponse,
    CriticalLabStatsDTO,
    CriticalLabTimelineDTO,
    CriticalLabValueDTO,
    EscalateRequest,
    RecheckRequest,
    TransitionRequest,
)
from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1/critical-labs", tags=["critical-labs"])


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _get_service(request: Request) -> object:
    """Get CriticalLabService from app state."""
    from ..application.critical_lab_service import CriticalLabService

    state = _get_state(request)
    service = CriticalLabService(
        value_repo=state.critical_lab_value_repo,  # type: ignore[attr-defined]
        timeline_repo=state.critical_lab_timeline_repo,  # type: ignore[attr-defined]
        clock=state.clock,  # type: ignore[attr-defined]
    )
    return service


def _to_dto(value: object, allowed_actions: list[str]) -> CriticalLabValueDTO:
    """Convert domain model to DTO."""
    from ..domain.critical_lab import CriticalLabValue

    assert isinstance(value, CriticalLabValue)
    return CriticalLabValueDTO(
        value_id=value.value_id,
        organization_id=value.organization_id,
        patient_id=value.patient_id,
        encounter_id=value.encounter_id,
        patient_name=value.patient_name,
        patient_age=value.patient_age,
        patient_gender=value.patient_gender,
        bed_code=value.bed_code,
        dept_code=value.dept_code,
        dept_name=value.dept_name,
        test_item=value.test_item,
        test_code=value.test_code,
        result_value=value.result_value,
        unit=value.unit,
        reference_range=value.reference_range,
        flag=value.flag,
        severity=value.severity,
        specimen_type=value.specimen_type,
        report_source=value.report_source,
        rule_id=value.rule_id,
        rule_name=value.rule_name,
        status=value.status,
        version=value.version,
        notifier_id=value.notifier_id,
        notifier_name=value.notifier_name,
        acknowledged_by=value.acknowledged_by,
        handled_by=value.handled_by,
        handling_note=value.handling_note,
        recheck_value=value.recheck_value,
        recheck_note=value.recheck_note,
        event_id=value.event_id,
        allowed_actions=allowed_actions,
    )


def _handle_error(exc: Exception) -> JSONResponse:
    """Map domain errors to HTTP responses."""
    from ..application.critical_lab_service import (
        CriticalLabInvalidTransitionError,
        CriticalLabNotFoundError,
        CriticalLabVersionConflictError,
    )

    if isinstance(exc, CriticalLabNotFoundError):
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": str(exc)})
    if isinstance(exc, CriticalLabVersionConflictError):
        return JSONResponse(
            status_code=409,
            content={
                "error": "version_conflict",
                "detail": str(exc),
                "expected_version": exc.expected,
                "actual_version": exc.actual,
            },
        )
    if isinstance(exc, CriticalLabInvalidTransitionError):
        return JSONResponse(
            status_code=409,
            content={
                "error": "invalid_transition",
                "detail": str(exc),
                "from_status": exc.from_status,
                "to_status": exc.to_status,
            },
        )
    return JSONResponse(status_code=500, content={"error": "internal_error", "detail": str(exc)})


# ------------------------------------------------------------------
# 创建
# ------------------------------------------------------------------


@router.post("", status_code=201)
async def create_critical_lab(
    body: CreateCriticalLabRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """创建一条危急值记录（从 LIS 接收或手工录入）。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService
    from ..domain.critical_lab import CriticalLabFlag, CriticalLabSeverity

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    value = await service.create_value(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        test_item=body.test_item,
        result_value=body.result_value,
        flag=CriticalLabFlag(body.flag),
        severity=CriticalLabSeverity(body.severity),
        test_code=body.test_code,
        unit=body.unit,
        reference_range=body.reference_range,
        specimen_type=body.specimen_type,
        report_source=body.report_source,
        rule_id=body.rule_id,
        rule_name=body.rule_name,
        patient_name=body.patient_name,
        patient_age=body.patient_age,
        patient_gender=body.patient_gender,
        bed_code=body.bed_code,
        dept_code=body.dept_code,
        dept_name=body.dept_name,
        notifier_id=body.notifier_id,
        notifier_name=body.notifier_name,
    )
    allowed = CriticalLabService.compute_allowed_actions(value.status)
    return JSONResponse(
        status_code=201,
        content=_to_dto(value, allowed).model_dump(),
    )


# ------------------------------------------------------------------
# 列表与统计
# ------------------------------------------------------------------


@router.get("")
async def list_critical_labs(
    request: Request,
    status: str | None = Query(None),
    dept_code: str | None = Query(None),
    severity: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """查询危急值列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService
    from ..domain.critical_lab import CriticalLabStatus

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    status_enum = CriticalLabStatus(status) if status else None
    values = await service.list_values(
        actor.organization_id,
        status=status_enum,
        dept_code=dept_code,
        severity=severity,
        limit=limit,
        offset=offset,
    )
    total = await service.value_repo.count(actor.organization_id, status=status_enum)
    items = [_to_dto(v, CriticalLabService.compute_allowed_actions(v.status)) for v in values]
    return JSONResponse(
        content=CriticalLabListResponse(items=items, total=total, limit=limit, offset=offset).model_dump(),
    )


@router.get("/stats")
async def get_stats(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取危急值统计。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    stats: dict[str, Any] = await service.get_stats(actor.organization_id)  # type: ignore[assignment]
    return JSONResponse(content=CriticalLabStatsDTO(**stats).model_dump())


# ------------------------------------------------------------------
# 详情
# ------------------------------------------------------------------


@router.get("/{value_id}")
async def get_critical_lab(
    value_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取危急值详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabNotFoundError, CriticalLabService

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    try:
        value = await service.get_value(value_id, actor.organization_id)
    except CriticalLabNotFoundError:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    allowed = CriticalLabService.compute_allowed_actions(value.status)
    return JSONResponse(content=_to_dto(value, allowed).model_dump())


# ------------------------------------------------------------------
# 时间轴
# ------------------------------------------------------------------


@router.get("/{value_id}/timeline")
async def get_timeline(
    value_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取时间轴。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    entries = await service.get_timeline(value_id)
    dtos = [
        CriticalLabTimelineDTO(
            entry_id=e.entry_id,
            value_id=e.value_id,
            action=e.action,
            actor_id=e.actor_id,
            actor_name=e.actor_name,
            timestamp=e.timestamp.isoformat(),
            note=e.note,
            from_status=e.from_status if e.from_status else None,
            to_status=e.to_status if e.to_status else None,
        )
        for e in entries
    ]
    return JSONResponse(content=[d.model_dump() for d in dtos])


# ------------------------------------------------------------------
# 状态流转
# ------------------------------------------------------------------


@router.post("/{value_id}/acknowledge")
async def acknowledge(
    value_id: str,
    body: TransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """签收危急值。"""
    return await _do_transition(
        request=request,
        value_id=value_id,
        actor=actor,
        method="acknowledge",
        expected_version=body.expected_version,
    )


@router.post("/{value_id}/handle")
async def handle(
    value_id: str,
    body: TransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """开始处置。"""
    return await _do_transition(
        request=request,
        value_id=value_id,
        actor=actor,
        method="start_handling",
        expected_version=body.expected_version,
    )


@router.post("/{value_id}/recheck")
async def recheck(
    value_id: str,
    body: RecheckRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """提交复查。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    try:
        value = await service.submit_recheck(
            value_id=value_id,
            organization_id=actor.organization_id,
            actor_id=actor.actor_id,
            expected_version=body.expected_version,
            recheck_value=body.recheck_value,
            recheck_note=body.recheck_note,
        )
    except Exception as exc:
        return _handle_error(exc)
    allowed = CriticalLabService.compute_allowed_actions(value.status)
    return JSONResponse(content=_to_dto(value, allowed).model_dump())


@router.post("/{value_id}/close")
async def close(
    value_id: str,
    body: TransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """闭环。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    try:
        value = await service.close(
            value_id=value_id,
            organization_id=actor.organization_id,
            actor_id=actor.actor_id,
            expected_version=body.expected_version,
        )
    except Exception as exc:
        return _handle_error(exc)
    allowed = CriticalLabService.compute_allowed_actions(value.status)
    return JSONResponse(content=_to_dto(value, allowed).model_dump())


@router.post("/{value_id}/escalate")
async def escalate(
    value_id: str,
    body: EscalateRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """升级（复查异常）。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    try:
        value = await service.escalate(
            value_id=value_id,
            organization_id=actor.organization_id,
            actor_id=actor.actor_id,
            expected_version=body.expected_version,
            escalation_note=body.escalation_note,
        )
    except Exception as exc:
        return _handle_error(exc)
    allowed = CriticalLabService.compute_allowed_actions(value.status)
    return JSONResponse(content=_to_dto(value, allowed).model_dump())


@router.post("/{value_id}/cancel")
async def cancel(
    value_id: str,
    body: CancelRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """取消（数据错误）。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    try:
        value = await service.cancel(
            value_id=value_id,
            organization_id=actor.organization_id,
            actor_id=actor.actor_id,
            expected_version=body.expected_version,
            cancel_reason=body.cancel_reason,
        )
    except Exception as exc:
        return _handle_error(exc)
    allowed = CriticalLabService.compute_allowed_actions(value.status)
    return JSONResponse(content=_to_dto(value, allowed).model_dump())


# ------------------------------------------------------------------
# Helper
# ------------------------------------------------------------------


async def _do_transition(
    *,
    request: Request,
    value_id: str,
    actor: CurrentActor,
    method: str,
    expected_version: int,
) -> JSONResponse:
    """通用状态转换处理。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.critical_lab_service import CriticalLabService

    service: CriticalLabService = _get_service(request)  # type: ignore[assignment]
    try:
        transition_method = getattr(service, method)
        value = await transition_method(
            value_id=value_id,
            organization_id=actor.organization_id,
            actor_id=actor.actor_id,
            expected_version=expected_version,
        )
    except Exception as exc:
        return _handle_error(exc)
    allowed = CriticalLabService.compute_allowed_actions(value.status)
    return JSONResponse(content=_to_dto(value, allowed).model_dump())
