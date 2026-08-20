"""M12 数字孪生仿真 API Router。

端点：
- POST /api/v1/digital-twin/simulations — 创建仿真
- GET /api/v1/digital-twin/simulations — 列表
- GET /api/v1/digital-twin/simulations/{simulation_id} — 详情
- POST /api/v1/digital-twin/simulations/{simulation_id}/start — 开始
- POST /api/v1/digital-twin/simulations/{simulation_id}/complete — 完成
- POST /api/v1/digital-twin/simulations/{simulation_id}/cancel — 取消
- POST /api/v1/digital-twin/simulations/{simulation_id}/fail — 失败
- GET /api/v1/digital-twin/simulations/{simulation_id}/results — 结果列表
- POST /api/v1/digital-twin/scenarios — 创建场景
- GET /api/v1/digital-twin/scenarios — 场景列表
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.digital_twin_service import DigitalTwinService
from .deps import CurrentActor, get_current_actor
from .digital_twin_dto import (
    CompleteSimulationRequest,
    CreateScenarioRequest,
    CreateSimulationRequest,
    DigitalTwinErrorResponse,
    ResultListDTO,
    ScenarioListDTO,
    SimulationConfigDTO,
    SimulationDTO,
    SimulationListDTO,
    SimulationResultDTO,
    SimulationScenarioDTO,
)

router = APIRouter(prefix="/api/v1/digital-twin")


def _get_service(request: Request) -> DigitalTwinService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.digital_twin_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=DigitalTwinErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _config_to_dto(c: Any) -> SimulationConfigDTO:
    return SimulationConfigDTO(
        config_id=c.config_id,
        simulation_type=c.simulation_type.value,
        parameters=c.parameters,
        duration_seconds=c.duration_seconds,
        time_step_seconds=c.time_step_seconds,
    )


def _scenario_to_dto(s: Any) -> SimulationScenarioDTO:
    return SimulationScenarioDTO(
        scenario_id=s.scenario_id,
        name=s.name,
        description=s.description,
        simulation_type=s.simulation_type.value,
        config=_config_to_dto(s.config),
        organization_id=s.organization_id,
        created_at=s.created_at.isoformat(),
    )


def _result_to_dto(r: Any) -> SimulationResultDTO:
    return SimulationResultDTO(
        result_id=r.result_id,
        simulation_id=r.simulation_id,
        status=r.status.value,
        output_data=r.output_data,
        metrics=r.metrics,
        duration_ms=r.duration_ms,
        safety_warnings=r.safety_warnings,
        disclaimer=r.disclaimer,
        created_at=r.created_at.isoformat(),
        completed_at=r.completed_at.isoformat() if r.completed_at else None,
    )


def _sim_to_dto(s: Any) -> SimulationDTO:
    return SimulationDTO(
        simulation_id=s.simulation_id,
        organization_id=s.organization_id,
        patient_id=s.patient_id,
        scenario=_scenario_to_dto(s.scenario),
        config=_config_to_dto(s.config),
        status=s.status.value,
        simulation_only=s.simulation_only,
        disclaimer="SIMULATION — 本仿真仅供研究参考，不可用于临床决策",
        results=tuple(_result_to_dto(r) for r in s.results),
        created_at=s.created_at.isoformat(),
        updated_at=s.updated_at.isoformat(),
        version=s.version,
    )


# ---------------------------------------------------------------------------
# Simulation CRUD
# ---------------------------------------------------------------------------


@router.post("/simulations", response_model=SimulationDTO)
async def create_simulation(
    request: Request,
    body: CreateSimulationRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationDTO | JSONResponse:
    """创建数字孪生仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        if body.scenario_id:
            sim = await svc.create_simulation(
                organization_id=actor.organization_id,
                patient_id=body.patient_id,
                scenario_id=body.scenario_id,
                config_type=body.simulation_type,
                parameters=body.parameters,
                duration_seconds=body.duration_seconds,
            )
        else:
            sim = await svc.create_simulation_standalone(
                organization_id=actor.organization_id,
                patient_id=body.patient_id,
                simulation_type=body.simulation_type,
                parameters=body.parameters,
                duration_seconds=body.duration_seconds,
            )
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.get("/simulations", response_model=SimulationListDTO)
async def list_simulations(
    request: Request,
    status: str | None = Query(None),
    patient_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationListDTO | JSONResponse:
    """列出数字孪生仿真。"""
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
    return SimulationListDTO(
        items=tuple(_sim_to_dto(s) for s in items),
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/simulations/{simulation_id}", response_model=SimulationDTO)
async def get_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationDTO | JSONResponse:
    """获取仿真详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    sim = await svc.get_simulation(actor.organization_id, simulation_id)
    if sim is None:
        return _error(404, "仿真不存在")
    return _sim_to_dto(sim)


@router.post("/simulations/{simulation_id}/start", response_model=SimulationDTO)
async def start_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationDTO | JSONResponse:
    """开始仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.start_simulation(actor.organization_id, simulation_id)
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/complete", response_model=SimulationDTO)
async def complete_simulation(
    request: Request,
    simulation_id: str,
    body: CompleteSimulationRequest | None = None,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationDTO | JSONResponse:
    """完成仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    output_data = body.output_data if body else {}
    metrics = body.metrics if body else {}
    try:
        sim = await svc.complete_simulation(
            actor.organization_id,
            simulation_id,
            output_data=output_data,
            metrics=metrics,
        )
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/cancel", response_model=SimulationDTO)
async def cancel_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationDTO | JSONResponse:
    """取消仿真。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.cancel_simulation(actor.organization_id, simulation_id)
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/simulations/{simulation_id}/fail", response_model=SimulationDTO)
async def fail_simulation(
    request: Request,
    simulation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationDTO | JSONResponse:
    """标记仿真失败。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        sim = await svc.fail_simulation(actor.organization_id, simulation_id)
        return _sim_to_dto(sim)
    except ValueError as e:
        return _error(400, str(e))


@router.get("/simulations/{simulation_id}/results", response_model=ResultListDTO)
async def get_simulation_results(
    request: Request,
    simulation_id: str,
    limit: int = Query(50, ge=1, le=200),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResultListDTO | JSONResponse:
    """获取仿真结果。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items = await svc.get_simulation_results(simulation_id, limit=limit)
    return ResultListDTO(
        items=tuple(_result_to_dto(r) for r in items),
        total_count=len(items),
    )


# ---------------------------------------------------------------------------
# Scenario CRUD
# ---------------------------------------------------------------------------


@router.post("/scenarios", response_model=SimulationScenarioDTO)
async def create_scenario(
    request: Request,
    body: CreateScenarioRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> SimulationScenarioDTO | JSONResponse:
    """创建仿真场景。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    scenario = await svc.create_scenario(
        organization_id=actor.organization_id,
        name=body.name,
        description=body.description,
        simulation_type=body.simulation_type,
        parameters=body.parameters,
    )
    return _scenario_to_dto(scenario)


@router.get("/scenarios", response_model=ScenarioListDTO)
async def list_scenarios(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ScenarioListDTO | JSONResponse:
    """列出仿真场景。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_scenarios(
        organization_id=actor.organization_id,
        limit=limit,
        offset=offset,
    )
    return ScenarioListDTO(
        items=tuple(_scenario_to_dto(s) for s in items),
        total_count=total,
        limit=limit,
        offset=offset,
    )
