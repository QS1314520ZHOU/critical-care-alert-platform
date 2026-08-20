"""Audit service for recording write operations.

Provides a clean API for recording audit events across the application.
All write operations should call this service to create audit trails.
"""

from __future__ import annotations

import logging
import uuid
from typing import Protocol, runtime_checkable

from ..domain.audit import AuditAction, AuditEvent, AuditResource, create_audit_event
from ..domain.audit_repository import AuditRepository

logger = logging.getLogger(__name__)


@runtime_checkable
class AuditContext(Protocol):
    """Audit context for a single request."""

    @property
    def correlation_id(self) -> str: ...

    @property
    def actor_id(self) -> str: ...

    @property
    def organization_id(self) -> str: ...

    @property
    def ip_address(self) -> str: ...

    @property
    def user_agent(self) -> str: ...


class DefaultAuditContext:
    """Default audit context implementation."""

    def __init__(
        self,
        correlation_id: str,
        actor_id: str,
        organization_id: str,
        ip_address: str = "",
        user_agent: str = "",
    ) -> None:
        self._correlation_id = correlation_id
        self._actor_id = actor_id
        self._organization_id = organization_id
        self._ip_address = ip_address
        self._user_agent = user_agent

    @property
    def correlation_id(self) -> str:
        return self._correlation_id

    @property
    def actor_id(self) -> str:
        return self._actor_id

    @property
    def organization_id(self) -> str:
        return self._organization_id

    @property
    def ip_address(self) -> str:
        return self._ip_address

    @property
    def user_agent(self) -> str:
        return self._user_agent


class AuditService:
    """Application service for recording audit events.

    All write operations should call record() to create an audit trail.
    Audit events are append-only and cannot be modified or deleted.
    """

    def __init__(self, audit_repo: AuditRepository) -> None:
        self._audit_repo = audit_repo

    async def record(
        self,
        *,
        actor_id: str,
        organization_id: str,
        action: AuditAction,
        resource: AuditResource,
        resource_id: str = "",
        before_state: str = "",
        after_state: str = "",
        changes: dict[str, str] | None = None,
        correlation_id: str = "",
        ip_address: str = "",
        user_agent: str = "",
        detail: str = "",
    ) -> AuditEvent:
        """Record an audit event. Returns the created audit event."""
        event = create_audit_event(
            audit_id=uuid.uuid4().hex,
            actor_id=actor_id,
            organization_id=organization_id,
            action=action,
            resource=resource,
            resource_id=resource_id,
            before_state=before_state,
            after_state=after_state,
            changes=changes,
            correlation_id=correlation_id,
            ip_address=ip_address,
            user_agent=user_agent,
            detail=detail,
        )
        try:
            await self._audit_repo.save(event)
        except Exception:
            logger.exception(
                "Failed to record audit event: action=%s resource=%s resource_id=%s",
                action.value,
                resource.value,
                resource_id,
            )
        return event

    async def record_lifecycle_action(
        self,
        *,
        actor_id: str,
        organization_id: str,
        event_id: str,
        action: str,
        before_status: str,
        after_status: str,
        note: str = "",
        correlation_id: str = "",
        ip_address: str = "",
        user_agent: str = "",
    ) -> AuditEvent:
        """Record a lifecycle action (state transition) audit event."""
        return await self.record(
            actor_id=actor_id,
            organization_id=organization_id,
            action=AuditAction.STATE_TRANSITION,
            resource=AuditResource.RISK_EVENT,
            resource_id=event_id,
            before_state=before_status,
            after_state=after_status,
            changes={"action": action, "note": note} if note else {"action": action},
            correlation_id=correlation_id,
            ip_address=ip_address,
            user_agent=user_agent,
            detail=f"Risk event {action}: {before_status} -> {after_status}",
        )

    async def record_task_action(
        self,
        *,
        actor_id: str,
        organization_id: str,
        task_id: str,
        action: AuditAction,
        before_status: str = "",
        after_status: str = "",
        detail: str = "",
        correlation_id: str = "",
    ) -> AuditEvent:
        """Record a task operation audit event."""
        return await self.record(
            actor_id=actor_id,
            organization_id=organization_id,
            action=action,
            resource=AuditResource.CLINICAL_TASK,
            resource_id=task_id,
            before_state=before_status,
            after_state=after_status,
            correlation_id=correlation_id,
            detail=detail,
        )

    async def record_create(
        self,
        *,
        actor_id: str,
        organization_id: str,
        resource: AuditResource,
        resource_id: str,
        detail: str = "",
        correlation_id: str = "",
    ) -> AuditEvent:
        """Record a create operation audit event."""
        return await self.record(
            actor_id=actor_id,
            organization_id=organization_id,
            action=AuditAction.CREATE,
            resource=resource,
            resource_id=resource_id,
            after_state="created",
            correlation_id=correlation_id,
            detail=detail,
        )

    async def record_read(
        self,
        *,
        actor_id: str,
        organization_id: str,
        resource: AuditResource,
        resource_id: str = "",
        detail: str = "",
        correlation_id: str = "",
    ) -> AuditEvent:
        """Record a read/export operation audit event."""
        return await self.record(
            actor_id=actor_id,
            organization_id=organization_id,
            action=AuditAction.READ,
            resource=resource,
            resource_id=resource_id,
            correlation_id=correlation_id,
            detail=detail,
        )
