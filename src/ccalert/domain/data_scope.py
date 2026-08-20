"""Data scope for row-level security.

DataScope defines the data visibility boundaries for a user.
It restricts which records a user can see based on organizational hierarchy.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, field_validator


class DataScopeLevel(StrEnum):
    """Data scope levels from broadest to narrowest."""

    ALL_ORG = "all_org"
    FACILITY = "facility"
    DEPARTMENT = "department"
    WARD = "ward"
    SELF = "self"
    ASSIGNED_PATIENTS = "assigned_patients"


class DataScope(BaseModel):
    """Defines a user's data visibility scope.

    Multiple scopes can be combined (union semantics).
    The narrowest applicable scope wins for each query.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    scope_id: str
    user_id: str
    organization_id: str
    level: DataScopeLevel
    facility_ids: tuple[str, ...] = ()
    department_ids: tuple[str, ...] = ()
    ward_ids: tuple[str, ...] = ()

    @field_validator("scope_id", "user_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("scope_id, user_id, organization_id cannot be empty")
        return v


def build_tenant_filter(
    scope: DataScope,
    *,
    facility_id: str | None = None,
    department_id: str | None = None,
    ward_id: str | None = None,
    patient_id: str | None = None,
) -> dict[str, str | list[str]]:
    """Build a filter dict from a DataScope for repository queries.

    Returns a dict with keys like "organization_id", "facility_ids", etc.
    that repositories should apply to all queries.
    """
    filters: dict[str, str | list[str]] = {"organization_id": scope.organization_id}

    if scope.level == DataScopeLevel.ALL_ORG:
        return filters

    if scope.level == DataScopeLevel.FACILITY:
        if scope.facility_ids:
            filters["facility_ids"] = list(scope.facility_ids)
        return filters

    if scope.level == DataScopeLevel.DEPARTMENT:
        if scope.facility_ids:
            filters["facility_ids"] = list(scope.facility_ids)
        if scope.department_ids:
            filters["department_ids"] = list(scope.department_ids)
        return filters

    if scope.level == DataScopeLevel.WARD:
        if scope.facility_ids:
            filters["facility_ids"] = list(scope.facility_ids)
        if scope.department_ids:
            filters["department_ids"] = list(scope.department_ids)
        if scope.ward_ids:
            filters["ward_ids"] = list(scope.ward_ids)
        return filters

    if scope.level in (DataScopeLevel.SELF, DataScopeLevel.ASSIGNED_PATIENTS):
        if patient_id:
            filters["patient_ids"] = [patient_id]
        return filters

    return filters
