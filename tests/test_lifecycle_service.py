"""RiskEventLifecycleService 测试。"""

from __future__ import annotations

import pytest

from ccalert.application.lifecycle_service import (
    IdempotencyConflictError,
    OptimisticLockError,
    RiskEventLifecycleService,
)
from ccalert.domain.alert_state_machine import InvalidTransitionError
from ccalert.domain.enums import Priority, RiskEventStatus
from tests.conftest import make_event

S = RiskEventStatus


class TestAcknowledge:
    @pytest.mark.asyncio
    async def test_open_to_acknowledged(self, lifecycle_service: RiskEventLifecycleService, event_repo):
        e = make_event()
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.acknowledge(
            e.event_id,
            actor="nurse-1",
            expected_version=1,
        )
        assert result.status == S.ACKNOWLEDGED
        assert result.version == 2

    @pytest.mark.asyncio
    async def test_non_open_rejected(self, lifecycle_service, event_repo):
        e = make_event(status=S.ACKNOWLEDGED, version=1)
        await event_repo.save(e, expected_version=0)
        with pytest.raises(InvalidTransitionError):
            await lifecycle_service.acknowledge(
                e.event_id,
                actor="nurse-1",
                expected_version=1,
            )


class TestStartAssessment:
    @pytest.mark.asyncio
    async def test_acknowledged_to_assessing(self, lifecycle_service, event_repo):
        e = make_event(status=S.ACKNOWLEDGED, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.start_assessment(
            e.event_id,
            actor="doctor-1",
            expected_version=1,
        )
        assert result.status == S.ASSESSING
        assert result.version == 2


class TestRecordAction:
    @pytest.mark.asyncio
    async def test_assessing_to_action(self, lifecycle_service, event_repo):
        e = make_event(status=S.ASSESSING, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.record_action(
            e.event_id,
            actor="doctor-1",
            action_type="medication",
            description="给予抗生素",
            expected_version=1,
        )
        assert result.status == S.ACTION_IN_PROGRESS


class TestScheduleReview:
    @pytest.mark.asyncio
    async def test_action_to_pending_review(self, lifecycle_service, event_repo):
        e = make_event(status=S.ACTION_IN_PROGRESS, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.schedule_review(
            e.event_id,
            actor="doctor-1",
            expected_version=1,
        )
        assert result.status == S.PENDING_REVIEW


class TestResolve:
    @pytest.mark.asyncio
    async def test_pending_review_to_resolved(self, lifecycle_service, event_repo):
        e = make_event(status=S.PENDING_REVIEW, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.resolve(
            e.event_id,
            actor="doctor-1",
            expected_version=1,
        )
        assert result.status == S.RESOLVED
        assert result.version == 2

    @pytest.mark.asyncio
    async def test_resolved_is_not_absolute_terminal_can_reopen(self, lifecycle_service, event_repo):
        e = make_event(status=S.RESOLVED, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.reopen(
            e.event_id,
            actor="doctor-1",
            reason="新发现",
            expected_version=1,
        )
        assert result.status == S.OPEN


class TestDismissFalsePositive:
    @pytest.mark.asyncio
    async def test_assessing_to_dismissed(self, lifecycle_service, event_repo):
        e = make_event(status=S.ASSESSING, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.dismiss_false_positive(
            e.event_id,
            actor="doctor-1",
            reason="假警报",
            expected_version=1,
        )
        assert result.status == S.DISMISSED_FALSE_POSITIVE

    @pytest.mark.asyncio
    async def test_dismissed_is_absolute_terminal(self, lifecycle_service, event_repo):
        e = make_event(status=S.DISMISSED_FALSE_POSITIVE, version=1)
        await event_repo.save(e, expected_version=0)
        with pytest.raises(InvalidTransitionError):
            await lifecycle_service.acknowledge(
                e.event_id,
                actor="nurse-1",
                expected_version=1,
            )

    @pytest.mark.asyncio
    async def test_dismissed_cannot_reopen(self, lifecycle_service, event_repo):
        e = make_event(status=S.DISMISSED_FALSE_POSITIVE, version=1)
        await event_repo.save(e, expected_version=0)
        with pytest.raises(InvalidTransitionError):
            await lifecycle_service.reopen(
                e.event_id,
                actor="doctor-1",
                reason="r",
                expected_version=1,
            )


class TestCancelDataError:
    @pytest.mark.asyncio
    async def test_open_to_cancelled(self, lifecycle_service, event_repo):
        e = make_event(status=S.OPEN, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.cancel_data_error(
            e.event_id,
            actor="system",
            reason="数据源异常",
            expected_version=1,
        )
        assert result.status == S.CANCELLED_DATA_ERROR

    @pytest.mark.asyncio
    async def test_cancelled_is_absolute_terminal(self, lifecycle_service, event_repo):
        e = make_event(status=S.CANCELLED_DATA_ERROR, version=1)
        await event_repo.save(e, expected_version=0)
        with pytest.raises(InvalidTransitionError):
            await lifecycle_service.reopen(
                e.event_id,
                actor="doctor-1",
                reason="r",
                expected_version=1,
            )


class TestReopen:
    @pytest.mark.asyncio
    async def test_resolved_to_open(self, lifecycle_service, event_repo):
        e = make_event(status=S.RESOLVED, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.reopen(
            e.event_id,
            actor="doctor-1",
            reason="新发现",
            expected_version=1,
        )
        assert result.status == S.OPEN
        assert result.version == 2
        assert result.first_detected_at == e.first_detected_at

    @pytest.mark.asyncio
    async def test_reopen_requires_reason(self, lifecycle_service, event_repo):
        e = make_event(status=S.RESOLVED, version=1)
        await event_repo.save(e, expected_version=0)
        with pytest.raises(ValueError, match="reason"):
            await lifecycle_service.reopen(
                e.event_id,
                actor="doctor-1",
                reason="",
                expected_version=1,
            )


class TestEscalate:
    @pytest.mark.asyncio
    async def test_escalate_increases_priority(self, lifecycle_service, event_repo):
        e = make_event(status=S.ACKNOWLEDGED, priority=Priority.P2, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.escalate(
            e.event_id,
            actor="doctor-1",
            to_priority=Priority.P0,
            reason="病情恶化",
            expected_version=1,
        )
        assert result.priority == Priority.P0
        assert result.status == S.ACKNOWLEDGED
        assert result.version == 2

    @pytest.mark.asyncio
    async def test_escalate_lower_priority_rejected(self, lifecycle_service, event_repo):
        e = make_event(status=S.ACKNOWLEDGED, priority=Priority.P1, version=1)
        await event_repo.save(e, expected_version=0)
        with pytest.raises(ValueError, match="只允许提高优先级"):
            await lifecycle_service.escalate(
                e.event_id,
                actor="doctor-1",
                to_priority=Priority.P2,
                reason="r",
                expected_version=1,
            )

    @pytest.mark.asyncio
    async def test_p0_re_escalation_appends_record_no_priority_change(self, lifecycle_service, event_repo):
        e = make_event(status=S.ACKNOWLEDGED, priority=Priority.P0, version=1)
        await event_repo.save(e, expected_version=0)
        result = await lifecycle_service.escalate(
            e.event_id,
            actor="doctor-1",
            to_priority=Priority.P0,
            reason="再次升级通知",
            expected_version=1,
        )
        assert result.priority == Priority.P0
        assert result.version == 2

    @pytest.mark.asyncio
    async def test_cannot_escalate_terminal(self, lifecycle_service, event_repo):
        e = make_event(status=S.RESOLVED, version=1)
        await event_repo.save(e, expected_version=0)
        with pytest.raises(InvalidTransitionError):
            await lifecycle_service.escalate(
                e.event_id,
                actor="doctor-1",
                to_priority=Priority.P0,
                reason="r",
                expected_version=1,
            )


class TestOptimisticLock:
    @pytest.mark.asyncio
    async def test_version_mismatch_rejected(self, lifecycle_service, event_repo):
        e = make_event(version=1)
        await event_repo.save(e, expected_version=0)
        with pytest.raises(OptimisticLockError):
            await lifecycle_service.acknowledge(
                e.event_id,
                actor="nurse-1",
                expected_version=99,
            )


class TestIdempotency:
    @pytest.mark.asyncio
    async def test_same_command_id_same_content_returns_cached(self, lifecycle_service, event_repo):
        e = make_event()
        await event_repo.save(e, expected_version=0)
        cmd_id = "cmd-idem-001"

        r1 = await lifecycle_service.acknowledge(
            e.event_id,
            actor="nurse-1",
            expected_version=1,
            command_id=cmd_id,
        )
        r2 = await lifecycle_service.acknowledge(
            e.event_id,
            actor="nurse-1",
            expected_version=2,
            command_id=cmd_id,
        )
        assert r1.event_id == r2.event_id
        assert r2.version == 2

    @pytest.mark.asyncio
    async def test_same_command_id_different_content_raises(self, lifecycle_service, event_repo):
        e = make_event()
        await event_repo.save(e, expected_version=0)
        cmd_id = "cmd-conflict-001"

        await lifecycle_service.acknowledge(
            e.event_id,
            actor="nurse-1",
            expected_version=1,
            command_id=cmd_id,
        )
        with pytest.raises(IdempotencyConflictError):
            await lifecycle_service.acknowledge(
                e.event_id,
                actor="nurse-2",
                expected_version=2,
                command_id=cmd_id,
            )


class TestEventNotFound:
    @pytest.mark.asyncio
    async def test_nonexistent_event_raises(self, lifecycle_service):
        with pytest.raises(ValueError, match="不存在"):
            await lifecycle_service.acknowledge(
                "no-such-event",
                actor="nurse-1",
                expected_version=1,
            )


class TestSnapshotImmutability:
    @pytest.mark.asyncio
    async def test_repository_returns_independent_copies(self, event_repo):
        e = make_event()
        await event_repo.save(e, expected_version=0)
        r1 = await event_repo.find_by_id(e.event_id)
        r2 = await event_repo.find_by_id(e.event_id)
        assert r1 is not r2
        assert r1 == r2

    @pytest.mark.asyncio
    async def test_version_increases_by_exactly_one(self, lifecycle_service, event_repo):
        e = make_event()
        await event_repo.save(e, expected_version=0)
        r1 = await lifecycle_service.acknowledge(e.event_id, actor="n1", expected_version=1)
        assert r1.version == 2
        r2 = await lifecycle_service.start_assessment(e.event_id, actor="d1", expected_version=2)
        assert r2.version == 3


class TestUnitOfWorkRollback:
    @pytest.mark.asyncio
    async def test_rollback_restores_event_state(self, uow_factory, event_repo):
        e = make_event()
        await event_repo.save(e, expected_version=0)

        with pytest.raises(RuntimeError, match="simulated"):
            async with uow_factory() as uow:
                event = await uow.events.find_by_id(e.event_id)
                new_event = event.model_copy(update={"status": S.ACKNOWLEDGED, "version": event.version + 1})
                await uow.events.save(new_event, expected_version=event.version)
                raise RuntimeError("simulated error")

        restored = await event_repo.find_by_id(e.event_id)
        assert restored is not None
        assert restored.status == S.OPEN
        assert restored.version == 1

    @pytest.mark.asyncio
    async def test_rollback_restores_history(self, uow_factory, history_repo):
        from ccalert.domain.event_history import EventAcknowledgement
        from tests.conftest import utc_now

        with pytest.raises(RuntimeError, match="simulated"):
            async with uow_factory() as uow:
                await uow.history.append_acknowledgement(
                    EventAcknowledgement(
                        ack_id="ack-1",
                        event_id="evt-1",
                        acknowledged_by="n1",
                        acknowledged_at=utc_now(),
                    )
                )
                raise RuntimeError("simulated error")

        result = await history_repo.list_by_event("evt-1")
        assert result["acknowledgements"] == []

    @pytest.mark.asyncio
    async def test_rollback_restores_commands(self, uow_factory, command_repo):
        with pytest.raises(RuntimeError, match="simulated"):
            async with uow_factory() as uow:
                await uow.commands.record("cmd-1", "evt-1")
                raise RuntimeError("simulated error")

        assert await command_repo.get_result("cmd-1") is None


class TestFullLifecycle:
    @pytest.mark.asyncio
    async def test_complete_happy_path(self, lifecycle_service, event_repo):
        e = make_event()
        await event_repo.save(e, expected_version=0)

        e = await lifecycle_service.acknowledge(e.event_id, actor="n1", expected_version=1)
        assert e.status == S.ACKNOWLEDGED

        e = await lifecycle_service.start_assessment(e.event_id, actor="d1", expected_version=2)
        assert e.status == S.ASSESSING

        e = await lifecycle_service.record_action(
            e.event_id,
            actor="d1",
            action_type="med",
            description="用药",
            expected_version=3,
        )
        assert e.status == S.ACTION_IN_PROGRESS

        e = await lifecycle_service.schedule_review(e.event_id, actor="d1", expected_version=4)
        assert e.status == S.PENDING_REVIEW

        e = await lifecycle_service.resolve(e.event_id, actor="d1", expected_version=5)
        assert e.status == S.RESOLVED

        e = await lifecycle_service.reopen(e.event_id, actor="d1", reason="复发", expected_version=6)
        assert e.status == S.OPEN

        e = await lifecycle_service.acknowledge(e.event_id, actor="n2", expected_version=7)
        assert e.status == S.ACKNOWLEDGED
        assert e.version == 8
