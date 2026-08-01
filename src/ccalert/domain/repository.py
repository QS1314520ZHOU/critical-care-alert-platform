"""Repository 协议：持久化接口。

Repository 只负责 CRUD，不负责状态转换、审计、通知。
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .delivery import DeliveryRecord
from .event_history import (
    EventAcknowledgement,
    EventAction,
    EventEscalation,
    EventReopened,
    EventReview,
)
from .patient_context import PatientContext
from .risk_event import RiskEvent


@runtime_checkable
class RiskEventRepository(Protocol):
    """风险事件持久化。"""

    async def save(self, event: RiskEvent, *, expected_version: int) -> str:
        """保存事件快照。返回 event_id。

        expected_version: 必须匹配当前存储中的 version，否则抛出 OptimisticLockError。
        若 deduplication_key 在同一组织范围内已存在活跃事件，返回已有 event_id（幂等）。
        """
        ...

    async def find_by_id(self, event_id: str) -> RiskEvent | None: ...

    async def find_active_by_patient(
        self,
        organization_id: str,
        patient_id: str,
    ) -> list[RiskEvent]: ...

    async def find_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> list[RiskEvent]: ...

    async def list_active(
        self,
        organization_id: str,
        facility_id: str | None = None,
        dept_code: str | None = None,
    ) -> list[RiskEvent]: ...

    async def exists_by_deduplication_key(
        self,
        organization_id: str,
        deduplication_key: str,
    ) -> RiskEvent | None:
        """检查去重键是否已存在活跃事件。"""
        ...


@runtime_checkable
class EventHistoryRepository(Protocol):
    """追加式历史记录持久化。"""

    async def append_acknowledgement(self, record: EventAcknowledgement) -> None: ...
    async def append_action(self, record: EventAction) -> None: ...
    async def append_review(self, record: EventReview) -> None: ...
    async def append_escalation(self, record: EventEscalation) -> None: ...
    async def append_reopen(self, record: EventReopened) -> None: ...
    async def append_delivery(self, record: DeliveryRecord) -> None: ...

    async def list_by_event(self, event_id: str) -> dict[str, list[object]]:
        """返回事件的全部历史记录，按类型分组。"""
        ...


@runtime_checkable
class PatientContextRepository(Protocol):
    """患者上下文构建。由 Adapter 层实现，领域层只定义协议。"""

    async def build_context(
        self,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
    ) -> PatientContext: ...


@runtime_checkable
class CommandLogRepository(Protocol):
    """命令幂等日志。防止同一命令重复执行。"""

    async def try_acquire(self, command_id: str, event_id: str) -> bool:
        """尝试获取命令锁。返回 True 表示首次执行，False 表示重复。"""
        ...

    async def get_result(self, command_id: str) -> str | None:
        """获取已执行命令的结果（event_id）。返回 None 表示未执行过。"""
        ...

    async def record(self, command_id: str, event_id: str) -> None:
        """记录命令执行结果（简化版）。"""
        ...

    async def record_full(self, record: object) -> None:
        """记录完整命令记录。"""
        ...

    async def get_result_snapshot(self, command_id: str) -> RiskEvent | None:
        """获取已执行命令的原始结果快照。返回 None 表示无快照。"""
        ...

    async def check_fingerprint(
        self,
        command_id: str,
        request_fingerprint: str,
    ) -> bool:
        """检查 command_id 的请求指纹是否匹配。匹配返回 True，冲突返回 False。"""
        ...
