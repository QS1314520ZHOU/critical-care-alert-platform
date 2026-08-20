"""风险事件生命周期服务。

负责：状态校验、乐观锁、追加式历史、幂等命令。
不负责：通知发送、RBAC 授权判断。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from ..domain.alert_state_machine import AlertStateMachine, InvalidTransitionError
from ..domain.commands import LifecycleCommand, compute_fingerprint, uuid_hex
from ..domain.enums import Priority, RiskEventStatus
from ..domain.event_history import (
    EventAcknowledgement,
    EventAction,
    EventEscalation,
    EventReopened,
    EventReview,
)
from ..domain.repository import (
    CommandLogRepository,
    EventHistoryRepository,
    RiskEventRepository,
)
from ..domain.risk_event import RiskEvent

# ---------------------------------------------------------------------------
# Clock
# ---------------------------------------------------------------------------


@runtime_checkable
class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class FixedClock:
    def __init__(self, fixed: datetime) -> None:
        self._now = fixed

    def now(self) -> datetime:
        return self._now


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class OptimisticLockError(Exception):
    def __init__(self, event_id: str, expected: int, actual: int) -> None:
        self.event_id = event_id
        self.expected = expected
        self.actual = actual
        super().__init__(f"乐观锁冲突: event={event_id}, expected=v{expected}, actual=v{actual}")


class IdempotencyConflictError(Exception):
    def __init__(self, command_id: str) -> None:
        self.command_id = command_id
        super().__init__(f"幂等冲突: command_id={command_id} 已执行但请求内容不同")


# ---------------------------------------------------------------------------
# UnitOfWork
# ---------------------------------------------------------------------------


class LifecycleUnitOfWork(ABC):
    events: RiskEventRepository
    history: EventHistoryRepository
    commands: CommandLogRepository
    receipts: Any  # EventGenerationReceiptRepository — typed in concrete impl

    @abstractmethod
    async def commit(self) -> None: ...

    @abstractmethod
    async def rollback(self) -> None: ...

    @abstractmethod
    async def __aenter__(self) -> LifecycleUnitOfWork: ...

    @abstractmethod
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None: ...


# ---------------------------------------------------------------------------
# Priority ordering
# ---------------------------------------------------------------------------

_PRIORITY_ORDER: dict[Priority, int] = {
    Priority.P3: 0,
    Priority.P2: 1,
    Priority.P1: 2,
    Priority.P0: 3,
}


# ---------------------------------------------------------------------------
# Lifecycle Service
# ---------------------------------------------------------------------------


class RiskEventLifecycleService:
    """风险事件生命周期管理。

    .. deprecated:: 3.2
        已废弃。所有 RiskEvent 状态变更必须通过 ClinicalWorkflowService。
        此类仅保留用于测试和兼容性。新代码不得直接调用此类方法。

    RiskEvent 是不可变快照，所有修改通过 model_dump + model_validate 创建新快照。
    幂等检查在状态机校验之前执行，确保重放命令直接返回缓存结果。
    """

    def __init__(self, uow_factory: Any, clock: Clock | None = None) -> None:
        self._uow_factory = uow_factory
        self._clock = clock or SystemClock()

    def _now(self) -> datetime:
        return self._clock.now()

    def _advance(self, event: RiskEvent, **overrides: Any) -> RiskEvent:
        """创建新的事件快照，version + 1。使用 model_dump + model_validate 确保完整验证。"""
        data = event.model_dump(mode="python")
        data["version"] = event.version + 1
        data["updated_at"] = self._now()
        data.update(overrides)
        return RiskEvent.model_validate(data)

    # ------------------------------------------------------------------
    # acknowledge
    # ------------------------------------------------------------------

    async def acknowledge(
        self,
        event_id: str,
        *,
        actor: str,
        note: str = "",
        expected_version: int,
        command_id: str | None = None,
    ) -> RiskEvent:
        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="acknowledge",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
                note=note,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            AlertStateMachine.validate_transition(event.status, RiskEventStatus.ACKNOWLEDGED)
            self._check_version(event, expected_version)

            now = self._now()
            new_event = self._advance(event, status=RiskEventStatus.ACKNOWLEDGED, last_evaluated_at=now)
            await uow.events.save(new_event, expected_version=event.version)

            await uow.history.append_acknowledgement(
                EventAcknowledgement(
                    ack_id=uuid_hex(),
                    event_id=event_id,
                    acknowledged_by=actor,
                    acknowledged_at=now,
                    note=note,
                )
            )

            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # start_assessment
    # ------------------------------------------------------------------

    async def start_assessment(
        self,
        event_id: str,
        *,
        actor: str,
        expected_version: int,
        command_id: str | None = None,
    ) -> RiskEvent:
        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="start_assessment",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            AlertStateMachine.validate_transition(event.status, RiskEventStatus.ASSESSING)
            self._check_version(event, expected_version)

            new_event = self._advance(event, status=RiskEventStatus.ASSESSING, last_evaluated_at=self._now())
            await uow.events.save(new_event, expected_version=event.version)
            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # record_action
    # ------------------------------------------------------------------

    async def record_action(
        self,
        event_id: str,
        *,
        actor: str,
        action_type: str,
        description: str,
        expected_version: int,
        command_id: str | None = None,
    ) -> RiskEvent:
        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="record_action",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
                action_type=action_type,
                description=description,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            AlertStateMachine.validate_transition(event.status, RiskEventStatus.ACTION_IN_PROGRESS)
            self._check_version(event, expected_version)

            now = self._now()
            new_event = self._advance(event, status=RiskEventStatus.ACTION_IN_PROGRESS, last_evaluated_at=now)
            await uow.events.save(new_event, expected_version=event.version)

            await uow.history.append_action(
                EventAction(
                    action_id=uuid_hex(),
                    event_id=event_id,
                    action_type=action_type,
                    description=description,
                    performed_by=actor,
                    performed_at=now,
                )
            )

            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # schedule_review
    # ------------------------------------------------------------------

    async def schedule_review(
        self,
        event_id: str,
        *,
        actor: str,
        expected_version: int,
        command_id: str | None = None,
    ) -> RiskEvent:
        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="schedule_review",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            AlertStateMachine.validate_transition(event.status, RiskEventStatus.PENDING_REVIEW)
            self._check_version(event, expected_version)

            new_event = self._advance(event, status=RiskEventStatus.PENDING_REVIEW, last_evaluated_at=self._now())
            await uow.events.save(new_event, expected_version=event.version)
            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # resolve
    # ------------------------------------------------------------------

    async def resolve(
        self,
        event_id: str,
        *,
        actor: str,
        note: str = "",
        expected_version: int,
        command_id: str | None = None,
    ) -> RiskEvent:
        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="resolve",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
                note=note,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            AlertStateMachine.validate_transition(event.status, RiskEventStatus.RESOLVED)
            self._check_version(event, expected_version)

            now = self._now()
            new_event = self._advance(event, status=RiskEventStatus.RESOLVED, last_evaluated_at=now)
            await uow.events.save(new_event, expected_version=event.version)

            await uow.history.append_review(
                EventReview(
                    review_id=uuid_hex(),
                    event_id=event_id,
                    reviewed_by=actor,
                    reviewed_at=now,
                    outcome="resolved",
                    note=note,
                )
            )

            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # dismiss_false_positive
    # ------------------------------------------------------------------

    async def dismiss_false_positive(
        self,
        event_id: str,
        *,
        actor: str,
        reason: str,
        expected_version: int,
        command_id: str | None = None,
    ) -> RiskEvent:
        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="dismiss_false_positive",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
                reason=reason,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            AlertStateMachine.validate_transition(event.status, RiskEventStatus.DISMISSED_FALSE_POSITIVE)
            self._check_version(event, expected_version)

            now = self._now()
            new_event = self._advance(event, status=RiskEventStatus.DISMISSED_FALSE_POSITIVE, last_evaluated_at=now)
            await uow.events.save(new_event, expected_version=event.version)

            await uow.history.append_review(
                EventReview(
                    review_id=uuid_hex(),
                    event_id=event_id,
                    reviewed_by=actor,
                    reviewed_at=now,
                    outcome="dismissed_false_positive",
                    note=reason,
                )
            )

            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # cancel_data_error
    # ------------------------------------------------------------------

    async def cancel_data_error(
        self,
        event_id: str,
        *,
        actor: str,
        reason: str,
        expected_version: int,
        command_id: str | None = None,
    ) -> RiskEvent:
        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="cancel_data_error",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
                reason=reason,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            AlertStateMachine.validate_transition(event.status, RiskEventStatus.CANCELLED_DATA_ERROR)
            self._check_version(event, expected_version)

            now = self._now()
            new_event = self._advance(event, status=RiskEventStatus.CANCELLED_DATA_ERROR, last_evaluated_at=now)
            await uow.events.save(new_event, expected_version=event.version)

            await uow.history.append_review(
                EventReview(
                    review_id=uuid_hex(),
                    event_id=event_id,
                    reviewed_by=actor,
                    reviewed_at=now,
                    outcome="cancelled_data_error",
                    note=reason,
                )
            )

            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # reopen
    # ------------------------------------------------------------------

    async def reopen(
        self,
        event_id: str,
        *,
        actor: str,
        reason: str,
        expected_version: int,
        command_id: str | None = None,
    ) -> RiskEvent:
        if not reason.strip():
            raise ValueError("reopen 必须填写 reason")

        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="reopen",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
                reason=reason,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            AlertStateMachine.validate_transition(event.status, RiskEventStatus.OPEN)
            self._check_version(event, expected_version)

            now = self._now()
            new_event = self._advance(
                event,
                status=RiskEventStatus.OPEN,
                last_evaluated_at=now,
                updated_at=now,
            )
            await uow.events.save(new_event, expected_version=event.version)

            await uow.history.append_reopen(
                EventReopened(
                    reopen_id=uuid_hex(),
                    event_id=event_id,
                    reason=reason,
                    reopened_by=actor,
                    reopened_at=now,
                    from_status=event.status,
                )
            )

            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # escalate
    # ------------------------------------------------------------------

    async def escalate(
        self,
        event_id: str,
        *,
        actor: str,
        to_priority: Priority,
        reason: str,
        expected_version: int,
        policy_id: str = "",
        command_id: str | None = None,
    ) -> RiskEvent:
        async with self._uow_factory() as uow:
            event = await self._load_event(uow, event_id)
            cmd = LifecycleCommand(
                command_type="escalate",
                organization_id=event.organization_id,
                event_id=event_id,
                actor_id=actor,
                reason=reason,
                to_priority=to_priority.value,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                return cached

            if AlertStateMachine.is_terminal(event.status) or event.status == RiskEventStatus.RESOLVED:
                raise InvalidTransitionError(event.status, event.status)
            self._check_version(event, expected_version)

            current_order = _PRIORITY_ORDER[event.priority]
            target_order = _PRIORITY_ORDER[to_priority]
            if target_order < current_order:
                raise ValueError(f"升级只允许提高优先级: {event.priority.value} → {to_priority.value} 不允许")

            now = self._now()
            if target_order > current_order:
                new_event = self._advance(event, priority=to_priority, last_evaluated_at=now)
            else:
                new_event = self._advance(event, last_evaluated_at=now)

            await uow.events.save(new_event, expected_version=event.version)

            history = await uow.history.list_by_event(event_id)
            escalation_count = len(history.get("escalations", []))

            await uow.history.append_escalation(
                EventEscalation(
                    escalation_id=uuid_hex(),
                    event_id=event_id,
                    previous_priority=event.priority,
                    new_priority=to_priority,
                    escalation_level=escalation_count + 1,
                    reason=reason,
                    escalated_by=actor,
                    triggered_at=now,
                    policy_id=policy_id,
                )
            )

            await self._record_command(uow, cmd_id, cmd, new_event, fp)
            await uow.commit()
            return new_event

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------

    async def _check_idempotency(
        self,
        uow: LifecycleUnitOfWork,
        command_id: str,
        fingerprint: str,
    ) -> RiskEvent | None:
        """检查幂等性。已执行且指纹匹配则返回缓存的结果快照；冲突则抛异常。"""
        existing_event_id = await uow.commands.get_result(command_id)
        if existing_event_id is None:
            return None
        fp_match = await uow.commands.check_fingerprint(command_id, fingerprint)
        if not fp_match:
            raise IdempotencyConflictError(command_id)
        snapshot = await uow.commands.get_result_snapshot(command_id)
        if snapshot is not None:
            return snapshot
        event = await uow.events.find_by_id(existing_event_id)
        return event

    async def _load_event(self, uow: LifecycleUnitOfWork, event_id: str) -> RiskEvent:
        event = await uow.events.find_by_id(event_id)
        if event is None:
            raise ValueError(f"事件不存在: {event_id}")
        return event

    @staticmethod
    def _check_version(event: RiskEvent, expected: int) -> None:
        if event.version != expected:
            raise OptimisticLockError(event.event_id, expected, event.version)

    async def _record_command(
        self,
        uow: LifecycleUnitOfWork,
        command_id: str,
        cmd: LifecycleCommand,
        event: RiskEvent,
        fingerprint: str,
    ) -> None:
        from ..infra.memory_repository import CommandRecord

        await uow.commands.record_full(
            CommandRecord(
                command_id=command_id,
                command_type=cmd.command_type,
                event_id=event.event_id,
                organization_id=event.organization_id,
                request_fingerprint=fingerprint,
                result_version=event.version,
                result_snapshot=event,
                created_at=self._now(),
            )
        )
