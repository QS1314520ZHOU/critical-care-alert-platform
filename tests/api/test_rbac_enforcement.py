"""Tests for RBAC permission enforcement in API routes."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app
from ccalert.domain.data_scope import DataScope, DataScopeLevel
from ccalert.domain.rbac import Permission, PermissionAction, PermissionResource, Role, UserRole


@pytest.fixture
def app() -> object:
    return create_app()


@pytest.fixture
async def client(app: object) -> AsyncClient:
    transport = ASGITransport(app=app)  # type: ignore[arg-type]
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


@pytest.fixture
async def seeded_rbac(app: object) -> None:
    """Seed RBAC data for tests."""
    state = app.state.app_state  # type: ignore[attr-type]

    # Create permissions
    await state.permission_repo.save(
        Permission(
            permission_id="perm_risk_read",
            resource=PermissionResource.RISK_EVENT,
            action=PermissionAction.READ,
        )
    )
    await state.permission_repo.save(
        Permission(
            permission_id="perm_risk_create",
            resource=PermissionResource.RISK_EVENT,
            action=PermissionAction.CREATE,
        )
    )
    await state.permission_repo.save(
        Permission(
            permission_id="perm_task_read",
            resource=PermissionResource.CLINICAL_TASK,
            action=PermissionAction.READ,
        )
    )

    # Create roles
    now = datetime.now(UTC)
    await state.role_repo.save(
        Role(
            role_id="role_clinician",
            organization_id="org-demo",
            name="clinician",
            display_name="Clinician",
            permission_ids=("perm_risk_read", "perm_risk_create", "perm_task_read"),
            is_system=True,
            created_at=now,
            updated_at=now,
        )
    )
    await state.role_repo.save(
        Role(
            role_id="role_viewer",
            organization_id="org-demo",
            name="viewer",
            display_name="Viewer",
            permission_ids=("perm_risk_read",),
            is_system=True,
            created_at=now,
            updated_at=now,
        )
    )

    # Assign roles
    await state.user_role_repo.assign(
        UserRole(
            assignment_id="assign-001",
            user_id="demo-clinician-001",
            organization_id="org-demo",
            role_id="role_clinician",
            assigned_at=now,
        )
    )
    await state.user_role_repo.assign(
        UserRole(
            assignment_id="assign-002",
            user_id="demo-viewer-001",
            organization_id="org-demo",
            role_id="role_viewer",
            assigned_at=now,
        )
    )

    # Create data scopes
    await state.data_scope_repo.save(
        DataScope(
            scope_id="scope-001",
            user_id="demo-clinician-001",
            organization_id="org-demo",
            level=DataScopeLevel.ALL_ORG,
        )
    )
    await state.data_scope_repo.save(
        DataScope(
            scope_id="scope-002",
            user_id="demo-viewer-001",
            organization_id="org-demo",
            level=DataScopeLevel.DEPARTMENT,
            facility_ids=("fac-demo",),
            department_ids=("dept-icu",),
        )
    )


class TestRBACService:
    """Test RbacService permission resolution."""

    async def test_get_user_permissions(
        self,
        app: object,
        seeded_rbac: None,  # noqa: ARG002
    ) -> None:

        state = app.state.app_state  # type: ignore[attr-type]
        svc = state.rbac_service
        assert svc is not None

        perms = await svc.get_user_permissions("org-demo", "demo-clinician-001")
        codenames = {p.codename for p in perms}
        assert "risk_event:create" in codenames
        assert "risk_event:read" in codenames
        assert "clinical_task:read" in codenames

    async def test_has_permission_true(
        self,
        app: object,
        seeded_rbac: None,  # noqa: ARG002
    ) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        svc = state.rbac_service
        assert svc is not None

        has = await svc.has_permission(
            "org-demo",
            "demo-clinician-001",
            PermissionResource.RISK_EVENT,
            PermissionAction.CREATE,
        )
        assert has is True

    async def test_has_permission_false(
        self,
        app: object,
        seeded_rbac: None,  # noqa: ARG002
    ) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        svc = state.rbac_service
        assert svc is not None

        has = await svc.has_permission(
            "org-demo",
            "demo-viewer-001",
            PermissionResource.RISK_EVENT,
            PermissionAction.CREATE,
        )
        assert has is False

    async def test_viewer_has_read_permission(
        self,
        app: object,
        seeded_rbac: None,  # noqa: ARG002
    ) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        svc = state.rbac_service
        assert svc is not None

        has = await svc.has_permission(
            "org-demo",
            "demo-viewer-001",
            PermissionResource.RISK_EVENT,
            PermissionAction.READ,
        )
        assert has is True

    async def test_viewer_lacks_create_permission(
        self,
        app: object,
        seeded_rbac: None,  # noqa: ARG002
    ) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        svc = state.rbac_service
        assert svc is not None

        has = await svc.has_permission(
            "org-demo",
            "demo-viewer-001",
            PermissionResource.RISK_EVENT,
            PermissionAction.CREATE,
        )
        assert has is False

    async def test_cross_org_no_permissions(
        self,
        app: object,
        seeded_rbac: None,  # noqa: ARG002
    ) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        svc = state.rbac_service
        assert svc is not None

        perms = await svc.get_user_permissions("org-other", "demo-clinician-001")
        assert len(perms) == 0

    async def test_data_scope_retrieval(
        self,
        app: object,
        seeded_rbac: None,  # noqa: ARG002
    ) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        svc = state.rbac_service
        assert svc is not None

        scopes = await svc.get_user_data_scopes("org-demo", "demo-clinician-001")
        assert len(scopes) == 1
        assert scopes[0].level == DataScopeLevel.ALL_ORG

    async def test_narrowest_scope(
        self,
        app: object,
        seeded_rbac: None,  # noqa: ARG002
    ) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        svc = state.rbac_service
        assert svc is not None

        scope = await svc.get_narrowest_scope("org-demo", "demo-viewer-001")
        assert scope is not None
        assert scope.level == DataScopeLevel.DEPARTMENT


class TestMemoryRBACRepository:
    """Test memory RBAC repository contract."""

    async def test_role_save_and_find(self, app: object) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        now = datetime.now(UTC)
        role = Role(
            role_id="test-role",
            organization_id="org-demo",
            name="test_role",
            display_name="Test Role",
            permission_ids=("perm1",),
            created_at=now,
            updated_at=now,
        )
        await state.role_repo.save(role)
        found = await state.role_repo.find_by_id("org-demo", "test-role")
        assert found is not None
        assert found.name == "test_role"

    async def test_user_role_assign_and_revoke(self, app: object) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        now = datetime.now(UTC)
        assignment = UserRole(
            assignment_id="test-assign",
            user_id="user-001",
            organization_id="org-demo",
            role_id="role-001",
            assigned_at=now,
        )
        await state.user_role_repo.assign(assignment)
        user_roles = await state.user_role_repo.list_by_user("org-demo", "user-001")
        assert len(user_roles) == 1

        revoked = await state.user_role_repo.revoke("org-demo", "user-001", "role-001")
        assert revoked is True
        user_roles = await state.user_role_repo.list_by_user("org-demo", "user-001")
        assert len(user_roles) == 0

    async def test_permission_save_and_find(self, app: object) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        perm = Permission(
            permission_id="test-perm",
            resource=PermissionResource.RISK_EVENT,
            action=PermissionAction.READ,
        )
        await state.permission_repo.save(perm)
        found = await state.permission_repo.find_by_id("test-perm")
        assert found is not None
        assert found.codename == "risk_event:read"

    async def test_data_scope_save_and_find(self, app: object) -> None:
        state = app.state.app_state  # type: ignore[attr-type]
        scope = DataScope(
            scope_id="test-scope",
            user_id="user-001",
            organization_id="org-demo",
            level=DataScopeLevel.WARD,
            facility_ids=("fac-1",),
            department_ids=("dept-1",),
            ward_ids=("ward-1",),
        )
        await state.data_scope_repo.save(scope)
        scopes = await state.data_scope_repo.find_by_user("org-demo", "user-001")
        assert len(scopes) == 1
        assert scopes[0].level == DataScopeLevel.WARD
