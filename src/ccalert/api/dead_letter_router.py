"""死信队列与重放 API Router。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.dead_letter_service import DeadLetterService
from .dead_letter_dto import (
    CreateDeadLetterRequest,
    CreateReplayRequest,
    DeadLetterDTO,
    DeadLetterErrorResponse,
    DeadLetterListDTO,
    ReplayJobDTO,
    ReplayJobListDTO,
    ResolveDeadLetterRequest,
)
from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1")


def _get_service(request: Request) -> DeadLetterService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.dead_letter_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=DeadLetterErrorResponse(error=error, detail=detail).model_dump(),
    )


def _record_to_dto(r: Any) -> DeadLetterDTO:
    return DeadLetterDTO(
        record_id=r.record_id,
        organization_id=r.organization_id,
        source_id=r.source_id,
        source_system=r.source_system,
        message_type=r.message_type,
        original_payload=r.original_payload,
        error_message=r.error_message,
        error_code=r.error_code,
        retry_count=r.retry_count,
        max_retries=r.max_retries,
        status=r.status.value,
        resolution_note=r.resolution_note,
        created_at=r.created_at.isoformat(),
        updated_at=r.updated_at.isoformat(),
        resolved_at=r.resolved_at.isoformat() if r.resolved_at else None,
    )


def _job_to_dto(j: Any) -> ReplayJobDTO:
    return ReplayJobDTO(
        job_id=j.job_id,
        organization_id=j.organization_id,
        record_ids=j.record_ids,
        status=j.status.value,
        total_count=j.total_count,
        success_count=j.success_count,
        failure_count=j.failure_count,
        error_message=j.error_message,
        created_at=j.created_at.isoformat(),
        started_at=j.started_at.isoformat() if j.started_at else None,
        completed_at=j.completed_at.isoformat() if j.completed_at else None,
    )


# ------------------------------------------------------------------
# Dead Letter CRUD
# ------------------------------------------------------------------


@router.post("/dead-letters", response_model=DeadLetterDTO)
async def create_dead_letter(
    request: Request,
    body: CreateDeadLetterRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DeadLetterDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    record = await service.create_record(
        organization_id=actor.organization_id,
        source_id=body.source_id,
        source_system=body.source_system,
        message_type=body.message_type,
        original_payload=body.original_payload,
        error_message=body.error_message,
        error_code=body.error_code,
        retry_count=body.retry_count,
    )
    return _record_to_dto(record)


@router.get("/dead-letters", response_model=DeadLetterListDTO)
async def list_dead_letters(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> DeadLetterListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    records, total = await service.list_records(actor.organization_id, status, limit, offset)
    return DeadLetterListDTO(items=[_record_to_dto(r) for r in records], total_count=total)


@router.get("/dead-letters/{record_id}", response_model=DeadLetterDTO)
async def get_dead_letter(
    record_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DeadLetterDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    record = await service.get_record(actor.organization_id, record_id)
    if record is None:
        return _error(404, "not_found", "死信记录不存在")
    return _record_to_dto(record)


@router.post("/dead-letters/{record_id}/resolve", response_model=DeadLetterDTO)
async def resolve_dead_letter(
    record_id: str,
    request: Request,
    body: ResolveDeadLetterRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DeadLetterDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    record = await service.resolve_record(actor.organization_id, record_id, body.note)
    if record is None:
        return _error(404, "not_found", "死信记录不存在")
    return _record_to_dto(record)


@router.post("/dead-letters/{record_id}/discard", response_model=DeadLetterDTO)
async def discard_dead_letter(
    record_id: str,
    request: Request,
    body: ResolveDeadLetterRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DeadLetterDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    record = await service.discard_record(actor.organization_id, record_id, body.note)
    if record is None:
        return _error(404, "not_found", "死信记录不存在")
    return _record_to_dto(record)


# ------------------------------------------------------------------
# Replay
# ------------------------------------------------------------------


@router.post("/replays", response_model=ReplayJobDTO)
async def create_replay(
    request: Request,
    body: CreateReplayRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ReplayJobDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    job = await service.create_replay(actor.organization_id, body.record_ids)
    return _job_to_dto(job)


@router.post("/replays/{job_id}/execute", response_model=ReplayJobDTO)
async def execute_replay(
    job_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ReplayJobDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    job = await service.execute_replay(actor.organization_id, job_id)
    if job is None:
        return _error(404, "not_found", "重放任务不存在")
    return _job_to_dto(job)


@router.get("/replays", response_model=ReplayJobListDTO)
async def list_replays(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> ReplayJobListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    jobs, total = await service.list_replays(actor.organization_id, limit, offset)
    return ReplayJobListDTO(items=[_job_to_dto(j) for j in jobs], total_count=total)
