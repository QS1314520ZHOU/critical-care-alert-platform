"""Audit repository protocol.

AuditEvent is append-only: save is the only write operation.
Queries support filtering by actor, resource, time range, and organization.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from ..domain.audit import AuditEvent


@runtime_checkable
class AuditRepository(Protocol):
    """Audit event persistence (append-only)."""

    async def save(self, event: AuditEvent) -> str:
        """Append an audit event. Returns audit_id."""
        ...

    async def find_by_id(self, audit_id: str) -> AuditEvent | None:
        """Find an audit event by ID."""
        ...

    async def list_by_org(
        self,
        organization_id: str,
        *,
        actor_id: str | None = None,
        resource: str | None = None,
        action: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
        cursor: str | None = None,
    ) -> list[AuditEvent]:
        """List audit events for an organization with optional filters."""
        ...

    async def count_by_org(self, organization_id: str) -> int:
        """Count total audit events for an organization."""
        ...
