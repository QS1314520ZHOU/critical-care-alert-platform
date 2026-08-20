"""数据源 Repository 契约测试。

Memory 和 PostgreSQL 实现必须通过相同的测试。
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.data_source import (
    DataSource,
    DataSourceStatus,
    DataSourceType,
    Endpoint,
    EndpointStatus,
    EndpointType,
    HealthStatus,
    SourceHealthSnapshot,
)
from ccalert.infra.memory_data_source_repository import (
    MemoryDataSourceRepository,
    MemoryEndpointRepository,
    MemoryHealthSnapshotRepository,
)


def _source(
    sid: str = "ds-001",
    org: str = "org-A",
    status: DataSourceStatus = DataSourceStatus.ACTIVE,
    **kw: object,
) -> DataSource:
    now = datetime.now(UTC)
    return DataSource(
        source_id=sid,
        organization_id=org,
        name=f"Source {sid}",
        source_type=DataSourceType.HL7V2,
        status=status,
        created_at=now,
        updated_at=now,
        version=1,
        **kw,  # type: ignore[arg-type]
    )


def _endpoint(eid: str = "ep-001", source: str = "ds-001", org: str = "org-A", **kw: object) -> Endpoint:
    now = datetime.now(UTC)
    return Endpoint(
        endpoint_id=eid,
        source_id=source,
        organization_id=org,
        endpoint_type=EndpointType.PUSH,
        name=f"Endpoint {eid}",
        status=EndpointStatus.OFFLINE,
        created_at=now,
        updated_at=now,
        **kw,  # type: ignore[arg-type]
    )


def _snapshot(sid: str = "hs-001", source: str = "ds-001", org: str = "org-A") -> SourceHealthSnapshot:
    return SourceHealthSnapshot(
        snapshot_id=sid,
        source_id=source,
        organization_id=org,
        checked_at=datetime.now(UTC),
        status=HealthStatus.HEALTHY,
    )


# ---------------------------------------------------------------------------
# DataSourceRepository contract
# ---------------------------------------------------------------------------


class DataSourceRepositoryContract:
    """DataSourceRepository 契约测试基类。子类设置 self.repo。"""

    repo: object

    @pytest.mark.asyncio
    async def test_save_and_find(self) -> None:
        source = _source()
        await self.repo.save(source)  # type: ignore[attr-defined]
        found = await self.repo.find_by_id("org-A", "ds-001")  # type: ignore[attr-defined]
        assert found is not None
        assert found.source_id == "ds-001"

    @pytest.mark.asyncio
    async def test_find_nonexistent(self) -> None:
        found = await self.repo.find_by_id("org-A", "nonexistent")  # type: ignore[attr-defined]
        assert found is None

    @pytest.mark.asyncio
    async def test_save_updates_existing(self) -> None:
        source = _source()
        await self.repo.save(source)  # type: ignore[attr-defined]
        updated = source.update_info(name="更新名称")
        await self.repo.save(updated)  # type: ignore[attr-defined]
        found = await self.repo.find_by_id("org-A", "ds-001")  # type: ignore[attr-defined]
        assert found is not None
        assert found.name == "更新名称"

    @pytest.mark.asyncio
    async def test_list_by_organization(self) -> None:
        await self.repo.save(_source("ds-001", "org-A"))  # type: ignore[attr-defined]
        await self.repo.save(_source("ds-002", "org-A"))  # type: ignore[attr-defined]
        await self.repo.save(_source("ds-003", "org-B"))  # type: ignore[attr-defined]

        items, total = await self.repo.list_by_organization("org-A")  # type: ignore[attr-defined]
        assert total == 2
        assert len(items) == 2

    @pytest.mark.asyncio
    async def test_list_with_status_filter(self) -> None:
        s1 = _source("ds-001", "org-A")
        s2 = _source("ds-002", "org-A", DataSourceStatus.INACTIVE)
        await self.repo.save(s1)  # type: ignore[attr-defined]
        await self.repo.save(s2)  # type: ignore[attr-defined]

        items, total = await self.repo.list_by_organization(  # type: ignore[attr-defined]
            "org-A", status=DataSourceStatus.ACTIVE
        )
        assert total == 1
        assert items[0].source_id == "ds-001"

    @pytest.mark.asyncio
    async def test_list_with_pagination(self) -> None:
        for i in range(5):
            await self.repo.save(_source(f"ds-{i:03d}", "org-A"))  # type: ignore[attr-defined]

        items, total = await self.repo.list_by_organization("org-A", limit=2, offset=0)  # type: ignore[attr-defined]
        assert total == 5
        assert len(items) == 2

    @pytest.mark.asyncio
    async def test_delete(self) -> None:
        await self.repo.save(_source())  # type: ignore[attr-defined]
        deleted = await self.repo.delete("org-A", "ds-001")  # type: ignore[attr-defined]
        assert deleted is True
        found = await self.repo.find_by_id("org-A", "ds-001")  # type: ignore[attr-defined]
        assert found is None

    @pytest.mark.asyncio
    async def test_delete_nonexistent(self) -> None:
        deleted = await self.repo.delete("org-A", "nonexistent")  # type: ignore[attr-defined]
        assert deleted is False

    @pytest.mark.asyncio
    async def test_tenant_isolation(self) -> None:
        await self.repo.save(_source("ds-001", "org-A"))  # type: ignore[attr-defined]
        found = await self.repo.find_by_id("org-B", "ds-001")  # type: ignore[attr-defined]
        assert found is None


class TestMemoryDataSourceRepository(DataSourceRepositoryContract):
    def setup_method(self) -> None:
        self.repo = MemoryDataSourceRepository()


# ---------------------------------------------------------------------------
# EndpointRepository contract
# ---------------------------------------------------------------------------


class EndpointRepositoryContract:
    """EndpointRepository 契约测试基类。"""

    repo: object

    @pytest.mark.asyncio
    async def test_save_and_find(self) -> None:
        ep = _endpoint()
        await self.repo.save(ep)  # type: ignore[attr-defined]
        found = await self.repo.find_by_id("org-A", "ep-001")  # type: ignore[attr-defined]
        assert found is not None
        assert found.endpoint_id == "ep-001"

    @pytest.mark.asyncio
    async def test_list_by_source(self) -> None:
        await self.repo.save(_endpoint("ep-001", "ds-001", "org-A"))  # type: ignore[attr-defined]
        await self.repo.save(_endpoint("ep-002", "ds-001", "org-A"))  # type: ignore[attr-defined]
        await self.repo.save(_endpoint("ep-003", "ds-002", "org-A"))  # type: ignore[attr-defined]

        items = await self.repo.list_by_source("org-A", "ds-001")  # type: ignore[attr-defined]
        assert len(items) == 2

    @pytest.mark.asyncio
    async def test_delete(self) -> None:
        await self.repo.save(_endpoint())  # type: ignore[attr-defined]
        deleted = await self.repo.delete("org-A", "ep-001")  # type: ignore[attr-defined]
        assert deleted is True

    @pytest.mark.asyncio
    async def test_tenant_isolation(self) -> None:
        await self.repo.save(_endpoint("ep-001", "ds-001", "org-A"))  # type: ignore[attr-defined]
        found = await self.repo.find_by_id("org-B", "ep-001")  # type: ignore[attr-defined]
        assert found is None


class TestMemoryEndpointRepository(EndpointRepositoryContract):
    def setup_method(self) -> None:
        self.repo = MemoryEndpointRepository()


# ---------------------------------------------------------------------------
# HealthSnapshotRepository contract
# ---------------------------------------------------------------------------


class HealthSnapshotRepositoryContract:
    """HealthSnapshotRepository 契约测试基类。"""

    repo: object

    @pytest.mark.asyncio
    async def test_save_and_list(self) -> None:
        snap = _snapshot()
        await self.repo.save(snap)  # type: ignore[attr-defined]
        items = await self.repo.list_by_source("org-A", "ds-001")  # type: ignore[attr-defined]
        assert len(items) == 1
        assert items[0].snapshot_id == "hs-001"

    @pytest.mark.asyncio
    async def test_get_latest(self) -> None:
        from datetime import timedelta

        t1 = datetime.now(UTC)
        t2 = t1 + timedelta(seconds=1)
        snap1 = SourceHealthSnapshot(
            snapshot_id="hs-001",
            source_id="ds-001",
            organization_id="org-A",
            checked_at=t1,
            status=HealthStatus.HEALTHY,
        )
        snap2 = SourceHealthSnapshot(
            snapshot_id="hs-002",
            source_id="ds-001",
            organization_id="org-A",
            checked_at=t2,
            status=HealthStatus.HEALTHY,
        )
        await self.repo.save(snap1)  # type: ignore[attr-defined]
        await self.repo.save(snap2)  # type: ignore[attr-defined]
        latest = await self.repo.get_latest("org-A", "ds-001")  # type: ignore[attr-defined]
        assert latest is not None
        assert latest.snapshot_id == "hs-002"

    @pytest.mark.asyncio
    async def test_get_latest_empty(self) -> None:
        latest = await self.repo.get_latest("org-A", "nonexistent")  # type: ignore[attr-defined]
        assert latest is None

    @pytest.mark.asyncio
    async def test_tenant_isolation(self) -> None:
        await self.repo.save(_snapshot("hs-001", "ds-001", "org-A"))  # type: ignore[attr-defined]
        items = await self.repo.list_by_source("org-B", "ds-001")  # type: ignore[attr-defined]
        assert len(items) == 0


class TestMemoryHealthSnapshotRepository(HealthSnapshotRepositoryContract):
    def setup_method(self) -> None:
        self.repo = MemoryHealthSnapshotRepository()
