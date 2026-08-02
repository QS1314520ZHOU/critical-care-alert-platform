"""临床任务：自动生成的处置任务，关联 RiskEvent 生命周期。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .enums import TaskPriority, TaskStatus, TaskType


class ClinicalTask(BaseModel):
    """不可变临床任务快照。所有修改必须通过 model_copy() 创建新实例。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 标识
    task_id: str
    task_key: str  # 幂等键：SHA256(org + event + episode + version + task_type)

    # 组织范围
    organization_id: str
    facility_id: str

    # 患者标识（不含姓名等直接身份信息）
    patient_id: str
    encounter_id: str

    # 关联事件
    event_id: str
    episode_key: str

    # 任务属性
    task_type: TaskType
    status: TaskStatus
    priority: TaskPriority
    title: str
    description_code: str  # 稳定 code，不存储随意长文本

    # 指派
    assigned_role: str = ""
    assigned_actor_id: str = ""

    # 时间线
    created_at: datetime
    due_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    escalated_at: datetime | None = None

    # 版本追踪
    source_event_version: int = 0
    required_event_status: str = ""  # 任务执行前 Event 必须处于的状态
    target_event_status: str = ""  # 任务执行后 Event 将变为的状态

    # 关联
    correlation_id: str = ""

    # 乐观锁
    version: int = 1

    @field_validator(
        "task_id",
        "task_key",
        "organization_id",
        "facility_id",
        "patient_id",
        "encounter_id",
        "event_id",
    )
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("version")
    @classmethod
    def _version_gte_1(cls, v: int) -> int:
        if v < 1:
            raise ValueError("version 必须 >= 1")
        return v

    @field_validator(
        "created_at",
        "due_at",
        "started_at",
        "completed_at",
        "cancelled_at",
        "escalated_at",
        mode="before",
    )
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    @property
    def is_open(self) -> bool:
        """任务是否处于开放状态（未完成、未取消）。"""
        return self.status in {
            TaskStatus.PENDING,
            TaskStatus.ASSIGNED,
            TaskStatus.IN_PROGRESS,
            TaskStatus.OVERDUE,
            TaskStatus.ESCALATED,
        }

    @property
    def is_terminal(self) -> bool:
        """任务是否处于终态。"""
        return self.status in {
            TaskStatus.COMPLETED,
            TaskStatus.CANCELLED,
        }
