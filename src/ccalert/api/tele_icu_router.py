"""Tele-ICU 远程协同 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from .deps import CurrentActor, get_current_actor
from .tele_icu_dto import (
    ISBARDTO,
    AcceptConsultRequest,
    ConsultListResponse,
    FacilityListResponse,
    FacilityStatusDTO,
    RequestConsultRequest,
    RequestTransferRequest,
    TeleIcuConsultDTO,
    TransferDTO,
    TransferListResponse,
    TransitionTransferRequest,
    UpdateFacilityStatusRequest,
)

router = APIRouter(prefix="/api/v1/tele-icu", tags=["tele-icu"])


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _get_service(request: Request) -> object:
    """Get TeleIcuService from app state."""
    from ..application.tele_icu_service import TeleIcuService

    state = _get_state(request)
    return TeleIcuService(
        consult_repo=state.tele_icu_consult_repo,  # type: ignore[attr-defined]
        transfer_repo=state.cross_facility_transfer_repo,  # type: ignore[attr-defined]
        facility_repo=state.facility_status_repo,  # type: ignore[attr-defined]
        clock=state.clock,  # type: ignore[attr-defined]
    )


def _consult_to_dto(c: object) -> TeleIcuConsultDTO:
    from ..domain.tele_icu import TeleIcuConsult

    assert isinstance(c, TeleIcuConsult)
    return TeleIcuConsultDTO(
        consult_id=c.consult_id,
        organization_id=c.organization_id,
        requesting_facility_id=c.requesting_facility_id,
        requesting_facility_name=c.requesting_facility_name,
        requesting_doctor_id=c.requesting_doctor_id,
        requesting_doctor_name=c.requesting_doctor_name,
        requesting_dept=c.requesting_dept,
        receiving_facility_id=c.receiving_facility_id,
        receiving_facility_name=c.receiving_facility_name,
        receiving_doctor_id=c.receiving_doctor_id,
        receiving_doctor_name=c.receiving_doctor_name,
        patient_id=c.patient_id,
        patient_name=c.patient_name,
        patient_age=c.patient_age,
        patient_gender=c.patient_gender,
        bed_code=c.bed_code,
        primary_diagnosis=c.primary_diagnosis,
        isbar=ISBARDTO(
            identification=c.isbar.identification,
            situation=c.isbar.situation,
            assessment=c.isbar.assessment,
            recommendation=c.isbar.recommendation,
        ),
        clinical_summary=c.clinical_summary,
        vital_signs=c.vital_signs,
        status=c.status,
        version=c.version,
    )


def _transfer_to_dto(t: object) -> TransferDTO:
    from ..domain.tele_icu import CrossFacilityTransfer

    assert isinstance(t, CrossFacilityTransfer)
    return TransferDTO(
        transfer_id=t.transfer_id,
        organization_id=t.organization_id,
        patient_id=t.patient_id,
        patient_name=t.patient_name,
        patient_age=t.patient_age,
        patient_gender=t.patient_gender,
        from_facility_id=t.from_facility_id,
        from_facility_name=t.from_facility_name,
        to_facility_id=t.to_facility_id,
        to_facility_name=t.to_facility_name,
        risk_level=t.risk_level,
        diagnosis=t.diagnosis,
        transfer_reason=t.transfer_reason,
        status=t.status,
        version=t.version,
        eta_minutes=t.eta_minutes,
    )


def _handle_error(exc: Exception) -> JSONResponse:
    from ..application.tele_icu_service import TeleIcuConsultNotFoundError, TransferNotFoundError

    if isinstance(exc, (TeleIcuConsultNotFoundError, TransferNotFoundError)):
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": str(exc)})
    return JSONResponse(status_code=500, content={"error": "internal_error", "detail": str(exc)})


# ------------------------------------------------------------------
# 远程会诊
# ------------------------------------------------------------------


@router.post("/consults", status_code=201)
async def request_consult(
    body: RequestConsultRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """申请远程会诊。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService
    from ..domain.tele_icu import ISBARRecord

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    isbar = ISBARRecord(
        identification=body.isbar.identification,
        situation=body.isbar.situation,
        assessment=body.isbar.assessment,
        recommendation=body.isbar.recommendation,
    )
    consult = await service.request_consult(
        organization_id=actor.organization_id,
        requesting_facility_id=body.requesting_facility_id,
        requesting_facility_name=body.requesting_facility_name,
        requesting_doctor_id=body.requesting_doctor_id,
        requesting_doctor_name=body.requesting_doctor_name,
        requesting_dept=body.requesting_dept,
        receiving_facility_id=body.receiving_facility_id,
        receiving_facility_name=body.receiving_facility_name,
        patient_id=body.patient_id,
        patient_name=body.patient_name,
        patient_age=body.patient_age,
        patient_gender=body.patient_gender,
        bed_code=body.bed_code,
        primary_diagnosis=body.primary_diagnosis,
        isbar=isbar,
        clinical_summary=body.clinical_summary,
        vital_signs=body.vital_signs,
    )
    return JSONResponse(status_code=201, content=_consult_to_dto(consult).model_dump())


@router.get("/consults")
async def list_consults(
    request: Request,
    facility_id: str | None = Query(None),
    status: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """查询远程会诊列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService
    from ..domain.tele_icu import TeleIcuConsultStatus

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    status_enum = TeleIcuConsultStatus(status) if status else None
    consults = await service.list_consults(actor.organization_id, facility_id=facility_id, status=status_enum)
    return JSONResponse(content=ConsultListResponse(items=[_consult_to_dto(c) for c in consults]).model_dump())


@router.get("/consults/{consult_id}")
async def get_consult(
    consult_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取会诊详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    try:
        consult = await service.get_consult(consult_id, actor.organization_id)
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_consult_to_dto(consult).model_dump())


@router.post("/consults/{consult_id}/accept")
async def accept_consult(
    consult_id: str,
    body: AcceptConsultRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """接受会诊。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    try:
        consult = await service.accept_consult(
            consult_id,
            actor.organization_id,
            body.receiving_doctor_id,
            body.receiving_doctor_name,
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_consult_to_dto(consult).model_dump())


@router.post("/consults/{consult_id}/start")
async def start_consult(
    consult_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """开始会诊。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    try:
        consult = await service.start_consult(consult_id, actor.organization_id)
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_consult_to_dto(consult).model_dump())


@router.post("/consults/{consult_id}/complete")
async def complete_consult(
    consult_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """完成会诊。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    try:
        consult = await service.complete_consult(consult_id, actor.organization_id)
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_consult_to_dto(consult).model_dump())


# ------------------------------------------------------------------
# 跨院转诊
# ------------------------------------------------------------------


@router.post("/transfers", status_code=201)
async def request_transfer(
    body: RequestTransferRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """申请跨院转诊。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService
    from ..domain.tele_icu import TransferRiskLevel

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    transfer = await service.request_transfer(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        patient_name=body.patient_name,
        patient_age=body.patient_age,
        patient_gender=body.patient_gender,
        from_facility_id=body.from_facility_id,
        from_facility_name=body.from_facility_name,
        to_facility_id=body.to_facility_id,
        to_facility_name=body.to_facility_name,
        risk_level=TransferRiskLevel(body.risk_level),
        diagnosis=body.diagnosis,
        transfer_reason=body.transfer_reason,
        eta_minutes=body.eta_minutes,
    )
    return JSONResponse(status_code=201, content=_transfer_to_dto(transfer).model_dump())


@router.get("/transfers")
async def list_transfers(
    request: Request,
    facility_id: str | None = Query(None),
    status: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """查询跨院转诊列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService
    from ..domain.tele_icu import TransferStatus

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    status_enum = TransferStatus(status) if status else None
    transfers = await service.list_transfers(actor.organization_id, facility_id=facility_id, status=status_enum)
    return JSONResponse(content=TransferListResponse(items=[_transfer_to_dto(t) for t in transfers]).model_dump())


@router.post("/transfers/{transfer_id}/transition")
async def transition_transfer(
    transfer_id: str,
    body: TransitionTransferRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """转诊状态转换。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService
    from ..domain.tele_icu import TransferStatus

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    try:
        transfer = await service.transition_transfer(
            transfer_id,
            actor.organization_id,
            TransferStatus(body.target_status),
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_transfer_to_dto(transfer).model_dump())


# ------------------------------------------------------------------
# 院区状态
# ------------------------------------------------------------------


@router.post("/facilities", status_code=201)
async def update_facility_status(
    body: UpdateFacilityStatusRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """更新院区 ICU 状态。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    status = await service.update_facility_status(
        organization_id=actor.organization_id,
        facility_id=body.facility_id,
        facility_name=body.facility_name,
        icu_total_beds=body.icu_total_beds,
        icu_occupied_beds=body.icu_occupied_beds,
        critical_patients=body.critical_patients,
        experts_on_duty=body.experts_on_duty,
    )
    return JSONResponse(
        status_code=201,
        content=FacilityStatusDTO(
            facility_id=status.facility_id,
            facility_name=status.facility_name,
            icu_total_beds=status.icu_total_beds,
            icu_occupied_beds=status.icu_occupied_beds,
            icu_occupancy_rate=status.icu_occupancy_rate,
            critical_patients=status.critical_patients,
            experts_on_duty=status.experts_on_duty,
        ).model_dump(),
    )


@router.get("/facilities")
async def list_facilities(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取所有院区状态。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.tele_icu_service import TeleIcuService

    service: TeleIcuService = _get_service(request)  # type: ignore[assignment]
    facilities = await service.list_facilities(actor.organization_id)
    return JSONResponse(
        content=FacilityListResponse(
            items=[
                FacilityStatusDTO(
                    facility_id=f.facility_id,
                    facility_name=f.facility_name,
                    icu_total_beds=f.icu_total_beds,
                    icu_occupied_beds=f.icu_occupied_beds,
                    icu_occupancy_rate=f.icu_occupancy_rate,
                    critical_patients=f.critical_patients,
                    experts_on_duty=f.experts_on_duty,
                )
                for f in facilities
            ]
        ).model_dump()
    )
