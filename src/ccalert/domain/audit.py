"""Audit event domain model.

AuditEvent captures all write operations for compliance and traceability.
Audit events are append-only and cannot be modified or deleted by normal operations.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, field_validator


class AuditAction(StrEnum):
    """Types of auditable actions."""

    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    STATE_TRANSITION = "state_transition"
    ASSIGN = "assign"
    REVOKE = "revoke"
    LOGIN = "login"
    LOGOUT = "logout"
    EXPORT = "export"
    APPROVE = "approve"
    REJECT = "reject"


class AuditResource(StrEnum):
    """Resources that can be audited."""

    RISK_EVENT = "risk_event"
    CLINICAL_TASK = "clinical_task"
    NOTIFICATION = "notification"
    PATIENT_RECORD = "patient_record"
    ENCOUNTER_RECORD = "encounter_record"
    CLINICAL_DATA = "clinical_data"
    RULE_CONFIG = "rule_config"
    ROLE = "role"
    USER_ROLE = "user_role"
    DATA_SCOPE = "data_scope"
    DATA_SOURCE = "data_source"
    DEVICE = "device"
    SYSTEM = "system"


class AuditEvent(BaseModel):
    """Immutable audit event record.

    Append-only: once created, never modified or deleted.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    audit_id: str
    timestamp: datetime

    # Actor
    actor_id: str
    organization_id: str

    # Action
    action: AuditAction
    resource: AuditResource
    resource_id: str = ""

    # Change details
    before_state: str = ""
    after_state: str = ""
    changes: dict[str, str] = {}

    # Context
    correlation_id: str = ""
    ip_address: str = ""
    user_agent: str = ""
    detail: str = ""

    @field_validator("audit_id", "actor_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("audit_id, actor_id, organization_id cannot be empty")
        return v

    @field_validator("timestamp")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("timestamp must be timezone-aware")
        return v


def create_audit_event(
    *,
    audit_id: str,
    actor_id: str,
    organization_id: str,
    action: AuditAction,
    resource: AuditResource,
    resource_id: str = "",
    before_state: str = "",
    after_state: str = "",
    changes: dict[str, str] | None = None,
    correlation_id: str = "",
    ip_address: str = "",
    user_agent: str = "",
    detail: str = "",
) -> AuditEvent:
    """Factory function to create an AuditEvent with current timestamp."""
    return AuditEvent(
        audit_id=audit_id,
        timestamp=datetime.now(UTC),
        actor_id=actor_id,
        organization_id=organization_id,
        action=action,
        resource=resource,
        resource_id=resource_id,
        before_state=before_state,
        after_state=after_state,
        changes=changes or {},
        correlation_id=correlation_id,
        ip_address=ip_address,
        user_agent=user_agent,
        detail=detail,
    )
