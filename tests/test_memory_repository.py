"""内存 Repository 测试。"""

from __future__ import annotations

import pytest

from ccalert.application.lifecycle_service import OptimisticLockError
from ccalert.domain.enums import RiskEventStatus
from ccalert.infra.memory_repository import (
    MemoryCommandLogRepository,
    MemoryEventHistoryRepository,
    MemoryRiskEventRepository,
)
from tests.conftest import make_event


class TestRiskEventRepository:
    @pytest.mark.asyncio
    async def test_save_and_find(self):
        repo = MemoryRiskEventRepository()
        e = make_event()
        eid = await repo.save(e, expected_version=0)
        assert eid == e.event_id
        found = await repo.find_by_id(eid)
        assert found is not None
        assert found.event_id == e.event_id

    @pytest.mark.asyncio
    async def test_find_nonexistent(self):
        repo = MemoryRiskEventRepository()
        assert await repo.find_by_id("nope") is None

    @pytest.mark.asyncio
    async def test_find_active_filters_terminal(self):
        repo = MemoryRiskEventRepository()
        active = make_event(event_id="e1", status=RiskEventStatus.OPEN)
        resolved = make_event(
            event_id="e2",
            deduplication_key="dedup-e2",
            status=RiskEventStatus.RESOLVED,
        )
        await repo.save(active, expected_version=0)
        await repo.save(resolved, expected_version=0)
        result = await repo.find_active_by_patient("org-1", "pat-1")
        assert len(result) == 1
        assert result[0].event_id == "e1"

    @pytest.mark.asyncio
    async def test_deduplication_key(self):
        repo = MemoryRiskEventRepository()
        e1 = make_event(event_id="e1")
        await repo.save(e1, expected_version=0)
        e2 = make_event(event_id="e2")
        result = await repo.save(e2, expected_version=0)
        assert result == "e1"

    @pytest.mark.asyncio
    async def test_exists_by_deduplication_key(self):
        repo = MemoryRiskEventRepository()
        e = make_event()
        await repo.save(e, expected_version=0)
        found = await repo.exists_by_deduplication_key("org-1", "dedup-001")
        assert found is not None
        assert found.event_id == e.event_id

    @pytest.mark.asyncio
    async def test_different_org_same_dedup_key(self):
        repo = MemoryRiskEventRepository()
        e1 = make_event(event_id="e1", organization_id="org-1")
        e2 = make_event(event_id="e2", organization_id="org-2", deduplication_key="dedup-001")
        await repo.save(e1, expected_version=0)
        result = await repo.save(e2, expected_version=0)
        assert result == "e2"

    @pytest.mark.asyncio
    async def test_list_active_with_filters(self):
        repo = MemoryRiskEventRepository()
        e1 = make_event(event_id="e1", facility_id="f1", dept_code="ICU")
        e2 = make_event(event_id="e2", deduplication_key="d2", facility_id="f2", dept_code="ER")
        await repo.save(e1, expected_version=0)
        await repo.save(e2, expected_version=0)

        all_active = await repo.list_active("org-1")
        assert len(all_active) == 2

        filtered = await repo.list_active("org-1", facility_id="f1")
        assert len(filtered) == 1
        assert filtered[0].event_id == "e1"

    @pytest.mark.asyncio
    async def test_optimistic_lock_on_update(self):
        repo = MemoryRiskEventRepository()
        e = make_event(version=1)
        await repo.save(e, expected_version=0)

        updated = e.model_copy(update={"status": RiskEventStatus.ACKNOWLEDGED, "version": 2})
        await repo.save(updated, expected_version=1)

        with pytest.raises(OptimisticLockError):
            await repo.save(updated, expected_version=1)  # version 已变为 2

    @pytest.mark.asyncio
    async def test_returns_independent_copies(self):
        repo = MemoryRiskEventRepository()
        e = make_event()
        await repo.save(e, expected_version=0)
        r1 = await repo.find_by_id(e.event_id)
        r2 = await repo.find_by_id(e.event_id)
        assert r1 is not r2
        assert r1 == r2


class TestEventHistoryRepository:
    @pytest.mark.asyncio
    async def test_list_empty(self):
        repo = MemoryEventHistoryRepository()
        result = await repo.list_by_event("evt-001")
        assert all(v == [] for v in result.values())


class TestCommandLogRepository:
    @pytest.mark.asyncio
    async def test_try_acquire_first_time(self):
        repo = MemoryCommandLogRepository()
        assert await repo.try_acquire("cmd-1", "evt-1") is True

    @pytest.mark.asyncio
    async def test_try_acquire_duplicate(self):
        repo = MemoryCommandLogRepository()
        await repo.try_acquire("cmd-1", "evt-1")
        assert await repo.try_acquire("cmd-1", "evt-1") is False

    @pytest.mark.asyncio
    async def test_get_result(self):
        repo = MemoryCommandLogRepository()
        assert await repo.get_result("cmd-1") is None
        await repo.record("cmd-1", "evt-1")
        assert await repo.get_result("cmd-1") == "evt-1"
