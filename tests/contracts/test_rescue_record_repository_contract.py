"""Contract tests for RescueRecordRepository implementations."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.commands import uuid_hex
from ccalert.domain.rescue_record import (
    RescueEventType,
    RescueRecord,
    RescueStatus,
    RescueTeamMember,
    RescueTimelineEntry,
)
from ccalert.infra.memory_rescue_record_repository import (
    MemoryRescueRecordRepository,
    MemoryRescueTeamRepository,
    MemoryRescueTimelineRepository,
)


def _make_record(
    rescue_id: str | None = None,
    org_id: str = "org-001",
    patient_id: str = "p-001",
    status: RescueStatus = RescueStatus.IN_PROGRESS,
) -> RescueRecord:
    now = datetime.now(UTC)
    return RescueRecord(
        rescue_id=rescue_id or uuid_hex(),
        organization_id=org_id,
        facility_id="fac-001",
        patient_id=patient_id,
        encounter_id="e-001",
        rescue_type="cardiac_arrest",
        trigger_reason="心跳骤停",
        status=status,
        started_at=now,
        created_at=now,
        updated_at=now,
    )


class TestMemoryRescueRecordRepository:
    @pytest.fixture
    def repo(self) -> MemoryRescueRecordRepository:
        return MemoryRescueRecordRepository()

    async def test_save_and_find(self, repo: MemoryRescueRecordRepository) -> None:
        r = _make_record(rescue_id="r-001")
        await repo.save(r)
        found = await repo.find_by_id("r-001", "org-001")
        assert found is not None
        assert found.rescue_id == "r-001"

    async def test_list_active(self, repo: MemoryRescueRecordRepository) -> None:
        await repo.save(_make_record(rescue_id="r-001", status=RescueStatus.IN_PROGRESS))
        await repo.save(_make_record(rescue_id="r-002", status=RescueStatus.TERMINATED))
        active = await repo.list_active("org-001")
        assert len(active) == 1
        assert active[0].rescue_id == "r-001"

    async def test_list_by_patient(self, repo: MemoryRescueRecordRepository) -> None:
        await repo.save(_make_record(rescue_id="r-001", patient_id="p-001"))
        await repo.save(_make_record(rescue_id="r-002", patient_id="p-002"))
        results = await repo.list_by_patient("org-001", "p-001")
        assert len(results) == 1

    async def test_org_isolation(self, repo: MemoryRescueRecordRepository) -> None:
        await repo.save(_make_record(rescue_id="r-001", org_id="org-001"))
        await repo.save(_make_record(rescue_id="r-002", org_id="org-002"))
        assert len(await repo.list_active("org-001")) == 1


class TestMemoryRescueTimelineRepository:
    @pytest.fixture
    def repo(self) -> MemoryRescueTimelineRepository:
        return MemoryRescueTimelineRepository()

    async def test_append_and_list(self, repo: MemoryRescueTimelineRepository) -> None:
        await repo.append(
            RescueTimelineEntry(
                entry_id=uuid_hex(),
                rescue_id="r-001",
                event_type=RescueEventType.EVENT,
                timestamp=datetime.now(UTC),
            )
        )
        await repo.append(
            RescueTimelineEntry(
                entry_id=uuid_hex(),
                rescue_id="r-001",
                event_type=RescueEventType.ACTION,
                timestamp=datetime.now(UTC),
            )
        )
        entries = await repo.list_by_rescue("r-001")
        assert len(entries) == 2

    async def test_list_empty(self, repo: MemoryRescueTimelineRepository) -> None:
        assert await repo.list_by_rescue("nope") == []


class TestMemoryRescueTeamRepository:
    @pytest.fixture
    def repo(self) -> MemoryRescueTeamRepository:
        return MemoryRescueTeamRepository()

    async def test_save_and_list(self, repo: MemoryRescueTeamRepository) -> None:
        await repo.save_member(
            RescueTeamMember(
                member_id=uuid_hex(),
                rescue_id="r-001",
                actor_id="nurse-001",
                actor_name="李护士",
                role="ICU护士",
            )
        )
        await repo.save_member(
            RescueTeamMember(
                member_id=uuid_hex(),
                rescue_id="r-001",
                actor_id="dr-001",
                actor_name="王医生",
                role="麻醉科",
            )
        )
        members = await repo.list_by_rescue("r-001")
        assert len(members) == 2

    async def test_save_updates_existing(self, repo: MemoryRescueTeamRepository) -> None:
        await repo.save_member(
            RescueTeamMember(
                member_id="m-001",
                rescue_id="r-001",
                actor_id="nurse-001",
                actor_name="李护士",
                role="ICU护士",
            )
        )
        await repo.save_member(
            RescueTeamMember(
                member_id="m-002",
                rescue_id="r-001",
                actor_id="nurse-001",
                actor_name="李护士",
                role="ICU组长",
            )
        )
        members = await repo.list_by_rescue("r-001")
        assert len(members) == 1
        assert members[0].role == "ICU组长"
