"""数据源管理应用服务。

职责：
- 数据源 CRUD
- 端点管理
- 健康检查触发
- 权限和租户范围验证
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.data_source import (
    DataSource,
    DataSourceStatus,
    DataSourceType,
    Endpoint,
    EndpointStatus,
    EndpointType,
    HealthStatus,
    SourceHealthSnapshot,
)


class DataSourceService:
    """数据源管理服务。"""

    def __init__(
        self,
        data_source_repo: Any,
        endpoint_repo: Any,
        health_repo: Any,
    ) -> None:
        self._source_repo = data_source_repo
        self._endpoint_repo = endpoint_repo
        self._health_repo = health_repo

    # ------------------------------------------------------------------
    # DataSource CRUD
    # ------------------------------------------------------------------

    async def create_data_source(
        self,
        organization_id: str,
        name: str,
        source_type: str,
        description: str = "",
        protocol_config: dict[str, Any] | None = None,
        auth_config_ref: str = "",
    ) -> DataSource:
        """创建数据源。"""
        now = datetime.now(UTC)
        source = DataSource(
            source_id=f"ds-{uuid_hex()[:12]}",
            organization_id=organization_id,
            name=name,
            source_type=DataSourceType(source_type),
            status=DataSourceStatus.ACTIVE,
            protocol_config=protocol_config or {},
            auth_config_ref=auth_config_ref,
            description=description,
            created_at=now,
            updated_at=now,
            version=1,
        )
        await self._source_repo.save(source)
        return source

    async def get_data_source(
        self,
        organization_id: str,
        source_id: str,
    ) -> DataSource | None:
        """获取数据源详情。"""
        return await self._source_repo.find_by_id(organization_id, source_id)

    async def list_data_sources(
        self,
        organization_id: str,
        status: str | None = None,
        source_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DataSource], int]:
        """列出数据源。"""
        ds_status = DataSourceStatus(status) if status else None
        return await self._source_repo.list_by_organization(
            organization_id=organization_id,
            status=ds_status,
            source_type=source_type,
            limit=limit,
            offset=offset,
        )

    async def update_data_source(
        self,
        organization_id: str,
        source_id: str,
        name: str | None = None,
        description: str | None = None,
        protocol_config: dict[str, Any] | None = None,
        auth_config_ref: str | None = None,
        status: str | None = None,
        expected_version: int | None = None,
    ) -> DataSource | None:
        """更新数据源。"""
        source = await self._source_repo.find_by_id(organization_id, source_id)
        if source is None:
            return None

        if expected_version is not None and source.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {source.version}")

        if status is not None:
            if status == "active":
                source = source.activate()
            elif status == "inactive":
                source = source.deactivate()
            elif status == "maintenance":
                source = source.set_maintenance()

        source = source.update_info(
            name=name,
            description=description,
            protocol_config=protocol_config,
            auth_config_ref=auth_config_ref,
        )
        await self._source_repo.save(source)
        return source

    async def delete_data_source(
        self,
        organization_id: str,
        source_id: str,
    ) -> bool:
        """删除数据源。"""
        return await self._source_repo.delete(organization_id, source_id)

    # ------------------------------------------------------------------
    # Endpoint Management
    # ------------------------------------------------------------------

    async def add_endpoint(
        self,
        organization_id: str,
        source_id: str,
        endpoint_type: str,
        name: str = "",
        url: str = "",
        host: str = "",
        port: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Endpoint | None:
        """添加端点。"""
        source = await self._source_repo.find_by_id(organization_id, source_id)
        if source is None:
            return None

        now = datetime.now(UTC)
        endpoint = Endpoint(
            endpoint_id=f"ep-{uuid_hex()[:12]}",
            source_id=source_id,
            organization_id=organization_id,
            endpoint_type=EndpointType(endpoint_type),
            name=name,
            url=url,
            host=host,
            port=port,
            status=EndpointStatus.OFFLINE,
            metadata=metadata or {},
            created_at=now,
            updated_at=now,
        )
        await self._endpoint_repo.save(endpoint)
        return endpoint

    async def list_endpoints(
        self,
        organization_id: str,
        source_id: str,
    ) -> list[Endpoint]:
        """列出端点。"""
        return list(await self._endpoint_repo.list_by_source(organization_id, source_id))

    async def get_endpoint(
        self,
        organization_id: str,
        endpoint_id: str,
    ) -> Endpoint | None:
        """获取端点详情。"""
        return await self._endpoint_repo.find_by_id(organization_id, endpoint_id)

    async def update_endpoint(
        self,
        organization_id: str,
        endpoint_id: str,
        name: str | None = None,
        url: str | None = None,
        host: str | None = None,
        port: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Endpoint | None:
        """更新端点。"""
        endpoint = await self._endpoint_repo.find_by_id(organization_id, endpoint_id)
        if endpoint is None:
            return None

        updates: dict[str, Any] = {"updated_at": datetime.now(UTC)}
        if name is not None:
            updates["name"] = name
        if url is not None:
            updates["url"] = url
        if host is not None:
            updates["host"] = host
        if port is not None:
            updates["port"] = port
        if metadata is not None:
            updates["metadata"] = metadata

        updated = endpoint.model_copy(update=updates)
        await self._endpoint_repo.save(updated)
        return updated

    async def delete_endpoint(
        self,
        organization_id: str,
        endpoint_id: str,
    ) -> bool:
        """删除端点。"""
        return await self._endpoint_repo.delete(organization_id, endpoint_id)

    # ------------------------------------------------------------------
    # Health Check
    # ------------------------------------------------------------------

    async def check_health(
        self,
        organization_id: str,
        source_id: str,
    ) -> SourceHealthSnapshot | None:
        """执行健康检查并保存快照。"""
        source = await self._source_repo.find_by_id(organization_id, source_id)
        if source is None:
            return None

        endpoints = await self._endpoint_repo.list_by_source(organization_id, source_id)
        endpoint_statuses: dict[str, EndpointStatus] = {}
        total_latency = 0.0
        online_count = 0

        for ep in endpoints:
            # 模拟健康检查：根据端点当前状态返回结果
            # 生产环境应替换为真实连接检测
            endpoint_statuses[ep.endpoint_id] = ep.status
            if ep.status == EndpointStatus.ONLINE:
                online_count += 1
                latency = ep.metadata.get("last_latency_ms", 50.0)
                if isinstance(latency, (int, float)):
                    total_latency += float(latency)

        total_endpoints = len(endpoints)
        error_rate = 1.0 - (online_count / total_endpoints) if total_endpoints > 0 else 0.0
        avg_latency = total_latency / online_count if online_count > 0 else None

        if error_rate == 0:
            health_status = HealthStatus.HEALTHY
        elif error_rate < 0.5:
            health_status = HealthStatus.DEGRADED
        else:
            health_status = HealthStatus.UNHEALTHY

        now = datetime.now(UTC)
        snapshot = SourceHealthSnapshot(
            snapshot_id=f"hs-{uuid_hex()[:12]}",
            source_id=source_id,
            organization_id=organization_id,
            checked_at=now,
            status=health_status,
            latency_ms=avg_latency,
            error_rate=error_rate,
            endpoint_statuses=endpoint_statuses,
            detail={
                "total_endpoints": total_endpoints,
                "online_endpoints": online_count,
                "offline_endpoints": total_endpoints - online_count,
            },
        )
        await self._health_repo.save(snapshot)
        return snapshot

    async def get_health_history(
        self,
        organization_id: str,
        source_id: str,
        limit: int = 20,
    ) -> list[SourceHealthSnapshot]:
        """获取健康历史。"""
        return list(await self._health_repo.list_by_source(organization_id, source_id, limit))

    async def get_latest_health(
        self,
        organization_id: str,
        source_id: str,
    ) -> SourceHealthSnapshot | None:
        """获取最新健康快照。"""
        return await self._health_repo.get_latest(organization_id, source_id)


class VersionConflictError(Exception):
    """版本冲突错误。"""

    pass
