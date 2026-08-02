"""内存 Repository 实现，用于测试和开发。"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from ..application.lifecycle_service import OptimisticLockError
from ..domain.clinical_task import ClinicalTask
from ..domain.delivery import DeliveryRecord
from ..domain.enums import NotificationStatus, RiskEventStatus, TaskStatus
from ..domain.event_generation.receipt import EventGenerationReceipt
from ..domain.event_history import (
    EventAcknowledgement,
    EventAction,
    EventEscalation,
    EventReopened,
    EventReview,
)
from ..domain.notification import InAppNotification
from ..domain.repository import DuplicateNotificationError, DuplicateReceiptError
from ..domain.risk_event import RiskEvent

# 终态集合，用于过滤活跃事件
_TERMINAL = frozenset(
    {
        RiskEventStatus.RESOLVED,
        RiskEventStatus.DISMISSED_FALSE_POSITIVE,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    }
)


class MemoryRiskEventRepository:
    """内存风险事件仓库。所有 save/find 操作基于深拷贝。"""

    def __init__(self) -> None:
        self._store: dict[str, RiskEvent] = {}

    async def save(self, event: RiskEvent, *, expected_version: int) -> str:
        # 去重检查：organization_id + deduplication_key
        for existing in self._store.values():
            if (
                existing.organization_id == event.organization_id
                and existing.deduplication_key == event.deduplication_key
                and existing.event_id != event.event_id
                and existing.status not in _TERMINAL
            ):
                return existing.event_id

        # 乐观锁检查（新事件 version=1 时跳过）
        if event.event_id in self._store:
            stored = self._store[event.event_id]
            if stored.version != expected_version:
                raise OptimisticLockError(event.event_id, expected_version, stored.version)

        self._store[event.event_id] = _deep_copy_event(event)
        return event.event_id

    async def find_by_id(self, event_id: str) -> RiskEvent | None:
        event = self._store.get(event_id)
        return _deep_copy_event(event) if event else None

    async def find_active_by_patient(
        self,
        organization_id: str,
        patient_id: str,
    ) -> list[RiskEvent]:
        return [
            _deep_copy_event(e)
            for e in self._store.values()
            if e.organization_id == organization_id and e.patient_id == patient_id and e.status not in _TERMINAL
        ]

    async def find_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> list[RiskEvent]:
        return [
            _deep_copy_event(e)
            for e in self._store.values()
            if e.organization_id == organization_id and e.encounter_id == encounter_id
        ]

    async def list_active(
        self,
        organization_id: str,
        facility_id: str | None = None,
        dept_code: str | None = None,
    ) -> list[RiskEvent]:
        results = [
            e for e in self._store.values() if e.organization_id == organization_id and e.status not in _TERMINAL
        ]
        if facility_id is not None:
            results = [e for e in results if e.facility_id == facility_id]
        if dept_code is not None:
            results = [e for e in results if e.dept_code == dept_code]
        return [_deep_copy_event(e) for e in results]

    async def exists_by_deduplication_key(
        self,
        organization_id: str,
        deduplication_key: str,
    ) -> RiskEvent | None:
        for e in self._store.values():
            if (
                e.organization_id == organization_id
                and e.deduplication_key == deduplication_key
                and e.status not in _TERMINAL
            ):
                return _deep_copy_event(e)
        return None

    async def find_by_deduplication_key(
        self,
        organization_id: str,
        deduplication_key: str,
    ) -> RiskEvent | None:
        """查找去重键对应的最新事件（含已解决事件）。

        同一 deduplication_key 可以存在多个历史 episode（不同 episode_key）。
        排序语义：updated_at DESC, version DESC, created_at DESC, event_id DESC
        确保同时间戳下结果确定。
        """

        def _sort_key(e: RiskEvent) -> tuple[datetime, int, datetime, str]:
            return (e.updated_at, e.version, e.created_at, e.event_id)

        candidates = [
            e
            for e in self._store.values()
            if e.organization_id == organization_id and e.deduplication_key == deduplication_key
        ]
        if not candidates:
            return None
        latest = max(candidates, key=_sort_key)
        return _deep_copy_event(latest)

    def snapshot(self) -> dict[str, RiskEvent]:
        return {k: _deep_copy_event(v) for k, v in self._store.items()}

    def restore(self, snapshot: dict[str, RiskEvent]) -> None:
        self._store = {k: _deep_copy_event(v) for k, v in snapshot.items()}


class MemoryEventHistoryRepository:
    """内存历史记录仓库。"""

    def __init__(self) -> None:
        self._ack: dict[str, list[EventAcknowledgement]] = {}
        self._actions: dict[str, list[EventAction]] = {}
        self._reviews: dict[str, list[EventReview]] = {}
        self._escalations: dict[str, list[EventEscalation]] = {}
        self._reopens: dict[str, list[EventReopened]] = {}
        self._deliveries: dict[str, list[DeliveryRecord]] = {}

    async def append_acknowledgement(self, record: EventAcknowledgement) -> None:
        self._ack.setdefault(record.event_id, []).append(record)

    async def append_action(self, record: EventAction) -> None:
        self._actions.setdefault(record.event_id, []).append(record)

    async def append_review(self, record: EventReview) -> None:
        self._reviews.setdefault(record.event_id, []).append(record)

    async def append_escalation(self, record: EventEscalation) -> None:
        self._escalations.setdefault(record.event_id, []).append(record)

    async def append_reopen(self, record: EventReopened) -> None:
        self._reopens.setdefault(record.event_id, []).append(record)

    async def append_delivery(self, record: DeliveryRecord) -> None:
        self._deliveries.setdefault(record.event_id, []).append(record)

    async def list_by_event(self, event_id: str) -> dict[str, list[object]]:
        return {
            "acknowledgements": list(self._ack.get(event_id, [])),
            "actions": list(self._actions.get(event_id, [])),
            "reviews": list(self._reviews.get(event_id, [])),
            "escalations": list(self._escalations.get(event_id, [])),
            "reopens": list(self._reopens.get(event_id, [])),
            "deliveries": list(self._deliveries.get(event_id, [])),
        }

    def snapshot(self) -> dict[str, Any]:
        return {
            "ack": {k: list(v) for k, v in self._ack.items()},
            "actions": {k: list(v) for k, v in self._actions.items()},
            "reviews": {k: list(v) for k, v in self._reviews.items()},
            "escalations": {k: list(v) for k, v in self._escalations.items()},
            "reopens": {k: list(v) for k, v in self._reopens.items()},
            "deliveries": {k: list(v) for k, v in self._deliveries.items()},
        }

    def restore(self, snapshot: dict[str, Any]) -> None:
        self._ack = {k: list(v) for k, v in snapshot.get("ack", {}).items()}
        self._actions = {k: list(v) for k, v in snapshot.get("actions", {}).items()}
        self._reviews = {k: list(v) for k, v in snapshot.get("reviews", {}).items()}
        self._escalations = {k: list(v) for k, v in snapshot.get("escalations", {}).items()}
        self._reopens = {k: list(v) for k, v in snapshot.get("reopens", {}).items()}
        self._deliveries = {k: list(v) for k, v in snapshot.get("deliveries", {}).items()}


@dataclass
class CommandRecord:
    command_id: str
    command_type: str
    event_id: str
    organization_id: str
    request_fingerprint: str
    result_version: int
    result_snapshot: RiskEvent | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class MemoryCommandLogRepository:
    """内存命令幂等日志。"""

    def __init__(self) -> None:
        self._log: dict[str, CommandRecord] = {}

    async def try_acquire(self, command_id: str, event_id: str) -> bool:
        if command_id in self._log:
            return False
        self._log[command_id] = CommandRecord(
            command_id=command_id,
            command_type="pending",
            event_id=event_id,
            organization_id="",
            request_fingerprint="",
            result_version=0,
        )
        return True

    async def get_result(self, command_id: str) -> str | None:
        rec = self._log.get(command_id)
        return rec.event_id if rec else None

    async def record(self, command_id: str, event_id: str) -> None:
        if command_id not in self._log:
            self._log[command_id] = CommandRecord(
                command_id=command_id,
                command_type="unknown",
                event_id=event_id,
                organization_id="",
                request_fingerprint="",
                result_version=0,
            )

    async def record_full(self, record: CommandRecord) -> None:
        self._log[record.command_id] = record

    async def check_fingerprint(
        self,
        command_id: str,
        request_fingerprint: str,
    ) -> bool:
        rec = self._log.get(command_id)
        if rec is None:
            return True
        return rec.request_fingerprint == request_fingerprint

    async def get_result_snapshot(self, command_id: str) -> RiskEvent | None:
        rec = self._log.get(command_id)
        if rec is None:
            return None
        return _deep_copy_event(rec.result_snapshot) if rec.result_snapshot else None

    def snapshot(self) -> dict[str, CommandRecord]:
        return dict(self._log)

    def restore(self, snapshot: dict[str, CommandRecord]) -> None:
        self._log = dict(snapshot)


class MemoryEventGenerationReceiptRepository:
    """内存回执仓库，支持唯一性约束。"""

    def __init__(self) -> None:
        # Key: (organization_id, finding_id) → receipt
        self._store: dict[tuple[str, str], EventGenerationReceipt] = {}

    async def find_by_finding_id(
        self,
        organization_id: str,
        finding_id: str,
    ) -> EventGenerationReceipt | None:
        key = (organization_id, finding_id)
        receipt = self._store.get(key)
        return receipt.model_copy(deep=True) if receipt else None

    async def save(self, receipt: EventGenerationReceipt) -> None:
        key = (receipt.organization_id, receipt.finding_id)
        if key in self._store:
            raise DuplicateReceiptError(receipt.organization_id, receipt.finding_id)
        self._store[key] = receipt.model_copy(deep=True)

    def snapshot(self) -> dict[tuple[str, str], EventGenerationReceipt]:
        return {k: v.model_copy(deep=True) for k, v in self._store.items()}

    def restore(self, snapshot: dict[tuple[str, str], EventGenerationReceipt]) -> None:
        self._store = {k: v.model_copy(deep=True) for k, v in snapshot.items()}


class MemoryLifecycleUnitOfWork:
    """内存生命周期工作单元，带 asyncio.Lock 并发隔离。

    在进入上下文时获取锁并做快照，commit/rollback 在锁内完成，
    __aexit__ 保证释放锁（即使发生异常或取消）。
    """

    def __init__(
        self,
        events: MemoryRiskEventRepository,
        history: MemoryEventHistoryRepository,
        commands: MemoryCommandLogRepository,
        receipts: MemoryEventGenerationReceiptRepository | None = None,
        lock: asyncio.Lock | None = None,
    ) -> None:
        self.events = events
        self.history = history
        self.commands = commands
        self.receipts = receipts or MemoryEventGenerationReceiptRepository()
        self._lock = lock or asyncio.Lock()
        self._events_snap: dict[str, RiskEvent] | None = None
        self._history_snap: dict[str, Any] | None = None
        self._commands_snap: dict[str, CommandRecord] | None = None
        self._receipts_snap: dict[tuple[str, str], EventGenerationReceipt] | None = None
        self._committed = False
        self._entered = False

    async def commit(self) -> None:
        if self._committed:
            raise RuntimeError("UnitOfWork 已提交，不能重复 commit")
        self._committed = True
        self._events_snap = None
        self._history_snap = None
        self._commands_snap = None
        self._receipts_snap = None

    async def rollback(self) -> None:
        if self._events_snap is not None:
            self.events.restore(self._events_snap)
        if self._history_snap is not None:
            self.history.restore(self._history_snap)
        if self._commands_snap is not None:
            self.commands.restore(self._commands_snap)
        if self._receipts_snap is not None:
            self.receipts.restore(self._receipts_snap)

    async def __aenter__(self) -> MemoryLifecycleUnitOfWork:
        if self._entered:
            raise RuntimeError("UnitOfWork 不能重复进入")
        self._entered = True
        await self._lock.acquire()
        self._events_snap = self.events.snapshot()
        self._history_snap = self.history.snapshot()
        self._commands_snap = self.commands.snapshot()
        self._receipts_snap = self.receipts.snapshot()
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        try:
            if exc_type is not None and not self._committed:
                await self.rollback()
        finally:
            self._lock.release()


def _deep_copy_event(event: RiskEvent) -> RiskEvent:
    """深拷贝 RiskEvent。"""
    return event.model_copy(deep=True)


def _deep_copy_task(task: ClinicalTask) -> ClinicalTask:
    """深拷贝 ClinicalTask。"""
    return task.model_copy(deep=True)


def _deep_copy_notification(notification: InAppNotification) -> InAppNotification:
    """深拷贝 InAppNotification。"""
    return notification.model_copy(deep=True)


# ---------------------------------------------------------------------------
# 任务终态集合
# ---------------------------------------------------------------------------

_TASK_TERMINAL = frozenset({TaskStatus.COMPLETED, TaskStatus.CANCELLED})


# ---------------------------------------------------------------------------
# MemoryClinicalTaskRepository
# ---------------------------------------------------------------------------


class MemoryClinicalTaskRepository:
    """内存临床任务仓库。"""

    def __init__(self) -> None:
        self._store: dict[str, ClinicalTask] = {}

    async def save(self, task: ClinicalTask) -> str:
        """保存任务。如果 task_key 已存在，返回已有 task_id（幂等）。"""
        # 幂等检查：task_key 唯一
        for existing in self._store.values():
            if existing.task_key == task.task_key and existing.task_id != task.task_id:
                return existing.task_id

        self._store[task.task_id] = _deep_copy_task(task)
        return task.task_id

    async def find_by_id(self, task_id: str) -> ClinicalTask | None:
        task = self._store.get(task_id)
        return _deep_copy_task(task) if task else None

    async def find_by_task_key(self, task_key: str) -> ClinicalTask | None:
        for task in self._store.values():
            if task.task_key == task_key:
                return _deep_copy_task(task)
        return None

    async def find_open_by_event(
        self,
        organization_id: str,
        event_id: str,
    ) -> list[ClinicalTask]:
        return [
            _deep_copy_task(t)
            for t in self._store.values()
            if t.organization_id == organization_id and t.event_id == event_id and t.is_open
        ]

    async def find_by_assignee(
        self,
        organization_id: str,
        assigned_actor_id: str,
        status: TaskStatus | None = None,
    ) -> list[ClinicalTask]:
        results = [
            t
            for t in self._store.values()
            if t.organization_id == organization_id and t.assigned_actor_id == assigned_actor_id
        ]
        if status is not None:
            results = [t for t in results if t.status == status]
        return [_deep_copy_task(t) for t in results]

    async def list_tasks(
        self,
        organization_id: str,
        facility_id: str | None = None,
        assigned_actor_id: str | None = None,
        assigned_role: str | None = None,
        status: TaskStatus | None = None,
        task_type: str | None = None,
        event_id: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[ClinicalTask]:
        results = [t for t in self._store.values() if not organization_id or t.organization_id == organization_id]
        if facility_id is not None:
            results = [t for t in results if t.facility_id == facility_id]
        if assigned_actor_id is not None:
            results = [t for t in results if t.assigned_actor_id == assigned_actor_id]
        if assigned_role is not None:
            results = [t for t in results if t.assigned_role == assigned_role]
        if status is not None:
            results = [t for t in results if t.status == status]
        if task_type is not None:
            results = [t for t in results if t.task_type.value == task_type]
        if event_id is not None:
            results = [t for t in results if t.event_id == event_id]

        # Sort by created_at desc, then task_id for determinism
        results.sort(key=lambda t: (t.created_at, t.task_id), reverse=True)

        # Cursor pagination
        if cursor:
            found = False
            filtered: list[ClinicalTask] = []
            for t in results:
                if found:
                    filtered.append(t)
                elif t.task_id == cursor:
                    found = True
            results = filtered

        return [_deep_copy_task(t) for t in results[:limit]]

    async def count_by_status(
        self,
        organization_id: str,
        assigned_actor_id: str | None = None,
    ) -> dict[str, int]:
        counts: dict[str, int] = {}
        for t in self._store.values():
            if t.organization_id != organization_id:
                continue
            if assigned_actor_id and t.assigned_actor_id != assigned_actor_id:
                continue
            key = t.status.value
            counts[key] = counts.get(key, 0) + 1
        return counts

    def snapshot(self) -> dict[str, ClinicalTask]:
        return {k: _deep_copy_task(v) for k, v in self._store.items()}

    def restore(self, snapshot: dict[str, ClinicalTask]) -> None:
        self._store = {k: _deep_copy_task(v) for k, v in snapshot.items()}


# ---------------------------------------------------------------------------
# MemoryInAppNotificationRepository
# ---------------------------------------------------------------------------


class MemoryInAppNotificationRepository:
    """内存站内通知仓库。"""

    def __init__(self) -> None:
        self._store: dict[str, InAppNotification] = {}

    async def save(self, notification: InAppNotification) -> str:
        """保存通知。如果 deduplication_key 已存在且不是同一通知，抛出异常。"""
        # 幂等检查：允许更新同一 notification_id
        for existing in self._store.values():
            same_key = existing.deduplication_key == notification.deduplication_key
            same_id = existing.notification_id == notification.notification_id
            if same_key and not same_id:
                raise DuplicateNotificationError(notification.deduplication_key)

        self._store[notification.notification_id] = _deep_copy_notification(notification)
        return notification.notification_id

    async def find_by_id(self, notification_id: str) -> InAppNotification | None:
        n = self._store.get(notification_id)
        return _deep_copy_notification(n) if n else None

    async def find_by_dedup_key(self, deduplication_key: str) -> InAppNotification | None:
        for n in self._store.values():
            if n.deduplication_key == deduplication_key:
                return _deep_copy_notification(n)
        return None

    async def list_by_recipient(
        self,
        organization_id: str,
        recipient_actor_id: str,
        status: NotificationStatus | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[InAppNotification]:
        results = [
            n
            for n in self._store.values()
            if n.organization_id == organization_id and n.recipient_actor_id == recipient_actor_id
        ]
        if status is not None:
            results = [n for n in results if n.status == status]

        # Sort by created_at desc
        results.sort(key=lambda n: (n.created_at, n.notification_id), reverse=True)

        # Cursor pagination
        if cursor:
            found = False
            filtered: list[InAppNotification] = []
            for n in results:
                if found:
                    filtered.append(n)
                elif n.notification_id == cursor:
                    found = True
            results = filtered

        return [_deep_copy_notification(n) for n in results[:limit]]

    async def count_unread(
        self,
        organization_id: str,
        recipient_actor_id: str,
    ) -> int:
        return sum(
            1
            for n in self._store.values()
            if n.organization_id == organization_id
            and n.recipient_actor_id == recipient_actor_id
            and n.status == NotificationStatus.UNREAD
        )

    def snapshot(self) -> dict[str, InAppNotification]:
        return {k: _deep_copy_notification(v) for k, v in self._store.items()}

    def restore(self, snapshot: dict[str, InAppNotification]) -> None:
        self._store = {k: _deep_copy_notification(v) for k, v in snapshot.items()}


# ---------------------------------------------------------------------------
# 组合 UoW：覆盖事件、历史、命令、回执、任务、通知
# ---------------------------------------------------------------------------


class MemoryTaskUnitOfWork:
    """内存任务工作单元，覆盖任务和通知仓库。

    与 MemoryLifecycleUnitOfWork 共享同一个 asyncio.Lock，
    确保生命周期操作和任务操作之间的事务一致性。
    """

    def __init__(
        self,
        tasks: MemoryClinicalTaskRepository,
        notifications: MemoryInAppNotificationRepository,
        lock: asyncio.Lock | None = None,
    ) -> None:
        self.tasks = tasks
        self.notifications = notifications
        self._lock = lock or asyncio.Lock()
        self._tasks_snap: dict[str, ClinicalTask] | None = None
        self._notifications_snap: dict[str, InAppNotification] | None = None
        self._committed = False
        self._entered = False

    async def commit(self) -> None:
        if self._committed:
            raise RuntimeError("UnitOfWork 已提交，不能重复 commit")
        self._committed = True
        self._tasks_snap = None
        self._notifications_snap = None

    async def rollback(self) -> None:
        if self._tasks_snap is not None:
            self.tasks.restore(self._tasks_snap)
        if self._notifications_snap is not None:
            self.notifications.restore(self._notifications_snap)

    async def __aenter__(self) -> MemoryTaskUnitOfWork:
        if self._entered:
            raise RuntimeError("UnitOfWork 不能重复进入")
        self._entered = True
        await self._lock.acquire()
        self._tasks_snap = self.tasks.snapshot()
        self._notifications_snap = self.notifications.snapshot()
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        try:
            if exc_type is not None and not self._committed:
                await self.rollback()
        finally:
            self._lock.release()


class MemoryFullUnitOfWork:
    """内存完整工作单元，同时覆盖事件生命周期和任务/通知。

    确保事件更新、任务完成/创建、通知创建在同一事务中。
    """

    def __init__(
        self,
        events: MemoryRiskEventRepository,
        history: MemoryEventHistoryRepository,
        commands: MemoryCommandLogRepository,
        receipts: MemoryEventGenerationReceiptRepository,
        tasks: MemoryClinicalTaskRepository,
        notifications: MemoryInAppNotificationRepository,
        lock: asyncio.Lock | None = None,
    ) -> None:
        self.events = events
        self.history = history
        self.commands = commands
        self.receipts = receipts
        self.tasks = tasks
        self.notifications = notifications
        self._lock = lock or asyncio.Lock()
        self._events_snap: dict[str, RiskEvent] | None = None
        self._history_snap: dict[str, Any] | None = None
        self._commands_snap: dict[str, CommandRecord] | None = None
        self._receipts_snap: dict[tuple[str, str], EventGenerationReceipt] | None = None
        self._tasks_snap: dict[str, ClinicalTask] | None = None
        self._notifications_snap: dict[str, InAppNotification] | None = None
        self._committed = False
        self._entered = False

    async def commit(self) -> None:
        if self._committed:
            raise RuntimeError("UnitOfWork 已提交，不能重复 commit")
        self._committed = True
        self._events_snap = None
        self._history_snap = None
        self._commands_snap = None
        self._receipts_snap = None
        self._tasks_snap = None
        self._notifications_snap = None

    async def rollback(self) -> None:
        if self._events_snap is not None:
            self.events.restore(self._events_snap)
        if self._history_snap is not None:
            self.history.restore(self._history_snap)
        if self._commands_snap is not None:
            self.commands.restore(self._commands_snap)
        if self._receipts_snap is not None:
            self.receipts.restore(self._receipts_snap)
        if self._tasks_snap is not None:
            self.tasks.restore(self._tasks_snap)
        if self._notifications_snap is not None:
            self.notifications.restore(self._notifications_snap)

    async def __aenter__(self) -> MemoryFullUnitOfWork:
        if self._entered:
            raise RuntimeError("UnitOfWork 不能重复进入")
        self._entered = True
        await self._lock.acquire()
        self._events_snap = self.events.snapshot()
        self._history_snap = self.history.snapshot()
        self._commands_snap = self.commands.snapshot()
        self._receipts_snap = self.receipts.snapshot()
        self._tasks_snap = self.tasks.snapshot()
        self._notifications_snap = self.notifications.snapshot()
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        try:
            if exc_type is not None and not self._committed:
                await self.rollback()
        finally:
            self._lock.release()


class MemoryFullUnitOfWorkFactory:
    """工厂：创建 MemoryFullUnitOfWork 实例。

    所有实例共享相同的底层仓库和锁，
    确保数据在同一进程内跨请求持久化。
    """

    def __init__(
        self,
        events: MemoryRiskEventRepository,
        history: MemoryEventHistoryRepository,
        commands: MemoryCommandLogRepository,
        receipts: MemoryEventGenerationReceiptRepository,
        tasks: MemoryClinicalTaskRepository,
        notifications: MemoryInAppNotificationRepository,
    ) -> None:
        self._events = events
        self._history = history
        self._commands = commands
        self._receipts = receipts
        self._tasks = tasks
        self._notifications = notifications
        self._lock = asyncio.Lock()

    def __call__(self) -> MemoryFullUnitOfWork:
        return MemoryFullUnitOfWork(
            events=self._events,
            history=self._history,
            commands=self._commands,
            receipts=self._receipts,
            tasks=self._tasks,
            notifications=self._notifications,
            lock=self._lock,
        )
