"""Tests for RBAC API Router."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app

DEMO_HEADERS_ORG_A = {
    "X-Demo-Actor-Id": "doc-001",
    "X-Demo-Org-Id": "org-alpha",
    "X-Demo-Facility-Id": "fac-01",
    "X-Demo-Actor-Roles": "clinician",
}

DEMO_HEADERS_ORG_B = {
    "X-Demo-Actor-Id": "doc-002",
    "X-Demo-Org-Id": "org-beta",
    "X-Demo-Facility-Id": "fac-02",
    "X-Demo-Actor-Roles": "nurse",
}


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_list_permissions(client: AsyncClient):
    resp = await client.get("/api/v1/rbac/permissions", headers=DEMO_HEADERS_ORG_A)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) >= 10
    codenames = [p["codename"] for p in data]
    assert "risk_event:read" in codenames
    assert "clinical_task:update" in codenames
    assert "audit_log:read" in codenames


@pytest.mark.asyncio
async def test_create_and_get_role(client: AsyncClient):
    # Create role
    create_payload = {
        "name": "icu_physician",
        "display_name": "ICU 主治医师",
        "description": "负责 ICU 患者临床决策",
        "permission_ids": ["risk_event:read", "risk_event:update", "clinical_task:update"],
    }
    create_resp = await client.post("/api/v1/rbac/roles", json=create_payload, headers=DEMO_HEADERS_ORG_A)
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["name"] == "icu_physician"
    assert created["display_name"] == "ICU 主治医师"
    assert created["organization_id"] == "org-alpha"
    assert "risk_event:read" in created["permission_ids"]
    role_id = created["role_id"]

    # Get role
    get_resp = await client.get(f"/api/v1/rbac/roles/{role_id}", headers=DEMO_HEADERS_ORG_A)
    assert get_resp.status_code == 200
    assert get_resp.json()["role_id"] == role_id

    # List roles
    list_resp = await client.get("/api/v1/rbac/roles", headers=DEMO_HEADERS_ORG_A)
    assert list_resp.status_code == 200
    roles = list_resp.json()
    assert any(r["role_id"] == role_id for r in roles)


@pytest.mark.asyncio
async def test_update_and_delete_role(client: AsyncClient):
    # Create role
    create_payload = {
        "name": "temp_nurse",
        "display_name": "临时护士",
        "permission_ids": ["notification:read"],
    }
    create_resp = await client.post("/api/v1/rbac/roles", json=create_payload, headers=DEMO_HEADERS_ORG_A)
    assert create_resp.status_code == 201
    role_id = create_resp.json()["role_id"]

    # Update role
    update_payload = {
        "display_name": "资深临时护士",
        "description": "已通过进阶培训",
        "permission_ids": ["notification:read", "notification:update"],
    }
    update_resp = await client.put(f"/api/v1/rbac/roles/{role_id}", json=update_payload, headers=DEMO_HEADERS_ORG_A)
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["display_name"] == "资深临时护士"
    assert "notification:update" in updated["permission_ids"]

    # Delete role
    del_resp = await client.delete(f"/api/v1/rbac/roles/{role_id}", headers=DEMO_HEADERS_ORG_A)
    assert del_resp.status_code == 204

    # Verify deleted
    get_resp = await client.get(f"/api/v1/rbac/roles/{role_id}", headers=DEMO_HEADERS_ORG_A)
    assert get_resp.status_code == 404


@pytest.mark.asyncio
async def test_user_role_assignment_and_effective_permissions(client: AsyncClient):
    # Ensure seed permissions are created
    await client.get("/api/v1/rbac/permissions", headers=DEMO_HEADERS_ORG_A)

    # Create a role with permissions
    role_payload = {
        "name": "duty_doctor",
        "display_name": "值班医生",
        "permission_ids": ["risk_event:read", "clinical_task:read", "clinical_task:update"],
    }
    role_resp = await client.post("/api/v1/rbac/roles", json=role_payload, headers=DEMO_HEADERS_ORG_A)
    assert role_resp.status_code == 201
    role_id = role_resp.json()["role_id"]

    # Assign role to user user_99
    assign_resp = await client.post(
        "/api/v1/rbac/users/user_99/roles",
        json={"role_id": role_id},
        headers=DEMO_HEADERS_ORG_A,
    )
    assert assign_resp.status_code == 201

    # Get user roles
    user_roles_resp = await client.get("/api/v1/rbac/users/user_99/roles", headers=DEMO_HEADERS_ORG_A)
    assert user_roles_resp.status_code == 200
    roles = user_roles_resp.json()
    assert any(r["role_id"] == role_id for r in roles)

    # Get effective permissions
    perms_resp = await client.get("/api/v1/rbac/users/user_99/permissions", headers=DEMO_HEADERS_ORG_A)
    assert perms_resp.status_code == 200
    perms = perms_resp.json()
    codenames = [p["codename"] for p in perms]
    assert "risk_event:read" in codenames
    assert "clinical_task:update" in codenames

    # Revoke role
    revoke_resp = await client.delete(f"/api/v1/rbac/users/user_99/roles/{role_id}", headers=DEMO_HEADERS_ORG_A)
    assert revoke_resp.status_code == 204

    # Verify no roles
    user_roles_after = await client.get("/api/v1/rbac/users/user_99/roles", headers=DEMO_HEADERS_ORG_A)
    assert len(user_roles_after.json()) == 0


@pytest.mark.asyncio
async def test_data_scope_management(client: AsyncClient):
    # Create data scope
    scope_payload = {
        "level": "ward",
        "facility_ids": ["fac-01"],
        "department_ids": ["dept-icu"],
        "ward_ids": ["ward-3a"],
    }
    create_resp = await client.post(
        "/api/v1/rbac/users/user_nurse_1/data-scopes",
        json=scope_payload,
        headers=DEMO_HEADERS_ORG_A,
    )
    assert create_resp.status_code == 201
    scope = create_resp.json()
    assert scope["level"] == "ward"
    assert "ward-3a" in scope["ward_ids"]
    scope_id = scope["scope_id"]

    # List scopes
    list_resp = await client.get("/api/v1/rbac/users/user_nurse_1/data-scopes", headers=DEMO_HEADERS_ORG_A)
    assert list_resp.status_code == 200
    assert any(s["scope_id"] == scope_id for s in list_resp.json())

    # Delete scope
    del_resp = await client.delete(f"/api/v1/rbac/data-scopes/{scope_id}", headers=DEMO_HEADERS_ORG_A)
    assert del_resp.status_code == 204


@pytest.mark.asyncio
async def test_cross_org_role_isolation(client: AsyncClient):
    # Create role in org-alpha
    create_resp = await client.post(
        "/api/v1/rbac/roles",
        json={"name": "isolated_role", "display_name": "隔离角色"},
        headers=DEMO_HEADERS_ORG_A,
    )
    assert create_resp.status_code == 201
    role_id = create_resp.json()["role_id"]

    # Org-beta should not find it
    get_resp_b = await client.get(f"/api/v1/rbac/roles/{role_id}", headers=DEMO_HEADERS_ORG_B)
    assert get_resp_b.status_code == 404
