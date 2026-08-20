"""数据源管理 API Router。

端点：
- POST /api/v1/data-sources — 创建数据源
- GET /api/v1/data-sources — 列表
- GET /api/v1/data-sources/{source_id} — 详情
- PUT /api/v1/data-sources/{source_id} — 更新
- DELETE /api/v1/data-sources/{source_id} — 删除
- POST /api/v1/data-sources/{source_id}/endpoints — 添加端点
- GET /api/v1/data-sources/{source_id}/endpoints — 端点列表
- PUT /api/v1/data-sources/endpoints/{endpoint_id} — 更新端点
- DELETE /api/v1/data-sources/endpoints/{endpoint_id} — 删除端点
- POST /api/v1/data-sources/{source_id}/health-check — 触发健康检查
- GET /api/v1/data-sources/{source_id}/health — 健康历史
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.data_source_service import DataSourceService, VersionConflictError
from .data_source_dto import (
    CreateDataSourceRequest,
    CreateEndpointRequest,
    DataSourceDTO,
    DataSourceErrorResponse,
    DataSourceListDTO,
    EndpointDTO,
    EndpointListDTO,
    HealthHistoryDTO,
    HealthSnapshotDTO,
    UpdateDataSourceRequest,
    UpdateEndpointRequest,
)
from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1")


def _get_service(request: Request) -> DataSourceService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.data_source_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=DataSourceErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _source_to_dto(source: Any, endpoint_count: int = 0, health_status: str = "") -> DataSourceDTO:
    return DataSourceDTO(
        source_id=source.source_id,
        organization_id=source.organization_id,
        name=source.name,
        source_type=source.source_type.value,
        status=source.status.value,
        protocol_config=source.protocol_config,
        auth_config_ref=source.auth_config_ref,
        description=source.description,
        created_at=source.created_at.isoformat(),
        updated_at=source.updated_at.isoformat(),
        version=source.version,
        endpoint_count=endpoint_count,
        latest_health_status=health_status,
    )


def _endpoint_to_dto(ep: Any) -> EndpointDTO:
    return EndpointDTO(
        endpoint_id=ep.endpoint_id,
        source_id=ep.source_id,
        organization_id=ep.organization_id,
        endpoint_type=ep.endpoint_type.value,
        name=ep.name,
        url=ep.url,
        host=ep.host,
        port=ep.port,
        status=ep.status.value,
        last_check_at=ep.last_check_at.isoformat() if ep.last_check_at else None,
        last_success_at=ep.last_success_at.isoformat() if ep.last_success_at else None,
        error_count=ep.error_count,
        consecutive_errors=ep.consecutive_errors,
        metadata=ep.metadata,
        created_at=ep.created_at.isoformat(),
        updated_at=ep.updated_at.isoformat(),
    )


def _snapshot_to_dto(snap: Any) -> HealthSnapshotDTO:
    return HealthSnapshotDTO(
        snapshot_id=snap.snapshot_id,
        source_id=snap.source_id,
        checked_at=snap.checked_at.isoformat(),
        status=snap.status.value,
        latency_ms=snap.latency_ms,
        error_rate=snap.error_rate,
        endpoint_statuses={k: v.value for k, v in snap.endpoint_statuses.items()},
        detail=snap.detail,
    )


# ------------------------------------------------------------------
# DataSource CRUD
# ------------------------------------------------------------------


@router.post("/data-sources", response_model=DataSourceDTO)
async def create_data_source(
    request: Request,
    body: CreateDataSourceRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DataSourceDTO | JSONResponse:
    """创建数据源。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    try:
        source = await service.create_data_source(
            organization_id=actor.organization_id,
            name=body.name,
            source_type=body.source_type,
            description=body.description,
            protocol_config=body.protocol_config,
            auth_config_ref=body.auth_config_ref,
        )
        return _source_to_dto(source)
    except ValueError as e:
        return _error(422, "validation_error", str(e))


@router.get("/data-sources", response_model=DataSourceListDTO)
async def list_data_sources(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    status: str | None = Query(None, description="状态筛选"),
    source_type: str | None = Query(None, description="类型筛选"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> DataSourceListDTO | JSONResponse:
    """列出数据源。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    sources, total = await service.list_data_sources(
        organization_id=actor.organization_id,
        status=status,
        source_type=source_type,
        limit=limit,
        offset=offset,
    )

    dtos: list[DataSourceDTO] = []
    for s in sources:
        endpoints = await service.list_endpoints(actor.organization_id, s.source_id)
        health = await service.get_latest_health(actor.organization_id, s.source_id)
        dtos.append(
            _source_to_dto(s, endpoint_count=len(endpoints), health_status=health.status.value if health else "")
        )

    return DataSourceListDTO(items=dtos, total_count=total, limit=limit, offset=offset)


@router.get("/data-sources/{source_id}", response_model=DataSourceDTO)
async def get_data_source(
    source_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DataSourceDTO | JSONResponse:
    """获取数据源详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    source = await service.get_data_source(actor.organization_id, source_id)
    if source is None:
        return _error(404, "not_found", "数据源不存在")

    endpoints = await service.list_endpoints(actor.organization_id, source_id)
    health = await service.get_latest_health(actor.organization_id, source_id)
    return _source_to_dto(source, endpoint_count=len(endpoints), health_status=health.status.value if health else "")


@router.put("/data-sources/{source_id}", response_model=DataSourceDTO)
async def update_data_source(
    source_id: str,
    request: Request,
    body: UpdateDataSourceRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DataSourceDTO | JSONResponse:
    """更新数据源。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    try:
        source = await service.update_data_source(
            organization_id=actor.organization_id,
            source_id=source_id,
            name=body.name,
            description=body.description,
            protocol_config=body.protocol_config,
            auth_config_ref=body.auth_config_ref,
            status=body.status,
            expected_version=body.expected_version,
        )
        if source is None:
            return _error(404, "not_found", "数据源不存在")
        return _source_to_dto(source)
    except VersionConflictError as e:
        return _error(409, "version_conflict", str(e))


@router.delete("/data-sources/{source_id}")
async def delete_data_source(
    source_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除数据源。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    deleted = await service.delete_data_source(actor.organization_id, source_id)
    if not deleted:
        return _error(404, "not_found", "数据源不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Endpoint Management
# ------------------------------------------------------------------


@router.post("/data-sources/{source_id}/endpoints", response_model=EndpointDTO)
async def create_endpoint(
    source_id: str,
    request: Request,
    body: CreateEndpointRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EndpointDTO | JSONResponse:
    """添加端点。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    endpoint = await service.add_endpoint(
        organization_id=actor.organization_id,
        source_id=source_id,
        endpoint_type=body.endpoint_type,
        name=body.name,
        url=body.url,
        host=body.host,
        port=body.port,
        metadata=body.metadata,
    )
    if endpoint is None:
        return _error(404, "not_found", "数据源不存在")
    return _endpoint_to_dto(endpoint)


@router.get("/data-sources/{source_id}/endpoints", response_model=EndpointListDTO)
async def list_endpoints(
    source_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EndpointListDTO | JSONResponse:
    """列出端点。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    endpoints = await service.list_endpoints(actor.organization_id, source_id)
    return EndpointListDTO(
        items=[_endpoint_to_dto(e) for e in endpoints],
        total_count=len(endpoints),
    )


@router.put("/data-sources/endpoints/{endpoint_id}", response_model=EndpointDTO)
async def update_endpoint(
    endpoint_id: str,
    request: Request,
    body: UpdateEndpointRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EndpointDTO | JSONResponse:
    """更新端点。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    endpoint = await service.update_endpoint(
        organization_id=actor.organization_id,
        endpoint_id=endpoint_id,
        name=body.name,
        url=body.url,
        host=body.host,
        port=body.port,
        metadata=body.metadata,
    )
    if endpoint is None:
        return _error(404, "not_found", "端点不存在")
    return _endpoint_to_dto(endpoint)


@router.delete("/data-sources/endpoints/{endpoint_id}")
async def delete_endpoint(
    endpoint_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除端点。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    deleted = await service.delete_endpoint(actor.organization_id, endpoint_id)
    if not deleted:
        return _error(404, "not_found", "端点不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Health Check
# ------------------------------------------------------------------


@router.post("/data-sources/{source_id}/health-check", response_model=HealthSnapshotDTO)
async def trigger_health_check(
    source_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> HealthSnapshotDTO | JSONResponse:
    """触发健康检查。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    snapshot = await service.check_health(actor.organization_id, source_id)
    if snapshot is None:
        return _error(404, "not_found", "数据源不存在")
    return _snapshot_to_dto(snapshot)


@router.get("/data-sources/{source_id}/health", response_model=HealthHistoryDTO)
async def get_health_history(
    source_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    limit: int = Query(20, ge=1, le=100),
) -> HealthHistoryDTO | JSONResponse:
    """获取健康历史。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    snapshots = await service.get_health_history(actor.organization_id, source_id, limit)
    return HealthHistoryDTO(
        source_id=source_id,
        snapshots=[_snapshot_to_dto(s) for s in snapshots],
    )
