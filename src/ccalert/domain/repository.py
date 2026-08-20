"""Repository 协议：持久化接口。

Repository 只负责 CRUD，不负责状态转换、审计、通知。
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from .clinical_data import ClinicalDataItem
from .clinical_task import ClinicalTask
from .delivery import DeliveryRecord
from .enums import NotificationStatus, TaskStatus
from .event_generation.receipt import EventGenerationReceipt
from .event_history import (
    EventAcknowledgement,
    EventAction,
    EventEscalation,
    EventReopened,
    EventReview,
)
from .import_session import ImportRow, ImportSession
from .notification import InAppNotification
from .patient_context import PatientContext
from .patient_record import EncounterRecord, PatientRecord
from .risk_event import RiskEvent
from .scoring_rule import GoldStandardCase, RuleApprovalRecord, ScoringRuleVersion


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
        """检查去重键是否已存在活跃事件（不含终态）。"""
        ...

    async def find_by_deduplication_key(
        self,
        organization_id: str,
        deduplication_key: str,
    ) -> RiskEvent | None:
        """查找去重键对应的最新事件（含已解决事件）。

        同一 deduplication_key 可以存在多个历史 episode（不同 episode_key）。
        此方法返回该风险流的最新 Event（按 updated_at DESC, version DESC 排序）。
        用于：reopen 检查、新 episode 创建判断。
        """
        ...


@runtime_checkable
class EventGenerationReceiptRepository(Protocol):
    """已处理 Finding 的回执仓库。

    每条 receipt 记录一个 finding_id 已被成功处理。
    用于幂等判断：同一个 finding_id 重复提交时识别为 exact_duplicate。

    唯一身份：organization_id + finding_id
    """

    async def find_by_finding_id(
        self,
        organization_id: str,
        finding_id: str,
    ) -> EventGenerationReceipt | None:
        """查找已处理的 finding 回执。返回 None 表示未处理过。"""
        ...

    async def save(self, receipt: EventGenerationReceipt) -> None:
        """保存回执。如果 organization_id + finding_id 已存在，抛出 DuplicateReceiptError。"""
        ...


class DuplicateReceiptError(Exception):
    """同一 organization_id + finding_id 重复保存。"""

    def __init__(self, organization_id: str, finding_id: str) -> None:
        self.organization_id = organization_id
        self.finding_id = finding_id
        super().__init__(f"receipt already exists: org={organization_id}, finding={finding_id}")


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


# ---------------------------------------------------------------------------
# ClinicalTask Repository
# ---------------------------------------------------------------------------


@runtime_checkable
class ClinicalTaskRepository(Protocol):
    """临床任务持久化。"""

    async def save(self, task: ClinicalTask) -> str:
        """保存任务。返回 task_id。

        如果 task_key 已存在，返回已有 task_id（幂等）。
        """
        ...

    async def find_by_id(self, task_id: str) -> ClinicalTask | None: ...

    async def find_by_task_key(self, task_key: str) -> ClinicalTask | None:
        """通过幂等键查找任务。"""
        ...

    async def find_open_by_event(
        self,
        organization_id: str,
        event_id: str,
    ) -> list[ClinicalTask]:
        """查找事件的所有开放任务。"""
        ...

    async def find_by_assignee(
        self,
        organization_id: str,
        assigned_actor_id: str,
        status: TaskStatus | None = None,
    ) -> list[ClinicalTask]:
        """查找指派给某人的任务。"""
        ...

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
        """列出任务，支持筛选。"""
        ...

    async def count_by_status(
        self,
        organization_id: str,
        assigned_actor_id: str | None = None,
    ) -> dict[str, int]:
        """按状态统计任务数量。"""
        ...

    def snapshot(self) -> dict[str, ClinicalTask]: ...

    def restore(self, snapshot: dict[str, ClinicalTask]) -> None: ...


# ---------------------------------------------------------------------------
# InAppNotification Repository
# ---------------------------------------------------------------------------


class DuplicateNotificationError(Exception):
    """同一 deduplication_key 重复保存。"""

    def __init__(self, deduplication_key: str) -> None:
        self.deduplication_key = deduplication_key
        super().__init__(f"notification already exists: dedup_key={deduplication_key}")


@runtime_checkable
class InAppNotificationRepository(Protocol):
    """站内通知持久化。"""

    async def save(self, notification: InAppNotification) -> str:
        """保存通知。返回 notification_id。

        如果 deduplication_key 已存在，抛出 DuplicateNotificationError。
        """
        ...

    async def find_by_id(self, notification_id: str) -> InAppNotification | None: ...

    async def find_by_dedup_key(self, deduplication_key: str) -> InAppNotification | None:
        """通过去重键查找通知。"""
        ...

    async def list_by_recipient(
        self,
        organization_id: str,
        recipient_actor_id: str,
        status: NotificationStatus | None = None,
        notification_type: str | None = None,
        severity: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[InAppNotification]:
        """列出接收人的通知。"""
        ...

    async def count_unread(
        self,
        organization_id: str,
        recipient_actor_id: str,
    ) -> int:
        """统计未读通知数量。"""
        ...

    def snapshot(self) -> dict[str, InAppNotification]: ...

    def restore(self, snapshot: dict[str, InAppNotification]) -> None: ...


# ---------------------------------------------------------------------------
# PatientRecord Repository
# ---------------------------------------------------------------------------


@runtime_checkable
class PatientRecordRepository(Protocol):
    """患者记录持久化。"""

    async def save(self, record: PatientRecord) -> str:
        """保存患者记录。返回 patient_id。"""
        ...

    async def find_by_id(
        self,
        organization_id: str,
        patient_id: str,
    ) -> PatientRecord | None:
        """查找患者。跨组织返回 None。"""
        ...

    async def list_by_org(
        self,
        organization_id: str,
        facility_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[PatientRecord]:
        """列出组织下的患者。"""
        ...


# ---------------------------------------------------------------------------
# EncounterRecord Repository
# ---------------------------------------------------------------------------


class EncounterNotFoundError(Exception):
    """住院记录不存在。"""

    def __init__(self, encounter_id: str) -> None:
        self.encounter_id = encounter_id
        super().__init__(f"Encounter not found: {encounter_id}")


class EncounterAlreadyDischargedError(Exception):
    """住院记录已出院。"""

    def __init__(self, encounter_id: str) -> None:
        self.encounter_id = encounter_id
        super().__init__(f"Encounter already discharged: {encounter_id}")


@runtime_checkable
class EncounterRecordRepository(Protocol):
    """住院记录持久化。"""

    async def save(self, record: EncounterRecord, *, expected_version: int) -> str:
        """保存住院记录。返回 encounter_id。

        expected_version: 乐观锁版本号。
        """
        ...

    async def find_by_id(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> EncounterRecord | None:
        """查找住院记录。跨组织返回 None。"""
        ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        status: str | None = None,
        limit: int = 50,
    ) -> list[EncounterRecord]:
        """列出患者的所有住院记录。"""
        ...


# ---------------------------------------------------------------------------
# ClinicalDataItem Repository
# ---------------------------------------------------------------------------


@runtime_checkable
class ClinicalDataRepository(Protocol):
    """临床数据持久化。"""

    async def save(self, item: ClinicalDataItem) -> str:
        """保存临床数据记录。返回 item_id。"""
        ...

    async def find_by_id(
        self,
        organization_id: str,
        item_id: str,
    ) -> ClinicalDataItem | None:
        """查找单条记录。"""
        ...

    async def list_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
        code: str | None = None,
        start_time: object | None = None,
        end_time: object | None = None,
        limit: int = 200,
        include_history: bool = False,
    ) -> list[ClinicalDataItem]:
        """列出住院记录的临床数据。

        include_history=False 时只返回每个 logical_signature 的最新修订。
        """
        ...

    async def find_latest_by_code(
        self,
        organization_id: str,
        encounter_id: str,
        code: str,
    ) -> ClinicalDataItem | None:
        """查找指定代码的最新修订。"""
        ...

    async def find_by_logical_signature(
        self,
        organization_id: str,
        logical_signature: str,
    ) -> list[ClinicalDataItem]:
        """查找同一逻辑签名的所有修订。"""
        ...

    async def count_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> int:
        """统计住院记录的临床数据条数。"""
        ...


# ---------------------------------------------------------------------------
# ImportSession Repository
# ---------------------------------------------------------------------------


@runtime_checkable
class ImportSessionRepository(Protocol):
    """导入会话持久化。"""

    async def save_session(self, session: ImportSession) -> str:
        """保存导入会话。返回 import_id。"""
        ...

    async def find_session_by_id(self, import_id: str) -> ImportSession | None:
        """查找导入会话。"""
        ...

    async def save_rows(self, rows: list[ImportRow]) -> None:
        """保存导入行。"""
        ...

    async def find_rows_by_import(self, import_id: str) -> list[ImportRow]:
        """查找导入会话的所有行。"""
        ...

    async def update_session_status(
        self,
        import_id: str,
        status: str,
        *,
        confirmed_at: Any | None = None,
        version: int | None = None,
    ) -> None:
        """更新导入会话状态。"""
        ...


@runtime_checkable
class ScoringRuleRepository(Protocol):
    """评分规则版本持久化。"""

    async def save(self, rule: ScoringRuleVersion) -> str:
        """保存规则版本。返回 rule_id。"""
        ...

    async def find_by_id(self, rule_id: str, version: int) -> ScoringRuleVersion | None:
        """查找指定版本。"""
        ...

    async def find_active_version(self, rule_id: str) -> ScoringRuleVersion | None:
        """查找当前激活版本。"""
        ...

    async def list_rules(
        self,
        organization_id: str = "",
        status: str | None = None,
        rule_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ScoringRuleVersion]:
        """列出规则。"""
        ...

    async def count_rules(
        self,
        organization_id: str = "",
        status: str | None = None,
    ) -> int:
        """统计规则数量。"""
        ...

    async def list_versions(self, rule_id: str) -> list[ScoringRuleVersion]:
        """列出规则所有版本。"""
        ...


@runtime_checkable
class RuleApprovalRepository(Protocol):
    """规则审批记录持久化。"""

    async def save(self, record: RuleApprovalRecord) -> str:
        """保存审批记录。"""
        ...

    async def list_by_rule(self, rule_id: str, version: int | None = None) -> list[RuleApprovalRecord]:
        """列出规则的审批记录。"""
        ...


@runtime_checkable
class GoldStandardCaseRepository(Protocol):
    """金标准病例持久化。"""

    async def save(self, case: GoldStandardCase) -> str:
        """保存金标准病例。"""
        ...

    async def find_by_id(self, case_id: str) -> GoldStandardCase | None:
        """查找金标准病例。"""
        ...

    async def list_by_rule(self, rule_id: str) -> list[GoldStandardCase]:
        """列出规则关联的金标准病例。"""
        ...

    async def list_all(self, organization_id: str = "", limit: int = 50) -> list[GoldStandardCase]:
        """列出所有金标准病例。"""
        ...
