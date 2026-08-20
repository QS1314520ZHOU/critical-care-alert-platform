"""预后分析与长期随访 API Router。

端点：
- POST /api/v1/prognosis/records — 创建预后评估
- GET /api/v1/prognosis/records — 列表
- GET /api/v1/prognosis/records/{prognosis_id} — 详情
- POST /api/v1/prognosis/records/{prognosis_id}/finalize — 定稿
- POST /api/v1/prognosis/records/{prognosis_id}/update-outcome — 更新预后
- POST /api/v1/prognosis/records/{prognosis_id}/archive — 归档
- DELETE /api/v1/prognosis/records/{prognosis_id} — 删除
- POST /api/v1/prognosis/plans — 创建随访计划
- GET /api/v1/prognosis/plans — 列表
- GET /api/v1/prognosis/plans/{plan_id} — 详情
- POST /api/v1/prognosis/plans/{plan_id}/action — 暂停/恢复/完成/取消
- DELETE /api/v1/prognosis/plans/{plan_id} — 删除
- POST /api/v1/prognosis/tasks — 创建随访任务
- GET /api/v1/prognosis/tasks/plan/{plan_id} — 按计划列出任务
- GET /api/v1/prognosis/tasks/patient/{patient_id} — 按患者列出任务
- GET /api/v1/prognosis/tasks/{task_id} — 任务详情
- POST /api/v1/prognosis/tasks/{task_id}/complete — 完成任务
- POST /api/v1/prognosis/tasks/{task_id}/miss — 标记错过
- POST /api/v1/prognosis/tasks/{task_id}/cancel — 取消任务
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.prognosis_service import PrognosisService
from .deps import CurrentActor, get_current_actor
from .prognosis_dto import (
    CompleteTaskRequest,
    CreateFollowUpPlanRequest,
    CreateFollowUpTaskRequest,
    CreatePrognosisRequest,
    FollowUpPlanActionRequest,
    FollowUpPlanDTO,
    FollowUpPlanListDTO,
    FollowUpTaskDTO,
    FollowUpTaskListDTO,
    PrognosisErrorResponse,
    PrognosisRecordDTO,
    PrognosisRecordListDTO,
    UpdatePrognosisOutcomeRequest,
)

router = APIRouter(prefix="/api/v1/prognosis")


def _get_service(request: Request) -> PrognosisService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.prognosis_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=PrognosisErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _prognosis_to_dto(p: Any) -> PrognosisRecordDTO:
    return PrognosisRecordDTO(
        prognosis_id=p.prognosis_id,
        organization_id=p.organization_id,
        patient_id=p.patient_id,
        encounter_id=p.encounter_id,
        predicted_outcome=p.predicted_outcome.value,
        predicted_outcome_detail=p.predicted_outcome_detail,
        estimated_survival_months=p.estimated_survival_months,
        quality_of_life_score=p.quality_of_life_score,
        risk_factors=p.risk_factors,
        contributing_conditions=p.contributing_conditions,
        functional_status=p.functional_status,
        discharge_disposition=p.discharge_disposition,
        follow_up_recommended=p.follow_up_recommended,
        notes=p.notes,
        status=p.status.value,
        assessed_by=p.assessed_by,
        created_at=p.created_at.isoformat(),
        updated_at=p.updated_at.isoformat(),
        version=p.version,
    )


def _plan_to_dto(p: Any) -> FollowUpPlanDTO:
    return FollowUpPlanDTO(
        plan_id=p.plan_id,
        organization_id=p.organization_id,
        patient_id=p.patient_id,
        prognosis_id=p.prognosis_id,
        plan_name=p.plan_name,
        description=p.description,
        status=p.status.value,
        start_date=p.start_date.isoformat(),
        end_date=p.end_date.isoformat() if p.end_date else None,
        total_tasks=p.total_tasks,
        completed_tasks=p.completed_tasks,
        notes=p.notes,
        created_by=p.created_by,
        created_at=p.created_at.isoformat(),
        updated_at=p.updated_at.isoformat(),
        version=p.version,
    )


def _task_to_dto(t: Any) -> FollowUpTaskDTO:
    return FollowUpTaskDTO(
        task_id=t.task_id,
        organization_id=t.organization_id,
        patient_id=t.patient_id,
        plan_id=t.plan_id,
        task_type=t.task_type.value,
        task_name=t.task_name,
        description=t.description,
        scheduled_date=t.scheduled_date.isoformat() if t.scheduled_date else None,
        due_date=t.due_date.isoformat() if t.due_date else None,
        completed_date=t.completed_date.isoformat() if t.completed_date else None,
        status=t.status.value,
        outcome_notes=t.outcome_notes,
        assigned_to=t.assigned_to,
        created_at=t.created_at.isoformat(),
        updated_at=t.updated_at.isoformat(),
        version=t.version,
    )


# ------------------------------------------------------------------
# Prognosis Record CRUD
# ------------------------------------------------------------------


@router.post("/records", response_model=PrognosisRecordDTO)
async def create_prognosis(
    request: Request,
    body: CreatePrognosisRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> PrognosisRecordDTO | JSONResponse:
    """创建预后评估。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.create_prognosis(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        predicted_outcome=body.predicted_outcome,
        predicted_outcome_detail=body.predicted_outcome_detail,
        estimated_survival_months=body.estimated_survival_months,
        quality_of_life_score=body.quality_of_life_score,
        risk_factors=body.risk_factors,
        notes=body.notes,
        assessed_by=actor.actor_id,
    )
    return _prognosis_to_dto(record)


@router.get("/records", response_model=PrognosisRecordListDTO)
async def list_prognoses(
    request: Request,
    patient_id: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> PrognosisRecordListDTO | JSONResponse:
    """列出预后评估。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_prognoses(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return PrognosisRecordListDTO(
        items=[_prognosis_to_dto(p) for p in items],
        total_count=total,
    )


@router.get("/records/{prognosis_id}", response_model=PrognosisRecordDTO)
async def get_prognosis(
    request: Request,
    prognosis_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> PrognosisRecordDTO | JSONResponse:
    """获取预后评估详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.get_prognosis(actor.organization_id, prognosis_id)
    if record is None:
        return _error(404, "预后评估不存在")
    return _prognosis_to_dto(record)


@router.put("/records/{prognosis_id}/finalize", response_model=PrognosisRecordDTO)
async def finalize_prognosis(
    request: Request,
    prognosis_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> PrognosisRecordDTO | JSONResponse:
    """定稿预后评估。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        record = await svc.finalize_prognosis(actor.organization_id, prognosis_id)
        if record is None:
            return _error(404, "预后评估不存在")
        return _prognosis_to_dto(record)
    except ValueError as e:
        return _error(400, str(e))


@router.put("/records/{prognosis_id}/outcome", response_model=PrognosisRecordDTO)
async def update_prognosis_outcome(
    request: Request,
    prognosis_id: str,
    body: UpdatePrognosisOutcomeRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> PrognosisRecordDTO | JSONResponse:
    """更新预后结局。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.update_prognosis_outcome(
        organization_id=actor.organization_id,
        prognosis_id=prognosis_id,
        predicted_outcome=body.predicted_outcome,
        detail=body.detail,
    )
    if record is None:
        return _error(404, "预后评估不存在")
    return _prognosis_to_dto(record)


@router.put("/records/{prognosis_id}/archive", response_model=PrognosisRecordDTO)
async def archive_prognosis(
    request: Request,
    prognosis_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> PrognosisRecordDTO | JSONResponse:
    """归档预后评估。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.archive_prognosis(actor.organization_id, prognosis_id)
    if record is None:
        return _error(404, "预后评估不存在")
    return _prognosis_to_dto(record)


@router.delete("/records/{prognosis_id}")
async def delete_prognosis(
    request: Request,
    prognosis_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除预后评估。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_prognosis(actor.organization_id, prognosis_id)
    if not deleted:
        return _error(404, "预后评估不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Follow-Up Plan CRUD
# ------------------------------------------------------------------


@router.post("/plans", response_model=FollowUpPlanDTO)
async def create_plan(
    request: Request,
    body: CreateFollowUpPlanRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpPlanDTO | JSONResponse:
    """创建随访计划。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    plan = await svc.create_plan(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        plan_name=body.plan_name,
        description=body.description,
        prognosis_id=body.prognosis_id,
        notes=body.notes,
        created_by=actor.actor_id,
    )
    return _plan_to_dto(plan)


@router.get("/plans", response_model=FollowUpPlanListDTO)
async def list_plans(
    request: Request,
    patient_id: str,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpPlanListDTO | JSONResponse:
    """列出随访计划。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_plans(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return FollowUpPlanListDTO(
        items=[_plan_to_dto(p) for p in items],
        total_count=total,
    )


@router.get("/plans/{plan_id}", response_model=FollowUpPlanDTO)
async def get_plan(
    request: Request,
    plan_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpPlanDTO | JSONResponse:
    """获取随访计划详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    plan = await svc.get_plan(actor.organization_id, plan_id)
    if plan is None:
        return _error(404, "随访计划不存在")
    return _plan_to_dto(plan)


@router.put("/plans/{plan_id}/action", response_model=FollowUpPlanDTO)
async def toggle_plan(
    request: Request,
    plan_id: str,
    body: FollowUpPlanActionRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpPlanDTO | JSONResponse:
    """切换随访计划状态。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        plan = await svc.toggle_plan(
            organization_id=actor.organization_id,
            plan_id=plan_id,
            action=body.action,
            expected_version=body.expected_version,
        )
        if plan is None:
            return _error(404, "随访计划不存在")
        return _plan_to_dto(plan)
    except ValueError as e:
        return _error(400, str(e))


@router.delete("/plans/{plan_id}")
async def delete_plan(
    request: Request,
    plan_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除随访计划。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_plan(actor.organization_id, plan_id)
    if not deleted:
        return _error(404, "随访计划不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Follow-Up Task CRUD
# ------------------------------------------------------------------


@router.post("/tasks", response_model=FollowUpTaskDTO)
async def create_task(
    request: Request,
    body: CreateFollowUpTaskRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpTaskDTO | JSONResponse:
    """创建随访任务。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    from datetime import UTC, datetime

    scheduled_date = None
    if body.scheduled_date:
        scheduled_date = datetime.fromisoformat(body.scheduled_date).replace(tzinfo=UTC)
    task = await svc.create_task(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        plan_id=body.plan_id,
        task_type=body.task_type,
        task_name=body.task_name,
        description=body.description,
        scheduled_date=scheduled_date,
        assigned_to=body.assigned_to,
    )
    return _task_to_dto(task)


@router.get("/tasks/by-plan", response_model=FollowUpTaskListDTO)
async def list_tasks_by_plan(
    request: Request,
    plan_id: str,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpTaskListDTO | JSONResponse:
    """按计划列出随访任务。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_tasks_by_plan(
        organization_id=actor.organization_id,
        plan_id=plan_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return FollowUpTaskListDTO(
        items=[_task_to_dto(t) for t in items],
        total_count=total,
    )


@router.get("/tasks/by-patient", response_model=FollowUpTaskListDTO)
async def list_tasks_by_patient(
    request: Request,
    patient_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpTaskListDTO | JSONResponse:
    """按患者列出随访任务。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_tasks_by_patient(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        limit=limit,
        offset=offset,
    )
    return FollowUpTaskListDTO(
        items=[_task_to_dto(t) for t in items],
        total_count=total,
    )


@router.get("/tasks/{task_id}", response_model=FollowUpTaskDTO)
async def get_task(
    request: Request,
    task_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpTaskDTO | JSONResponse:
    """获取随访任务详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    task = await svc.get_task(actor.organization_id, task_id)
    if task is None:
        return _error(404, "随访任务不存在")
    return _task_to_dto(task)


@router.put("/tasks/{task_id}/complete", response_model=FollowUpTaskDTO)
async def complete_task(
    request: Request,
    task_id: str,
    body: CompleteTaskRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpTaskDTO | JSONResponse:
    """完成随访任务。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        task = await svc.complete_task(
            organization_id=actor.organization_id,
            task_id=task_id,
            outcome_notes=body.outcome_notes,
            expected_version=body.expected_version,
        )
        if task is None:
            return _error(404, "随访任务不存在")
        return _task_to_dto(task)
    except ValueError as e:
        return _error(400, str(e))


@router.put("/tasks/{task_id}/miss", response_model=FollowUpTaskDTO)
async def mark_task_missed(
    request: Request,
    task_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpTaskDTO | JSONResponse:
    """标记随访任务为错过。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        task = await svc.mark_task_missed(
            organization_id=actor.organization_id,
            task_id=task_id,
        )
        if task is None:
            return _error(404, "随访任务不存在")
        return _task_to_dto(task)
    except ValueError as e:
        return _error(400, str(e))


@router.put("/tasks/{task_id}/cancel", response_model=FollowUpTaskDTO)
async def cancel_task(
    request: Request,
    task_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> FollowUpTaskDTO | JSONResponse:
    """取消随访任务。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        task = await svc.cancel_task(
            organization_id=actor.organization_id,
            task_id=task_id,
        )
        if task is None:
            return _error(404, "随访任务不存在")
        return _task_to_dto(task)
    except ValueError as e:
        return _error(400, str(e))


