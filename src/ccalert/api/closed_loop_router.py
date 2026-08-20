"""闭环控制仿真 API Router。

CRITICAL SAFETY: 所有操作必须 simulation_only=True。

端点：
- POST /api/v1/closed-loop/simulations — 创建仿真
- GET /api/v1/closed-loop/simulations — 列表
- GET /api/v1/closed-loop/simulations/{simulation_id} — 详情
- POST /api/v1/closed-loop/simulations/{simulation_id}/start — 开始
- POST /api/v1/closed-loop/simulations/{simulation_id}/pause — 暂停
- POST /api/v1/closed-loop/simulations/{simulation_id}/resume — 恢复
- POST /api/v1/closed-loop/simulations/{simulation_id}/emergency-stop — 紧急停止
- POST /api/v1/closed-loop/simulations/{simulation_id}/complete — 完成
- POST /api/v1/closed-loop/simulations/{simulation_id}/fail — 失败
- POST /api/v1/closed-loop/simulations/{simulation_id}/infusions — 添加模拟输注
- POST /api/v1/closed-loop/simulations/{simulation_id}/ventilator — 添加模拟呼吸机
- GET /api/v1/closed-loop/simulations/{simulation_id}/emergency-stops — 紧急停止记录
- POST /api/v1/closed-loop/policies — 创建策略
- GET /api/v1/closed-loop/policies — 策略列表
- GET /api/v1/closed-loop/policies/{policy_id} — 策略详情
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.closed_loop_service import ClosedLoopService
from .closed_loop_dto import (
    AddInfusionRequest,
    AddVentilatorParamsRequest,
    ClosedLoopErrorResponse,
    ClosedLoopSimulationDTO,
    ClosedLoopSimulationListDTO,
    CreateClosedLoopSimulationRequest,
    CreateSimulationPolicyRequest,
    EmergencyStopRequest,
    SimulationPolicyDTO,
    SimulationPolicyListDTO,
)
from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1/closed-loop")


def _get_service(request: Request) -> ClosedLoopService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.closed_loop_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ClosedLoopErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _infusion_to_dto(i: Any) -> dict[str, Any]:
    return {
        "infusion_id": i.infusion_id,
        "simulation_id": i.simulation_id,
        "drug_name": i.drug_name,
        "concentration": i.concentration,
        "rate": i.rate,
        "unit": i.unit,
        "duration_minutes": i.duration_minutes,
        "is_simulation": i.is_simulation,
        "disclaimer": i.disclaimer,
        "started_at": i.started_at.isoformat() if i.started_at else None,
        "stopped_at": i.stopped_at.isoformat() if i.stopped_at else None,
    }


def _ventilator_to_dto(v: Any) -> dict[str, Any]:
    return {
        "ventilator_id": v.ventilator_id,
        "simulation_id": v.simulation_id,
        "mode": v.mode,
        "tidal_volume": v.tidal_volume,
        "respiratory_rate": v.respiratory_rate,
        "peep": v.peep,
        "fio2": v.fio2,
        "pip": v.pip,
        "is_simulation": v.is_simulation,
        "disclaimer": v.disclaimer,
        "started_at": v.started_at.isoformat() if v.started_at else None,
        "stopped_at": v.stopped_at.isoformat() if v.stopped_at else None,
    }


def _estop_to_dto(s: Any) -> dict[str, Any]:
    return {
        "stop_id": s.stop_id,
        "simulation_id": s.simulation_id,
        "reason": s.reason.value,
        "description": s.description,
        "triggered_by": s.triggered_by,
        "triggered_at": s.triggered_at.isoformat(),
        "actions_taken": tuple(s.actions_taken),
    }


def _sim_to_dto(s: Any) -> ClosedLoopSimulationDTO:
    return ClosedLoopSimulationDTO(
        simulation_id=s.simulation_id,
        organization_id=s.organization_id,
        patient_id=s.patient_id,
        policy_id=s.policy_id,
        status=s.status.value,
        simulation_only=s.simulation_only,
        disclaimer=s.disclaimer,
        infusions=tuple(_infusion_to_dto(i) for i in s.infusions),
        ventilator_params=tuple(_ventilator_to_dto(v) for v in s.ventilator_params),
        emergency_stops=tuple(_estop_to_dto(es) for es in s.emergency_stops),
        output_data=s.output_data,
        created_at=s.created_at.isoformat(),
        updated_at=s.updated_at.isoformat(),
        version=s.version,
    )


def _policy_to_dto(p: Any) -> SimulationPolicyDTO:
    return SimulationPolicyDTO(
        policy_id=p.policy_id,
        name=p.name,
        description=p.description,
        enabled=p.enabled,
        safety_limits=p.safety_limits,
        max_duration_seconds=p.max_duration_seconds,
        auto_stop_on_anomaly=p.auto_stop_on_anomaly,
        created_at=p.created_at.isoformat(),
    )


# ------------------------------------------------------------------
# Simulation CRUD
# ------------------------------------------------------------------


@router.post("/simulations", response_model=ClosedLoopSimulationDTO)
async def create_simulation(
    request: Request,
    body: CreateClosedLoopSimulationRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """创建闭环控制仿真（SIMULATION ONLY）。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.create_simulation(
            organization_id=actor.organization_id,
            patient_id=body.patient_id,
            policy_id=body.policy_id,
        )
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.get("/simulations", response_model=ClosedLoopSimulationListDTO)
async def list_simulations(
    request: Request,
    status: str | None = Query(None),
    patient_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationListDTO | JSONResponse:
    """列出仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_simulations(
        organization_id=actor.organization_id,
        status=status,
        patient_id=patient_id,
        limit=limit,
        offset=offset,
    )
    return ClosedLoopSimulationListDTO(
        items=tuple(_sim_to_dto(s) for s in items),
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/simulations/{simulation_id}", response_model=ClosedLoopSimulationDTO)
async def get_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """获取仿真详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    sim = await svc.get_simulation(actor.organization_id, simulation_id)
    if sim is None:
        return _error(404, "仿真不存在")
    return _sim_to_dto(sim)


@router.post("/simulations/{simulation_id}/start", response_model=ClosedLoopSimulationDTO)
async def start_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """开始仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.start_simulation(actor.organization_id, simulation_id)
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/pause", response_model=ClosedLoopSimulationDTO)
async def pause_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """暂停仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.pause_simulation(actor.organization_id, simulation_id)
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/resume", response_model=ClosedLoopSimulationDTO)
async def resume_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """恢复仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.resume_simulation(actor.organization_id, simulation_id)
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/emergency-stop", response_model=ClosedLoopSimulationDTO)
async def emergency_stop_simulation(
    request: Request,
    simulation_id: str,
    body: EmergencyStopRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """紧急停止仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.emergency_stop_simulation(
            organization_id=actor.organization_id,
            simulation_id=simulation_id,
            reason=body.reason,
            description=body.description,
            triggered_by=body.triggered_by or actor.actor_id,
        )
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/complete", response_model=ClosedLoopSimulationDTO)
async def complete_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """完成仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.complete_simulation(actor.organization_id, simulation_id)
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/fail", response_model=ClosedLoopSimulationDTO)
async def fail_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """标记仿真失败。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.fail_simulation(actor.organization_id, simulation_id)
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/infusions", response_model=ClosedLoopSimulationDTO)
async def add_infusion(
    request: Request,
    simulation_id: str,
    body: AddInfusionRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """添加模拟输注。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.add_infusion(
            organization_id=actor.organization_id,
            simulation_id=simulation_id,
            drug_name=body.drug_name,
            concentration=body.concentration,
            rate=body.rate,
            unit=body.unit,
            duration_minutes=body.duration_minutes,
        )
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/ventilator", response_model=ClosedLoopSimulationDTO)
async def add_ventilator_params(
    request: Request,
    simulation_id: str,
    body: AddVentilatorParamsRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClosedLoopSimulationDTO | JSONResponse:
    """添加模拟呼吸机参数。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.add_ventilator_params(
            organization_id=actor.organization_id,
            simulation_id=simulation_id,
            mode=body.mode,
            tidal_volume=body.tidal_volume,
            respiratory_rate=body.respiratory_rate,
            peep=body.peep,
            fio2=body.fio2,
            pip=body.pip,
        )
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.get("/simulations/{simulation_id}/emergency-stops")
async def get_emergency_stops(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> dict[str, Any]:
    """获取仿真紧急停止记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: dict[str, Any]  # type: ignore[return-value]
    svc = _get_service(request)
    items = await svc.get_emergency_stops(simulation_id)
    return {"items": [_estop_to_dto(s) for s in items], "total_count": len(items)}


# ------------------------------------------------------------------
# Simulation Policy CRUD
# ------------------------------------------------------------------


@router.post("/policies", response_model=SimulationPolicyDTO)
async def create_policy(
    request: Request,
    body: CreateSimulationPolicyRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationPolicyDTO | JSONResponse:
    """创建仿真策略。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    policy = await svc.create_policy(
        name=body.name,
        description=body.description,
        enabled=body.enabled,
        safety_limits=body.safety_limits,
        max_duration_seconds=body.max_duration_seconds,
        auto_stop_on_anomaly=body.auto_stop_on_anomaly,
    )
    return _policy_to_dto(policy)


@router.get("/policies", response_model=SimulationPolicyListDTO)
async def list_policies(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationPolicyListDTO | JSONResponse:
    """列出仿真策略。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_policies(limit=limit, offset=offset)
    return SimulationPolicyListDTO(
        items=tuple(_policy_to_dto(p) for p in items),
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/policies/{policy_id}", response_model=SimulationPolicyDTO)
async def get_policy(
    request: Request,
    policy_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationPolicyDTO | JSONResponse:
    """获取策略详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    policy = await svc.get_policy(actor.organization_id, policy_id)
    if policy is None:
        return _error(404, "仿真策略不存在")
    return _policy_to_dto(policy)
