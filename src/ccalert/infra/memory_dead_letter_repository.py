"""Memory 死信队列 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.dead_letter import DeadLetterRecord, DeadLetterStatus, ReplayJob


class MemoryDeadLetterRepository:
    def __init__(self) -> None:
        self._records: dict[str, DeadLetterRecord] = {}

    async def save(self, record: DeadLetterRecord) -> None:
        self._records[f"{record.organization_id}:{record.record_id}"] = record

    async def find_by_id(self, organization_id: str, record_id: str) -> DeadLetterRecord | None:
        return self._records.get(f"{organization_id}:{record_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: DeadLetterStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DeadLetterRecord], int]:
        items = [
            r
            for r in self._records.values()
            if r.organization_id == organization_id and (status is None or r.status == status)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        return items[offset : offset + limit], len(items)

    async def delete(self, organization_id: str, record_id: str) -> bool:
        key = f"{organization_id}:{record_id}"
        if key in self._records:
            del self._records[key]
            return True
        return False


class MemoryReplayJobRepository:
    def __init__(self) -> None:
        self._jobs: dict[str, ReplayJob] = {}

    async def save(self, job: ReplayJob) -> None:
        self._jobs[f"{job.organization_id}:{job.job_id}"] = job

    async def find_by_id(self, organization_id: str, job_id: str) -> ReplayJob | None:
        return self._jobs.get(f"{organization_id}:{job_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[Sequence[ReplayJob], int]:
        items = [j for j in self._jobs.values() if j.organization_id == organization_id]
        items.sort(key=lambda j: j.created_at, reverse=True)
        return items[offset : offset + limit], len(items)
