"""追加式历史记录：签收、处置、复核、升级、重新打开。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .enums import Priority, RiskEventStatus


class EventAcknowledgement(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    ack_id: str
    event_id: str
    acknowledged_by: str
    acknowledged_at: datetime
    note: str = ""

    @field_validator("ack_id", "event_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("acknowledged_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


class EventAction(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    action_id: str
    event_id: str
    action_type: str
    description: str
    performed_by: str
    performed_at: datetime
    outcome: str = ""

    @field_validator("action_id", "event_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("performed_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


class EventReview(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    review_id: str
    event_id: str
    reviewed_by: str
    reviewed_at: datetime
    outcome: str
    note: str = ""

    @field_validator("review_id", "event_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("reviewed_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


# 优先级顺序：P3 < P2 < P1 < P0
_PRIORITY_ORDER: dict[Priority, int] = {
    Priority.P3: 0,
    Priority.P2: 1,
    Priority.P1: 2,
    Priority.P0: 3,
}


class EventEscalation(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    escalation_id: str
    event_id: str
    previous_priority: Priority
    new_priority: Priority
    escalation_level: int = 1
    reason: str
    escalated_by: str
    triggered_at: datetime
    policy_id: str = ""
    target_roles: list[str] = []

    @field_validator("escalation_id", "event_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("triggered_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    @field_validator("new_priority")
    @classmethod
    def _must_escalate(cls, v: Priority) -> Priority:
        # 升级方向由 LifecycleService 校验，此处仅做数据完整性校验
        return v


class EventReopened(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reopen_id: str
    event_id: str
    reason: str
    reopened_by: str
    reopened_at: datetime
    from_status: RiskEventStatus

    @field_validator("reopen_id", "event_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("reopened_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v
