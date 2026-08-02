"""实时监测大屏 API 路由。

Router 只依赖 MonitoringQueryProtocol。
服务缺失时返回 500 明确配置错误，不回退。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.monitoring_query_service import (
    MonitoringEvent,
    MonitoringPatientCard,
    MonitoringQueryProtocol,
    MonitoringSummary,
)
from .deps import AppState, CurrentActor, get_current_actor
from .monitoring_dto import (
    MonitoringDashboardResponseDTO,
    MonitoringEventDTO,
    MonitoringPatientCardDTO,
    MonitoringSummaryDTO,
)

router = APIRouter(prefix="/api/v1/monitoring")


def _get_state(request: Request):
    return request.app.state.app_state


def _error_response(status_code: int, error: str, detail: str = "") -> JSONResponse:
    content: dict[str, str] = {"error": error}
    if detail:
        content["detail"] = detail
    return JSONResponse(status_code=status_code, content=content)


def _get_monitoring_service(state: AppState) -> MonitoringQueryProtocol:
    """获取监测查询服务。缺失时抛出异常，不回退。"""
    service = getattr(state, "monitoring_query_service", None)
    if service is None:
        raise RuntimeError(
            "monitoring_query_service not configured. Integration must set state.monitoring_query_service."
        )
    return service


# ---------------------------------------------------------------------------
# DTO conversion
# ---------------------------------------------------------------------------


def _summary_to_dto(s: MonitoringSummary) -> MonitoringSummaryDTO:
    return MonitoringSummaryDTO(
        total_monitored_patients=s.total_monitored_patients,
        high_risk_count=s.high_risk_count,
        medium_risk_count=s.medium_risk_count,
        low_risk_count=s.low_risk_count,
        unknown_risk_count=s.unknown_risk_count,
        open_event_count=s.open_event_count,
        unacknowledged_event_count=s.unacknowledged_event_count,
        assigned_task_count=s.assigned_task_count,
        near_due_task_count=s.near_due_task_count,
        overdue_task_count=s.overdue_task_count,
        stale_data_count=s.stale_data_count,
        generated_at=s.generated_at,
    )


def _event_to_dto(e: MonitoringEvent) -> MonitoringEventDTO:
    return MonitoringEventDTO(
        event_id=e.event_id,
        event_type=e.event_type,
        severity=e.severity,
        status=e.status,
        risk_score=e.risk_score,
    )


def _card_to_dto(c: MonitoringPatientCard) -> MonitoringPatientCardDTO:
    return MonitoringPatientCardDTO(
        patient_id=c.patient_id,
        display_code=c.display_code,
        encounter_id=c.encounter_id,
        facility_id=c.facility_id,
        ward=c.ward,
        bed=c.bed,
        risk_level=c.risk_level,
        latest_score=c.latest_score,
        trend=c.trend,
        latest_clinical_time=c.latest_clinical_time,
        freshness=c.freshness,
        active_event_count=c.active_event_count,
        event_status=c.event_status,
        has_unacknowledged=c.has_unacknowledged,
        pending_task_count=c.pending_task_count,
        overdue_task_count=c.overdue_task_count,
        allowed_actions=list(c.allowed_actions),
        data_quality_status=c.data_quality_status,
        events=[_event_to_dto(e) for e in c.events],
        detail_url=c.detail_url,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/summary")
async def get_monitoring_summary(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    try:
        service = _get_monitoring_service(state)
    except RuntimeError as e:
        return _error_response(500, "service_not_configured", str(e))
    try:
        summary = await service.get_summary(
            organization_id=actor.organization_id,
            facility_id=actor.facility_id,
        )
    except Exception:
        return _error_response(500, "query_error", "数据查询失败")
    return JSONResponse(content=_summary_to_dto(summary).model_dump())


@router.get("/dashboard")
async def get_monitoring_dashboard(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    ward: str | None = Query(None, description="病区筛选"),
    risk_level: str | None = Query(None, description="风险等级: high/medium/low/unknown"),
    event_status: str | None = Query(None, description="事件状态筛选"),
    freshness: str | None = Query(None, description="新鲜度: fresh/delayed/stale/unknown"),
    sort_by: str = Query("risk", description="排序: risk/score/updated"),
    sort_order: str = Query("desc", description="方向: asc/desc"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
) -> JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor

    valid_sort_by = {"risk", "score", "updated"}
    if sort_by not in valid_sort_by:
        return _error_response(422, "invalid_param", f"sort_by must be one of: {', '.join(sorted(valid_sort_by))}")
    valid_sort_order = {"asc", "desc"}
    if sort_order not in valid_sort_order:
        valid = ", ".join(sorted(valid_sort_order))
        return _error_response(422, "invalid_param", f"sort_order must be one of: {valid}")
    valid_risk = {"high", "medium", "low", "unknown"}
    if risk_level is not None and risk_level not in valid_risk:
        return _error_response(422, "invalid_param", f"risk_level must be one of: {', '.join(sorted(valid_risk))}")
    valid_freshness = {"fresh", "delayed", "stale", "unknown"}
    if freshness is not None and freshness not in valid_freshness:
        return _error_response(422, "invalid_param", f"freshness must be one of: {', '.join(sorted(valid_freshness))}")

    state = _get_state(request)
    try:
        service = _get_monitoring_service(state)
    except RuntimeError as e:
        return _error_response(500, "service_not_configured", str(e))
    try:
        result = await service.get_dashboard(
            organization_id=actor.organization_id,
            facility_id=actor.facility_id,
            ward=ward,
            risk_level=risk_level,
            event_status=event_status,
            freshness=freshness,
            sort_by=sort_by,
            sort_order=sort_order,
            page=page,
            page_size=page_size,
        )
    except Exception:
        return _error_response(500, "query_error", "数据查询失败")

    return JSONResponse(
        content=MonitoringDashboardResponseDTO(
            summary=_summary_to_dto(result.summary),
            patients=[_card_to_dto(c) for c in result.patients],
            total=result.total,
            page=result.page,
            page_size=result.page_size,
            total_pages=result.total_pages,
            wards=list(result.wards),
        ).model_dump()
    )
