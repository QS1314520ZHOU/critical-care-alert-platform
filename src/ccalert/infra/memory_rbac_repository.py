"""In-memory RBAC repository implementations for testing and development."""

from __future__ import annotations

from ..domain.data_scope import DataScope
from ..domain.rbac import Permission, Role, UserRole


class MemoryRoleRepository:
    """In-memory role repository."""

    def __init__(self) -> None:
        self._store: dict[tuple[str, str], Role] = {}  # (org_id, role_id) -> Role

    async def save(self, role: Role) -> str:
        key = (role.organization_id, role.role_id)
        self._store[key] = role.model_copy(deep=True)
        return role.role_id

    async def find_by_id(self, organization_id: str, role_id: str) -> Role | None:
        role = self._store.get((organization_id, role_id))
        return role.model_copy(deep=True) if role else None

    async def find_by_name(self, organization_id: str, name: str) -> Role | None:
        for role in self._store.values():
            if role.organization_id == organization_id and role.name == name:
                return role.model_copy(deep=True)
        return None

    async def list_by_org(self, organization_id: str) -> list[Role]:
        roles = [r for r in self._store.values() if r.organization_id == organization_id]
        return [r.model_copy(deep=True) for r in roles]

    async def delete(self, organization_id: str, role_id: str) -> bool:
        role = self._store.get((organization_id, role_id))
        if role is None or role.is_system:
            return False
        del self._store[(organization_id, role_id)]
        return True


class MemoryUserRoleRepository:
    """In-memory user-role assignment repository."""

    def __init__(self) -> None:
        self._store: dict[str, UserRole] = {}  # assignment_id -> UserRole

    async def assign(self, assignment: UserRole) -> str:
        # Check for duplicate assignment
        for existing in self._store.values():
            if (
                existing.organization_id == assignment.organization_id
                and existing.user_id == assignment.user_id
                and existing.role_id == assignment.role_id
            ):
                return existing.assignment_id
        self._store[assignment.assignment_id] = assignment.model_copy(deep=True)
        return assignment.assignment_id

    async def revoke(self, organization_id: str, user_id: str, role_id: str) -> bool:
        to_delete = [
            aid
            for aid, a in self._store.items()
            if a.organization_id == organization_id and a.user_id == user_id and a.role_id == role_id
        ]
        if not to_delete:
            return False
        for aid in to_delete:
            del self._store[aid]
        return True

    async def list_by_user(self, organization_id: str, user_id: str) -> list[UserRole]:
        assignments = [a for a in self._store.values() if a.organization_id == organization_id and a.user_id == user_id]
        return [a.model_copy(deep=True) for a in assignments]

    async def list_by_role(self, organization_id: str, role_id: str) -> list[UserRole]:
        assignments = [a for a in self._store.values() if a.organization_id == organization_id and a.role_id == role_id]
        return [a.model_copy(deep=True) for a in assignments]


class MemoryPermissionRepository:
    """In-memory permission catalog repository."""

    def __init__(self) -> None:
        self._store: dict[str, Permission] = {}  # permission_id -> Permission

    async def save(self, permission: Permission) -> str:
        self._store[permission.permission_id] = permission.model_copy(deep=True)
        return permission.permission_id

    async def find_by_id(self, permission_id: str) -> Permission | None:
        perm = self._store.get(permission_id)
        return perm.model_copy(deep=True) if perm else None

    async def list_all(self) -> list[Permission]:
        return [p.model_copy(deep=True) for p in self._store.values()]

    async def find_by_resource(self, resource: str) -> list[Permission]:
        perms = [p for p in self._store.values() if p.resource.value == resource]
        return [p.model_copy(deep=True) for p in perms]


class MemoryDataScopeRepository:
    """In-memory data scope repository."""

    def __init__(self) -> None:
        self._store: dict[str, DataScope] = {}  # scope_id -> DataScope

    async def save(self, scope: DataScope) -> str:
        self._store[scope.scope_id] = scope.model_copy(deep=True)
        return scope.scope_id

    async def find_by_user(self, organization_id: str, user_id: str) -> list[DataScope]:
        scopes = [s for s in self._store.values() if s.organization_id == organization_id and s.user_id == user_id]
        return [s.model_copy(deep=True) for s in scopes]

    async def delete(self, scope_id: str) -> bool:
        if scope_id in self._store:
            del self._store[scope_id]
            return True
        return False
