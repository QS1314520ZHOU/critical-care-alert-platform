"""任务操作服务：处理任务领取、转派、交班等操作。

确保任务操作与 RiskEvent 生命周期的一致性。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..domain.clinical_task import ClinicalTask
from ..domain.enums import TaskStatus
from ..domain.repository import ClinicalTaskRepository
from .lifecycle_service import OptimisticLockError
from .task_sync_service import NotificationService


class TaskOperationsService:
    """任务操作服务。"""

    def __init__(
        self,
        task_repo: ClinicalTaskRepository,
        notification_service: NotificationService,
        clock: Any,
    ) -> None:
        self._task_repo = task_repo
        self._notification_service = notification_service
        self._clock = clock

    def _now(self) -> datetime:
        return self._clock.now()

    async def assign_task(
        self,
        task_id: str,
        *,
        organization_id: str,
        assigned_actor_id: str,
        assigned_role: str = "",
        expected_version: int,
    ) -> ClinicalTask:
        """领取/指派任务。"""
        task = await self._task_repo.find_by_id(task_id)
        if task is None:
            raise ValueError(f"任务不存在: {task_id}")
        if task.organization_id != organization_id:
            raise ValueError(f"任务不存在: {task_id}")
        if task.version != expected_version:
            raise OptimisticLockError(task_id, expected_version, task.version)
        if not task.is_open:
            raise ValueError(f"任务已完成或取消: {task_id}")

        now = self._now()
        updated = task.model_copy(
            update={
                "status": TaskStatus.ASSIGNED,
                "assigned_actor_id": assigned_actor_id,
                "assigned_role": assigned_role or task.assigned_role,
                "started_at": task.started_at or now,
                "version": task.version + 1,
            }
        )
        await self._task_repo.save(updated)

        # 创建指派通知
        await self._notification_service.create_notification(
            organization_id=task.organization_id,
            facility_id=task.facility_id,
            recipient_actor_id=assigned_actor_id,
            recipient_role=assigned_role or task.assigned_role,
            event_id=task.event_id,
            task_id=task.task_id,
            notification_type="task_assigned",
            severity="info",
            title_code="notification.task_assigned",
            message_code="notification.task_assigned.message",
            message_params={"task_title": task.title},
            deduplication_key=f"task_assigned:{task.task_id}:{assigned_actor_id}",
        )

        return updated

    async def start_task(
        self,
        task_id: str,
        *,
        organization_id: str,
        assigned_actor_id: str,
        expected_version: int,
    ) -> ClinicalTask:
        """开始办理任务。"""
        task = await self._task_repo.find_by_id(task_id)
        if task is None:
            raise ValueError(f"任务不存在: {task_id}")
        if task.organization_id != organization_id:
            raise ValueError(f"任务不存在: {task_id}")
        if task.version != expected_version:
            raise OptimisticLockError(task_id, expected_version, task.version)
        if not task.is_open:
            raise ValueError(f"任务已完成或取消: {task_id}")
        if task.assigned_actor_id and task.assigned_actor_id != assigned_actor_id:
            raise ValueError("任务已指派给其他人员")

        updated = task.model_copy(
            update={
                "status": TaskStatus.IN_PROGRESS,
                "assigned_actor_id": assigned_actor_id,
                "started_at": task.started_at or self._now(),
                "version": task.version + 1,
            }
        )
        await self._task_repo.save(updated)
        return updated

    async def complete_task(
        self,
        task_id: str,
        *,
        organization_id: str,
        expected_version: int,
    ) -> ClinicalTask:
        """完成任务。

        注意：如果任务对应临床状态命令，应通过正式的 LifecycleService 执行。
        此方法仅标记任务完成，不更新 RiskEvent 状态。
        """
        task = await self._task_repo.find_by_id(task_id)
        if task is None:
            raise ValueError(f"任务不存在: {task_id}")
        if task.organization_id != organization_id:
            raise ValueError(f"任务不存在: {task_id}")
        if task.version != expected_version:
            raise OptimisticLockError(task_id, expected_version, task.version)
        if task.is_terminal:
            raise ValueError(f"任务已完成或取消: {task_id}")

        updated = task.model_copy(
            update={
                "status": TaskStatus.COMPLETED,
                "completed_at": self._now(),
                "version": task.version + 1,
            }
        )
        await self._task_repo.save(updated)
        return updated

    async def reassign_task(
        self,
        task_id: str,
        *,
        organization_id: str,
        new_actor_id: str,
        new_role: str = "",
        expected_version: int,
    ) -> ClinicalTask:
        """转派任务。"""
        task = await self._task_repo.find_by_id(task_id)
        if task is None:
            raise ValueError(f"任务不存在: {task_id}")
        if task.organization_id != organization_id:
            raise ValueError(f"任务不存在: {task_id}")
        if task.version != expected_version:
            raise OptimisticLockError(task_id, expected_version, task.version)
        if not task.is_open:
            raise ValueError(f"任务已完成或取消: {task_id}")

        old_actor = task.assigned_actor_id
        updated = task.model_copy(
            update={
                "assigned_actor_id": new_actor_id,
                "assigned_role": new_role or task.assigned_role,
                "version": task.version + 1,
            }
        )
        await self._task_repo.save(updated)

        # 通知新负责人
        await self._notification_service.create_notification(
            organization_id=task.organization_id,
            facility_id=task.facility_id,
            recipient_actor_id=new_actor_id,
            recipient_role=new_role or task.assigned_role,
            event_id=task.event_id,
            task_id=task.task_id,
            notification_type="task_reassigned",
            severity="info",
            title_code="notification.task_reassigned",
            message_code="notification.task_reassigned.message",
            message_params={"task_title": task.title, "from_actor": old_actor},
            deduplication_key=f"task_reassigned:{task.task_id}:{new_actor_id}:{self._now().isoformat()}",
        )

        return updated

    async def handoff_task(
        self,
        task_id: str,
        *,
        organization_id: str,
        handoff_to_actor_id: str,
        handoff_to_role: str = "",
        handoff_reason: str = "",
        expected_version: int,
    ) -> ClinicalTask:
        """交班移交。"""
        task = await self._task_repo.find_by_id(task_id)
        if task is None:
            raise ValueError(f"任务不存在: {task_id}")
        if task.organization_id != organization_id:
            raise ValueError(f"任务不存在: {task_id}")
        if task.version != expected_version:
            raise OptimisticLockError(task_id, expected_version, task.version)
        if not task.is_open:
            raise ValueError(f"任务已完成或取消: {task_id}")

        old_actor = task.assigned_actor_id
        updated = task.model_copy(
            update={
                "assigned_actor_id": handoff_to_actor_id,
                "assigned_role": handoff_to_role or task.assigned_role,
                "version": task.version + 1,
            }
        )
        await self._task_repo.save(updated)

        # 通知接手人
        await self._notification_service.create_notification(
            organization_id=task.organization_id,
            facility_id=task.facility_id,
            recipient_actor_id=handoff_to_actor_id,
            recipient_role=handoff_to_role or task.assigned_role,
            event_id=task.event_id,
            task_id=task.task_id,
            notification_type="handoff_required",
            severity="warning",
            title_code="notification.handoff_required",
            message_code="notification.handoff_required.message",
            message_params={
                "task_title": task.title,
                "from_actor": old_actor,
                "reason": handoff_reason,
            },
            deduplication_key=f"handoff:{task.task_id}:{handoff_to_actor_id}:{self._now().isoformat()}",
        )

        return updated
