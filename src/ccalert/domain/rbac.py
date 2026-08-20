"""RBAC domain models.

Defines Permission, Role, and UserRole for role-based access control.
These are immutable domain objects; mutations go through application services.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, field_validator

# ---------------------------------------------------------------------------
# Permission
# ---------------------------------------------------------------------------


class PermissionAction(StrEnum):
    """Granular permission actions."""

    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    APPROVE = "approve"
    EXPORT = "export"


class PermissionResource(StrEnum):
    """Resources that can be permissioned."""

    RISK_EVENT = "risk_event"
    CLINICAL_TASK = "clinical_task"
    NOTIFICATION = "notification"
    PATIENT_RECORD = "patient_record"
    ENCOUNTER_RECORD = "encounter_record"
    CLINICAL_DATA = "clinical_data"
    RULE_CONFIG = "rule_config"
    RULE_APPROVAL = "rule_approval"
    USER_MANAGEMENT = "user_management"
    ROLE_MANAGEMENT = "role_management"
    AUDIT_LOG = "audit_log"
    DATA_SOURCE = "data_source"
    DEVICE = "device"
    DATA_EXPORT = "data_export"
    MONITORING_DASHBOARD = "monitoring_dashboard"
    SYSTEM_OPS = "system_ops"


class Permission(BaseModel):
    """A single permission entry.

    Format: resource:action (e.g. "risk_event:create")
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    permission_id: str
    resource: PermissionResource
    action: PermissionAction
    description: str = ""

    @property
    def codename(self) -> str:
        return f"{self.resource.value}:{self.action.value}"

    @field_validator("permission_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("permission_id cannot be empty")
        return v


# ---------------------------------------------------------------------------
# Role
# ---------------------------------------------------------------------------


class Role(BaseModel):
    """A named role with an ordered set of permissions.

    Roles are scoped to an organization. System-level roles have
    is_system=True and cannot be modified or deleted.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    role_id: str
    organization_id: str
    name: str
    display_name: str
    description: str = ""
    permission_ids: tuple[str, ...] = ()
    is_system: bool = False
    created_at: datetime
    updated_at: datetime

    @field_validator("role_id", "organization_id", "name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("role_id, organization_id, name cannot be empty")
        return v

    @field_validator("created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return v


# ---------------------------------------------------------------------------
# UserRole (assignment)
# ---------------------------------------------------------------------------


class UserRole(BaseModel):
    """Assigns a role to a user within an organization.

    A user can have multiple roles. The effective permission set is
    the union of all assigned roles' permissions.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    assignment_id: str
    user_id: str
    organization_id: str
    role_id: str
    assigned_at: datetime
    assigned_by: str = ""

    @field_validator("assignment_id", "user_id", "organization_id", "role_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("IDs cannot be empty")
        return v

    @field_validator("assigned_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return v
