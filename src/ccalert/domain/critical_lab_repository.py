"""检验危急值 Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .critical_lab import CriticalLabStatus, CriticalLabTimelineEntry, CriticalLabValue


@runtime_checkable
class CriticalLabValueRepository(Protocol):
    """危急值记录持久化。"""

    async def save(self, value: CriticalLabValue) -> None: ...

    async def find_by_id(self, value_id: str, organization_id: str) -> CriticalLabValue | None: ...

    async def list_values(
        self,
        organization_id: str,
        *,
        status: CriticalLabStatus | None = None,
        dept_code: str | None = None,
        severity: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[CriticalLabValue]: ...

    async def count(
        self,
        organization_id: str,
        *,
        status: CriticalLabStatus | None = None,
    ) -> int: ...

    async def count_by_status(self, organization_id: str) -> dict[str, int]: ...

    async def avg_acknowledge_time(self, organization_id: str) -> float:
        """平均签收时间（秒）。"""
        ...

    async def avg_close_time(self, organization_id: str) -> float:
        """平均闭环时间（秒）。"""
        ...


@runtime_checkable
class CriticalLabTimelineRepository(Protocol):
    """危急值时间轴持久化。"""

    async def append(self, entry: CriticalLabTimelineEntry) -> None: ...

    async def list_by_value(self, value_id: str) -> list[CriticalLabTimelineEntry]: ...
