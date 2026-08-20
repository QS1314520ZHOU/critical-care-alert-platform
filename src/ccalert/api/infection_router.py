"""医院感染管理 API Router。

端点：
- POST /api/v1/infection/cases — 创建感染病例
- GET /api/v1/infection/cases — 列表
- GET /api/v1/infection/cases/{case_id} — 详情
- POST /api/v1/infection/cases/{case_id}/action — 状态操作
- DELETE /api/v1/infection/cases/{case_id} — 删除
- POST /api/v1/infection/alerts — 创建告警
- GET /api/v1/infection/alerts — 列表
- GET /api/v1/infection/alerts/{alert_id} — 详情
- POST /api/v1/infection/alerts/{alert_id}/acknowledge — 确认
- POST /api/v1/infection/alerts/{alert_id}/resolve — 解决
- POST /api/v1/infection/alerts/{alert_id}/dismiss — 驳回
- DELETE /api/v1/infection/alerts/{alert_id} — 删除
- POST /api/v1/infection/antibiotics — 创建抗菌药物记录
- GET /api/v1/infection/antibiotics — 列表
- GET /api/v1/infection/antibiotics/{antibiotic_id} — 详情
- POST /api/v1/infection/antibiotics/{antibiotic_id}/stop — 停止
- POST /api/v1/infection/antibiotics/{antibiotic_id}/de-escalate — 降阶梯
- DELETE /api/v1/infection/antibiotics/{antibiotic_id} — 删除
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.infection_service import InfectionService
from .deps import CurrentActor, get_current_actor
from .infection_dto import (
    AntibioticRecordDTO,
    AntibioticRecordListDTO,
    CreateAntibioticRecordRequest,
    CreateInfectionAlertRequest,
    CreateInfectionCaseRequest,
    InfectionAlertDTO,
    InfectionAlertListDTO,
    InfectionCaseDTO,
    InfectionCaseListDTO,
    InfectionErrorResponse,
    UpdateInfectionCaseStatusRequest,
)

router = APIRouter(prefix="/api/v1/infection")


def _get_service(request: Request) -> InfectionService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.infection_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=InfectionErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _case_to_dto(c: Any) -> InfectionCaseDTO:
    return InfectionCaseDTO(
        case_id=c.case_id,
        organization_id=c.organization_id,
        patient_id=c.patient_id,
        encounter_id=c.encounter_id,
        infection_type=c.infection_type.value,
        infection_site=c.infection_site,
        pathogen=c.pathogen,
        pathogen_code=c.pathogen_code,
        is_multiresistant=c.is_multiresistant,
        status=c.status.value,
        onset_time=c.onset_time.isoformat() if c.onset_time else None,
        confirmed_time=c.confirmed_time.isoformat() if c.confirmed_time else None,
        resolved_time=c.resolved_time.isoformat() if c.resolved_time else None,
        notes=c.notes,
        created_by=c.created_by,
        created_at=c.created_at.isoformat(),
        updated_at=c.updated_at.isoformat(),
        version=c.version,
    )


def _alert_to_dto(a: Any) -> InfectionAlertDTO:
    return InfectionAlertDTO(
        alert_id=a.alert_id,
        organization_id=a.organization_id,
        patient_id=a.patient_id,
        case_id=a.case_id,
        severity=a.severity.value,
        message=a.message,
        status=a.status.value,
        acknowledged_by=a.acknowledged_by,
        resolved_by=a.resolved_by,
        resolved_at=a.resolved_at.isoformat() if a.resolved_at else None,
        created_at=a.created_at.isoformat(),
        version=a.version,
    )


def _antibiotic_to_dto(a: Any) -> AntibioticRecordDTO:
    return AntibioticRecordDTO(
        antibiotic_id=a.antibiotic_id,
        organization_id=a.organization_id,
        patient_id=a.patient_id,
        encounter_id=a.encounter_id,
        case_id=a.case_id,
        drug_name=a.drug_name,
        drug_code=a.drug_code,
        dose=a.dose,
        dose_unit=a.dose_unit,
        route=a.route.value,
        frequency=a.frequency,
        start_time=a.start_time.isoformat(),
        end_time=a.end_time.isoformat() if a.end_time else None,
        is_prophylactic=a.is_prophylactic,
        reason=a.reason,
        culture_result=a.culture_result,
        de_escalated=a.de_escalated,
        notes=a.notes,
        prescribed_by=a.prescribed_by,
        created_at=a.created_at.isoformat(),
        updated_at=a.updated_at.isoformat(),
        version=a.version,
    )


# ------------------------------------------------------------------
# Infection Case CRUD
# ------------------------------------------------------------------


@router.post("/cases", response_model=InfectionCaseDTO)
async def create_case(
    request: Request,
    body: CreateInfectionCaseRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionCaseDTO | JSONResponse:
    """创建感染病例。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    case = await svc.create_case(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        infection_type=body.infection_type,
        infection_site=body.infection_site,
        pathogen=body.pathogen,
        pathogen_code=body.pathogen_code,
        is_multiresistant=body.is_multiresistant,
        notes=body.notes,
        created_by=actor.actor_id,
    )
    return _case_to_dto(case)


@router.get("/cases", response_model=InfectionCaseListDTO)
async def list_cases(
    request: Request,
    patient_id: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionCaseListDTO | JSONResponse:
    """列出感染病例。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_cases(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return InfectionCaseListDTO(
        items=[_case_to_dto(c) for c in items],
        total_count=total,
    )


@router.get("/cases/{case_id}", response_model=InfectionCaseDTO)
async def get_case(
    request: Request,
    case_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionCaseDTO | JSONResponse:
    """获取感染病例详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    case = await svc.get_case(actor.organization_id, case_id)
    if case is None:
        return _error(404, "感染病例不存在")
    return _case_to_dto(case)


@router.put("/cases/{case_id}/status", response_model=InfectionCaseDTO)
async def update_case_status(
    request: Request,
    case_id: str,
    body: UpdateInfectionCaseStatusRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionCaseDTO | JSONResponse:
    """更新感染病例状态。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        case = await svc.update_case_status(
            organization_id=actor.organization_id,
            case_id=case_id,
            action=body.action,
        )
        if case is None:
            return _error(404, "感染病例不存在")
        return _case_to_dto(case)
    except ValueError as e:
        return _error(400, str(e))


@router.delete("/cases/{case_id}")
async def delete_case(
    request: Request,
    case_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除感染病例。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_case(actor.organization_id, case_id)
    if not deleted:
        return _error(404, "感染病例不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Infection Alert CRUD
# ------------------------------------------------------------------


@router.post("/alerts", response_model=InfectionAlertDTO)
async def create_alert(
    request: Request,
    body: CreateInfectionAlertRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionAlertDTO | JSONResponse:
    """创建感染告警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    alert = await svc.create_alert(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        case_id=body.case_id,
        severity=body.severity,
        message=body.message,
    )
    return _alert_to_dto(alert)


@router.get("/alerts", response_model=InfectionAlertListDTO)
async def list_alerts(
    request: Request,
    patient_id: str,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionAlertListDTO | JSONResponse:
    """列出感染告警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_alerts(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return InfectionAlertListDTO(
        items=[_alert_to_dto(a) for a in items],
        total_count=total,
    )


@router.get("/alerts/{alert_id}", response_model=InfectionAlertDTO)
async def get_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionAlertDTO | JSONResponse:
    """获取感染告警详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    alert = await svc.get_alert(actor.organization_id, alert_id)
    if alert is None:
        return _error(404, "感染告警不存在")
    return _alert_to_dto(alert)


@router.api_route("/alerts/{alert_id}/acknowledge", methods=["POST", "PUT"], response_model=InfectionAlertDTO)
async def acknowledge_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionAlertDTO | JSONResponse:
    """确认感染告警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        alert = await svc.acknowledge_alert(
            organization_id=actor.organization_id,
            alert_id=alert_id,
            actor_id=actor.actor_id,
        )
        if alert is None:
            return _error(404, "感染告警不存在")
        return _alert_to_dto(alert)
    except ValueError as e:
        return _error(400, str(e))


@router.api_route("/alerts/{alert_id}/resolve", methods=["POST", "PUT"], response_model=InfectionAlertDTO)
async def resolve_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionAlertDTO | JSONResponse:
    """解决感染告警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        alert = await svc.resolve_alert(
            organization_id=actor.organization_id,
            alert_id=alert_id,
            actor_id=actor.actor_id,
        )
        if alert is None:
            return _error(404, "感染告警不存在")
        return _alert_to_dto(alert)
    except ValueError as e:
        return _error(400, str(e))


@router.api_route("/alerts/{alert_id}/dismiss", methods=["POST", "PUT"], response_model=InfectionAlertDTO)
async def dismiss_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InfectionAlertDTO | JSONResponse:
    """驳回感染告警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        alert = await svc.dismiss_alert(
            organization_id=actor.organization_id,
            alert_id=alert_id,
            actor_id=actor.actor_id,
        )
        if alert is None:
            return _error(404, "感染告警不存在")
        return _alert_to_dto(alert)
    except ValueError as e:
        return _error(400, str(e))


@router.delete("/alerts/{alert_id}")
async def delete_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除感染告警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_alert(actor.organization_id, alert_id)
    if not deleted:
        return _error(404, "感染告警不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Antibiotic Record CRUD
# ------------------------------------------------------------------


@router.post("/antibiotics", response_model=AntibioticRecordDTO)
async def create_antibiotic_record(
    request: Request,
    body: CreateAntibioticRecordRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AntibioticRecordDTO | JSONResponse:
    """创建抗菌药物记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.create_antibiotic_record(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        drug_name=body.drug_name,
        drug_code=body.drug_code,
        dose=body.dose,
        dose_unit=body.dose_unit,
        route=body.route,
        frequency=body.frequency,
        is_prophylactic=body.is_prophylactic,
        reason=body.reason,
        case_id=body.case_id,
        prescribed_by=actor.actor_id,
    )
    return _antibiotic_to_dto(record)


@router.get("/antibiotics", response_model=AntibioticRecordListDTO)
async def list_antibiotic_records(
    request: Request,
    patient_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AntibioticRecordListDTO | JSONResponse:
    """列出抗菌药物记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_antibiotic_records(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        limit=limit,
        offset=offset,
    )
    return AntibioticRecordListDTO(
        items=[_antibiotic_to_dto(a) for a in items],
        total_count=total,
    )


@router.get("/antibiotics/{antibiotic_id}", response_model=AntibioticRecordDTO)
async def get_antibiotic_record(
    request: Request,
    antibiotic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AntibioticRecordDTO | JSONResponse:
    """获取抗菌药物记录详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.get_antibiotic_record(actor.organization_id, antibiotic_id)
    if record is None:
        return _error(404, "抗菌药物记录不存在")
    return _antibiotic_to_dto(record)


@router.api_route("/antibiotics/{antibiotic_id}/stop", methods=["POST", "PUT"], response_model=AntibioticRecordDTO)
async def stop_antibiotic(
    request: Request,
    antibiotic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AntibioticRecordDTO | JSONResponse:
    """停止抗菌药物。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        record = await svc.stop_antibiotic(
            organization_id=actor.organization_id,
            antibiotic_id=antibiotic_id,
        )
        if record is None:
            return _error(404, "抗菌药物记录不存在")
        return _antibiotic_to_dto(record)
    except ValueError as e:
        return _error(400, str(e))


@router.api_route(
    "/antibiotics/{antibiotic_id}/de-escalate",
    methods=["POST", "PUT"],
    response_model=AntibioticRecordDTO,
)
async def de_escalate_antibiotic(
    request: Request,
    antibiotic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AntibioticRecordDTO | JSONResponse:
    """降阶梯治疗。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        record = await svc.de_escalate_antibiotic(
            organization_id=actor.organization_id,
            antibiotic_id=antibiotic_id,
        )
        if record is None:
            return _error(404, "抗菌药物记录不存在")
        return _antibiotic_to_dto(record)
    except ValueError as e:
        return _error(400, str(e))


@router.delete("/antibiotics/{antibiotic_id}")
async def delete_antibiotic_record(
    request: Request,
    antibiotic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除抗菌药物记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_antibiotic_record(actor.organization_id, antibiotic_id)
    if not deleted:
        return _error(404, "抗菌药物记录不存在")
    return JSONResponse(content={"deleted": True})


