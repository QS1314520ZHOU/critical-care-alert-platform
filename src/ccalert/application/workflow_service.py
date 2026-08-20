"""统一临床工作流服务。

所有 RiskEvent 生命周期操作的唯一入口。
内部协调 Event、Task、Notification 在同一事务中提交。
Router 不得直接调用 LifecycleService 或 TaskSynchronizationService。

职责：
1. 读取 RiskEvent
2. 校验 organization/scope
3. 校验 expected_version
4. 执行合法状态转换（AlertStateMachine）
5. 同步任务（完成旧任务 + 创建新任务）
6. 创建必要通知
7. 单次 commit
8. 任意失败全部 rollback
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..domain.alert_state_machine import ABSOLUTE_TERMINAL_STATES, AlertStateMachine, InvalidTransitionError
from ..domain.clinical_task import ClinicalTask
from ..domain.commands import LifecycleCommand, compute_fingerprint, uuid_hex
from ..domain.enums import Priority, RiskEventStatus
from ..domain.event_history import (
    EventAcknowledgement,
    EventAction,
    EventEscalation,
    EventReopened,
    EventReview,
)
from ..domain.notification import InAppNotification
from ..domain.risk_event import RiskEvent
from .lifecycle_service import Clock, IdempotencyConflictError, OptimisticLockError, SystemClock
from .task_sync_service import NotificationService, TaskSynchronizationService


@dataclass(frozen=True)
class WorkflowResult:
    """工作流执行结果。"""

    event: RiskEvent
    completed_tasks: list[ClinicalTask]
    new_tasks: list[ClinicalTask]
    notifications: list[InAppNotification]
    current_allowed_actions: list[str]


# Priority ordering for escalate validation
_PRIORITY_ORDER: dict[Priority, int] = {
    Priority.P3: 0,
    Priority.P2: 1,
    Priority.P1: 2,
    Priority.P0: 3,
}


def _compute_allowed_actions(status: RiskEventStatus) -> list[str]:
    """从状态机计算允许的操作。"""
    _STATUS_TO_ACTION: dict[RiskEventStatus, str] = {
        RiskEventStatus.ACKNOWLEDGED: "acknowledge",
        RiskEventStatus.ASSESSING: "start_assessment",
        RiskEventStatus.ACTION_IN_PROGRESS: "record_action",
        RiskEventStatus.PENDING_REVIEW: "schedule_review",
        RiskEventStatus.RESOLVED: "resolve",
        RiskEventStatus.OPEN: "reopen",
        RiskEventStatus.DISMISSED_FALSE_POSITIVE: "",
        RiskEventStatus.CANCELLED_DATA_ERROR: "",
    }
    allowed_targets = AlertStateMachine.allowed_transitions(status)
    actions: list[str] = []
    for target in allowed_targets:
        action = _STATUS_TO_ACTION.get(target)
        if action:
            actions.append(action)
    # escalate is always allowed for non-terminal, non-resolved events
    if status not in ABSOLUTE_TERMINAL_STATES and status != RiskEventStatus.RESOLVED:
        actions.append("escalate")
    # dismiss and cancel are always available from non-terminal states
    if status not in ABSOLUTE_TERMINAL_STATES and status != RiskEventStatus.RESOLVED:
        actions.append("dismiss_false_positive")
        actions.append("cancel_data_error")
    return sorted(set(actions))


class ClinicalWorkflowService:
    """统一临床工作流服务。

    所有 RiskEvent 状态变更必须通过此服务。
    Router 不得直接调用 LifecycleService 或 TaskSynchronizationService。
    """

    def __init__(
        self,
        full_uow_factory: Any,
        task_sync_service: TaskSynchronizationService,
        notification_service: NotificationService,
        clock: Clock | None = None,
    ) -> None:
        self._full_uow_factory = full_uow_factory
        self._task_sync = task_sync_service
        self._notification_service = notification_service
        self._clock = clock or SystemClock()

    def _now(self) -> datetime:
        return self._clock.now()

    async def execute_lifecycle_action(
        self,
        action: str,
        event_id: str,
        *,
        actor: str,
        organization_id: str,
        expected_version: int,
        note: str = "",
        action_type: str = "",
        description: str = "",
        command_id: str | None = None,
        to_priority: str = "",
    ) -> WorkflowResult:
        """执行生命周期操作，统一事务。

        流程：
        1. 在 FullUoW 中加载 RiskEvent
        2. 幂等检查
        3. 校验 expected_version
        4. 执行状态转换
        5. 保存 Event + 历史 + 命令记录
        6. 同步任务（完成旧任务 + 创建新任务）
        7. 创建 TASK_ASSIGNED 通知
        8. 单次 commit
        9. 任意失败全部 rollback
        """
        async with self._full_uow_factory() as uow:
            # 1. 加载事件
            event = await uow.events.find_by_id(event_id)
            if event is None:
                raise ValueError(f"事件不存在: {event_id}")
            if event.organization_id != organization_id:
                raise ValueError(f"事件不存在: {event_id}")

            # 2. 幂等检查
            cmd = LifecycleCommand(
                command_type=action,
                organization_id=organization_id,
                event_id=event_id,
                actor_id=actor,
                note=note,
                action_type=action_type or None,
                description=description or None,
            )
            fp = compute_fingerprint(cmd)
            cmd_id = command_id or uuid_hex()

            cached = await self._check_idempotency(uow, cmd_id, fp)
            if cached is not None:
                # 幂等命中：重新同步任务（可能已在之前的事务中完成）
                new_tasks = await self._task_sync.sync_tasks_with_uow(cached, uow.tasks)
                allowed = _compute_allowed_actions(cached.status)
                return WorkflowResult(
                    event=cached,
                    completed_tasks=[],
                    new_tasks=new_tasks,
                    notifications=[],
                    current_allowed_actions=allowed,
                )

            # 3. 校验 version
            if event.version != expected_version:
                raise OptimisticLockError(event_id, expected_version, event.version)

            # 4. 执行状态转换
            now = self._now()
            if action == "escalate":
                # Escalate does not change status, only priority
                if AlertStateMachine.is_terminal(event.status) or event.status == RiskEventStatus.RESOLVED:
                    raise InvalidTransitionError(event.status, event.status)
                try:
                    target_priority = Priority(to_priority)
                except ValueError:
                    raise ValueError(f"invalid priority: {to_priority}") from None
                current_order = _PRIORITY_ORDER.get(event.priority, 0)
                target_order = _PRIORITY_ORDER.get(target_priority, 0)
                if target_order <= current_order:
                    raise ValueError(
                        f"escalate only allows higher priority: {event.priority.value} -> {to_priority} not allowed"
                    )
                new_event = self._advance_event(event, event.status, now, priority=target_priority)
            else:
                target_status = self._action_to_target_status(action)
                AlertStateMachine.validate_transition(event.status, target_status)
                new_event = self._advance_event(event, target_status, now)

            # 5. 保存 Event
            await uow.events.save(new_event, expected_version=event.version)

            # 保存历史记录
            await self._append_history(
                uow,
                action,
                event_id,
                actor,
                note,
                action_type,
                description,
                now,
                event=event,
                to_priority=to_priority,
            )

            # 记录命令（幂等）
            from ..infra.memory_repository import CommandRecord

            await uow.commands.record_full(
                CommandRecord(
                    command_id=cmd_id,
                    command_type=action,
                    event_id=event_id,
                    organization_id=organization_id,
                    request_fingerprint=fp,
                    result_version=new_event.version,
                    result_snapshot=new_event,
                    created_at=now,
                )
            )

            # 6. 同步任务
            completed_tasks, new_tasks = await self._task_sync.sync_tasks_full_with_uow(new_event, uow.tasks, now)

            # 7. 创建 TASK_ASSIGNED 通知
            notifications: list[InAppNotification] = []
            for task in new_tasks:
                if task.assigned_actor_id:
                    notif = await self._create_task_assigned_notification(
                        task=task,
                        now=now,
                        notification_repo=uow.notifications,
                    )
                    if notif is not None:
                        notifications.append(notif)

            # 8. commit
            await uow.commit()

            allowed = _compute_allowed_actions(new_event.status)
            return WorkflowResult(
                event=new_event,
                completed_tasks=completed_tasks,
                new_tasks=new_tasks,
                notifications=notifications,
                current_allowed_actions=allowed,
            )

    async def sync_tasks_for_event(
        self,
        event: RiskEvent,
    ) -> list[ClinicalTask]:
        """为已有事件同步任务（用于 EventGenerationService 创建后）。

        使用 FullUoW 但只操作 task 和 notification 仓库。
        """
        async with self._full_uow_factory() as uow:
            tasks = await self._task_sync.sync_tasks_with_uow(event, uow.tasks)

            # 为有 assigned_actor_id 的新任务创建通知
            now = self._now()
            for task in tasks:
                if task.assigned_actor_id:
                    await self._create_task_assigned_notification(
                        task=task,
                        now=now,
                        notification_repo=uow.notifications,
                    )

            await uow.commit()
            return tasks

    def _action_to_target_status(self, action: str) -> RiskEventStatus:
        """将操作名映射为目标状态。escalate 不走此路径。"""
        mapping: dict[str, RiskEventStatus] = {
            "acknowledge": RiskEventStatus.ACKNOWLEDGED,
            "start_assessment": RiskEventStatus.ASSESSING,
            "record_action": RiskEventStatus.ACTION_IN_PROGRESS,
            "schedule_review": RiskEventStatus.PENDING_REVIEW,
            "resolve": RiskEventStatus.RESOLVED,
            "dismiss_false_positive": RiskEventStatus.DISMISSED_FALSE_POSITIVE,
            "cancel_data_error": RiskEventStatus.CANCELLED_DATA_ERROR,
            "reopen": RiskEventStatus.OPEN,
        }
        target = mapping.get(action)
        if target is None:
            raise ValueError(f"未知操作: {action}")
        return target

    def _advance_event(
        self, event: RiskEvent, target_status: RiskEventStatus, now: datetime, *, priority: Priority | None = None
    ) -> RiskEvent:
        """创建新事件快照，version + 1。"""
        data = event.model_dump(mode="python")
        data["status"] = target_status
        data["version"] = event.version + 1
        data["updated_at"] = now
        data["last_evaluated_at"] = now
        if priority is not None:
            data["priority"] = priority
        return RiskEvent.model_validate(data)

    async def _append_history(
        self,
        uow: Any,
        action: str,
        event_id: str,
        actor: str,
        note: str,
        action_type: str,
        description: str,
        now: datetime,
        *,
        event: Any = None,
        to_priority: str = "",
    ) -> None:
        """追加历史记录。"""
        if action == "acknowledge":
            await uow.history.append_acknowledgement(
                EventAcknowledgement(
                    ack_id=uuid_hex(),
                    event_id=event_id,
                    acknowledged_by=actor,
                    acknowledged_at=now,
                    note=note,
                )
            )
        elif action == "record_action":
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
        elif action == "resolve":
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
        elif action == "dismiss_false_positive":
            await uow.history.append_review(
                EventReview(
                    review_id=uuid_hex(),
                    event_id=event_id,
                    reviewed_by=actor,
                    reviewed_at=now,
                    outcome="dismissed_false_positive",
                    note=note,
                )
            )
        elif action == "cancel_data_error":
            await uow.history.append_review(
                EventReview(
                    review_id=uuid_hex(),
                    event_id=event_id,
                    reviewed_by=actor,
                    reviewed_at=now,
                    outcome="cancelled_data_error",
                    note=note,
                )
            )
        elif action == "reopen":
            await uow.history.append_reopen(
                EventReopened(
                    reopen_id=uuid_hex(),
                    event_id=event_id,
                    reason=note,
                    reopened_by=actor,
                    reopened_at=now,
                    from_status=RiskEventStatus.RESOLVED,
                )
            )
        elif action == "escalate":
            await uow.history.append_escalation(
                EventEscalation(
                    escalation_id=uuid_hex(),
                    event_id=event_id,
                    previous_priority=event.priority,
                    new_priority=Priority(to_priority) if to_priority else event.priority,
                    reason=note,
                    escalated_by=actor,
                    triggered_at=now,
                )
            )
        # start_assessment 和 schedule_review 不需要额外历史记录

    async def _check_idempotency(
        self,
        uow: Any,
        command_id: str,
        fingerprint: str,
    ) -> RiskEvent | None:
        """检查幂等性。已执行且指纹匹配则返回缓存结果；冲突则抛异常。"""
        existing_event_id = await uow.commands.get_result(command_id)
        if existing_event_id is None:
            return None
        fp_match = await uow.commands.check_fingerprint(command_id, fingerprint)
        if not fp_match:
            raise IdempotencyConflictError(command_id)
        snapshot = await uow.commands.get_result_snapshot(command_id)
        if snapshot is not None:
            return snapshot
        return await uow.events.find_by_id(existing_event_id)

    async def _create_task_assigned_notification(
        self,
        task: ClinicalTask,
        now: datetime,
        notification_repo: Any,
    ) -> InAppNotification | None:
        """为任务创建 TASK_ASSIGNED 通知。幂等。"""
        dedup_key = f"task_assigned:{task.task_id}:{task.assigned_actor_id}"
        existing = await notification_repo.find_by_dedup_key(dedup_key)
        if existing is not None:
            return None

        notification = InAppNotification(
            notification_id=uuid_hex(),
            deduplication_key=dedup_key,
            organization_id=task.organization_id,
            facility_id=task.facility_id,
            recipient_actor_id=task.assigned_actor_id,
            recipient_role=task.assigned_role,
            event_id=task.event_id,
            task_id=task.task_id,
            notification_type="task_assigned",  # type: ignore[arg-type]
            severity="info",
            title_code="notification.task_assigned",
            message_code="notification.task_assigned.message",
            message_params={"task_title": task.title},
            status="unread",  # type: ignore[arg-type]
            created_at=now,
        )
        await notification_repo.save(notification)
        return notification
