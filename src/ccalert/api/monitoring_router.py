"""实时监测大屏 API 路由。

只读查询端点，不修改 RiskEvent 状态。
不返回 PII，organization 来自 CurrentActor。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.monitoring_query_service import (
    MonitoringDashboardQueryService,
    MonitoringPatientCard,
    MonitoringSummary,
)
from .deps import AppState, CurrentActor, get_current_actor
from .monitoring_dto import (
    MonitoringDashboardResponseDTO,
    MonitoringPatientCardDTO,
    MonitoringSummaryDTO,
)

router = APIRouter(prefix="/api/v1/monitoring")


def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _error_response(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    """Return a safe error response without stack traces."""
    content: dict[str, str] = {"error": error, "detail": detail}
    if code:
        content["code"] = code
    return JSONResponse(
        status_code=status_code,
        content=content,
    )


# ---------------------------------------------------------------------------
# DTO conversion helpers
# ---------------------------------------------------------------------------


def _summary_to_dto(summary: MonitoringSummary) -> MonitoringSummaryDTO:
    """Convert MonitoringSummary dataclass to DTO."""
    return MonitoringSummaryDTO(
        total_monitored_patients=summary.total_monitored_patients,
        high_risk_count=summary.high_risk_count,
        medium_risk_count=summary.medium_risk_count,
        low_risk_count=summary.low_risk_count,
        unknown_risk_count=summary.unknown_risk_count,
        open_event_count=summary.open_event_count,
        unacknowledged_event_count=summary.unacknowledged_event_count,
        assigned_task_count=summary.assigned_task_count,
        near_due_task_count=summary.near_due_task_count,
        overdue_task_count=summary.overdue_task_count,
        stale_data_count=summary.stale_data_count,
        generated_at=summary.generated_at,
    )


def _card_to_dto(card: MonitoringPatientCard) -> MonitoringPatientCardDTO:
    """Convert MonitoringPatientCard dataclass to DTO."""
    return MonitoringPatientCardDTO(
        patient_id=card.patient_id,
        display_code=card.display_code,
        encounter_id=card.encounter_id,
        facility_id=card.facility_id,
        ward=card.ward,
        bed_display=card.bed_display,
        risk_level=card.risk_level,
        latest_score=card.latest_score,
        risk_trend=card.risk_trend,
        latest_clinical_time=card.latest_clinical_time,
        data_freshness=card.data_freshness,
        open_event_id=card.open_event_id,
        event_status=card.event_status,
        open_task_count=card.open_task_count,
        overdue_task_count=card.overdue_task_count,
        allowed_actions=list(card.allowed_actions),
    )


def _create_dashboard_service(state: AppState) -> MonitoringDashboardQueryService:
    """Create MonitoringDashboardQueryService from app state."""
    assert state.event_repo is not None
    assert state.task_repo is not None

    # For memory backend, create a simple adapter that returns None for clinical time
    class _MemoryClinicalDataAdapter:
        """Adapter for memory backend - no clinical data available."""

        async def find_latest_clinical_time(
            self,
            organization_id: str,
            encounter_id: str,
        ) -> None:
            return None

    return MonitoringDashboardQueryService(
        event_repo=state.event_repo,
        task_repo=state.task_repo,
        clinical_data_port=_MemoryClinicalDataAdapter(),
        clock=state.clock,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/summary", response_model=MonitoringSummaryDTO)
async def get_monitoring_summary(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    facility_id: str | None = Query(None, description="Facility filter (optional)"),
) -> MonitoringSummaryDTO | JSONResponse:
    """获取监测大屏汇总统计。

    organization 来自 CurrentActor，不从客户端传入。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)
    service = _create_dashboard_service(state)

    try:
        summary = await service.get_summary(
            organization_id=actor.organization_id,
            facility_id=facility_id,
        )
    except Exception:
        return _error_response(500, "query_error", "Failed to query monitoring summary")

    return _summary_to_dto(summary)


@router.get("/dashboard", response_model=MonitoringDashboardResponseDTO)
async def get_monitoring_dashboard(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    facility_id: str | None = Query(None, description="Facility filter (optional)"),
    risk_level: str | None = Query(None, description="Risk level filter: high, medium, low, unknown"),
    sort_by: str = Query("risk_desc", description="Sort: risk_desc, risk_asc, name_asc, name_desc, latest_desc"),
    limit: int = Query(50, ge=1, le=200, description="Page size"),
    cursor: str | None = Query(None, description="Pagination cursor (patient_id)"),
) -> MonitoringDashboardResponseDTO | JSONResponse:
    """获取监测大屏完整数据：汇总 + 患者卡片。

    organization 来自 CurrentActor，不从客户端传入。
    支持筛选、排序、分页。
    """
    if isinstance(actor, JSONResponse):
        return actor

    # Validate risk_level
    valid_risk_levels = {"high", "medium", "low", "unknown"}
    if risk_level is not None and risk_level not in valid_risk_levels:
        return _error_response(
            422,
            "invalid_param",
            f"risk_level must be one of: {', '.join(sorted(valid_risk_levels))}",
        )

    # Validate sort_by
    valid_sort_options = {"risk_desc", "risk_asc", "name_asc", "name_desc", "latest_desc"}
    if sort_by not in valid_sort_options:
        return _error_response(
            422,
            "invalid_param",
            f"sort_by must be one of: {', '.join(sorted(valid_sort_options))}",
        )

    state = _get_state(request)
    service = _create_dashboard_service(state)

    try:
        result = await service.get_dashboard(
            organization_id=actor.organization_id,
            facility_id=facility_id,
            risk_level=risk_level,
            sort_by=sort_by,
            limit=limit,
            cursor=cursor,
        )
    except Exception:
        return _error_response(500, "query_error", "Failed to query monitoring dashboard")

    return MonitoringDashboardResponseDTO(
        summary=_summary_to_dto(result.summary),
        patients=[_card_to_dto(c) for c in result.patients],
        next_cursor=result.next_cursor,
        total_count=result.total_count,
    )
