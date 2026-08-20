"""RBAC repository protocols.

Defines the persistence contracts for roles, permissions, and data scope.
PostgreSQL and memory implementations must both satisfy these protocols.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..domain.data_scope import DataScope
from ..domain.rbac import Permission, Role, UserRole


@runtime_checkable
class RoleRepository(Protocol):
    """Role persistence."""

    async def save(self, role: Role) -> str:
        """Save a role. Returns role_id."""
        ...

    async def find_by_id(self, organization_id: str, role_id: str) -> Role | None:
        """Find a role by ID within an organization."""
        ...

    async def find_by_name(self, organization_id: str, name: str) -> Role | None:
        """Find a role by name within an organization."""
        ...

    async def list_by_org(self, organization_id: str) -> list[Role]:
        """List all roles for an organization."""
        ...

    async def delete(self, organization_id: str, role_id: str) -> bool:
        """Delete a role. System roles cannot be deleted. Returns True if deleted."""
        ...


@runtime_checkable
class UserRoleRepository(Protocol):
    """User-role assignment persistence."""

    async def assign(self, assignment: UserRole) -> str:
        """Assign a role to a user. Returns assignment_id."""
        ...

    async def revoke(self, organization_id: str, user_id: str, role_id: str) -> bool:
        """Revoke a role assignment. Returns True if revoked."""
        ...

    async def list_by_user(self, organization_id: str, user_id: str) -> list[UserRole]:
        """List all role assignments for a user within an organization."""
        ...

    async def list_by_role(self, organization_id: str, role_id: str) -> list[UserRole]:
        """List all users with a given role within an organization."""
        ...


@runtime_checkable
class PermissionRepository(Protocol):
    """Permission catalog persistence."""

    async def save(self, permission: Permission) -> str:
        """Save a permission. Returns permission_id."""
        ...

    async def find_by_id(self, permission_id: str) -> Permission | None:
        """Find a permission by ID."""
        ...

    async def list_all(self) -> list[Permission]:
        """List all registered permissions."""
        ...

    async def find_by_resource(self, resource: str) -> list[Permission]:
        """Find all permissions for a resource."""
        ...


@runtime_checkable
class DataScopeRepository(Protocol):
    """Data scope persistence."""

    async def save(self, scope: DataScope) -> str:
        """Save a data scope. Returns scope_id."""
        ...

    async def find_by_user(self, organization_id: str, user_id: str) -> list[DataScope]:
        """Find all data scopes for a user within an organization."""
        ...

    async def delete(self, scope_id: str) -> bool:
        """Delete a data scope. Returns True if deleted."""
        ...
