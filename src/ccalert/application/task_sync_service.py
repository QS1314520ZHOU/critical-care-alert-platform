"""任务同步服务：根据 RiskEvent 状态自动创建/完成临床任务。

职责：
- 接收最新 RiskEvent
- 查询当前开放任务
- 根据 event.allowed_actions 决定下一任务
- 幂等完成不再适用的任务
- 创建当前唯一需要执行的任务
- 不重新实现 Lifecycle 状态机
"""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

from ..domain.alert_state_machine import AlertStateMachine
from ..domain.clinical_task import ClinicalTask
from ..domain.commands import uuid_hex
from ..domain.enums import (
    NotificationStatus,
    NotificationType,
    RiskEventStatus,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from ..domain.notification import InAppNotification
from ..domain.repository import (
    ClinicalTaskRepository,
    InAppNotificationRepository,
)
from ..domain.risk_event import RiskEvent
from ..domain.task_sla_policy import TaskSlaPolicy, priority_to_task_priority

# ---------------------------------------------------------------------------
# Task identity computation
# ---------------------------------------------------------------------------


def compute_task_key(
    *,
    organization_id: str,
    event_id: str,
    episode_key: str,
    source_event_version: int,
    task_type: TaskType,
) -> str:
    """计算任务幂等键。

    同一个 Event version 和 task_type 只能有一个任务。
    """
    parts = [
        f"org:{organization_id.strip()}",
        f"evt:{event_id.strip()}",
        f"ep:{episode_key.strip()}",
        f"ver:{source_event_version}",
        f"type:{task_type.value}",
    ]
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Task title / description mappings
# ---------------------------------------------------------------------------

_TASK_TITLES: dict[TaskType, str] = {
    TaskType.ACKNOWLEDGE_EVENT: "确认风险事件",
    TaskType.START_ASSESSMENT: "开始临床评估",
    TaskType.RECORD_INTERVENTION: "记录处置措施",
    TaskType.SCHEDULE_REVIEW: "安排临床复查",
    TaskType.COMPLETE_REVIEW: "完成复查并决定是否解除",
    TaskType.HANDOFF_REVIEW: "交接班移交",
}

_TASK_DESCRIPTION_CODES: dict[TaskType, str] = {
    TaskType.ACKNOWLEDGE_EVENT: "task.desc.acknowledge_event",
    TaskType.START_ASSESSMENT: "task.desc.start_assessment",
    TaskType.RECORD_INTERVENTION: "task.desc.record_intervention",
    TaskType.SCHEDULE_REVIEW: "task.desc.schedule_review",
    TaskType.COMPLETE_REVIEW: "task.desc.complete_review",
    TaskType.HANDOFF_REVIEW: "task.desc.handoff_review",
}

# 任务执行前 Event 必须处于的状态
_TASK_REQUIRED_STATUS: dict[TaskType, str] = {
    TaskType.ACKNOWLEDGE_EVENT: RiskEventStatus.OPEN.value,
    TaskType.START_ASSESSMENT: RiskEventStatus.ACKNOWLEDGED.value,
    TaskType.RECORD_INTERVENTION: RiskEventStatus.ASSESSING.value,
    TaskType.SCHEDULE_REVIEW: RiskEventStatus.ACTION_IN_PROGRESS.value,
    TaskType.COMPLETE_REVIEW: RiskEventStatus.PENDING_REVIEW.value,
}

# 任务执行后 Event 将变为的状态
_TASK_TARGET_STATUS: dict[TaskType, str] = {
    TaskType.ACKNOWLEDGE_EVENT: RiskEventStatus.ACKNOWLEDGED.value,
    TaskType.START_ASSESSMENT: RiskEventStatus.ASSESSING.value,
    TaskType.RECORD_INTERVENTION: RiskEventStatus.ACTION_IN_PROGRESS.value,
    TaskType.SCHEDULE_REVIEW: RiskEventStatus.PENDING_REVIEW.value,
    TaskType.COMPLETE_REVIEW: RiskEventStatus.RESOLVED.value,
}

# allowed_action → TaskType mapping
_ACTION_TO_TASK_TYPE: dict[str, TaskType] = {
    "acknowledge": TaskType.ACKNOWLEDGE_EVENT,
    "start_assessment": TaskType.START_ASSESSMENT,
    "record_action": TaskType.RECORD_INTERVENTION,
    "schedule_review": TaskType.SCHEDULE_REVIEW,
    "resolve": TaskType.COMPLETE_REVIEW,
}

# Status → assigned role hint
_STATUS_ASSIGNED_ROLE: dict[RiskEventStatus, str] = {
    RiskEventStatus.OPEN: "nurse",
    RiskEventStatus.ACKNOWLEDGED: "doctor",
    RiskEventStatus.ASSESSING: "doctor",
    RiskEventStatus.ACTION_IN_PROGRESS: "nurse",
    RiskEventStatus.PENDING_REVIEW: "doctor",
}


# ---------------------------------------------------------------------------
# TaskSynchronizationService
# ---------------------------------------------------------------------------


class TaskSynchronizationService:
    """任务同步服务。根据 RiskEvent 状态自动管理临床任务。"""

    def __init__(
        self,
        task_repo: ClinicalTaskRepository,
        sla_policy: TaskSlaPolicy,
        clock: Any,
    ) -> None:
        self._task_repo = task_repo
        self._sla_policy = sla_policy
        self._clock = clock

    def _now(self) -> datetime:
        return self._clock.now()

    def _compute_allowed_actions(self, status: RiskEventStatus) -> list[str]:
        """从状态机计算允许的操作。"""
        allowed_targets = AlertStateMachine.allowed_transitions(status)
        actions: list[str] = []
        _STATUS_TO_ACTION: dict[RiskEventStatus, str] = {
            RiskEventStatus.ACKNOWLEDGED: "acknowledge",
            RiskEventStatus.ASSESSING: "start_assessment",
            RiskEventStatus.ACTION_IN_PROGRESS: "record_action",
            RiskEventStatus.PENDING_REVIEW: "schedule_review",
            RiskEventStatus.RESOLVED: "resolve",
        }
        for target in allowed_targets:
            action = _STATUS_TO_ACTION.get(target)
            if action is not None:
                actions.append(action)
        return sorted(set(actions))

    async def sync_tasks(self, event: RiskEvent) -> list[ClinicalTask]:
        """同步任务状态。使用内部 task_repo。"""
        now = self._now()
        _, new_tasks = await self._sync_impl(event, self._task_repo, now)
        return new_tasks

    async def sync_tasks_with_uow(
        self,
        event: RiskEvent,
        task_repo: ClinicalTaskRepository,
    ) -> list[ClinicalTask]:
        """在外部 UoW 中同步任务。使用传入的 task_repo 而非内部 repo。"""
        now = self._now()
        _completed, new = await self._sync_impl(event, task_repo, now)
        return new

    async def sync_tasks_full_with_uow(
        self,
        event: RiskEvent,
        task_repo: ClinicalTaskRepository,
        now: datetime,
    ) -> tuple[list[ClinicalTask], list[ClinicalTask]]:
        """在外部 UoW 中同步任务，返回 (completed_tasks, new_tasks)。"""
        return await self._sync_impl(event, task_repo, now)

    async def _sync_impl(
        self,
        event: RiskEvent,
        task_repo: ClinicalTaskRepository,
        now: datetime,
    ) -> tuple[list[ClinicalTask], list[ClinicalTask]]:
        """同步任务的核心实现。

        1. 获取当前事件的开放任务
        2. 完成不再适用的任务
        3. 创建当前需要的新任务
        """
        open_tasks = await task_repo.find_open_by_event(
            organization_id=event.organization_id,
            event_id=event.event_id,
        )

        completed_tasks: list[ClinicalTask] = []

        # 完成不再适用的任务
        for task in open_tasks:
            if not self._is_task_still_valid(task, event):
                completed = task.model_copy(
                    update={
                        "status": TaskStatus.COMPLETED,
                        "completed_at": now,
                        "version": task.version + 1,
                    }
                )
                await task_repo.save(completed)
                completed_tasks.append(completed)

        # 如果事件处于终态，取消所有开放任务
        if event.status in {
            RiskEventStatus.RESOLVED,
            RiskEventStatus.DISMISSED_FALSE_POSITIVE,
            RiskEventStatus.CANCELLED_DATA_ERROR,
        }:
            remaining = await task_repo.find_open_by_event(
                organization_id=event.organization_id,
                event_id=event.event_id,
            )
            for task in remaining:
                cancelled = task.model_copy(
                    update={
                        "status": TaskStatus.CANCELLED,
                        "cancelled_at": now,
                        "version": task.version + 1,
                    }
                )
                await task_repo.save(cancelled)
            return completed_tasks, []

        # 创建当前需要的任务
        allowed_actions = self._compute_allowed_actions(event.status)
        new_tasks: list[ClinicalTask] = []

        for action in allowed_actions:
            task_type = _ACTION_TO_TASK_TYPE.get(action)
            if task_type is None:
                continue

            task_key = compute_task_key(
                organization_id=event.organization_id,
                event_id=event.event_id,
                episode_key=event.episode_key,
                source_event_version=event.version,
                task_type=task_type,
            )

            existing = await task_repo.find_by_task_key(task_key)
            if existing is not None:
                new_tasks.append(existing)
                continue

            task_priority = priority_to_task_priority(event.priority)
            due_at = self._compute_due_at(task_type, task_priority, event)
            assigned_role = _STATUS_ASSIGNED_ROLE.get(event.status, "")

            task = ClinicalTask(
                task_id=uuid_hex(),
                task_key=task_key,
                organization_id=event.organization_id,
                facility_id=event.facility_id,
                patient_id=event.patient_id,
                encounter_id=event.encounter_id,
                event_id=event.event_id,
                episode_key=event.episode_key,
                task_type=task_type,
                status=TaskStatus.PENDING,
                priority=task_priority,
                title=_TASK_TITLES.get(task_type, task_type.value),
                description_code=_TASK_DESCRIPTION_CODES.get(task_type, ""),
                assigned_role=assigned_role,
                created_at=now,
                due_at=due_at,
                source_event_version=event.version,
                required_event_status=_TASK_REQUIRED_STATUS.get(task_type, ""),
                target_event_status=_TASK_TARGET_STATUS.get(task_type, ""),
            )

            saved_id = await task_repo.save(task)
            saved = await task_repo.find_by_id(saved_id)
            if saved is not None:
                new_tasks.append(saved)

        return completed_tasks, new_tasks

    def _is_task_still_valid(self, task: ClinicalTask, event: RiskEvent) -> bool:
        """检查任务是否仍然适用于当前事件状态。"""
        # 如果任务对应的事件版本已经过期，任务不再有效
        if task.source_event_version < event.version:
            return False

        # 检查任务类型是否仍然在允许的操作中
        allowed_actions = self._compute_allowed_actions(event.status)
        for action in allowed_actions:
            task_type = _ACTION_TO_TASK_TYPE.get(action)
            if task_type == task.task_type:
                return True
        return False

    def _compute_due_at(
        self,
        task_type: TaskType,
        task_priority: TaskPriority,
        event: RiskEvent,
    ) -> datetime | None:
        """计算任务截止时间。"""
        duration = self._sla_policy.get_duration(task_type, task_priority)
        if duration is None:
            return None
        return self._now() + duration


# ---------------------------------------------------------------------------
# Task SLA Service
# ---------------------------------------------------------------------------


class TaskSlaService:
    """任务 SLA 检查服务。"""

    def __init__(
        self,
        task_repo: ClinicalTaskRepository,
        notification_repo: InAppNotificationRepository,
        sla_policy: TaskSlaPolicy,
        clock: Any,
    ) -> None:
        self._task_repo = task_repo
        self._notification_repo = notification_repo
        self._sla_policy = sla_policy
        self._clock = clock

    def _now(self) -> datetime:
        return self._clock.now()

    def get_time_status(self, task: ClinicalTask) -> dict[str, Any]:
        """获取任务的时间状态。"""
        now = self._now()
        result: dict[str, Any] = {
            "due_soon": False,
            "overdue": False,
            "remaining_seconds": None,
        }

        if task.due_at is None:
            return result
        if task.is_terminal:
            return result

        remaining = (task.due_at - now).total_seconds()
        result["remaining_seconds"] = remaining

        if remaining < 0:
            result["overdue"] = True
        else:
            rule = self._sla_policy.get_rule(task.task_type, task.priority)
            if rule and remaining <= rule.due_soon_threshold.total_seconds():
                result["due_soon"] = True

        return result

    async def check_overdue_tasks(self) -> list[dict[str, Any]]:
        """检查超时任务，标记 OVERDUE 并创建 TASK_OVERDUE 通知。

        幂等：已 OVERDUE/ESCALATED 的任务跳过；已发过通知的跳过。
        """
        now = self._now()
        results: list[dict[str, Any]] = []

        all_tasks = await self._task_repo.list_tasks(
            organization_id="",
            limit=10000,
        )

        for task in all_tasks:
            if not task.is_open:
                continue
            if task.due_at is None:
                continue
            if task.due_at > now:
                continue

            if task.status in {TaskStatus.OVERDUE, TaskStatus.ESCALATED}:
                continue

            overdue_task = task.model_copy(
                update={
                    "status": TaskStatus.OVERDUE,
                    "version": task.version + 1,
                }
            )
            await self._task_repo.save(overdue_task)

            dedup_key = f"task_overdue:{task.task_id}"
            existing = await self._notification_repo.find_by_dedup_key(dedup_key)
            notification_created = False
            if existing is None:
                notification = InAppNotification(
                    notification_id=uuid_hex(),
                    deduplication_key=dedup_key,
                    organization_id=task.organization_id,
                    facility_id=task.facility_id,
                    recipient_actor_id=task.assigned_actor_id or task.event_id,
                    recipient_role=task.assigned_role,
                    event_id=task.event_id,
                    task_id=task.task_id,
                    notification_type=NotificationType.TASK_OVERDUE,  # type: ignore[arg-type]
                    severity="warning",
                    title_code="notification.task_overdue",
                    message_code="notification.task_overdue.message",
                    message_params={"task_title": task.title},
                    status=NotificationStatus.UNREAD,  # type: ignore[arg-type]
                    created_at=now,
                )
                await self._notification_repo.save(notification)
                notification_created = True

            results.append(
                {
                    "task_id": task.task_id,
                    "task_type": task.task_type.value,
                    "event_id": task.event_id,
                    "priority": task.priority.value,
                    "notification_created": notification_created,
                }
            )

        return results

    async def check_due_soon_tasks(self) -> list[dict[str, Any]]:
        """检查即将超时的任务，创建 TASK_DUE_SOON 通知。

        幂等：同一任务只发一次 due_soon 通知。
        """
        now = self._now()
        results: list[dict[str, Any]] = []

        all_tasks = await self._task_repo.list_tasks(
            organization_id="",
            limit=10000,
        )

        for task in all_tasks:
            if not task.is_open:
                continue
            if task.due_at is None:
                continue

            rule = self._sla_policy.get_rule(task.task_type, task.priority)
            if rule is None:
                continue

            remaining = (task.due_at - now).total_seconds()
            if remaining < 0 or remaining > rule.due_soon_threshold.total_seconds():
                continue

            dedup_key = f"due_soon:{task.task_id}"
            existing = await self._notification_repo.find_by_dedup_key(dedup_key)
            if existing is not None:
                continue

            notification = InAppNotification(
                notification_id=uuid_hex(),
                deduplication_key=dedup_key,
                organization_id=task.organization_id,
                facility_id=task.facility_id,
                recipient_actor_id=task.assigned_actor_id or task.event_id,
                recipient_role=task.assigned_role,
                event_id=task.event_id,
                task_id=task.task_id,
                notification_type=NotificationType.TASK_DUE_SOON,  # type: ignore[arg-type]
                severity="warning",
                title_code="notification.task_due_soon",
                message_code="notification.task_due_soon.message",
                message_params={"task_title": task.title, "remaining_seconds": str(int(remaining))},
                status=NotificationStatus.UNREAD,  # type: ignore[arg-type]
                created_at=now,
            )
            await self._notification_repo.save(notification)

            results.append(
                {
                    "task_id": task.task_id,
                    "task_type": task.task_type.value,
                    "event_id": task.event_id,
                    "priority": task.priority.value,
                    "remaining_seconds": remaining,
                    "notification_created": True,
                }
            )

        return results


# ---------------------------------------------------------------------------
# Notification Service
# ---------------------------------------------------------------------------


class NotificationService:
    """站内通知服务。"""

    def __init__(
        self,
        notification_repo: InAppNotificationRepository,
        clock: Any,
    ) -> None:
        self._notification_repo = notification_repo
        self._clock = clock

    def _now(self) -> datetime:
        return self._clock.now()

    async def create_notification(
        self,
        *,
        organization_id: str,
        facility_id: str,
        recipient_actor_id: str,
        recipient_role: str,
        event_id: str,
        task_id: str,
        notification_type: str,
        severity: str,
        title_code: str,
        message_code: str,
        message_params: dict[str, str] | None = None,
        deduplication_key: str,
    ) -> InAppNotification:
        """创建通知。幂等：同一 deduplication_key 只创建一次。"""
        # 幂等检查
        existing = await self._notification_repo.find_by_dedup_key(deduplication_key)
        if existing is not None:
            return existing

        notification = InAppNotification(
            notification_id=uuid_hex(),
            deduplication_key=deduplication_key,
            organization_id=organization_id,
            facility_id=facility_id,
            recipient_actor_id=recipient_actor_id,
            recipient_role=recipient_role,
            event_id=event_id,
            task_id=task_id,
            notification_type=notification_type,  # type: ignore[arg-type]
            severity=severity,
            title_code=title_code,
            message_code=message_code,
            message_params=message_params or {},
            status="unread",  # type: ignore[arg-type]
            created_at=self._now(),
        )

        await self._notification_repo.save(notification)
        return notification

    async def mark_read(
        self,
        notification_id: str,
        organization_id: str,
        recipient_actor_id: str,
    ) -> InAppNotification | None:
        """标记通知为已读。scope 不匹配返回 None。"""
        notification = await self._notification_repo.find_by_id(notification_id)
        if notification is None:
            return None
        if notification.organization_id != organization_id:
            return None
        if notification.recipient_actor_id != recipient_actor_id:
            return None

        read_notification = notification.model_copy(
            update={
                "status": NotificationStatus.READ,
                "read_at": self._now(),
            }
        )
        await self._notification_repo.save(read_notification)
        return read_notification

    async def acknowledge_notification(
        self,
        notification_id: str,
        organization_id: str,
        recipient_actor_id: str,
    ) -> InAppNotification | None:
        """确认通知。scope 不匹配返回 None。"""
        notification = await self._notification_repo.find_by_id(notification_id)
        if notification is None:
            return None
        if notification.organization_id != organization_id:
            return None
        if notification.recipient_actor_id != recipient_actor_id:
            return None

        ack_notification = notification.model_copy(
            update={
                "status": NotificationStatus.ACKNOWLEDGED,
                "acknowledged_at": self._now(),
            }
        )
        await self._notification_repo.save(ack_notification)
        return ack_notification
