"""Memory-based Critical Lab Value repository implementations."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

from ..domain.critical_lab import (
    CriticalLabStatus,
    CriticalLabTimelineEntry,
    CriticalLabValue,
)


class MemoryCriticalLabValueRepository:
    """In-memory CriticalLabValue repository."""

    def __init__(self) -> None:
        self._store: dict[str, CriticalLabValue] = {}

    async def save(self, value: CriticalLabValue) -> None:
        self._store[value.value_id] = value

    async def find_by_id(self, value_id: str, organization_id: str) -> CriticalLabValue | None:
        v = self._store.get(value_id)
        if v is not None and v.organization_id == organization_id:
            return v
        return None

    async def list_values(
        self,
        organization_id: str,
        *,
        status: CriticalLabStatus | None = None,
        dept_code: str | None = None,
        severity: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[CriticalLabValue]:
        results = [v for v in self._store.values() if v.organization_id == organization_id]
        if status is not None:
            results = [v for v in results if v.status == status]
        if dept_code is not None:
            results = [v for v in results if v.dept_code == dept_code]
        if severity is not None:
            results = [v for v in results if v.severity == severity]
        # Sort by created_at descending (newest first)
        results.sort(key=lambda v: v.created_at or datetime.min.replace(tzinfo=UTC), reverse=True)
        return results[offset : offset + limit]

    async def count(
        self,
        organization_id: str,
        *,
        status: CriticalLabStatus | None = None,
    ) -> int:
        results = [v for v in self._store.values() if v.organization_id == organization_id]
        if status is not None:
            results = [v for v in results if v.status == status]
        return len(results)

    async def count_by_status(self, organization_id: str) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for v in self._store.values():
            if v.organization_id == organization_id:
                counts[v.status] += 1
        return dict(counts)

    async def avg_acknowledge_time(self, organization_id: str) -> float:
        acked = [
            v
            for v in self._store.values()
            if v.organization_id == organization_id and v.acknowledged_at and v.created_at
        ]
        if not acked:
            return 0.0
        total = sum(
            (v.acknowledged_at - v.created_at).total_seconds() for v in acked if v.acknowledged_at and v.created_at
        )
        return total / len(acked)

    async def avg_close_time(self, organization_id: str) -> float:
        closed = [
            v
            for v in self._store.values()
            if v.organization_id == organization_id
            and v.status == CriticalLabStatus.CLOSED
            and v.handled_at
            and v.created_at
        ]
        if not closed:
            return 0.0
        total = sum((v.handled_at - v.created_at).total_seconds() for v in closed if v.handled_at and v.created_at)
        return total / len(closed)


class MemoryCriticalLabTimelineRepository:
    """In-memory CriticalLabTimeline repository."""

    def __init__(self) -> None:
        self._entries: dict[str, list[CriticalLabTimelineEntry]] = {}

    async def append(self, entry: CriticalLabTimelineEntry) -> None:
        if entry.value_id not in self._entries:
            self._entries[entry.value_id] = []
        self._entries[entry.value_id].append(entry)

    async def list_by_value(self, value_id: str) -> list[CriticalLabTimelineEntry]:
        entries = self._entries.get(value_id, [])
        return sorted(entries, key=lambda e: e.timestamp)
