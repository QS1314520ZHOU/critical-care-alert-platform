"""Memory 数据源 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.data_source import (
    DataSource,
    DataSourceStatus,
    Endpoint,
    SourceHealthSnapshot,
)


class MemoryDataSourceRepository:
    """内存数据源 Repository。"""

    def __init__(self) -> None:
        self._sources: dict[str, DataSource] = {}  # key: f"{org}:{source_id}"

    async def save(self, source: DataSource) -> None:
        key = f"{source.organization_id}:{source.source_id}"
        self._sources[key] = source

    async def find_by_id(self, organization_id: str, source_id: str) -> DataSource | None:
        return self._sources.get(f"{organization_id}:{source_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: DataSourceStatus | None = None,
        source_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DataSource], int]:
        items = [
            s
            for s in self._sources.values()
            if s.organization_id == organization_id
            and (status is None or s.status == status)
            and (source_type is None or s.source_type == source_type)
        ]
        items.sort(key=lambda s: s.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, source_id: str) -> bool:
        key = f"{organization_id}:{source_id}"
        if key in self._sources:
            del self._sources[key]
            return True
        return False


class MemoryEndpointRepository:
    """内存端点 Repository。"""

    def __init__(self) -> None:
        self._endpoints: dict[str, Endpoint] = {}  # key: f"{org}:{endpoint_id}"

    async def save(self, endpoint: Endpoint) -> None:
        key = f"{endpoint.organization_id}:{endpoint.endpoint_id}"
        self._endpoints[key] = endpoint

    async def find_by_id(self, organization_id: str, endpoint_id: str) -> Endpoint | None:
        return self._endpoints.get(f"{organization_id}:{endpoint_id}")

    async def list_by_source(
        self,
        organization_id: str,
        source_id: str,
    ) -> Sequence[Endpoint]:
        return [
            e for e in self._endpoints.values() if e.organization_id == organization_id and e.source_id == source_id
        ]

    async def delete(self, organization_id: str, endpoint_id: str) -> bool:
        key = f"{organization_id}:{endpoint_id}"
        if key in self._endpoints:
            del self._endpoints[key]
            return True
        return False


class MemoryHealthSnapshotRepository:
    """内存健康快照 Repository。"""

    def __init__(self) -> None:
        self._snapshots: list[SourceHealthSnapshot] = []

    async def save(self, snapshot: SourceHealthSnapshot) -> None:
        self._snapshots.append(snapshot)

    async def list_by_source(
        self,
        organization_id: str,
        source_id: str,
        limit: int = 20,
    ) -> Sequence[SourceHealthSnapshot]:
        items = [s for s in self._snapshots if s.organization_id == organization_id and s.source_id == source_id]
        items.sort(key=lambda s: s.checked_at, reverse=True)
        return items[:limit]

    async def get_latest(
        self,
        organization_id: str,
        source_id: str,
    ) -> SourceHealthSnapshot | None:
        items = await self.list_by_source(organization_id, source_id, limit=1)
        return items[0] if items else None
