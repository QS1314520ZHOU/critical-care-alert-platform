"""RRT/MET Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .rrt import RrtCall, RrtTimelineEntry


@runtime_checkable
class RrtCallRepository(Protocol):
    """RRT 呼叫记录持久化。"""

    async def save(self, call: RrtCall) -> None: ...

    async def find_by_id(self, call_id: str, organization_id: str) -> RrtCall | None: ...

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        severity: str | None = None,
        limit: int = 100,
    ) -> list[RrtCall]: ...

    async def list_by_event(self, event_id: str) -> list[RrtCall]: ...

    async def count_active(self, organization_id: str) -> int: ...

    async def avg_response_time(self, organization_id: str) -> float: ...

    async def success_rate(self, organization_id: str) -> float: ...


@runtime_checkable
class RrtTimelineRepository(Protocol):
    """RRT 时间轴持久化。"""

    async def append(self, entry: RrtTimelineEntry) -> None: ...

    async def list_by_call(self, call_id: str) -> list[RrtTimelineEntry]: ...
