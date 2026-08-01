"""UnitOfWork 并发隔离测试。"""

from __future__ import annotations

import asyncio

import pytest

from ccalert.application.lifecycle_service import FixedClock, RiskEventLifecycleService
from ccalert.domain.enums import RiskEventStatus
from ccalert.infra.memory_repository import (
    MemoryCommandLogRepository,
    MemoryEventHistoryRepository,
    MemoryLifecycleUnitOfWork,
    MemoryRiskEventRepository,
)
from tests.conftest import make_event, utc_now


class TestUnitOfWorkConcurrency:
    @pytest.mark.asyncio
    async def test_concurrent_updates_same_event_only_one_succeeds(self):
        """并发更新同一事件时，乐观锁保证最多一个成功。"""
        event_repo = MemoryRiskEventRepository()
        history_repo = MemoryEventHistoryRepository()
        command_repo = MemoryCommandLogRepository()
        lock = asyncio.Lock()
        clock = FixedClock(utc_now())

        def factory():
            return MemoryLifecycleUnitOfWork(
                events=event_repo,
                history=history_repo,
                commands=command_repo,
                lock=lock,
            )

        e = make_event(version=1)
        await event_repo.save(e, expected_version=0)

        svc = RiskEventLifecycleService(factory, clock=clock)

        # 并发发起两个 acknowledge
        results = await asyncio.gather(
            svc.acknowledge(e.event_id, actor="n1", expected_version=1),
            svc.acknowledge(e.event_id, actor="n2", expected_version=1),
            return_exceptions=True,
        )

        successes = [r for r in results if not isinstance(r, Exception)]
        failures = [r for r in results if isinstance(r, Exception)]

        assert len(successes) == 1
        assert len(failures) == 1
        assert successes[0].status == RiskEventStatus.ACKNOWLEDGED

    @pytest.mark.asyncio
    async def test_cannot_enter_uow_twice(self):
        """同一 UnitOfWork 不能重复进入。"""
        event_repo = MemoryRiskEventRepository()
        history_repo = MemoryEventHistoryRepository()
        command_repo = MemoryCommandLogRepository()
        lock = asyncio.Lock()

        uow = MemoryLifecycleUnitOfWork(
            events=event_repo,
            history=history_repo,
            commands=command_repo,
            lock=lock,
        )
        async with uow:
            with pytest.raises(RuntimeError, match="不能重复进入"):
                async with uow:
                    pass

    @pytest.mark.asyncio
    async def test_cannot_commit_twice(self):
        """commit 后不能重复 commit。"""
        event_repo = MemoryRiskEventRepository()
        history_repo = MemoryEventHistoryRepository()
        command_repo = MemoryCommandLogRepository()
        lock = asyncio.Lock()

        uow = MemoryLifecycleUnitOfWork(
            events=event_repo,
            history=history_repo,
            commands=command_repo,
            lock=lock,
        )
        async with uow:
            await uow.commit()
            with pytest.raises(RuntimeError, match="已提交"):
                await uow.commit()

    @pytest.mark.asyncio
    async def test_lock_released_after_exception(self):
        """异常后锁必须释放。"""
        event_repo = MemoryRiskEventRepository()
        history_repo = MemoryEventHistoryRepository()
        command_repo = MemoryCommandLogRepository()
        lock = asyncio.Lock()

        def factory():
            return MemoryLifecycleUnitOfWork(
                events=event_repo,
                history=history_repo,
                commands=command_repo,
                lock=lock,
            )

        with pytest.raises(RuntimeError):
            async with factory():
                raise RuntimeError("simulated")

        # 锁已释放，可以再次进入
        async with factory():
            pass  # 不应死锁

    @pytest.mark.asyncio
    async def test_rollback_restores_state_on_exception(self):
        """异常时自动回滚。"""
        event_repo = MemoryRiskEventRepository()
        history_repo = MemoryEventHistoryRepository()
        command_repo = MemoryCommandLogRepository()
        lock = asyncio.Lock()

        e = make_event()
        await event_repo.save(e, expected_version=0)

        def factory():
            return MemoryLifecycleUnitOfWork(
                events=event_repo,
                history=history_repo,
                commands=command_repo,
                lock=lock,
            )

        with pytest.raises(RuntimeError, match="simulated"):
            async with factory() as uow:
                event = await uow.events.find_by_id(e.event_id)
                new_event = event.model_copy(update={"status": RiskEventStatus.ACKNOWLEDGED, "version": 2})
                await uow.events.save(new_event, expected_version=1)
                raise RuntimeError("simulated error")

        restored = await event_repo.find_by_id(e.event_id)
        assert restored is not None
        assert restored.status == RiskEventStatus.OPEN
        assert restored.version == 1
