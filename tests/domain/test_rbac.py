"""Tests for RBAC domain models, repository, and service.

Covers:
- Permission codename generation
- Role CRUD via memory repository
- UserRole assignment and revocation
- RbacService permission resolution
- DataScope filtering
- PermissionDeniedError
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ccalert.application.rbac_service import (
    PermissionDeniedError,
    RbacService,
)
from ccalert.domain.data_scope import DataScope, DataScopeLevel, build_tenant_filter
from ccalert.domain.rbac import (
    Permission,
    PermissionAction,
    PermissionResource,
    Role,
    UserRole,
)
from ccalert.infra.memory_rbac_repository import (
    MemoryDataScopeRepository,
    MemoryPermissionRepository,
    MemoryRoleRepository,
    MemoryUserRoleRepository,
)


def _now() -> datetime:
    return datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


# ---------------------------------------------------------------------------
# Permission domain
# ---------------------------------------------------------------------------


class TestPermission:
    def test_codename(self):
        p = Permission(
            permission_id="perm-1",
            resource=PermissionResource.RISK_EVENT,
            action=PermissionAction.CREATE,
        )
        assert p.codename == "risk_event:create"

    def test_frozen(self):
        p = Permission(
            permission_id="perm-1",
            resource=PermissionResource.RISK_EVENT,
            action=PermissionAction.READ,
        )
        with pytest.raises(ValidationError):
            p.permission_id = "changed"  # type: ignore[misc]

    def test_forbid_extra(self):
        with pytest.raises(ValidationError):
            Permission(
                permission_id="perm-1",
                resource=PermissionResource.RISK_EVENT,
                action=PermissionAction.READ,
                extra_field="bad",  # type: ignore[call-arg]
            )


# ---------------------------------------------------------------------------
# Role domain
# ---------------------------------------------------------------------------


class TestRole:
    def test_basic_creation(self):
        now = _now()
        role = Role(
            role_id="role-1",
            organization_id="org-1",
            name="nurse",
            display_name="护士",
            permission_ids=("perm-1", "perm-2"),
            created_at=now,
            updated_at=now,
        )
        assert role.role_id == "role-1"
        assert role.is_system is False
        assert len(role.permission_ids) == 2

    def test_system_role(self):
        now = _now()
        role = Role(
            role_id="role-sys",
            organization_id="org-1",
            name="admin",
            display_name="管理员",
            is_system=True,
            created_at=now,
            updated_at=now,
        )
        assert role.is_system is True


# ---------------------------------------------------------------------------
# MemoryRoleRepository
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_role_crud():
    repo = MemoryRoleRepository()
    now = _now()
    role = Role(
        role_id="role-1",
        organization_id="org-1",
        name="nurse",
        display_name="护士",
        created_at=now,
        updated_at=now,
    )

    await repo.save(role)
    found = await repo.find_by_id("org-1", "role-1")
    assert found is not None
    assert found.name == "nurse"

    # Find by name
    found_by_name = await repo.find_by_name("org-1", "nurse")
    assert found_by_name is not None

    # List by org
    roles = await repo.list_by_org("org-1")
    assert len(roles) == 1

    # Cross-org isolation
    other = await repo.find_by_id("org-2", "role-1")
    assert other is None

    # Delete non-system role
    deleted = await repo.delete("org-1", "role-1")
    assert deleted is True
    assert await repo.find_by_id("org-1", "role-1") is None


@pytest.mark.asyncio
async def test_system_role_cannot_be_deleted():
    repo = MemoryRoleRepository()
    now = _now()
    role = Role(
        role_id="role-sys",
        organization_id="org-1",
        name="admin",
        display_name="管理员",
        is_system=True,
        created_at=now,
        updated_at=now,
    )
    await repo.save(role)
    deleted = await repo.delete("org-1", "role-sys")
    assert deleted is False
    assert await repo.find_by_id("org-1", "role-sys") is not None


# ---------------------------------------------------------------------------
# MemoryUserRoleRepository
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_user_role_assign_revoke():
    repo = MemoryUserRoleRepository()
    assignment = UserRole(
        assignment_id="ua-1",
        user_id="user-1",
        organization_id="org-1",
        role_id="role-nurse",
        assigned_at=_now(),
    )

    await repo.assign(assignment)

    # List by user
    assignments = await repo.list_by_user("org-1", "user-1")
    assert len(assignments) == 1

    # Duplicate assign is idempotent
    dup_id = await repo.assign(assignment)
    assert dup_id == "ua-1"

    # Revoke
    revoked = await repo.revoke("org-1", "user-1", "role-nurse")
    assert revoked is True
    assert len(await repo.list_by_user("org-1", "user-1")) == 0

    # Revoke non-existent returns False
    revoked2 = await repo.revoke("org-1", "user-1", "role-nurse")
    assert revoked2 is False


# ---------------------------------------------------------------------------
# RbacService
# ---------------------------------------------------------------------------


@pytest.fixture
def rbac_service():
    role_repo = MemoryRoleRepository()
    user_role_repo = MemoryUserRoleRepository()
    perm_repo = MemoryPermissionRepository()
    data_scope_repo = MemoryDataScopeRepository()
    svc = RbacService(role_repo, user_role_repo, perm_repo, data_scope_repo)
    return svc, role_repo, user_role_repo, perm_repo, data_scope_repo


@pytest.mark.asyncio
async def test_rbac_service_resolves_permissions(rbac_service):
    service, role_repo, user_role_repo, perm_repo, _ = rbac_service
    now = _now()

    # Create permissions
    perm_read = Permission(
        permission_id="perm-read",
        resource=PermissionResource.RISK_EVENT,
        action=PermissionAction.READ,
    )
    perm_write = Permission(
        permission_id="perm-write",
        resource=PermissionResource.RISK_EVENT,
        action=PermissionAction.CREATE,
    )
    await perm_repo.save(perm_read)
    await perm_repo.save(perm_write)

    # Create role with read permission
    role = Role(
        role_id="role-nurse",
        organization_id="org-1",
        name="nurse",
        display_name="护士",
        permission_ids=("perm-read",),
        created_at=now,
        updated_at=now,
    )
    await role_repo.save(role)

    # Assign role to user
    assignment = UserRole(
        assignment_id="ua-1",
        user_id="user-1",
        organization_id="org-1",
        role_id="role-nurse",
        assigned_at=now,
    )
    await user_role_repo.assign(assignment)

    # Check permissions
    assert await service.has_permission("org-1", "user-1", PermissionResource.RISK_EVENT, PermissionAction.READ)
    assert not await service.has_permission("org-1", "user-1", PermissionResource.RISK_EVENT, PermissionAction.CREATE)

    # require_permission raises
    with pytest.raises(PermissionDeniedError):
        await service.require_permission("org-1", "user-1", PermissionResource.RISK_EVENT, PermissionAction.CREATE)

    # require_permission passes
    await service.require_permission("org-1", "user-1", PermissionResource.RISK_EVENT, PermissionAction.READ)


@pytest.mark.asyncio
async def test_rbac_service_union_of_roles(rbac_service):
    service, role_repo, user_role_repo, perm_repo, _ = rbac_service
    now = _now()

    # Create two permissions
    perm_read = Permission(
        permission_id="perm-read",
        resource=PermissionResource.RISK_EVENT,
        action=PermissionAction.READ,
    )
    perm_export = Permission(
        permission_id="perm-export",
        resource=PermissionResource.DATA_EXPORT,
        action=PermissionAction.EXPORT,
    )
    await perm_repo.save(perm_read)
    await perm_repo.save(perm_export)

    # Two roles with different permissions
    role1 = Role(
        role_id="role-a",
        organization_id="org-1",
        name="a",
        display_name="A",
        permission_ids=("perm-read",),
        created_at=now,
        updated_at=now,
    )
    role2 = Role(
        role_id="role-b",
        organization_id="org-1",
        name="b",
        display_name="B",
        permission_ids=("perm-export",),
        created_at=now,
        updated_at=now,
    )
    await role_repo.save(role1)
    await role_repo.save(role2)

    # Assign both roles
    await user_role_repo.assign(
        UserRole(
            assignment_id="ua-1",
            user_id="user-1",
            organization_id="org-1",
            role_id="role-a",
            assigned_at=now,
        )
    )
    await user_role_repo.assign(
        UserRole(
            assignment_id="ua-2",
            user_id="user-1",
            organization_id="org-1",
            role_id="role-b",
            assigned_at=now,
        )
    )

    # User has both permissions (union)
    perms = await service.get_user_permissions("org-1", "user-1")
    codenames = {p.codename for p in perms}
    assert "risk_event:read" in codenames
    assert "data_export:export" in codenames


@pytest.mark.asyncio
async def test_rbac_service_cross_org_isolation(rbac_service):
    service, role_repo, user_role_repo, perm_repo, _ = rbac_service
    now = _now()

    perm = Permission(
        permission_id="perm-read",
        resource=PermissionResource.RISK_EVENT,
        action=PermissionAction.READ,
    )
    await perm_repo.save(perm)

    role = Role(
        role_id="role-1",
        organization_id="org-1",
        name="nurse",
        display_name="护士",
        permission_ids=("perm-read",),
        created_at=now,
        updated_at=now,
    )
    await role_repo.save(role)

    await user_role_repo.assign(
        UserRole(
            assignment_id="ua-1",
            user_id="user-1",
            organization_id="org-1",
            role_id="role-1",
            assigned_at=now,
        )
    )

    # Same user, different org — no permissions
    assert not await service.has_permission("org-2", "user-1", PermissionResource.RISK_EVENT, PermissionAction.READ)


# ---------------------------------------------------------------------------
# DataScope
# ---------------------------------------------------------------------------


class TestDataScope:
    def test_basic_creation(self):
        scope = DataScope(
            scope_id="s1",
            user_id="user-1",
            organization_id="org-1",
            level=DataScopeLevel.ALL_ORG,
        )
        assert scope.level == DataScopeLevel.ALL_ORG

    def test_frozen(self):
        scope = DataScope(
            scope_id="s1",
            user_id="user-1",
            organization_id="org-1",
            level=DataScopeLevel.ALL_ORG,
        )
        with pytest.raises(ValidationError):
            scope.level = DataScopeLevel.SELF  # type: ignore[misc]


class TestBuildTenantFilter:
    def test_all_org(self):
        scope = DataScope(
            scope_id="s1",
            user_id="u1",
            organization_id="org-1",
            level=DataScopeLevel.ALL_ORG,
        )
        f = build_tenant_filter(scope)
        assert f == {"organization_id": "org-1"}

    def test_facility(self):
        scope = DataScope(
            scope_id="s1",
            user_id="u1",
            organization_id="org-1",
            level=DataScopeLevel.FACILITY,
            facility_ids=("fac-1", "fac-2"),
        )
        f = build_tenant_filter(scope)
        assert f["organization_id"] == "org-1"
        assert f["facility_ids"] == ["fac-1", "fac-2"]

    def test_self_with_patient(self):
        scope = DataScope(
            scope_id="s1",
            user_id="u1",
            organization_id="org-1",
            level=DataScopeLevel.SELF,
        )
        f = build_tenant_filter(scope, patient_id="pat-1")
        assert f["patient_ids"] == ["pat-1"]
