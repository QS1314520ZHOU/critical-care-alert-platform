"""数据源 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .data_source import (
    DataSource,
    DataSourceStatus,
    Endpoint,
    SourceHealthSnapshot,
)


class DataSourceRepository(Protocol):
    """数据源 Repository 接口。"""

    async def save(self, source: DataSource) -> None:
        """保存数据源（创建或更新）。"""
        ...

    async def find_by_id(self, organization_id: str, source_id: str) -> DataSource | None:
        """按 ID 查找数据源。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: DataSourceStatus | None = None,
        source_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DataSource], int]:
        """列出组织下的数据源。返回 (列表, 总数)。"""
        ...

    async def delete(self, organization_id: str, source_id: str) -> bool:
        """删除数据源。返回是否成功。"""
        ...


class EndpointRepository(Protocol):
    """端点 Repository 接口。"""

    async def save(self, endpoint: Endpoint) -> None:
        """保存端点。"""
        ...

    async def find_by_id(self, organization_id: str, endpoint_id: str) -> Endpoint | None:
        """按 ID 查找端点。"""
        ...

    async def list_by_source(
        self,
        organization_id: str,
        source_id: str,
    ) -> Sequence[Endpoint]:
        """列出数据源下的端点。"""
        ...

    async def delete(self, organization_id: str, endpoint_id: str) -> bool:
        """删除端点。"""
        ...


class HealthSnapshotRepository(Protocol):
    """健康快照 Repository 接口。"""

    async def save(self, snapshot: SourceHealthSnapshot) -> None:
        """保存健康快照。"""
        ...

    async def list_by_source(
        self,
        organization_id: str,
        source_id: str,
        limit: int = 20,
    ) -> Sequence[SourceHealthSnapshot]:
        """列出数据源的健康历史。"""
        ...

    async def get_latest(
        self,
        organization_id: str,
        source_id: str,
    ) -> SourceHealthSnapshot | None:
        """获取最新健康快照。"""
        ...
