"""Audit Log API Router.

Provides query and retrieval endpoints for append-only audit events.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------


class AuditEventDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    audit_id: str
    actor_id: str
    organization_id: str
    action: str
    resource: str
    resource_id: str = ""
    before_state: str = ""
    after_state: str = ""
    changes: dict[str, str] = Field(default_factory=dict)
    correlation_id: str = ""
    ip_address: str = ""
    user_agent: str = ""
    detail: str = ""
    timestamp: datetime


class AuditListResponseDTO(BaseModel):
    items: list[AuditEventDTO]
    total: int
    has_more: bool = False
    next_cursor: str | None = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/events", response_model=AuditListResponseDTO)
async def list_audit_events(
    request: Request,
    actor_id: str | None = Query(default=None, description="Filter by actor ID"),  # noqa: B008
    resource: str | None = Query(default=None, description="Filter by resource type"),  # noqa: B008
    action: str | None = Query(default=None, description="Filter by action type"),  # noqa: B008
    start_time: datetime | None = Query(default=None, description="Filter by start time (ISO 8601)"),  # noqa: B008
    end_time: datetime | None = Query(default=None, description="Filter by end time (ISO 8601)"),  # noqa: B008
    limit: int = Query(default=50, ge=1, le=200, description="Page limit"),  # noqa: B008
    cursor: str | None = Query(default=None, description="Pagination cursor"),  # noqa: B008
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AuditListResponseDTO:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Query audit logs for the current organization."""
    state = request.app.state.app_state
    if not state.audit_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Audit repo not initialized")

    events = await state.audit_repo.list_by_org(
        organization_id=actor.organization_id,
        actor_id=actor_id,
        resource=resource,
        action=action,
        start_time=start_time,
        end_time=end_time,
        limit=limit + 1,
        cursor=cursor,
    )

    has_more = len(events) > limit
    page_events = events[:limit]
    next_cursor = page_events[-1].audit_id if has_more and page_events else None

    count = await state.audit_repo.count_by_org(actor.organization_id)

    return AuditListResponseDTO(
        items=[
            AuditEventDTO(
                audit_id=e.audit_id,
                actor_id=e.actor_id,
                organization_id=e.organization_id,
                action=e.action.value,
                resource=e.resource.value,
                resource_id=e.resource_id,
                before_state=e.before_state,
                after_state=e.after_state,
                changes=dict(e.changes),
                correlation_id=e.correlation_id,
                ip_address=e.ip_address,
                user_agent=e.user_agent,
                detail=e.detail,
                timestamp=e.timestamp,
            )
            for e in page_events
        ],
        total=count,
        has_more=has_more,
        next_cursor=next_cursor,
    )


@router.get("/events/{audit_id}", response_model=AuditEventDTO)
async def get_audit_event(
    audit_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AuditEventDTO:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Get audit event details by ID."""
    state = request.app.state.app_state
    if not state.audit_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Audit repo not initialized")

    event = await state.audit_repo.find_by_id(audit_id)
    if event is None or event.organization_id != actor.organization_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audit event not found")

    return AuditEventDTO(
        audit_id=event.audit_id,
        actor_id=event.actor_id,
        organization_id=event.organization_id,
        action=event.action.value,
        resource=event.resource.value,
        resource_id=event.resource_id,
        before_state=event.before_state,
        after_state=event.after_state,
        changes=dict(event.changes),
        correlation_id=event.correlation_id,
        ip_address=event.ip_address,
        user_agent=event.user_agent,
        detail=event.detail,
        timestamp=event.timestamp,
    )

