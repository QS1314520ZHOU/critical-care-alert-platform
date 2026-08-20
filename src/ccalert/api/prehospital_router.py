"""院前急救衔接 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from .deps import CurrentActor, get_current_actor
from .prehospital_dto import (
    AddAlertRequest,
    CheckItemRequest,
    ChecklistItemDTO,
    CreatePrehospitalCaseRequest,
    PrehospitalAlertDTO,
    PrehospitalCaseDTO,
    PrehospitalCaseListResponse,
    PrehospitalStatsDTO,
    TransferChecklistDTO,
    TransitionCaseRequest,
)

router = APIRouter(prefix="/api/v1/prehospital", tags=["prehospital"])


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _get_service(request: Request) -> object:
    """Get PrehospitalService from app state."""
    from ..application.prehospital_service import PrehospitalService

    state = _get_state(request)
    return PrehospitalService(
        case_repo=state.prehospital_case_repo,  # type: ignore[attr-defined]
        clock=state.clock,  # type: ignore[attr-defined]
    )


def _alert_to_dto(a: object) -> PrehospitalAlertDTO:
    from ..domain.prehospital import PrehospitalAlert

    assert isinstance(a, PrehospitalAlert)
    return PrehospitalAlertDTO(
        alert_id=a.alert_id,
        case_id=a.case_id,
        severity=a.severity,
        title=a.title,
        detail=a.detail,
        source=a.source,
    )


def _checklist_to_dto(cl: object) -> TransferChecklistDTO | None:
    from ..domain.prehospital import TransferChecklist

    if cl is None:
        return None
    assert isinstance(cl, TransferChecklist)
    return TransferChecklistDTO(
        checklist_id=cl.checklist_id,
        case_id=cl.case_id,
        items=[
            ChecklistItemDTO(
                item_id=i.item_id,
                label=i.label,
                status=i.status,
                checked_by=i.checked_by,
            )
            for i in cl.items
        ],
    )


def _case_to_dto(c: object) -> PrehospitalCaseDTO:
    from ..domain.prehospital import PrehospitalCase

    assert isinstance(c, PrehospitalCase)
    return PrehospitalCaseDTO(
        case_id=c.case_id,
        organization_id=c.organization_id,
        patient_id=c.patient_id,
        patient_name=c.patient_name,
        patient_age=c.patient_age,
        patient_gender=c.patient_gender,
        chief_complaint=c.chief_complaint,
        ambulance_plate=c.ambulance_plate,
        ambulance_type=c.ambulance_type,
        distance_km=c.distance_km,
        eta_minutes=c.eta_minutes,
        diagnosis=c.diagnosis,
        vital_signs=c.vital_signs,
        ecg_findings=c.ecg_findings,
        medications_given=c.medications_given,
        interventions=c.interventions,
        target_dept=c.target_dept,
        target_bed=c.target_bed,
        status=c.status,
        version=c.version,
        alerts=[_alert_to_dto(a) for a in c.alerts],
        checklist=_checklist_to_dto(c.checklist),
        rrt_call_id=c.rrt_call_id,
    )


def _handle_error(exc: Exception) -> JSONResponse:
    from ..application.prehospital_service import PrehospitalCaseNotFoundError

    if isinstance(exc, PrehospitalCaseNotFoundError):
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": str(exc)})
    return JSONResponse(status_code=500, content={"error": "internal_error", "detail": str(exc)})


# ------------------------------------------------------------------
# 创建
# ------------------------------------------------------------------


@router.post("/cases", status_code=201)
async def create_case(
    body: CreatePrehospitalCaseRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """创建院前急救病例。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.prehospital_service import PrehospitalService
    from ..domain.prehospital import AmbulanceType

    service: PrehospitalService = _get_service(request)  # type: ignore[assignment]
    case = await service.create_case(
        organization_id=actor.organization_id,
        patient_name=body.patient_name,
        chief_complaint=body.chief_complaint,
        ambulance_plate=body.ambulance_plate,
        ambulance_type=AmbulanceType(body.ambulance_type),
        distance_km=body.distance_km,
        eta_minutes=body.eta_minutes,
        diagnosis=body.diagnosis,
        vital_signs=body.vital_signs,
        ecg_findings=body.ecg_findings,
        medications_given=body.medications_given,
        interventions=body.interventions,
        target_dept=body.target_dept,
        patient_id=body.patient_id,
        patient_age=body.patient_age,
        patient_gender=body.patient_gender,
    )
    return JSONResponse(status_code=201, content=_case_to_dto(case).model_dump())


# ------------------------------------------------------------------
# 列表与统计
# ------------------------------------------------------------------


@router.get("/cases")
async def list_cases(
    request: Request,
    status: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """查询活跃病例列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.prehospital_service import PrehospitalService
    from ..domain.prehospital import PrehospitalCaseStatus

    service: PrehospitalService = _get_service(request)  # type: ignore[assignment]
    status_enum = PrehospitalCaseStatus(status) if status else None
    cases = await service.list_active_cases(actor.organization_id, status=status_enum)
    return JSONResponse(content=PrehospitalCaseListResponse(items=[_case_to_dto(c) for c in cases]).model_dump())


@router.get("/cases/stats")
async def get_stats(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取统计数据。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.prehospital_service import PrehospitalService

    service: PrehospitalService = _get_service(request)  # type: ignore[assignment]
    stats = await service.get_stats(actor.organization_id)
    return JSONResponse(content=PrehospitalStatsDTO(**stats).model_dump())


# ------------------------------------------------------------------
# 详情
# ------------------------------------------------------------------


@router.get("/cases/{case_id}")
async def get_case(
    case_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取病例详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.prehospital_service import PrehospitalService

    service: PrehospitalService = _get_service(request)  # type: ignore[assignment]
    try:
        case = await service.get_case(case_id, actor.organization_id)
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_case_to_dto(case).model_dump())


# ------------------------------------------------------------------
# 状态流转
# ------------------------------------------------------------------


@router.post("/cases/{case_id}/transition")
async def transition_case(
    case_id: str,
    body: TransitionCaseRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """状态转换。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.prehospital_service import PrehospitalService
    from ..domain.prehospital import PrehospitalCaseStatus

    service: PrehospitalService = _get_service(request)  # type: ignore[assignment]
    try:
        case = await service.transition(
            case_id,
            actor.organization_id,
            PrehospitalCaseStatus(body.target_status),
            expected_version=body.expected_version,
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_case_to_dto(case).model_dump())


# ------------------------------------------------------------------
# 预警
# ------------------------------------------------------------------


@router.post("/cases/{case_id}/alerts", status_code=201)
async def add_alert(
    case_id: str,
    body: AddAlertRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """添加院前预警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.prehospital_service import PrehospitalService
    from ..domain.prehospital import AlertSeverity

    service: PrehospitalService = _get_service(request)  # type: ignore[assignment]
    try:
        case = await service.add_alert(
            case_id,
            actor.organization_id,
            severity=AlertSeverity(body.severity),
            title=body.title,
            detail=body.detail,
            source=body.source,
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(status_code=201, content=_case_to_dto(case).model_dump())


# ------------------------------------------------------------------
# 转运清单
# ------------------------------------------------------------------


@router.post("/cases/{case_id}/checklist/check")
async def check_item(
    case_id: str,
    body: CheckItemRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """勾选转运清单项。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.prehospital_service import PrehospitalService

    service: PrehospitalService = _get_service(request)  # type: ignore[assignment]
    try:
        case = await service.check_item(
            case_id,
            actor.organization_id,
            body.item_id,
            checked_by=actor.actor_id,
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_case_to_dto(case).model_dump())
