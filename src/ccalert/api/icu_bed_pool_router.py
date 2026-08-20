"""ICU 床位池 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.icu_bed_pool import IcuBed, IcuBedPool
from .deps import CurrentActor, get_current_actor
from .icu_bed_pool_dto import (
    AssignBedRequest,
    BedTransitionRequest,
    CreateBedRequest,
    IcuBedDTO,
    IcuBedListResponse,
    IcuBedPoolDTO,
    IcuBedPoolListResponse,
)

router = APIRouter(prefix="/api/v1/icu-beds")

_BED_STATUS_LABELS = {
    "available": "空闲可用",
    "occupied": "已占用",
    "reserved": "已预留",
    "maintenance": "维护中",
    "cleaning": "清洁消毒中",
}


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _to_dto(bed: IcuBed) -> IcuBedDTO:
    return IcuBedDTO(
        bed_id=bed.bed_id,
        organization_id=bed.organization_id,
        bed_code=bed.bed_code,
        bed_name=bed.bed_name,
        icu_code=bed.icu_code,
        icu_name=bed.icu_name,
        bed_type=bed.bed_type.value,
        status=bed.status.value,
        status_label=_BED_STATUS_LABELS.get(bed.status.value, bed.status.value),
        patient_id=bed.patient_id,
        encounter_id=bed.encounter_id,
        patient_name=bed.patient_name,
        admitted_at=bed.admitted_at.isoformat() if bed.admitted_at else "",
        has_ventilator=bed.has_ventilator,
        has_monitor=bed.has_monitor,
        has_infusion_pump=bed.has_infusion_pump,
        notes=bed.notes,
        version=bed.version,
    )


def _pool_to_dto(pool: IcuBedPool) -> IcuBedPoolDTO:
    return IcuBedPoolDTO(
        icu_code=pool.icu_code,
        icu_name=pool.icu_name,
        total_beds=pool.total_beds,
        available_beds=pool.available_beds,
        occupied_beds=pool.occupied_beds,
        reserved_beds=pool.reserved_beds,
        maintenance_beds=pool.maintenance_beds,
        cleaning_beds=pool.cleaning_beds,
        occupancy_rate=round(pool.occupancy_rate, 3),
    )


@router.post("", response_model=IcuBedDTO)
async def create_bed(
    body: CreateBedRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuBedDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_bed_pool_service") and state.icu_bed_pool_service is not None
    bed = await state.icu_bed_pool_service.create_bed(
        organization_id=actor.organization_id,
        facility_id=actor.facility_id,
        bed_code=body.bed_code,
        bed_name=body.bed_name,
        icu_code=body.icu_code,
        icu_name=body.icu_name,
        bed_type=body.bed_type,
        has_ventilator=body.has_ventilator,
        has_monitor=body.has_monitor,
        has_infusion_pump=body.has_infusion_pump,
        notes=body.notes,
    )
    return _to_dto(bed)


@router.get("", response_model=IcuBedListResponse)
async def list_beds(
    request: Request,
    icu_code: str = Query(...),
    status: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuBedListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_bed_pool_service") and state.icu_bed_pool_service is not None
    beds = await state.icu_bed_pool_service.list_beds(actor.organization_id, icu_code, status=status)
    return IcuBedListResponse(beds=[_to_dto(b) for b in beds], total_count=len(beds))


@router.get("/available", response_model=IcuBedListResponse)
async def list_available_beds(
    request: Request,
    icu_code: str | None = Query(None),
    bed_type: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuBedListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_bed_pool_service") and state.icu_bed_pool_service is not None
    beds = await state.icu_bed_pool_service.list_available_beds(
        actor.organization_id, icu_code=icu_code, bed_type=bed_type
    )
    return IcuBedListResponse(beds=[_to_dto(b) for b in beds], total_count=len(beds))


@router.get("/pools", response_model=IcuBedPoolListResponse)
async def list_pools(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuBedPoolListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_bed_pool_service") and state.icu_bed_pool_service is not None
    pools = await state.icu_bed_pool_service.get_all_pools(actor.organization_id)
    return IcuBedPoolListResponse(pools=[_pool_to_dto(p) for p in pools])


@router.get("/{bed_id}", response_model=IcuBedDTO)
async def get_bed(
    bed_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuBedDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_bed_pool_service") and state.icu_bed_pool_service is not None
    bed = await state.icu_bed_pool_service.get_bed(bed_id, actor.organization_id)
    if bed is None:
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": "床位不存在"})
    return _to_dto(bed)


@router.post("/{bed_id}/assign", response_model=IcuBedDTO)
async def assign_bed(
    bed_id: str,
    body: AssignBedRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuBedDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_bed_pool_service") and state.icu_bed_pool_service is not None
    try:
        bed = await state.icu_bed_pool_service.assign_bed(
            bed_id,
            organization_id=actor.organization_id,
            patient_id=body.patient_id,
            encounter_id=body.encounter_id,
            patient_name=body.patient_name,
            expected_version=body.expected_version,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    except Exception as e:
        error_str = str(e)
        if "版本冲突" in error_str:
            return JSONResponse(status_code=409, content={"error": "version_conflict", "detail": error_str})
        if "非法状态转换" in error_str:
            return JSONResponse(status_code=409, content={"error": "invalid_transition", "detail": error_str})
        return JSONResponse(status_code=500, content={"error": "internal_error", "detail": error_str})
    return _to_dto(bed)


@router.post("/{bed_id}/release", response_model=IcuBedDTO)
async def release_bed(
    bed_id: str,
    request: Request,
    expected_version: int = Query(...),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuBedDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_bed_pool_service") and state.icu_bed_pool_service is not None
    try:
        bed = await state.icu_bed_pool_service.release_bed(
            bed_id,
            organization_id=actor.organization_id,
            expected_version=expected_version,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _to_dto(bed)


@router.post("/{bed_id}/transition", response_model=IcuBedDTO)
async def transition_bed(
    bed_id: str,
    body: BedTransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> IcuBedDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "icu_bed_pool_service") and state.icu_bed_pool_service is not None
    try:
        bed = await state.icu_bed_pool_service.transition_bed(
            bed_id,
            organization_id=actor.organization_id,
            target_status=body.target_status,
            expected_version=body.expected_version,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    except Exception as e:
        error_str = str(e)
        if "版本冲突" in error_str:
            return JSONResponse(status_code=409, content={"error": "version_conflict", "detail": error_str})
        if "非法状态转换" in error_str:
            return JSONResponse(status_code=409, content={"error": "invalid_transition", "detail": error_str})
        return JSONResponse(status_code=500, content={"error": "internal_error", "detail": error_str})
    return _to_dto(bed)
