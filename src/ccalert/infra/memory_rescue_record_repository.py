"""Memory Rescue Record Repository 实现。"""

from __future__ import annotations

from ..domain.rescue_record import (
    RescueRecord,
    RescueStatus,
    RescueTeamMember,
    RescueTimelineEntry,
)


class MemoryRescueRecordRepository:
    """内存抢救记录仓库。"""

    def __init__(self) -> None:
        self._records: dict[str, RescueRecord] = {}

    async def save(self, record: RescueRecord) -> None:
        self._records[record.rescue_id] = record

    async def find_by_id(self, rescue_id: str, organization_id: str) -> RescueRecord | None:
        r = self._records.get(rescue_id)
        if r and r.organization_id == organization_id:
            return r
        return None

    async def list_active(self, organization_id: str) -> list[RescueRecord]:
        return [
            r
            for r in self._records.values()
            if r.organization_id == organization_id and r.status == RescueStatus.IN_PROGRESS
        ]

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[RescueRecord]:
        return [
            r for r in self._records.values() if r.organization_id == organization_id and r.patient_id == patient_id
        ]

    async def list_by_event(self, event_id: str) -> list[RescueRecord]:
        return [r for r in self._records.values() if r.event_id == event_id]


class MemoryRescueTimelineRepository:
    """内存抢救时间轴仓库。"""

    def __init__(self) -> None:
        self._entries: dict[str, list[RescueTimelineEntry]] = {}

    async def append(self, entry: RescueTimelineEntry) -> None:
        self._entries.setdefault(entry.rescue_id, []).append(entry)

    async def list_by_rescue(self, rescue_id: str) -> list[RescueTimelineEntry]:
        return list(self._entries.get(rescue_id, []))


class MemoryRescueTeamRepository:
    """内存抢救团队仓库。"""

    def __init__(self) -> None:
        self._members: dict[str, list[RescueTeamMember]] = {}

    async def save_member(self, member: RescueTeamMember) -> None:
        members = self._members.setdefault(member.rescue_id, [])
        # Update existing or add new
        for i, m in enumerate(members):
            if m.actor_id == member.actor_id:
                members[i] = member
                return
        members.append(member)

    async def list_by_rescue(self, rescue_id: str) -> list[RescueTeamMember]:
        return list(self._members.get(rescue_id, []))
