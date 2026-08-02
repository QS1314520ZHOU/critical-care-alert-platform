"""实时监测大屏 API 路由。

匹配前端 9993dc0 契约。
Router 只依赖 MonitoringQueryProtocol，不判断后端类型。
organization 来自 CurrentActor，不从客户端传入。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.monitoring_query_service import (
    MemoryMonitoringQueryService,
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


def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _error_response(status_code: int, error: str, detail: str = "") -> JSONResponse:
    """Return a safe error response without stack traces."""
    content: dict[str, str] = {"error": error}
    if detail:
        content["detail"] = detail
    return JSONResponse(status_code=status_code, content=content)


# ---------------------------------------------------------------------------
# DTO conversion helpers
# ---------------------------------------------------------------------------


def _summary_to_dto(summary: MonitoringSummary) -> MonitoringSummaryDTO:
    """Convert MonitoringSummary dataclass to DTO."""
    return MonitoringSummaryDTO(
        patient_count=summary.patient_count,
        high_risk_count=summary.high_risk_count,
        medium_risk_count=summary.medium_risk_count,
        low_risk_count=summary.low_risk_count,
        open_event_count=summary.open_event_count,
        unconfirmed_event_count=summary.unconfirmed_event_count,
        due_soon_task_count=summary.due_soon_task_count,
        overdue_task_count=summary.overdue_task_count,
        data_interrupted_count=summary.data_interrupted_count,
    )


def _event_to_dto(event: MonitoringEvent) -> MonitoringEventDTO:
    """Convert MonitoringEvent dataclass to DTO."""
    return MonitoringEventDTO(
        event_id=event.event_id,
        event_type=event.event_type,
        severity=event.severity,
        status=event.status,
    )


def _card_to_dto(card: MonitoringPatientCard) -> MonitoringPatientCardDTO:
    """Convert MonitoringPatientCard dataclass to DTO."""
    return MonitoringPatientCardDTO(
        patient_id=card.patient_id,
        encounter_id=card.encounter_id,
        dept_code=card.dept_code,
        bed_code=card.bed_code,
        risk_level=card.risk_level,
        active_event_count=card.active_event_count,
        has_unconfirmed=card.has_unconfirmed,
        data_quality_status=card.data_quality_status,
        freshness=card.freshness,
        events=[_event_to_dto(e) for e in card.events],
    )


# ---------------------------------------------------------------------------
# Service factory (集成 AI 可通过 AppState 注入)
# ---------------------------------------------------------------------------


def _get_monitoring_service(state: AppState) -> MonitoringQueryProtocol:
    """获取监测查询服务。

    优先使用 AppState 中的注入实现。
    如果未注入，创建 Memory 默认实现。
    集成 AI 应在 AppState._init_services() 中注入正确的实现。
    """
    # Check if a monitoring service was injected into AppState
    injected = getattr(state, "monitoring_query_service", None)
    if injected is not None and isinstance(injected, MonitoringQueryProtocol):
        return injected

    # Default: create Memory implementation
    assert state.event_repo is not None
    assert state.task_repo is not None
    assert state.clinical_data_repo is not None
    assert state.history_repo is not None
    assert state.clock is not None

    return MemoryMonitoringQueryService(
        event_repo=state.event_repo,
        task_repo=state.task_repo,
        clinical_data_repo=state.clinical_data_repo,
        history_repo=state.history_repo,
        clock=state.clock,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/summary")
async def get_monitoring_summary(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取监测大屏汇总统计 — 匹配前端 9 字段。"""
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)
    service = _get_monitoring_service(state)

    try:
        summary = await service.get_summary(
            organization_id=actor.organization_id,
            facility_id=actor.facility_id,
        )
    except Exception:
        return _error_response(500, "query_error", "数据查询失败")

    dto = _summary_to_dto(summary)
    return JSONResponse(content=dto.model_dump())


@router.get("/dashboard")
async def get_monitoring_dashboard(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    ward: str | None = Query(None, description="病区筛选 (dept_code)"),
    risk_level: str | None = Query(None, description="风险等级筛选: high/medium/low"),
    event_status: str | None = Query(None, description="事件状态筛选"),
    freshness: str | None = Query(None, description="新鲜度筛选: fresh/recent/stale/expired"),
    sort_by: str = Query("risk", description="排序字段: risk/score/updated"),
    sort_order: str = Query("desc", description="排序方向: asc/desc"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
) -> JSONResponse:
    """获取监测大屏患者卡片数据 — 匹配前端顶层结构。"""
    if isinstance(actor, JSONResponse):
        return actor

    # Validate parameters
    valid_sort_by = {"risk", "score", "updated"}
    if sort_by not in valid_sort_by:
        return _error_response(422, "invalid_param", f"sort_by must be one of: {', '.join(sorted(valid_sort_by))}")

    valid_sort_order = {"asc", "desc"}
    if sort_order not in valid_sort_order:
        return _error_response(
            422, "invalid_param", f"sort_order must be one of: {', '.join(sorted(valid_sort_order))}"
        )

    valid_risk_levels = {"high", "medium", "low"}
    if risk_level is not None and risk_level not in valid_risk_levels:
        return _error_response(
            422, "invalid_param", f"risk_level must be one of: {', '.join(sorted(valid_risk_levels))}"
        )

    valid_freshness = {"fresh", "recent", "stale", "expired"}
    if freshness is not None and freshness not in valid_freshness:
        return _error_response(422, "invalid_param", f"freshness must be one of: {', '.join(sorted(valid_freshness))}")

    state = _get_state(request)
    service = _get_monitoring_service(state)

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
            patients=[_card_to_dto(c) for c in result.patients],
            total=result.total,
            page=result.page,
            page_size=result.page_size,
            total_pages=result.total_pages,
            wards=list(result.wards),
        ).model_dump()
    )
