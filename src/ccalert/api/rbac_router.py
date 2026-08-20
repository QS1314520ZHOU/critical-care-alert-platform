"""RBAC API Router.

Provides endpoints for managing roles, permissions, user role assignments,
and data scopes.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from ..domain.data_scope import DataScope, DataScopeLevel
from ..domain.rbac import (
    Permission,
    PermissionAction,
    PermissionResource,
    Role,
    UserRole,
)
from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1/rbac", tags=["rbac"])

# Standard seed permissions catalog
DEFAULT_PERMISSIONS: tuple[tuple[PermissionResource, PermissionAction, str], ...] = (
    (PermissionResource.RISK_EVENT, PermissionAction.READ, "查看风险事件"),
    (PermissionResource.RISK_EVENT, PermissionAction.UPDATE, "签收、评估与处置风险事件"),
    (PermissionResource.RISK_EVENT, PermissionAction.CREATE, "生成或手动触发风险事件"),
    (PermissionResource.CLINICAL_TASK, PermissionAction.READ, "查看临床任务"),
    (PermissionResource.CLINICAL_TASK, PermissionAction.UPDATE, "认领、转派与完成临床任务"),
    (PermissionResource.NOTIFICATION, PermissionAction.READ, "查看站内通知"),
    (PermissionResource.NOTIFICATION, PermissionAction.UPDATE, "确认与标记已读通知"),
    (PermissionResource.PATIENT_RECORD, PermissionAction.READ, "查看患者与就诊信息"),
    (PermissionResource.PATIENT_RECORD, PermissionAction.CREATE, "录入患者与就诊信息"),
    (PermissionResource.CLINICAL_DATA, PermissionAction.READ, "查看临床检验与体征数据"),
    (PermissionResource.CLINICAL_DATA, PermissionAction.CREATE, "录入或导入临床数据"),
    (PermissionResource.RULE_CONFIG, PermissionAction.READ, "查看评分规则配置"),
    (PermissionResource.RULE_CONFIG, PermissionAction.UPDATE, "编辑评分规则配置"),
    (PermissionResource.RULE_APPROVAL, PermissionAction.APPROVE, "审批与发布评分规则"),
    (PermissionResource.USER_MANAGEMENT, PermissionAction.READ, "查看用户与权限"),
    (PermissionResource.USER_MANAGEMENT, PermissionAction.UPDATE, "管理用户与角色分配"),
    (PermissionResource.ROLE_MANAGEMENT, PermissionAction.READ, "查看角色定义"),
    (PermissionResource.ROLE_MANAGEMENT, PermissionAction.UPDATE, "创建与修改角色"),
    (PermissionResource.AUDIT_LOG, PermissionAction.READ, "查看与检索审计日志"),
    (PermissionResource.DATA_SOURCE, PermissionAction.READ, "查看数据源与接口状态"),
    (PermissionResource.DEVICE, PermissionAction.READ, "查看设备资产与绑定"),
    (PermissionResource.DATA_EXPORT, PermissionAction.EXPORT, "导出科研与质控数据"),
    (PermissionResource.MONITORING_DASHBOARD, PermissionAction.READ, "查看全院及病区监控大屏"),
    (PermissionResource.SYSTEM_OPS, PermissionAction.READ, "查看系统运维与健康状态"),
)


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------


class PermissionDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    permission_id: str
    resource: str
    action: str
    codename: str
    description: str = ""


class RoleDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role_id: str
    organization_id: str
    name: str
    display_name: str
    description: str = ""
    permission_ids: list[str] = Field(default_factory=list)
    is_system: bool = False
    created_at: datetime
    updated_at: datetime


class CreateRoleRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=64, description="角色唯一标识，如 clinician")
    display_name: str = Field(..., min_length=1, max_length=128, description="角色显示名称，如 临床医师")
    description: str = Field(default="", max_length=256)
    permission_ids: list[str] = Field(default_factory=list)


class UpdateRoleRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=256)
    permission_ids: list[str] | None = None


class UserRoleDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    assignment_id: str
    user_id: str
    organization_id: str
    role_id: str
    assigned_at: datetime
    assigned_by: str = ""


class AssignRoleRequest(BaseModel):
    role_id: str = Field(..., min_length=1)


class DataScopeDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    scope_id: str
    user_id: str
    organization_id: str
    level: str
    facility_ids: list[str] = Field(default_factory=list)
    department_ids: list[str] = Field(default_factory=list)
    ward_ids: list[str] = Field(default_factory=list)


class CreateDataScopeRequest(BaseModel):
    level: DataScopeLevel
    facility_ids: list[str] = Field(default_factory=list)
    department_ids: list[str] = Field(default_factory=list)
    ward_ids: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


async def _ensure_seed_permissions(state: Any) -> None:
    """Ensure standard permissions exist in the catalog."""
    if not state.permission_repo:
        return
    existing = await state.permission_repo.list_all()
    if not existing:
        for res, act, desc in DEFAULT_PERMISSIONS:
            pid = f"{res.value}:{act.value}"
            perm = Permission(
                permission_id=pid,
                resource=res,
                action=act,
                description=desc,
            )
            await state.permission_repo.save(perm)


@router.get("/permissions", response_model=list[PermissionDTO])
async def list_permissions(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> list[PermissionDTO]:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """List all available system permissions."""
    state = request.app.state.app_state
    if not state.permission_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="RBAC repo not initialized")

    await _ensure_seed_permissions(state)
    perms = await state.permission_repo.list_all()
    return [
        PermissionDTO(
            permission_id=p.permission_id,
            resource=p.resource.value,
            action=p.action.value,
            codename=p.codename,
            description=p.description,
        )
        for p in perms
    ]


@router.get("/roles", response_model=list[RoleDTO])
async def list_roles(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> list[RoleDTO]:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """List all roles for the current organization."""
    state = request.app.state.app_state
    if not state.role_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Role repo not initialized")

    roles = await state.role_repo.list_by_org(actor.organization_id)
    return [
        RoleDTO(
            role_id=r.role_id,
            organization_id=r.organization_id,
            name=r.name,
            display_name=r.display_name,
            description=r.description,
            permission_ids=list(r.permission_ids),
            is_system=r.is_system,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in roles
    ]


@router.post("/roles", response_model=RoleDTO, status_code=status.HTTP_201_CREATED)
async def create_role(
    body: CreateRoleRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RoleDTO:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Create a new role in the current organization."""
    state = request.app.state.app_state
    if not state.role_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Role repo not initialized")

    existing = await state.role_repo.find_by_name(actor.organization_id, body.name)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Role with name '{body.name}' already exists in this organization",
        )

    now = datetime.now(UTC)
    role_id = f"role_{uuid.uuid4().hex[:12]}"
    role = Role(
        role_id=role_id,
        organization_id=actor.organization_id,
        name=body.name,
        display_name=body.display_name,
        description=body.description,
        permission_ids=tuple(body.permission_ids),
        is_system=False,
        created_at=now,
        updated_at=now,
    )
    await state.role_repo.save(role)
    return RoleDTO(
        role_id=role.role_id,
        organization_id=role.organization_id,
        name=role.name,
        display_name=role.display_name,
        description=role.description,
        permission_ids=list(role.permission_ids),
        is_system=role.is_system,
        created_at=role.created_at,
        updated_at=role.updated_at,
    )


@router.get("/roles/{role_id}", response_model=RoleDTO)
async def get_role(
    role_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RoleDTO:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Get a specific role by ID."""
    state = request.app.state.app_state
    if not state.role_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Role repo not initialized")

    role = await state.role_repo.find_by_id(actor.organization_id, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    return RoleDTO(
        role_id=role.role_id,
        organization_id=role.organization_id,
        name=role.name,
        display_name=role.display_name,
        description=role.description,
        permission_ids=list(role.permission_ids),
        is_system=role.is_system,
        created_at=role.created_at,
        updated_at=role.updated_at,
    )


@router.put("/roles/{role_id}", response_model=RoleDTO)
async def update_role(
    role_id: str,
    body: UpdateRoleRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RoleDTO:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Update a role's display name, description, or permissions."""
    state = request.app.state.app_state
    if not state.role_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Role repo not initialized")

    role = await state.role_repo.find_by_id(actor.organization_id, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    if role.is_system:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="System roles cannot be modified")

    updated = Role(
        role_id=role.role_id,
        organization_id=role.organization_id,
        name=role.name,
        display_name=body.display_name if body.display_name is not None else role.display_name,
        description=body.description if body.description is not None else role.description,
        permission_ids=tuple(body.permission_ids) if body.permission_ids is not None else role.permission_ids,
        is_system=role.is_system,
        created_at=role.created_at,
        updated_at=datetime.now(UTC),
    )
    await state.role_repo.save(updated)
    return RoleDTO(
        role_id=updated.role_id,
        organization_id=updated.organization_id,
        name=updated.name,
        display_name=updated.display_name,
        description=updated.description,
        permission_ids=list(updated.permission_ids),
        is_system=updated.is_system,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    role_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> None:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Delete a custom role."""
    state = request.app.state.app_state
    if not state.role_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Role repo not initialized")

    role = await state.role_repo.find_by_id(actor.organization_id, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found")

    if role.is_system:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="System roles cannot be deleted")

    await state.role_repo.delete(actor.organization_id, role_id)


# ---------------------------------------------------------------------------
# User Role Assignments
# ---------------------------------------------------------------------------


@router.get("/users/{user_id}/roles", response_model=list[RoleDTO])
async def get_user_roles(
    user_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> list[RoleDTO]:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Get all roles assigned to a user."""
    state = request.app.state.app_state
    if not state.rbac_service:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="RBAC service not initialized")

    roles = await state.rbac_service.get_user_roles(actor.organization_id, user_id)
    return [
        RoleDTO(
            role_id=r.role_id,
            organization_id=r.organization_id,
            name=r.name,
            display_name=r.display_name,
            description=r.description,
            permission_ids=list(r.permission_ids),
            is_system=r.is_system,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in roles
    ]


@router.post("/users/{user_id}/roles", response_model=UserRoleDTO, status_code=status.HTTP_201_CREATED)
async def assign_user_role(
    user_id: str,
    body: AssignRoleRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> UserRoleDTO:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Assign a role to a user."""
    state = request.app.state.app_state
    if not state.user_role_repo or not state.role_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="RBAC repo not initialized")

    role = await state.role_repo.find_by_id(actor.organization_id, body.role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found in current organization")

    # Check if already assigned
    existing_assignments = await state.user_role_repo.list_by_user(actor.organization_id, user_id)
    for a in existing_assignments:
        if a.role_id == body.role_id:
            return UserRoleDTO(
                assignment_id=a.assignment_id,
                user_id=a.user_id,
                organization_id=a.organization_id,
                role_id=a.role_id,
                assigned_at=a.assigned_at,
                assigned_by=a.assigned_by,
            )

    assignment_id = f"asgn_{uuid.uuid4().hex[:12]}"
    assignment = UserRole(
        assignment_id=assignment_id,
        user_id=user_id,
        organization_id=actor.organization_id,
        role_id=body.role_id,
        assigned_at=datetime.now(UTC),
        assigned_by=actor.actor_id,
    )
    await state.user_role_repo.assign(assignment)
    return UserRoleDTO(
        assignment_id=assignment.assignment_id,
        user_id=assignment.user_id,
        organization_id=assignment.organization_id,
        role_id=assignment.role_id,
        assigned_at=assignment.assigned_at,
        assigned_by=assignment.assigned_by,
    )


@router.delete("/users/{user_id}/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_user_role(
    user_id: str,
    role_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> None:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Revoke a role assignment from a user."""
    state = request.app.state.app_state
    if not state.user_role_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="RBAC repo not initialized")

    revoked = await state.user_role_repo.revoke(actor.organization_id, user_id, role_id)
    if not revoked:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role assignment not found")


@router.get("/users/{user_id}/permissions", response_model=list[PermissionDTO])
async def get_user_effective_permissions(
    user_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> list[PermissionDTO]:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Get the union of all effective permissions for a user."""
    state = request.app.state.app_state
    if not state.rbac_service:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="RBAC service not initialized")

    await _ensure_seed_permissions(state)
    perms = await state.rbac_service.get_user_permissions(actor.organization_id, user_id)
    return [
        PermissionDTO(
            permission_id=p.permission_id,
            resource=p.resource.value,
            action=p.action.value,
            codename=p.codename,
            description=p.description,
        )
        for p in perms
    ]


# ---------------------------------------------------------------------------
# Data Scopes
# ---------------------------------------------------------------------------


@router.get("/users/{user_id}/data-scopes", response_model=list[DataScopeDTO])
async def get_user_data_scopes(
    user_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> list[DataScopeDTO]:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Get data visibility scopes for a user."""
    state = request.app.state.app_state
    if not state.data_scope_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="DataScope repo not initialized")

    scopes = await state.data_scope_repo.find_by_user(actor.organization_id, user_id)
    return [
        DataScopeDTO(
            scope_id=s.scope_id,
            user_id=s.user_id,
            organization_id=s.organization_id,
            level=s.level.value,
            facility_ids=list(s.facility_ids),
            department_ids=list(s.department_ids),
            ward_ids=list(s.ward_ids),
        )
        for s in scopes
    ]


@router.post("/users/{user_id}/data-scopes", response_model=DataScopeDTO, status_code=status.HTTP_201_CREATED)
async def create_user_data_scope(
    user_id: str,
    body: CreateDataScopeRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DataScopeDTO:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Create a data scope for a user."""
    state = request.app.state.app_state
    if not state.data_scope_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="DataScope repo not initialized")

    scope_id = f"scope_{uuid.uuid4().hex[:12]}"
    scope = DataScope(
        scope_id=scope_id,
        user_id=user_id,
        organization_id=actor.organization_id,
        level=body.level,
        facility_ids=tuple(body.facility_ids),
        department_ids=tuple(body.department_ids),
        ward_ids=tuple(body.ward_ids),
    )
    await state.data_scope_repo.save(scope)
    return DataScopeDTO(
        scope_id=scope.scope_id,
        user_id=scope.user_id,
        organization_id=scope.organization_id,
        level=scope.level.value,
        facility_ids=list(scope.facility_ids),
        department_ids=list(scope.department_ids),
        ward_ids=list(scope.ward_ids),
    )


@router.delete("/data-scopes/{scope_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_data_scope(
    scope_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> None:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """Delete a data scope by ID."""
    state = request.app.state.app_state
    if not state.data_scope_repo:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="DataScope repo not initialized")

    deleted = await state.data_scope_repo.delete(scope_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Data scope not found")

