"""死信队列 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .dead_letter import DeadLetterRecord, DeadLetterStatus, ReplayJob


class DeadLetterRepository(Protocol):
    """死信记录 Repository 接口。"""

    async def save(self, record: DeadLetterRecord) -> None: ...
    async def find_by_id(self, organization_id: str, record_id: str) -> DeadLetterRecord | None: ...
    async def list_by_organization(
        self,
        organization_id: str,
        status: DeadLetterStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DeadLetterRecord], int]: ...
    async def delete(self, organization_id: str, record_id: str) -> bool: ...


class ReplayJobRepository(Protocol):
    """重放任务 Repository 接口。"""

    async def save(self, job: ReplayJob) -> None: ...
    async def find_by_id(self, organization_id: str, job_id: str) -> ReplayJob | None: ...
    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[Sequence[ReplayJob], int]: ...
