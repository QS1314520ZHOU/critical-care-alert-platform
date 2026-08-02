"""站内通知：临床任务相关的站内通知。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .enums import NotificationStatus, NotificationType


class InAppNotification(BaseModel):
    """不可变站内通知快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 标识
    notification_id: str
    deduplication_key: str  # 幂等键：task + notification_type + escalation_level

    # 组织范围
    organization_id: str
    facility_id: str

    # 接收人
    recipient_actor_id: str
    recipient_role: str = ""

    # 关联
    event_id: str = ""
    task_id: str = ""

    # 通知属性
    notification_type: NotificationType
    severity: str = "info"  # info, warning, critical
    title_code: str  # 稳定 code
    message_code: str  # 稳定 code
    message_params: dict[str, str] = {}

    # 状态
    status: NotificationStatus = NotificationStatus.UNREAD

    # 时间线
    created_at: datetime
    read_at: datetime | None = None
    acknowledged_at: datetime | None = None

    # 关联
    correlation_id: str = ""

    @field_validator(
        "notification_id",
        "deduplication_key",
        "organization_id",
        "facility_id",
        "recipient_actor_id",
    )
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("created_at", "read_at", "acknowledged_at", mode="before")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v
