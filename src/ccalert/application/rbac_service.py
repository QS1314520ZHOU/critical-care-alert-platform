"""RBAC permission checking service.

Resolves a user's effective permissions from their role assignments.
Provides methods to check if a user has specific permissions.
"""

from __future__ import annotations

from ..domain.data_scope import DataScope, DataScopeLevel
from ..domain.rbac import Permission, PermissionAction, PermissionResource, Role
from ..domain.rbac_repository import (
    DataScopeRepository,
    PermissionRepository,
    RoleRepository,
    UserRoleRepository,
)


class PermissionDeniedError(Exception):
    """Raised when a user lacks the required permission."""

    def __init__(self, user_id: str, permission_codename: str, resource: str = "", action: str = "") -> None:
        self.user_id = user_id
        self.permission_codename = permission_codename
        self.resource = resource
        self.action = action
        super().__init__(f"Permission denied: user={user_id} requires {permission_codename}")


class RbacService:
    """RBAC permission resolution and checking.

    Resolves effective permissions by:
    1. Look up all UserRole assignments for the user
    2. Load each assigned Role
    3. Collect all permission_ids from all roles
    4. Return the union of permissions
    """

    def __init__(
        self,
        role_repo: RoleRepository,
        user_role_repo: UserRoleRepository,
        permission_repo: PermissionRepository,
        data_scope_repo: DataScopeRepository,
    ) -> None:
        self._role_repo = role_repo
        self._user_role_repo = user_role_repo
        self._permission_repo = permission_repo
        self._data_scope_repo = data_scope_repo

    async def get_user_roles(
        self,
        organization_id: str,
        user_id: str,
    ) -> list[Role]:
        """Get all roles assigned to a user within an organization."""
        assignments = await self._user_role_repo.list_by_user(organization_id, user_id)
        roles: list[Role] = []
        for assignment in assignments:
            role = await self._role_repo.find_by_id(organization_id, assignment.role_id)
            if role is not None:
                roles.append(role)
        return roles

    async def get_user_permissions(
        self,
        organization_id: str,
        user_id: str,
    ) -> list[Permission]:
        """Get the effective permission set for a user.

        Union of all permissions from all assigned roles.
        """
        roles = await self.get_user_roles(organization_id, user_id)

        # Collect unique permission_ids from all roles
        perm_ids: set[str] = set()
        for role in roles:
            perm_ids.update(role.permission_ids)

        # Load permissions
        permissions: list[Permission] = []
        for pid in perm_ids:
            perm = await self._permission_repo.find_by_id(pid)
            if perm is not None:
                permissions.append(perm)
        return permissions

    async def has_permission(
        self,
        organization_id: str,
        user_id: str,
        resource: PermissionResource,
        action: PermissionAction,
    ) -> bool:
        """Check if a user has a specific permission."""
        permissions = await self.get_user_permissions(organization_id, user_id)
        codename = f"{resource.value}:{action.value}"
        return any(p.codename == codename for p in permissions)

    async def require_permission(
        self,
        organization_id: str,
        user_id: str,
        resource: PermissionResource,
        action: PermissionAction,
    ) -> None:
        """Raise PermissionDeniedError if user lacks the permission."""
        has = await self.has_permission(organization_id, user_id, resource, action)
        if not has:
            raise PermissionDeniedError(
                user_id=user_id,
                permission_codename=f"{resource.value}:{action.value}",
                resource=resource.value,
                action=action.value,
            )

    async def get_user_data_scopes(
        self,
        organization_id: str,
        user_id: str,
    ) -> list[DataScope]:
        """Get all data scopes for a user."""
        return await self._data_scope_repo.find_by_user(organization_id, user_id)

    async def get_narrowest_scope(
        self,
        organization_id: str,
        user_id: str,
    ) -> DataScope | None:
        """Get the narrowest (most restrictive) data scope for a user.

        If no scopes exist, returns None (meaning no access).
        """
        scopes = await self.get_user_data_scopes(organization_id, user_id)
        if not scopes:
            return None

        # Order by restrictiveness (narrowest first)
        level_order = {
            DataScopeLevel.SELF: 0,
            DataScopeLevel.ASSIGNED_PATIENTS: 1,
            DataScopeLevel.WARD: 2,
            DataScopeLevel.DEPARTMENT: 3,
            DataScopeLevel.FACILITY: 4,
            DataScopeLevel.ALL_ORG: 5,
        }
        sorted_scopes = sorted(scopes, key=lambda s: level_order.get(s.level, 99))
        return sorted_scopes[0]
