"""抢救记录应用服务。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.rescue_record import (
    RescueEventType,
    RescueRecord,
    RescueStatus,
    RescueTeamMember,
    RescueTimelineEntry,
)


class RescueRecordService:
    """抢救记录服务。"""

    def __init__(
        self,
        rescue_repo: Any,
        rescue_timeline_repo: Any,
        rescue_team_repo: Any,
        clock: Any = None,
    ) -> None:
        self._repo = rescue_repo
        self._timeline_repo = rescue_timeline_repo
        self._team_repo = rescue_team_repo
        self._clock = clock

    def _now(self) -> datetime:
        if self._clock and hasattr(self._clock, "now"):
            return self._clock.now()
        return datetime.now(UTC)

    async def start_rescue(
        self,
        *,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
        patient_name: str = "",
        patient_age: int = 0,
        patient_gender: str = "",
        bed_code: str = "",
        dept_code: str = "",
        dept_name: str = "",
        diagnosis: str = "",
        rescue_type: str = "cardiac_arrest",
        trigger_reason: str = "",
        event_id: str = "",
        rrt_call_id: str = "",
        team_leader_id: str = "",
        team_leader_name: str = "",
    ) -> RescueRecord:
        now = self._now()
        record = RescueRecord(
            rescue_id=uuid_hex(),
            organization_id=organization_id,
            facility_id=facility_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            bed_code=bed_code,
            dept_code=dept_code,
            dept_name=dept_name,
            diagnosis=diagnosis,
            rescue_type=rescue_type,
            trigger_reason=trigger_reason,
            status=RescueStatus.IN_PROGRESS,
            event_id=event_id,
            rrt_call_id=rrt_call_id,
            started_at=now,
            team_leader_id=team_leader_id,
            team_leader_name=team_leader_name,
            created_at=now,
            updated_at=now,
        )
        await self._repo.save(record)

        await self._timeline_repo.append(
            RescueTimelineEntry(
                entry_id=uuid_hex(),
                rescue_id=record.rescue_id,
                event_type=RescueEventType.EVENT,
                timestamp=now,
                title="抢救开始",
                description=f"触发原因: {trigger_reason}",
                actor_id=team_leader_id,
                actor_name=team_leader_name,
            )
        )
        return record

    async def add_timeline_entry(
        self,
        rescue_id: str,
        *,
        organization_id: str,
        event_type: str,
        title: str = "",
        description: str = "",
        actor_id: str = "",
        actor_name: str = "",
        heart_rate: int | None = None,
        blood_pressure_systolic: int | None = None,
        blood_pressure_diastolic: int | None = None,
        spo2: int | None = None,
        respiratory_rate: int | None = None,
        temperature: float | None = None,
        drug_name: str = "",
        drug_dose: str = "",
        drug_route: str = "",
        is_acls_action: bool = False,
        timestamp: datetime | None = None,
    ) -> RescueTimelineEntry:
        record = await self._repo.find_by_id(rescue_id, organization_id)
        if record is None:
            raise ValueError(f"抢救记录不存在: {rescue_id}")

        now = timestamp or self._now()
        entry = RescueTimelineEntry(
            entry_id=uuid_hex(),
            rescue_id=rescue_id,
            event_type=RescueEventType(event_type),
            timestamp=now,
            title=title,
            description=description,
            actor_id=actor_id,
            actor_name=actor_name,
            heart_rate=heart_rate,
            blood_pressure_systolic=blood_pressure_systolic,
            blood_pressure_diastolic=blood_pressure_diastolic,
            spo2=spo2,
            respiratory_rate=respiratory_rate,
            temperature=temperature,
            drug_name=drug_name,
            drug_dose=drug_dose,
            drug_route=drug_route,
            is_acls_action=is_acls_action,
        )
        await self._timeline_repo.append(entry)

        # Update ACLS counters if applicable
        if event_type == "action" and is_acls_action and ("除颤" in title or "defibrillation" in title.lower()):
            data = record.model_dump(mode="python")
            data["defibrillation_count"] = record.defibrillation_count + 1
            data["updated_at"] = now
            await self._repo.save(RescueRecord.model_validate(data))

        return entry

    async def add_team_member(
        self,
        rescue_id: str,
        *,
        organization_id: str,
        actor_id: str,
        actor_name: str = "",
        role: str = "",
    ) -> RescueTeamMember:
        record = await self._repo.find_by_id(rescue_id, organization_id)
        if record is None:
            raise ValueError(f"抢救记录不存在: {rescue_id}")

        now = self._now()
        member = RescueTeamMember(
            member_id=uuid_hex(),
            rescue_id=rescue_id,
            actor_id=actor_id,
            actor_name=actor_name,
            role=role,
            joined_at=now,
        )
        await self._team_repo.save_member(member)

        await self._timeline_repo.append(
            RescueTimelineEntry(
                entry_id=uuid_hex(),
                rescue_id=rescue_id,
                event_type=RescueEventType.TEAM,
                timestamp=now,
                title=f"团队成员加入: {actor_name}",
                description=f"角色: {role}",
                actor_id=actor_id,
                actor_name=actor_name,
            )
        )
        return member

    async def end_rescue(
        self,
        rescue_id: str,
        *,
        organization_id: str,
        outcome: str,
        outcome_notes: str = "",
        actor_id: str = "",
        actor_name: str = "",
        expected_version: int,
    ) -> RescueRecord:
        record = await self._repo.find_by_id(rescue_id, organization_id)
        if record is None:
            raise ValueError(f"抢救记录不存在: {rescue_id}")
        if record.version != expected_version:
            raise ValueError(f"版本冲突: expected=v{expected_version}, actual=v{record.version}")

        now = self._now()
        status_map = {
            "rosc": RescueStatus.RETURN_OF_SPONTANEUS_CIRCULATION,
            "terminated": RescueStatus.TERMINATED,
            "transferred": RescueStatus.TRANSFERRED,
        }
        new_status = status_map.get(outcome, RescueStatus.TERMINATED)

        data = record.model_dump(mode="python")
        data["status"] = new_status
        data["outcome"] = outcome
        data["outcome_notes"] = outcome_notes
        data["ended_at"] = now
        data["version"] = record.version + 1
        data["updated_at"] = now
        if record.started_at:
            data["duration_seconds"] = int((now - record.started_at).total_seconds())

        new_record = RescueRecord.model_validate(data)
        await self._repo.save(new_record)

        await self._timeline_repo.append(
            RescueTimelineEntry(
                entry_id=uuid_hex(),
                rescue_id=rescue_id,
                event_type=RescueEventType.DECISION,
                timestamp=now,
                title=f"抢救结束: {outcome}",
                description=outcome_notes,
                actor_id=actor_id,
                actor_name=actor_name,
            )
        )
        return new_record

    async def get_record(self, rescue_id: str, organization_id: str) -> RescueRecord | None:
        return await self._repo.find_by_id(rescue_id, organization_id)

    async def list_active(self, organization_id: str) -> list[RescueRecord]:
        return await self._repo.list_active(organization_id)

    async def get_timeline(self, rescue_id: str) -> list[RescueTimelineEntry]:
        return await self._timeline_repo.list_by_rescue(rescue_id)

    async def get_team(self, rescue_id: str) -> list[RescueTeamMember]:
        return await self._team_repo.list_by_rescue(rescue_id)
