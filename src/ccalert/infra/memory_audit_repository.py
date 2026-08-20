"""In-memory audit repository for testing and development."""

from __future__ import annotations

from datetime import datetime

from ..domain.audit import AuditEvent


class MemoryAuditRepository:
    """In-memory audit repository.

    Audit events are append-only: once saved, never modified or deleted.
    """

    def __init__(self) -> None:
        self._store: dict[str, AuditEvent] = {}  # audit_id -> AuditEvent

    async def save(self, event: AuditEvent) -> str:
        self._store[event.audit_id] = event.model_copy(deep=True)
        return event.audit_id

    async def find_by_id(self, audit_id: str) -> AuditEvent | None:
        event = self._store.get(audit_id)
        return event.model_copy(deep=True) if event else None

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
        results = [e for e in self._store.values() if e.organization_id == organization_id]

        if actor_id is not None:
            results = [e for e in results if e.actor_id == actor_id]
        if resource is not None:
            results = [e for e in results if e.resource.value == resource]
        if action is not None:
            results = [e for e in results if e.action.value == action]
        if start_time is not None:
            results = [e for e in results if e.timestamp >= start_time]
        if end_time is not None:
            results = [e for e in results if e.timestamp <= end_time]

        # Sort by timestamp descending (newest first)
        results.sort(key=lambda e: (e.timestamp, e.audit_id), reverse=True)

        # Cursor-based pagination
        if cursor is not None:
            start = 0
            for i, e in enumerate(results):
                if e.audit_id == cursor:
                    start = i + 1
                    break
            results = results[start:]

        return [e.model_copy(deep=True) for e in results[:limit]]

    async def count_by_org(self, organization_id: str) -> int:
        return sum(1 for e in self._store.values() if e.organization_id == organization_id)
