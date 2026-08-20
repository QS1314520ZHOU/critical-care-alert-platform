"""死信队列与重放应用服务。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.dead_letter import (
    DeadLetterRecord,
    DeadLetterStatus,
    ReplayJob,
)


class DeadLetterService:
    def __init__(self, dead_letter_repo: Any, replay_repo: Any) -> None:
        self._dl_repo = dead_letter_repo
        self._replay_repo = replay_repo

    # ------------------------------------------------------------------
    # Dead Letter CRUD
    # ------------------------------------------------------------------

    async def create_record(
        self,
        organization_id: str,
        source_id: str = "",
        source_system: str = "",
        message_type: str = "",
        original_payload: dict[str, Any] | None = None,
        error_message: str = "",
        error_code: str = "",
        retry_count: int = 0,
    ) -> DeadLetterRecord:
        now = datetime.now(UTC)
        record = DeadLetterRecord(
            record_id=f"dl-{uuid_hex()[:12]}",
            organization_id=organization_id,
            source_id=source_id,
            source_system=source_system,
            message_type=message_type,
            original_payload=original_payload or {},
            error_message=error_message,
            error_code=error_code,
            retry_count=retry_count,
            created_at=now,
            updated_at=now,
        )
        await self._dl_repo.save(record)
        return record

    async def get_record(self, organization_id: str, record_id: str) -> DeadLetterRecord | None:
        return await self._dl_repo.find_by_id(organization_id, record_id)

    async def list_records(
        self,
        organization_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DeadLetterRecord], int]:
        dl_status = DeadLetterStatus(status) if status else None
        records, total = await self._dl_repo.list_by_organization(
            organization_id,
            status=dl_status,
            limit=limit,
            offset=offset,
        )
        return list(records), total

    async def resolve_record(self, organization_id: str, record_id: str, note: str = "") -> DeadLetterRecord | None:
        record = await self._dl_repo.find_by_id(organization_id, record_id)
        if record is None:
            return None
        resolved = record.mark_resolved(note)
        await self._dl_repo.save(resolved)
        return resolved

    async def discard_record(self, organization_id: str, record_id: str, note: str = "") -> DeadLetterRecord | None:
        record = await self._dl_repo.find_by_id(organization_id, record_id)
        if record is None:
            return None
        discarded = record.mark_discarded(note)
        await self._dl_repo.save(discarded)
        return discarded

    async def delete_record(self, organization_id: str, record_id: str) -> bool:
        return await self._dl_repo.delete(organization_id, record_id)

    # ------------------------------------------------------------------
    # Replay
    # ------------------------------------------------------------------

    async def create_replay(
        self,
        organization_id: str,
        record_ids: list[str],
    ) -> ReplayJob:
        now = datetime.now(UTC)
        job = ReplayJob(
            job_id=f"rp-{uuid_hex()[:12]}",
            organization_id=organization_id,
            record_ids=record_ids,
            total_count=len(record_ids),
            created_at=now,
        )
        await self._replay_repo.save(job)
        return job

    async def execute_replay(self, organization_id: str, job_id: str) -> ReplayJob | None:
        """执行重放（模拟）。生产环境应投入处理管道。"""
        job = await self._replay_repo.find_by_id(organization_id, job_id)
        if job is None:
            return None
        started = job.start()
        await self._replay_repo.save(started)

        # 模拟重放：标记所有关联的死信记录为已重放
        success = 0
        failure = 0
        for rid in job.record_ids:
            record = await self._dl_repo.find_by_id(organization_id, rid)
            if record and record.status == DeadLetterStatus.PENDING:
                replayed = record.mark_replayed()
                await self._dl_repo.save(replayed)
                success += 1
            else:
                failure += 1

        completed = started.complete(success, failure)
        await self._replay_repo.save(completed)
        return completed

    async def get_replay(self, organization_id: str, job_id: str) -> ReplayJob | None:
        return await self._replay_repo.find_by_id(organization_id, job_id)

    async def list_replays(
        self,
        organization_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ReplayJob], int]:
        jobs, total = await self._replay_repo.list_by_organization(organization_id, limit, offset)
        return list(jobs), total
