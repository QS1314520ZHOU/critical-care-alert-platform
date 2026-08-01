"""领域事件定义。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from ..enums import AlertSeverity, Priority, RiskEventStatus


class DomainEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    occurred_at: datetime
    organization_id: str
    patient_id: str

    @field_validator("event_id", "organization_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("occurred_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


class RiskEventCreated(DomainEvent):
    risk_event_id: str
    event_type: str
    severity: AlertSeverity
    priority: Priority
    deduplication_key: str


class RiskEventStatusChanged(DomainEvent):
    risk_event_id: str
    from_status: RiskEventStatus
    to_status: RiskEventStatus
    actor: str


class RiskEventEscalated(DomainEvent):
    risk_event_id: str
    from_priority: Priority
    to_priority: Priority
    actor: str
    reason: str


class RiskEventReopened(DomainEvent):
    risk_event_id: str
    actor: str
    reason: str
