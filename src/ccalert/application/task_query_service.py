"""临床任务和通知查询服务。

这些服务提供只读查询，不包含业务逻辑或状态变更。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..domain.clinical_task import ClinicalTask
from ..domain.enums import NotificationStatus, TaskStatus
from ..domain.notification import InAppNotification
from ..domain.repository import ClinicalTaskRepository, InAppNotificationRepository


@dataclass(frozen=True)
class TaskTimeStatus:
    """任务时间状态。"""

    due_soon: bool = False
    overdue: bool = False
    remaining_seconds: float | None = None


@dataclass(frozen=True)
class TaskWithTimeStatus:
    """带时间状态的任务。"""

    task: ClinicalTask
    time_status: TaskTimeStatus


class ClinicalTaskQueryService:
    """临床任务查询服务。"""

    def __init__(
        self,
        task_repo: ClinicalTaskRepository,
        clock: Any,
        sla_policy: Any = None,
    ) -> None:
        self._task_repo = task_repo
        self._clock = clock
        self._sla_policy = sla_policy

    def _now(self) -> datetime:
        return self._clock.now()

    def _compute_time_status(self, task: ClinicalTask) -> TaskTimeStatus:
        """计算任务时间状态。"""
        now = self._now()

        if task.due_at is None or task.is_terminal:
            return TaskTimeStatus()

        remaining = (task.due_at - now).total_seconds()

        if remaining < 0:
            return TaskTimeStatus(overdue=True, remaining_seconds=remaining)

        due_soon = False
        if self._sla_policy:
            rule = self._sla_policy.get_rule(task.task_type, task.priority)
            if rule and remaining <= rule.due_soon_threshold.total_seconds():
                due_soon = True

        return TaskTimeStatus(due_soon=due_soon, remaining_seconds=remaining)

    async def get_my_tasks(
        self,
        organization_id: str,
        assigned_actor_id: str,
    ) -> list[TaskWithTimeStatus]:
        """获取指派给某人的所有开放任务。"""
        tasks = await self._task_repo.find_by_assignee(
            organization_id=organization_id,
            assigned_actor_id=assigned_actor_id,
        )
        # 只返回开放任务
        open_tasks = [t for t in tasks if t.is_open]
        return [TaskWithTimeStatus(task=t, time_status=self._compute_time_status(t)) for t in open_tasks]

    async def get_available_tasks(
        self,
        organization_id: str,
        facility_id: str,
        roles: tuple[str, ...],
    ) -> list[TaskWithTimeStatus]:
        """获取可领取的角色池任务。

        条件：
        - assigned_actor_id 为空（未分配）
        - assigned_role 匹配当前操作者的角色之一
        - organization_id 和 facility_id 匹配
        - 状态为 PENDING（可领取）
        """
        tasks = await self._task_repo.list_tasks(
            organization_id=organization_id,
            facility_id=facility_id,
            status=TaskStatus.PENDING,
        )
        # 筛选：未分配 + 角色匹配
        available = [t for t in tasks if not t.assigned_actor_id and t.assigned_role in roles]
        return [TaskWithTimeStatus(task=t, time_status=self._compute_time_status(t)) for t in available]

    async def list_tasks(
        self,
        organization_id: str,
        facility_id: str | None = None,
        assigned_actor_id: str | None = None,
        assigned_role: str | None = None,
        status: str | None = None,
        task_type: str | None = None,
        event_id: str | None = None,
        overdue: bool | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[TaskWithTimeStatus]:
        """列出任务，支持筛选。"""
        task_status = TaskStatus(status) if status else None

        tasks = await self._task_repo.list_tasks(
            organization_id=organization_id,
            facility_id=facility_id,
            assigned_actor_id=assigned_actor_id,
            assigned_role=assigned_role,
            status=task_status,
            task_type=task_type,
            event_id=event_id,
            limit=limit,
            cursor=cursor,
        )

        result = [TaskWithTimeStatus(task=t, time_status=self._compute_time_status(t)) for t in tasks]

        # 应用 overdue 筛选
        if overdue is True:
            result = [r for r in result if r.time_status.overdue]
        elif overdue is False:
            result = [r for r in result if not r.time_status.overdue]

        return result

    async def get_task(
        self,
        task_id: str,
        organization_id: str,
    ) -> TaskWithTimeStatus | None:
        """获取单个任务。scope 不匹配返回 None。"""
        task = await self._task_repo.find_by_id(task_id)
        if task is None:
            return None
        if task.organization_id != organization_id:
            return None
        return TaskWithTimeStatus(task=task, time_status=self._compute_time_status(task))

    async def get_status_counts(
        self,
        organization_id: str,
        assigned_actor_id: str | None = None,
    ) -> dict[str, int]:
        """获取按状态统计的任务数量。"""
        return await self._task_repo.count_by_status(
            organization_id=organization_id,
            assigned_actor_id=assigned_actor_id,
        )


class NotificationQueryService:
    """站内通知查询服务。"""

    def __init__(self, notification_repo: InAppNotificationRepository) -> None:
        self._notifications = notification_repo

    async def list_notifications(
        self,
        organization_id: str,
        recipient_actor_id: str,
        status: str | None = None,
        notification_type: str | None = None,
        severity: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[InAppNotification]:
        """列出接收人的通知。"""
        notif_status = NotificationStatus(status) if status else None
        return await self._notifications.list_by_recipient(
            organization_id=organization_id,
            recipient_actor_id=recipient_actor_id,
            status=notif_status,
            notification_type=notification_type,
            severity=severity,
            limit=limit,
            cursor=cursor,
        )

    async def get_unread_count(
        self,
        organization_id: str,
        recipient_actor_id: str,
    ) -> int:
        """获取未读通知数量。"""
        return await self._notifications.count_unread(
            organization_id=organization_id,
            recipient_actor_id=recipient_actor_id,
        )

    async def get_notification(
        self,
        notification_id: str,
        organization_id: str,
        recipient_actor_id: str,
    ) -> InAppNotification | None:
        """获取单个通知。scope 不匹配返回 None。"""
        notification = await self._notifications.find_by_id(notification_id)
        if notification is None:
            return None
        if notification.organization_id != organization_id:
            return None
        if notification.recipient_actor_id != recipient_actor_id:
            return None
        return notification
