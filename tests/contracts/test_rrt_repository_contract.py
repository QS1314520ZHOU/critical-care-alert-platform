"""Contract tests for RrtCallRepository and RrtTimelineRepository implementations.

Both MemoryRrtCallRepository and PGRrtCallRepository must satisfy these contracts.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.commands import uuid_hex
from ccalert.domain.rrt import (
    RrtCall,
    RrtCallStatus,
    RrtTimelineEntry,
    RrtTriggerType,
)
from ccalert.infra.memory_rrt_repository import MemoryRrtCallRepository, MemoryRrtTimelineRepository


def _make_call(
    call_id: str | None = None,
    org_id: str = "org-001",
    patient_id: str = "p-001",
    encounter_id: str = "e-001",
    event_id: str = "",
    status: RrtCallStatus = RrtCallStatus.PENDING,
    dept_code: str = "ICU",
    severity: str = "high",
    version: int = 1,
) -> RrtCall:
    now = datetime.now(UTC)
    return RrtCall(
        call_id=call_id or uuid_hex(),
        organization_id=org_id,
        facility_id="fac-001",
        patient_id=patient_id,
        encounter_id=encounter_id,
        event_id=event_id,
        patient_name="测试患者",
        patient_age=65,
        patient_gender="男",
        bed_code="ICU-01",
        dept_code=dept_code,
        dept_name="重症监护室",
        trigger_type=RrtTriggerType.MANUAL_CALL,
        trigger_reason="测试原因",
        severity=severity,
        event_type="呼吸心跳骤停",
        status=status,
        version=version,
        called_at=now,
        created_at=now,
        updated_at=now,
    )


def _make_timeline_entry(
    entry_id: str | None = None,
    call_id: str = "call-001",
    status: RrtCallStatus = RrtCallStatus.PENDING,
) -> RrtTimelineEntry:
    return RrtTimelineEntry(
        entry_id=entry_id or uuid_hex(),
        call_id=call_id,
        status=status,
        timestamp=datetime.now(UTC),
        note=f"状态: {status.value}",
    )


class TestMemoryRrtCallRepository:
    """Contract tests for MemoryRrtCallRepository."""

    @pytest.fixture
    def repo(self) -> MemoryRrtCallRepository:
        return MemoryRrtCallRepository()

    async def test_save_and_find_by_id(self, repo: MemoryRrtCallRepository) -> None:
        call = _make_call(call_id="c-001")
        await repo.save(call)
        found = await repo.find_by_id("c-001", "org-001")
        assert found is not None
        assert found.call_id == "c-001"
        assert found.status == RrtCallStatus.PENDING

    async def test_find_nonexistent_returns_none(self, repo: MemoryRrtCallRepository) -> None:
        found = await repo.find_by_id("nonexistent", "org-001")
        assert found is None

    async def test_find_by_id_wrong_org_returns_none(self, repo: MemoryRrtCallRepository) -> None:
        call = _make_call(call_id="c-001", org_id="org-001")
        await repo.save(call)
        found = await repo.find_by_id("c-001", "org-002")
        assert found is None

    async def test_save_updates_existing(self, repo: MemoryRrtCallRepository) -> None:
        call = _make_call(call_id="c-001", status=RrtCallStatus.PENDING, version=1)
        await repo.save(call)
        updated = _make_call(call_id="c-001", status=RrtCallStatus.ACCEPTED, version=2)
        await repo.save(updated)
        found = await repo.find_by_id("c-001", "org-001")
        assert found is not None
        assert found.status == RrtCallStatus.ACCEPTED
        assert found.version == 2

    async def test_list_active_excludes_terminal(self, repo: MemoryRrtCallRepository) -> None:
        await repo.save(_make_call(call_id="c-001", status=RrtCallStatus.PENDING))
        await repo.save(_make_call(call_id="c-002", status=RrtCallStatus.ACCEPTED))
        await repo.save(_make_call(call_id="c-003", status=RrtCallStatus.COMPLETED))
        await repo.save(_make_call(call_id="c-004", status=RrtCallStatus.CANCELLED))
        await repo.save(_make_call(call_id="c-005", status=RrtCallStatus.TIMEOUT_ESCALATED))

        active = await repo.list_active("org-001")
        active_ids = {c.call_id for c in active}
        assert "c-001" in active_ids
        assert "c-002" in active_ids
        assert "c-003" not in active_ids
        assert "c-004" not in active_ids
        assert "c-005" not in active_ids

    async def test_list_active_filter_by_dept(self, repo: MemoryRrtCallRepository) -> None:
        await repo.save(_make_call(call_id="c-001", dept_code="ICU"))
        await repo.save(_make_call(call_id="c-002", dept_code="ER"))

        filtered = await repo.list_active("org-001", dept_code="ICU")
        assert len(filtered) == 1
        assert filtered[0].call_id == "c-001"

    async def test_list_active_filter_by_severity(self, repo: MemoryRrtCallRepository) -> None:
        await repo.save(_make_call(call_id="c-001", severity="high"))
        await repo.save(_make_call(call_id="c-002", severity="critical"))

        filtered = await repo.list_active("org-001", severity="critical")
        assert len(filtered) == 1
        assert filtered[0].call_id == "c-002"

    async def test_list_active_org_isolation(self, repo: MemoryRrtCallRepository) -> None:
        await repo.save(_make_call(call_id="c-001", org_id="org-001"))
        await repo.save(_make_call(call_id="c-002", org_id="org-002"))

        org1 = await repo.list_active("org-001")
        assert len(org1) == 1
        assert org1[0].call_id == "c-001"

    async def test_list_by_event(self, repo: MemoryRrtCallRepository) -> None:
        await repo.save(_make_call(call_id="c-001", event_id="evt-001"))
        await repo.save(_make_call(call_id="c-002", event_id="evt-002"))
        await repo.save(_make_call(call_id="c-003", event_id="evt-001"))

        calls = await repo.list_by_event("evt-001")
        assert len(calls) == 2

    async def test_count_active(self, repo: MemoryRrtCallRepository) -> None:
        await repo.save(_make_call(call_id="c-001", status=RrtCallStatus.PENDING))
        await repo.save(_make_call(call_id="c-002", status=RrtCallStatus.COMPLETED))
        count = await repo.count_active("org-001")
        assert count == 1

    async def test_avg_response_time(self, repo: MemoryRrtCallRepository) -> None:
        now = datetime.now(UTC)
        call = _make_call(call_id="c-001", status=RrtCallStatus.COMPLETED)
        data = call.model_dump(mode="python")
        data["called_at"] = now
        data["on_scene_at"] = now.replace(second=now.second + 30) if now.second < 30 else now
        completed = RrtCall.model_validate(data)
        await repo.save(completed)
        avg = await repo.avg_response_time("org-001")
        assert avg >= 0

    async def test_success_rate(self, repo: MemoryRrtCallRepository) -> None:
        await repo.save(_make_call(call_id="c-001", status=RrtCallStatus.COMPLETED))
        await repo.save(_make_call(call_id="c-002", status=RrtCallStatus.CANCELLED))
        await repo.save(_make_call(call_id="c-003", status=RrtCallStatus.PENDING))
        rate = await repo.success_rate("org-001")
        assert 0.0 < rate < 1.0


class TestMemoryRrtTimelineRepository:
    """Contract tests for MemoryRrtTimelineRepository."""

    @pytest.fixture
    def repo(self) -> MemoryRrtTimelineRepository:
        return MemoryRrtTimelineRepository()

    async def test_append_and_list(self, repo: MemoryRrtTimelineRepository) -> None:
        await repo.append(_make_timeline_entry(call_id="c-001", status=RrtCallStatus.PENDING))
        await repo.append(_make_timeline_entry(call_id="c-001", status=RrtCallStatus.ACCEPTED))
        await repo.append(_make_timeline_entry(call_id="c-002", status=RrtCallStatus.PENDING))

        entries = await repo.list_by_call("c-001")
        assert len(entries) == 2
        assert entries[0].status == RrtCallStatus.PENDING
        assert entries[1].status == RrtCallStatus.ACCEPTED

    async def test_list_empty_call(self, repo: MemoryRrtTimelineRepository) -> None:
        entries = await repo.list_by_call("nonexistent")
        assert entries == []
