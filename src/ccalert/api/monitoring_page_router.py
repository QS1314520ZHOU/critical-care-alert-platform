"""实时监测大屏 API 路由。

提供 /monitoring/summary 和 /monitoring/dashboard 两个只读端点。
/session/current 由 task_router 提供，此处不重复。
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.enums import RiskEventStatus
from .deps import AppState, CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1")


def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _error_response(status_code: int, error: str, detail: str = "") -> JSONResponse:
    """Return a safe error response without stack traces."""
    content: dict[str, str] = {"error": error}
    if detail:
        content["detail"] = detail
    return JSONResponse(status_code=status_code, content=content)


# Severity ordering for high/medium/low classification
_SEVERITY_ORDER: dict[str, int] = {
    "ungraded": 0,
    "info": 1,
    "warning": 2,
    "high": 3,
    "critical": 4,
}

# Map severity to risk level
_SEVERITY_TO_RISK: dict[str, str] = {
    "critical": "high",
    "high": "high",
    "warning": "medium",
    "info": "low",
    "ungraded": "low",
}


# ---------------------------------------------------------------------------
# GET /monitoring/summary
# ---------------------------------------------------------------------------


@router.get("/monitoring/summary")
async def monitoring_summary(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """监测大屏概要统计。

    返回：患者总数、高/中/低风险数、开放事件、未确认事件、
    即将超时/已超时任务、数据中断患者数。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)
    org_id = actor.organization_id
    fac_id = actor.facility_id

    # Patient summaries
    try:
        assert state.patient_query is not None
        summaries = await state.patient_query.list_patients(
            organization_id=org_id,
            facility_id=fac_id,
            limit=100,
        )
    except Exception:
        return _error_response(500, "query_error", "患者数据查询失败")

    patient_count = len(summaries)
    high_risk = 0
    medium_risk = 0
    low_risk = 0
    stale_data = 0

    for s in summaries:
        level = _SEVERITY_TO_RISK.get(s.highest_severity, "low")
        if level == "high":
            high_risk += 1
        elif level == "medium":
            medium_risk += 1
        else:
            low_risk += 1
        # Count patients with any non-valid data quality status
        if s.data_quality_status != "valid":
            stale_data += 1

    # Event counts
    try:
        assert state.event_query is not None
        all_events_result = await state.event_query.list_events(
            organization_id=org_id,
            facility_id=fac_id,
            limit=100,
        )
    except Exception:
        return _error_response(500, "query_error", "事件数据查询失败")

    open_events = 0
    unacknowledged_events = 0
    for e in all_events_result.events:
        if e.status not in {
            RiskEventStatus.RESOLVED,
            RiskEventStatus.DISMISSED_FALSE_POSITIVE,
            RiskEventStatus.CANCELLED_DATA_ERROR,
        }:
            open_events += 1
        # OPEN = detected but not yet acknowledged by a clinician
        if e.status == RiskEventStatus.OPEN:
            unacknowledged_events += 1

    # Task counts
    due_soon_count = 0
    overdue_count = 0
    try:
        assert state.task_query is not None
        all_tasks = await state.task_query.list_tasks(
            organization_id=org_id,
            facility_id=fac_id,
            limit=100,
        )
        for tw in all_tasks:
            if tw.time_status.overdue:
                overdue_count += 1
            elif tw.time_status.due_soon:
                due_soon_count += 1
    except Exception:
        pass  # Task query failure is non-critical for summary

    return JSONResponse(
        content={
            "patient_count": patient_count,
            "high_risk_count": high_risk,
            "medium_risk_count": medium_risk,
            "low_risk_count": low_risk,
            "open_event_count": open_events,
            "unacknowledged_event_count": unacknowledged_events,
            "due_soon_task_count": due_soon_count,
            "overdue_task_count": overdue_count,
            "stale_data_count": stale_data,
        }
    )


# ---------------------------------------------------------------------------
# GET /monitoring/dashboard
# ---------------------------------------------------------------------------


def _freshness_label(updated_at_iso: str) -> str:
    """Compute freshness label from ISO timestamp string."""
    try:
        updated = datetime.fromisoformat(updated_at_iso)
        now = datetime.now(updated.tzinfo) if updated.tzinfo else datetime.now(UTC)
        delta = (now - updated).total_seconds()
        if delta < 300:
            return "fresh"
        if delta < 3600:
            return "recent"
        if delta < 86400:
            return "stale"
        return "expired"
    except (ValueError, TypeError):
        return "unknown"


def _has_event_status(card: dict[str, Any], event_status: str) -> bool:
    """Check if a patient card has any event with the given status."""
    events = card.get("events")
    if not isinstance(events, list):
        return False
    items = cast(list[Any], events)
    for item in items:
        d = cast(dict[str, Any], item) if isinstance(item, dict) else None
        if d is not None and d.get("status") == event_status:
            return True
    return False


def _max_score_from_card(card: dict[str, Any]) -> float:
    """Extract the maximum risk score from a patient card's events."""
    events = card.get("events")
    if not isinstance(events, list):
        return 0.0
    items = cast(list[Any], events)
    scores: list[float] = []
    for item in items:
        d = cast(dict[str, Any], item) if isinstance(item, dict) else None
        if d is not None:
            v = d.get("risk_score")
            if isinstance(v, (int, float)):
                scores.append(float(v))
    return max(scores) if scores else 0.0


@router.get("/monitoring/dashboard")
async def monitoring_dashboard(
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
    """监测大屏患者卡片数据。

    支持筛选、排序、分页。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)
    org_id = actor.organization_id
    fac_id = actor.facility_id

    # Fetch patient summaries
    try:
        assert state.patient_query is not None
        summaries = await state.patient_query.list_patients(
            organization_id=org_id,
            facility_id=fac_id,
            limit=100,
        )
    except Exception:
        return _error_response(500, "query_error", "患者数据查询失败")

    # Build cards with event details
    cards: list[dict[str, Any]] = []
    for s in summaries:
        risk_level_val = _SEVERITY_TO_RISK.get(s.highest_severity, "low")

        # Get events for this patient
        try:
            assert state.event_query is not None
            events_result = await state.event_query.get_events_for_patient(
                organization_id=org_id,
                patient_id=s.patient_id,
                encounter_id=s.encounter_id,
            )
        except Exception:
            events_result = []

        event_list: list[dict[str, Any]] = []
        has_unconfirmed = False
        for ev in events_result:
            if ev.status in {
                RiskEventStatus.RESOLVED,
                RiskEventStatus.DISMISSED_FALSE_POSITIVE,
                RiskEventStatus.CANCELLED_DATA_ERROR,
            }:
                continue
            if ev.status == RiskEventStatus.OPEN:
                has_unconfirmed = True
            event_list.append(
                {
                    "event_id": ev.event_id,
                    "event_type": ev.event_type,
                    "severity": ev.severity.value,
                    "status": ev.status.value,
                    "risk_score": ev.risk_score,
                    "dept_code": ev.dept_code,
                    "bed_code": ev.bed_code,
                    "last_evaluated_at": ev.last_evaluated_at.isoformat(),
                }
            )

        updated_iso = s.latest_event_at.isoformat() if s.latest_event_at else ""
        freshness_val = _freshness_label(updated_iso) if updated_iso else "unknown"

        cards.append(
            {
                "patient_id": s.patient_id,
                "encounter_id": s.encounter_id,
                "dept_code": event_list[0]["dept_code"] if event_list else "",
                "bed_code": event_list[0]["bed_code"] if event_list else "",
                "risk_level": risk_level_val,
                "highest_severity": s.highest_severity,
                "highest_priority": s.highest_priority,
                "active_event_count": s.active_event_count,
                "has_unconfirmed": has_unconfirmed,
                "data_quality_status": s.data_quality_status,
                "freshness": freshness_val,
                "latest_event_at": updated_iso,
                "events": event_list,
            }
        )

    # Apply filters
    if ward:
        cards = [c for c in cards if c.get("dept_code") == ward]

    if risk_level:
        cards = [c for c in cards if c.get("risk_level") == risk_level]

    if event_status:
        filtered = [c for c in cards if _has_event_status(c, event_status)]
        cards = filtered

    if freshness:
        cards = [c for c in cards if c.get("freshness") == freshness]

    # Apply sorting
    _RISK_ORDER = {"high": 3, "medium": 2, "low": 1}
    reverse = sort_order == "desc"

    if sort_by == "risk":
        cards.sort(key=lambda c: _RISK_ORDER.get(str(c.get("risk_level", "low")), 0), reverse=reverse)
    elif sort_by == "score":
        cards.sort(key=_max_score_from_card, reverse=reverse)
    elif sort_by == "updated":
        cards.sort(key=lambda c: str(c.get("latest_event_at", "")), reverse=reverse)

    # Collect unique wards for filter options
    wards = sorted({str(c.get("dept_code", "")) for c in cards if c.get("dept_code")})

    # Pagination
    total = len(cards)
    start = (page - 1) * page_size
    end = start + page_size
    page_cards = cards[start:end]

    return JSONResponse(
        content={
            "patients": page_cards,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": (total + page_size - 1) // page_size if page_size > 0 else 0,
            "wards": wards,
        }
    )
