"""数据源领域模型测试。"""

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


def _make_source(**overrides: object) -> DataSource:
    now = datetime.now(UTC)
    defaults = {
        "source_id": "ds-001",
        "organization_id": "org-A",
        "name": "HIS 数据接口",
        "source_type": DataSourceType.HL7V2,
        "status": DataSourceStatus.ACTIVE,
        "created_at": now,
        "updated_at": now,
        "version": 1,
    }
    defaults.update(overrides)
    return DataSource(**defaults)  # type: ignore[arg-type]


def _make_endpoint(**overrides: object) -> Endpoint:
    now = datetime.now(UTC)
    defaults = {
        "endpoint_id": "ep-001",
        "source_id": "ds-001",
        "organization_id": "org-A",
        "endpoint_type": EndpointType.PUSH,
        "name": "HL7v2 MLLP",
        "status": EndpointStatus.OFFLINE,
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(overrides)
    return Endpoint(**defaults)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# DataSource
# ---------------------------------------------------------------------------


class TestDataSource:
    def test_create_valid(self) -> None:
        source = _make_source()
        assert source.source_id == "ds-001"
        assert source.organization_id == "org-A"
        assert source.status == DataSourceStatus.ACTIVE
        assert source.version == 1

    def test_empty_source_id_raises(self) -> None:
        with pytest.raises(ValueError, match="字段不能为空"):
            _make_source(source_id="")

    def test_empty_organization_id_raises(self) -> None:
        with pytest.raises(ValueError, match="字段不能为空"):
            _make_source(organization_id="")

    def test_empty_name_raises(self) -> None:
        with pytest.raises(ValueError, match="字段不能为空"):
            _make_source(name="")

    def test_naive_datetime_raises(self) -> None:
        with pytest.raises(ValueError, match="timezone-aware"):
            _make_source(created_at=datetime(2025, 1, 1))

    def test_activate(self) -> None:
        source = _make_source(status=DataSourceStatus.INACTIVE)
        activated = source.activate()
        assert activated.status == DataSourceStatus.ACTIVE
        assert activated.version == source.version + 1

    def test_activate_already_active_no_change(self) -> None:
        source = _make_source(status=DataSourceStatus.ACTIVE)
        same = source.activate()
        assert same is source

    def test_deactivate(self) -> None:
        source = _make_source(status=DataSourceStatus.ACTIVE)
        deactivated = source.deactivate()
        assert deactivated.status == DataSourceStatus.INACTIVE
        assert deactivated.version == source.version + 1

    def test_set_maintenance(self) -> None:
        source = _make_source()
        maintenance = source.set_maintenance()
        assert maintenance.status == DataSourceStatus.MAINTENANCE

    def test_update_info(self) -> None:
        source = _make_source()
        updated = source.update_info(name="新名称", description="新描述")
        assert updated.name == "新名称"
        assert updated.description == "新描述"
        assert updated.version == source.version + 1

    def test_frozen(self) -> None:
        source = _make_source()
        with pytest.raises((ValueError, AttributeError)):
            source.name = "不可修改"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


class TestEndpoint:
    def test_create_valid(self) -> None:
        ep = _make_endpoint()
        assert ep.endpoint_id == "ep-001"
        assert ep.status == EndpointStatus.OFFLINE
        assert ep.error_count == 0

    def test_empty_endpoint_id_raises(self) -> None:
        with pytest.raises(ValueError, match="字段不能为空"):
            _make_endpoint(endpoint_id="")

    def test_mark_online(self) -> None:
        ep = _make_endpoint(status=EndpointStatus.OFFLINE, consecutive_errors=3)
        online = ep.mark_online(latency_ms=25.5)
        assert online.status == EndpointStatus.ONLINE
        assert online.consecutive_errors == 0
        assert online.last_success_at is not None

    def test_mark_offline_increments_errors(self) -> None:
        ep = _make_endpoint(error_count=5, consecutive_errors=2)
        offline = ep.mark_offline("连接超时")
        assert offline.status == EndpointStatus.OFFLINE
        assert offline.error_count == 6
        assert offline.consecutive_errors == 3

    def test_mark_degraded(self) -> None:
        ep = _make_endpoint()
        degraded = ep.mark_degraded(latency_ms=5000)
        assert degraded.status == EndpointStatus.DEGRADED


# ---------------------------------------------------------------------------
# SourceHealthSnapshot
# ---------------------------------------------------------------------------


class TestSourceHealthSnapshot:
    def test_create_valid(self) -> None:
        snap = SourceHealthSnapshot(
            snapshot_id="hs-001",
            source_id="ds-001",
            organization_id="org-A",
            checked_at=datetime.now(UTC),
            status=HealthStatus.HEALTHY,
        )
        assert snap.status == HealthStatus.HEALTHY

    def test_empty_snapshot_id_raises(self) -> None:
        with pytest.raises(ValueError, match="字段不能为空"):
            SourceHealthSnapshot(
                snapshot_id="",
                source_id="ds-001",
                organization_id="org-A",
                checked_at=datetime.now(UTC),
                status=HealthStatus.HEALTHY,
            )

    def test_naive_checked_at_raises(self) -> None:
        with pytest.raises(ValueError, match="timezone-aware"):
            SourceHealthSnapshot(
                snapshot_id="hs-001",
                source_id="ds-001",
                organization_id="org-A",
                checked_at=datetime(2025, 1, 1),
                status=HealthStatus.HEALTHY,
            )
