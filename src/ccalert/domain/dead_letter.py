"""死信队列与消息重放领域模型。

覆盖：
- DeadLetterRecord: 死信记录
- ReplayJob: 重放任务
- DeadLetterStatus / ReplayStatus: 状态枚举
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DeadLetterStatus(StrEnum):
    """死信状态。"""

    PENDING = "pending"  # 待处理
    ANALYZING = "analyzing"  # 分析中
    RESOLVED = "resolved"  # 已解决（手动修复后重放）
    DISCARDED = "discarded"  # 已丢弃（确认无需处理）
    REPLAYED = "replayed"  # 已重放


class ReplayStatus(StrEnum):
    """重放状态。"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class DeadLetterRecord(BaseModel):
    """死信记录。

    当消息处理失败且重试耗尽后，进入死信队列。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    organization_id: str
    source_id: str = ""  # 数据源 ID
    source_system: str = ""  # 来源系统
    message_type: str = ""  # 消息类型
    original_payload: dict[str, Any] = Field(default_factory=dict)  # 原始消息
    error_message: str = ""  # 错误信息
    error_code: str = ""  # 错误码
    retry_count: int = 0  # 已重试次数
    max_retries: int = 3  # 最大重试次数
    status: DeadLetterStatus = DeadLetterStatus.PENDING
    resolution_note: str = ""  # 解决说明
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    resolved_at: datetime | None = None

    @field_validator("record_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at", "resolved_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def mark_resolved(self, note: str = "") -> DeadLetterRecord:
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": DeadLetterStatus.RESOLVED,
                "resolution_note": note,
                "resolved_at": now,
                "updated_at": now,
            }
        )

    def mark_discarded(self, note: str = "") -> DeadLetterRecord:
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": DeadLetterStatus.DISCARDED,
                "resolution_note": note,
                "resolved_at": now,
                "updated_at": now,
            }
        )

    def mark_replayed(self) -> DeadLetterRecord:
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": DeadLetterStatus.REPLAYED,
                "resolved_at": now,
                "updated_at": now,
            }
        )


class ReplayJob(BaseModel):
    """重放任务。

    将死信消息重新投入处理管道。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    job_id: str
    organization_id: str
    record_ids: list[str] = Field(default_factory=list)  # 关联的死信记录 ID
    status: ReplayStatus = ReplayStatus.PENDING
    total_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    error_message: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
    completed_at: datetime | None = None

    @field_validator("job_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    def start(self) -> ReplayJob:
        return self.model_copy(
            update={
                "status": ReplayStatus.RUNNING,
                "started_at": datetime.now(UTC),
            }
        )

    def complete(self, success: int, failure: int) -> ReplayJob:
        return self.model_copy(
            update={
                "status": ReplayStatus.COMPLETED,
                "success_count": success,
                "failure_count": failure,
                "completed_at": datetime.now(UTC),
            }
        )

    def fail(self, error: str) -> ReplayJob:
        return self.model_copy(
            update={
                "status": ReplayStatus.FAILED,
                "error_message": error,
                "completed_at": datetime.now(UTC),
            }
        )
