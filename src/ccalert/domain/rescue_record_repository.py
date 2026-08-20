"""抢救记录 Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .rescue_record import RescueRecord, RescueTeamMember, RescueTimelineEntry


@runtime_checkable
class RescueRecordRepository(Protocol):
    """抢救记录持久化。"""

    async def save(self, record: RescueRecord) -> None: ...

    async def find_by_id(self, rescue_id: str, organization_id: str) -> RescueRecord | None: ...

    async def list_active(self, organization_id: str) -> list[RescueRecord]: ...

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[RescueRecord]: ...

    async def list_by_event(self, event_id: str) -> list[RescueRecord]: ...


@runtime_checkable
class RescueTimelineRepository(Protocol):
    """抢救时间轴持久化。"""

    async def append(self, entry: RescueTimelineEntry) -> None: ...

    async def list_by_rescue(self, rescue_id: str) -> list[RescueTimelineEntry]: ...


@runtime_checkable
class RescueTeamRepository(Protocol):
    """抢救团队持久化。"""

    async def save_member(self, member: RescueTeamMember) -> None: ...

    async def list_by_rescue(self, rescue_id: str) -> list[RescueTeamMember]: ...
