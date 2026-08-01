"""幂等结果快照测试。"""

from __future__ import annotations

import pytest

from ccalert.application.lifecycle_service import (
    FixedClock,
    RiskEventLifecycleService,
)
from ccalert.domain.enums import RiskEventStatus
from ccalert.infra.memory_repository import (
    MemoryCommandLogRepository,
    MemoryEventHistoryRepository,
    MemoryLifecycleUnitOfWork,
    MemoryRiskEventRepository,
)
from tests.conftest import make_event, utc_now


class TestIdempotentResultSnapshot:
    @pytest.mark.asyncio
    async def test_replay_returns_original_snapshot_not_current_state(self):
        """重放命令返回原始结果快照，不返回当前状态。"""
        event_repo = MemoryRiskEventRepository()
        history_repo = MemoryEventHistoryRepository()
        command_repo = MemoryCommandLogRepository()
        import asyncio

        lock = asyncio.Lock()
        clock = FixedClock(utc_now())

        def factory():
            return MemoryLifecycleUnitOfWork(
                events=event_repo,
                history=history_repo,
                commands=command_repo,
                lock=lock,
            )

        svc = RiskEventLifecycleService(factory, clock=clock)

        e = make_event()
        await event_repo.save(e, expected_version=0)

        # 1. 执行 acknowledge，结果 version=2
        cmd_id = "cmd-snap-001"
        r1 = await svc.acknowledge(
            e.event_id,
            actor="n1",
            expected_version=1,
            command_id=cmd_id,
        )
        assert r1.version == 2
        assert r1.status == RiskEventStatus.ACKNOWLEDGED

        # 2. 继续推进事件到 version=3
        r2 = await svc.start_assessment(e.event_id, actor="d1", expected_version=2)
        assert r2.version == 3

        # 3. 重放原 acknowledge command_id
        r3 = await svc.acknowledge(
            e.event_id,
            actor="n1",
            expected_version=3,
            command_id=cmd_id,
        )

        # 4. 返回原始 version=2 结果，不是当前 version=3
        assert r3.version == 2
        assert r3.status == RiskEventStatus.ACKNOWLEDGED

        # 5. Repository 状态仍保持 version=3
        current = await event_repo.find_by_id(e.event_id)
        assert current is not None
        assert current.version == 3
        assert current.status == RiskEventStatus.ASSESSING

    @pytest.mark.asyncio
    async def test_replay_does_not_increment_version(self):
        """重放不增加 version。"""
        event_repo = MemoryRiskEventRepository()
        history_repo = MemoryEventHistoryRepository()
        command_repo = MemoryCommandLogRepository()
        import asyncio

        lock = asyncio.Lock()
        clock = FixedClock(utc_now())

        def factory():
            return MemoryLifecycleUnitOfWork(
                events=event_repo,
                history=history_repo,
                commands=command_repo,
                lock=lock,
            )

        svc = RiskEventLifecycleService(factory, clock=clock)

        e = make_event()
        await event_repo.save(e, expected_version=0)

        cmd_id = "cmd-snap-002"
        await svc.acknowledge(e.event_id, actor="n1", expected_version=1, command_id=cmd_id)

        # 重放
        r = await svc.acknowledge(e.event_id, actor="n1", expected_version=2, command_id=cmd_id)
        assert r.version == 2  # 原始结果

        # 再次重放
        r2 = await svc.acknowledge(e.event_id, actor="n1", expected_version=2, command_id=cmd_id)
        assert r2.version == 2  # 仍为原始结果

    @pytest.mark.asyncio
    async def test_replay_does_not_append_history(self):
        """重放不追加历史记录。"""
        event_repo = MemoryRiskEventRepository()
        history_repo = MemoryEventHistoryRepository()
        command_repo = MemoryCommandLogRepository()
        import asyncio

        lock = asyncio.Lock()
        clock = FixedClock(utc_now())

        def factory():
            return MemoryLifecycleUnitOfWork(
                events=event_repo,
                history=history_repo,
                commands=command_repo,
                lock=lock,
            )

        svc = RiskEventLifecycleService(factory, clock=clock)

        e = make_event()
        await event_repo.save(e, expected_version=0)

        cmd_id = "cmd-snap-003"
        await svc.acknowledge(e.event_id, actor="n1", expected_version=1, command_id=cmd_id)

        # 记录当前历史长度
        history_before = await history_repo.list_by_event(e.event_id)
        ack_count_before = len(history_before["acknowledgements"])

        # 重放
        await svc.acknowledge(e.event_id, actor="n1", expected_version=2, command_id=cmd_id)

        # 历史长度不变
        history_after = await history_repo.list_by_event(e.event_id)
        ack_count_after = len(history_after["acknowledgements"])
        assert ack_count_after == ack_count_before
