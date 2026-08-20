"""Tenant context for multi-tenant isolation.

TenantContext encapsulates the organization and facility scope
for the current request. It is derived from the authenticated
identity and must NOT be modifiable by the client.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class TenantContext(BaseModel):
    """Tenant context for the current request.

    Provides organization and facility scope for data isolation.
    All repository queries should apply this scope.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str

    @field_validator("organization_id", "facility_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Tenant scope fields cannot be empty")
        return v

    def with_facility(self, facility_id: str) -> TenantContext:
        """Create a new context with a different facility scope."""
        return TenantContext(
            organization_id=self.organization_id,
            facility_id=facility_id,
        )
