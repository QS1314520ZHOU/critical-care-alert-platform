"""TDM 治疗药物监测 API Router。

端点：
- POST /api/v1/tdm/records — 创建记录
- GET /api/v1/tdm/records — 列表
- GET /api/v1/tdm/records/{record_id} — 详情
- POST /api/v1/tdm/records/{record_id}/action — 状态操作
- DELETE /api/v1/tdm/records/{record_id} — 删除
- POST /api/v1/tdm/schedules — 创建监测计划
- GET /api/v1/tdm/schedules — 计划列表
- GET /api/v1/tdm/schedules/{schedule_id} — 计划详情
- POST /api/v1/tdm/schedules/{schedule_id}/toggle — 激活/停用
- POST /api/v1/tdm/alerts — 创建告警
- GET /api/v1/tdm/alerts — 告警列表
- GET /api/v1/tdm/alerts/{alert_id} — 告警详情
- POST /api/v1/tdm/alerts/{alert_id}/acknowledge — 确认
- POST /api/v1/tdm/alerts/{alert_id}/resolve — 解决
- POST /api/v1/tdm/alerts/{alert_id}/dismiss — 驳回
- DELETE /api/v1/tdm/alerts/{alert_id} — 删除
- POST /api/v1/tdm/concentration-results — 创建浓度结果
- GET /api/v1/tdm/concentration-results/{record_id} — 记录的浓度结果
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.tdm_service import TdmService
from .deps import CurrentActor, get_current_actor
from .tdm_dto import (
    CreateConcentrationResultRequest,
    CreateTdmAlertRequest,
    CreateTdmRecordRequest,
    CreateTdmScheduleRequest,
    TdmAlertDTO,
    TdmAlertListDTO,
    TdmConcentrationResultDTO,
    TdmConcentrationResultListDTO,
    TdmErrorResponse,
    TdmRecordDTO,
    TdmRecordListDTO,
    TdmScheduleDTO,
    TdmScheduleListDTO,
    ToggleTdmScheduleRequest,
    UpdateTdmRecordStatusRequest,
)

router = APIRouter(prefix="/api/v1/tdm")


def _get_service(request: Request) -> TdmService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.tdm_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=TdmErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _record_to_dto(r: Any) -> TdmRecordDTO:
    return TdmRecordDTO(
        record_id=r.record_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        drug_name=r.drug_name,
        drug_code=r.drug_code,
        dosage=r.dosage,
        dosage_unit=r.dosage_unit,
        route=r.route,
        status=r.status.value,
        collection_time=r.collection_time.isoformat() if r.collection_time else None,
        analysis_time=r.analysis_time.isoformat() if r.analysis_time else None,
        notes=r.notes,
        created_by=r.created_by,
        created_at=r.created_at.isoformat(),
        updated_at=r.updated_at.isoformat(),
        version=r.version,
    )


def _schedule_to_dto(s: Any) -> TdmScheduleDTO:
    return TdmScheduleDTO(
        schedule_id=s.schedule_id,
        organization_id=s.organization_id,
        patient_id=s.patient_id,
        drug_name=s.drug_name,
        drug_code=s.drug_code,
        frequency=s.frequency.value,
        target_trough=s.target_trough,
        target_peak=s.target_peak,
        concentration_unit=s.concentration_unit,
        is_active=s.is_active,
        start_date=s.start_date.isoformat() if s.start_date else "",
        end_date=s.end_date.isoformat() if s.end_date else None,
        notes=s.notes,
        created_by=s.created_by,
        created_at=s.created_at.isoformat(),
        updated_at=s.updated_at.isoformat(),
        version=s.version,
    )


def _alert_to_dto(a: Any) -> TdmAlertDTO:
    return TdmAlertDTO(
        alert_id=a.alert_id,
        organization_id=a.organization_id,
        patient_id=a.patient_id,
        record_id=a.record_id,
        drug_name=a.drug_name,
        severity=a.severity.value,
        message=a.message,
        measured_value=a.measured_value,
        target_range_low=a.target_range_low,
        target_range_high=a.target_range_high,
        concentration_unit=a.concentration_unit,
        status=a.status.value,
        acknowledged_by=a.acknowledged_by,
        resolved_by=a.resolved_by,
        resolved_at=a.resolved_at.isoformat() if a.resolved_at else None,
        created_at=a.created_at.isoformat(),
        version=a.version,
    )


def _result_to_dto(r: Any) -> TdmConcentrationResultDTO:
    return TdmConcentrationResultDTO(
        result_id=r.result_id,
        record_id=r.record_id,
        organization_id=r.organization_id,
        drug_name=r.drug_name,
        concentration=r.concentration,
        concentration_unit=r.concentration_unit,
        sample_type=r.sample_type,
        reference_range_low=r.reference_range_low,
        reference_range_high=r.reference_range_high,
        is_within_range=r.is_within_range,
        analysis_method=r.analysis_method,
        created_at=r.created_at.isoformat(),
    )


# ------------------------------------------------------------------
# TDM Record CRUD
# ------------------------------------------------------------------


@router.post("/records", response_model=TdmRecordDTO)
async def create_record(
    request: Request,
    body: CreateTdmRecordRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmRecordDTO | JSONResponse:
    """创建 TDM 记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.create_record(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        drug_name=body.drug_name,
        drug_code=body.drug_code,
        dosage=body.dosage,
        dosage_unit=body.dosage_unit,
        route=body.route,
        notes=body.notes,
        created_by=actor.actor_id,
    )
    return _record_to_dto(record)


@router.get("/records", response_model=TdmRecordListDTO)
async def list_records(
    request: Request,
    patient_id: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmRecordListDTO | JSONResponse:
    """列出 TDM 记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_records(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return TdmRecordListDTO(
        items=[_record_to_dto(r) for r in items],
        total_count=total,
    )


@router.get("/records/{record_id}", response_model=TdmRecordDTO)
async def get_record(
    request: Request,
    record_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmRecordDTO | JSONResponse:
    """获取 TDM 记录详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.get_record(actor.organization_id, record_id)
    if record is None:
        return _error(404, "记录不存在")
    return _record_to_dto(record)


@router.put("/records/{record_id}/status", response_model=TdmRecordDTO)
async def update_record_status(
    request: Request,
    record_id: str,
    body: UpdateTdmRecordStatusRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmRecordDTO | JSONResponse:
    """更新 TDM 记录状态。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        record = await svc.update_record_status(
            organization_id=actor.organization_id,
            record_id=record_id,
            action=body.action,
        )
        if record is None:
            return _error(404, "记录不存在")
        return _record_to_dto(record)
    except ValueError as e:
        return _error(400, str(e))


@router.delete("/records/{record_id}")
async def delete_record(
    request: Request,
    record_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除 TDM 记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_record(actor.organization_id, record_id)
    if not deleted:
        return _error(404, "记录不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# TDM Schedule CRUD
# ------------------------------------------------------------------


@router.post("/schedules", response_model=TdmScheduleDTO)
async def create_schedule(
    request: Request,
    body: CreateTdmScheduleRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmScheduleDTO | JSONResponse:
    """创建 TDM 监测计划。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    schedule = await svc.create_schedule(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        drug_name=body.drug_name,
        drug_code=body.drug_code,
        frequency=body.frequency,
        target_trough=body.target_trough,
        target_peak=body.target_peak,
        concentration_unit=body.concentration_unit,
        notes=body.notes,
        created_by=actor.actor_id,
    )
    return _schedule_to_dto(schedule)


@router.get("/schedules", response_model=TdmScheduleListDTO)
async def list_schedules(
    request: Request,
    patient_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmScheduleListDTO | JSONResponse:
    """列出 TDM 监测计划。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_schedules(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        limit=limit,
        offset=offset,
    )
    return TdmScheduleListDTO(
        items=[_schedule_to_dto(s) for s in items],
        total_count=total,
    )


@router.get("/schedules/{schedule_id}", response_model=TdmScheduleDTO)
async def get_schedule(
    request: Request,
    schedule_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmScheduleDTO | JSONResponse:
    """获取 TDM 监测计划详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    schedule = await svc.get_schedule(actor.organization_id, schedule_id)
    if schedule is None:
        return _error(404, "监测计划不存在")
    return _schedule_to_dto(schedule)


@router.put("/schedules/{schedule_id}/toggle", response_model=TdmScheduleDTO)
async def toggle_schedule(
    request: Request,
    schedule_id: str,
    body: ToggleTdmScheduleRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmScheduleDTO | JSONResponse:
    """激活或停用 TDM 监测计划。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        schedule = await svc.toggle_schedule(
            organization_id=actor.organization_id,
            schedule_id=schedule_id,
            activate=body.activate,
        )
        if schedule is None:
            return _error(404, "监测计划不存在")
        return _schedule_to_dto(schedule)
    except ValueError as e:
        return _error(400, str(e))


@router.delete("/schedules/{schedule_id}")
async def delete_schedule(
    request: Request,
    schedule_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除 TDM 监测计划。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_schedule(actor.organization_id, schedule_id)
    if not deleted:
        return _error(404, "监测计划不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# TDM Alert CRUD
# ------------------------------------------------------------------


@router.post("/alerts", response_model=TdmAlertDTO)
async def create_alert(
    request: Request,
    body: CreateTdmAlertRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmAlertDTO | JSONResponse:
    """创建 TDM 告警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    alert = await svc.create_alert(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        record_id=body.record_id,
        drug_name=body.drug_name,
        severity=body.severity,
        message=body.message,
        measured_value=body.measured_value,
        target_range_low=body.target_range_low,
        target_range_high=body.target_range_high,
        concentration_unit=body.concentration_unit,
    )
    return _alert_to_dto(alert)


@router.get("/alerts", response_model=TdmAlertListDTO)
async def list_alerts(
    request: Request,
    patient_id: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmAlertListDTO | JSONResponse:
    """列出 TDM 告警。"""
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
    return TdmAlertListDTO(
        items=[_alert_to_dto(a) for a in items],
        total_count=total,
    )


@router.get("/alerts/{alert_id}", response_model=TdmAlertDTO)
async def get_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmAlertDTO | JSONResponse:
    """获取 TDM 告警详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    alert = await svc.get_alert(actor.organization_id, alert_id)
    if alert is None:
        return _error(404, "告警不存在")
    return _alert_to_dto(alert)


@router.put("/alerts/{alert_id}/acknowledge", response_model=TdmAlertDTO)
async def acknowledge_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmAlertDTO | JSONResponse:
    """确认 TDM 告警。"""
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
            return _error(404, "告警不存在")
        return _alert_to_dto(alert)
    except ValueError as e:
        return _error(400, str(e))


@router.put("/alerts/{alert_id}/resolve", response_model=TdmAlertDTO)
async def resolve_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmAlertDTO | JSONResponse:
    """解决 TDM 告警。"""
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
            return _error(404, "告警不存在")
        return _alert_to_dto(alert)
    except ValueError as e:
        return _error(400, str(e))


@router.put("/alerts/{alert_id}/dismiss", response_model=TdmAlertDTO)
async def dismiss_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmAlertDTO | JSONResponse:
    """驳回 TDM 告警。"""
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
            return _error(404, "告警不存在")
        return _alert_to_dto(alert)
    except ValueError as e:
        return _error(400, str(e))


@router.delete("/alerts/{alert_id}")
async def delete_alert(
    request: Request,
    alert_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除 TDM 告警。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_alert(actor.organization_id, alert_id)
    if not deleted:
        return _error(404, "告警不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Concentration Results
# ------------------------------------------------------------------


@router.post("/concentration-results", response_model=TdmConcentrationResultDTO)
async def create_concentration_result(
    request: Request,
    body: CreateConcentrationResultRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmConcentrationResultDTO | JSONResponse:
    """创建浓度检测结果。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    result = await svc.create_concentration_result(
        organization_id=actor.organization_id,
        record_id=body.record_id,
        drug_name=body.drug_name,
        concentration=body.concentration,
        concentration_unit=body.concentration_unit,
        sample_type=body.sample_type,
        reference_range_low=body.reference_range_low,
        reference_range_high=body.reference_range_high,
        analysis_method=body.analysis_method,
    )
    return _result_to_dto(result)


@router.get("/concentration-results", response_model=TdmConcentrationResultListDTO)
async def list_concentration_results(
    request: Request,
    record_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TdmConcentrationResultListDTO | JSONResponse:
    """列出记录的浓度检测结果。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items = await svc.list_concentration_results(
        organization_id=actor.organization_id,
        record_id=record_id,
    )
    return TdmConcentrationResultListDTO(
        items=[_result_to_dto(r) for r in items],
    )



