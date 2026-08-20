"""数据质量事件 API Router。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.data_quality_incident_service import DataQualityIncidentService
from .data_quality_dto import (
    CreateIncidentRequest,
    IncidentDTO,
    IncidentErrorResponse,
    IncidentListDTO,
    TransitionIncidentRequest,
)
from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1")


def _get_service(request: Request) -> DataQualityIncidentService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.dq_incident_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=IncidentErrorResponse(error=error, detail=detail).model_dump(),
    )


def _to_dto(i: Any) -> IncidentDTO:
    return IncidentDTO(
        incident_id=i.incident_id,
        organization_id=i.organization_id,
        source_id=i.source_id,
        encounter_id=i.encounter_id,
        incident_type=i.incident_type.value,
        severity=i.severity.value,
        status=i.status.value,
        title=i.title,
        description=i.description,
        affected_code=i.affected_code,
        root_cause=i.root_cause,
        resolution=i.resolution,
        detail=i.detail,
        detected_at=i.detected_at.isoformat(),
        updated_at=i.updated_at.isoformat(),
        resolved_at=i.resolved_at.isoformat() if i.resolved_at else None,
    )


@router.post("/data-quality/incidents", response_model=IncidentDTO)
async def create_incident(
    request: Request,
    body: CreateIncidentRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IncidentDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    try:
        incident = await service.create(
            organization_id=actor.organization_id,
            incident_type=body.incident_type,
            severity=body.severity,
            title=body.title,
            description=body.description,
            source_id=body.source_id,
            encounter_id=body.encounter_id,
            affected_code=body.affected_code,
            detail=body.detail,
        )
        return _to_dto(incident)
    except ValueError as e:
        return _error(422, "validation_error", str(e))


@router.get("/data-quality/incidents", response_model=IncidentListDTO)
async def list_incidents(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> IncidentListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    items, total = await service.list(actor.organization_id, status, limit, offset)
    return IncidentListDTO(items=[_to_dto(i) for i in items], total_count=total)


@router.get("/data-quality/incidents/{incident_id}", response_model=IncidentDTO)
async def get_incident(
    incident_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IncidentDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    incident = await service.get(actor.organization_id, incident_id)
    if incident is None:
        return _error(404, "not_found", "事件不存在")
    return _to_dto(incident)


@router.post("/data-quality/incidents/{incident_id}/transition", response_model=IncidentDTO)
async def transition_incident(
    incident_id: str,
    request: Request,
    body: TransitionIncidentRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IncidentDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    incident = await service.transition(
        actor.organization_id,
        incident_id,
        body.new_status,
        root_cause=body.root_cause,
        resolution=body.resolution,
    )
    if incident is None:
        return _error(404, "not_found", "事件不存在")
    return _to_dto(incident)


@router.delete("/data-quality/incidents/{incident_id}")
async def delete_incident(
    incident_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    deleted = await service.delete(actor.organization_id, incident_id)
    if not deleted:
        return _error(404, "not_found", "事件不存在")
    return JSONResponse(content={"deleted": True})
