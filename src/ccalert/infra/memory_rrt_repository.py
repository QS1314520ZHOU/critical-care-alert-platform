"""Memory RRT Repository 实现。"""

from __future__ import annotations

from ..domain.rrt import RrtCall, RrtCallStatus, RrtTimelineEntry


class MemoryRrtCallRepository:
    """内存 RRT 呼叫仓库。"""

    def __init__(self) -> None:
        self._calls: dict[str, RrtCall] = {}

    async def save(self, call: RrtCall) -> None:
        self._calls[call.call_id] = call

    async def find_by_id(self, call_id: str, organization_id: str) -> RrtCall | None:
        call = self._calls.get(call_id)
        if call and call.organization_id == organization_id:
            return call
        return None

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        severity: str | None = None,
        limit: int = 100,
    ) -> list[RrtCall]:
        terminal = {RrtCallStatus.COMPLETED, RrtCallStatus.CANCELLED, RrtCallStatus.TIMEOUT_ESCALATED}
        results: list[RrtCall] = []
        for call in self._calls.values():
            if call.organization_id != organization_id:
                continue
            if call.status in terminal:
                continue
            if dept_code and call.dept_code != dept_code:
                continue
            if severity and call.severity != severity:
                continue
            results.append(call)
            if len(results) >= limit:
                break
        return results

    async def list_by_event(self, event_id: str) -> list[RrtCall]:
        return [c for c in self._calls.values() if c.event_id == event_id]

    async def count_active(self, organization_id: str) -> int:
        active = await self.list_active(organization_id)
        return len(active)

    async def avg_response_time(self, organization_id: str) -> float:
        terminal = {RrtCallStatus.COMPLETED}
        times: list[float] = []
        for call in self._calls.values():
            if call.organization_id != organization_id:
                continue
            if call.status not in terminal:
                continue
            if call.called_at and call.on_scene_at:
                delta = (call.on_scene_at - call.called_at).total_seconds()
                if delta > 0:
                    times.append(delta)
        return sum(times) / len(times) if times else 0.0

    async def success_rate(self, organization_id: str) -> float:
        total = 0
        completed = 0
        for call in self._calls.values():
            if call.organization_id != organization_id:
                continue
            if call.status in {RrtCallStatus.CANCELLED, RrtCallStatus.TIMEOUT_ESCALATED}:
                continue
            total += 1
            if call.status == RrtCallStatus.COMPLETED:
                completed += 1
        return completed / total if total > 0 else 0.0


class MemoryRrtTimelineRepository:
    """内存 RRT 时间轴仓库。"""

    def __init__(self) -> None:
        self._entries: dict[str, list[RrtTimelineEntry]] = {}

    async def append(self, entry: RrtTimelineEntry) -> None:
        self._entries.setdefault(entry.call_id, []).append(entry)

    async def list_by_call(self, call_id: str) -> list[RrtTimelineEntry]:
        return list(self._entries.get(call_id, []))
