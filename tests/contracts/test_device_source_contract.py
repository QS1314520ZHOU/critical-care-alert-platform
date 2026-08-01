"""DeviceSource 端口契约测试。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.device import DeviceBinding
from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation


class FakeDeviceSource:
    def __init__(self, bindings: list[DeviceBinding], observations: list[Observation]) -> None:
        self._bindings = bindings
        self._observations = observations

    async def get_device_bindings(self, org: str, fac: str, pid: str, **kw) -> list[DeviceBinding]:
        return [b for b in self._bindings if b.patient_id == pid]

    async def get_device_observations(self, org: str, fac: str, device_id: str, **kw) -> list[Observation]:
        return [o for o in self._observations if o.source_record_id == device_id]


_BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)
_BINDINGS = [
    DeviceBinding(
        binding_id="b1",
        patient_id="p1",
        device_type="monitor",
        device_id="dev-1",
        bind_time=_BASE - timedelta(hours=24),
    ),
    DeviceBinding(
        binding_id="b2",
        patient_id="p1",
        device_type="vent",
        device_id="dev-2",
        bind_time=_BASE - timedelta(hours=12),
        unbind_time=_BASE - timedelta(hours=1),
    ),
]
_OBS = [
    Observation(
        category=ObservationCategory.DEVICE_PARAMETER,
        code="param_HR",
        display_name="HR",
        value_number=82,
        unit="bpm",
        observed_at=_BASE - timedelta(hours=1),
        source_record_id="dev-1",
    ),
]


class TestDeviceSourceContract:
    @pytest.fixture
    def source(self):
        return FakeDeviceSource(_BINDINGS, _OBS)

    @pytest.mark.asyncio
    async def test_get_bindings(self, source):
        result = await source.get_device_bindings("org-1", "fac-1", "p1")
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_active_only(self, source):
        result = await source.get_device_bindings("org-1", "fac-1", "p1", active_only=True)
        active = [b for b in result if b.unbind_time is None]
        assert len(active) == 1

    @pytest.mark.asyncio
    async def test_device_observations(self, source):
        result = await source.get_device_observations("org-1", "fac-1", "dev-1")
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_empty_result(self, source):
        result = await source.get_device_bindings("org-1", "fac-1", "nonexistent")
        assert result == []

    @pytest.mark.asyncio
    async def test_unbound_device(self, source):
        bindings = await source.get_device_bindings("org-1", "fac-1", "p1")
        unbound = [b for b in bindings if b.unbind_time is not None]
        assert len(unbound) == 1

    @pytest.mark.asyncio
    async def test_result_frozen(self, source):
        from pydantic import ValidationError

        bindings = await source.get_device_bindings("org-1", "fac-1", "p1")
        with pytest.raises(ValidationError):
            bindings[0].device_id = "changed"  # type: ignore[misc]

    @pytest.mark.asyncio
    async def test_no_pymongo_in_types(self, source):
        bindings = await source.get_device_bindings("org-1", "fac-1", "p1")
        assert isinstance(bindings[0], DeviceBinding)

    @pytest.mark.asyncio
    async def test_binding_time_boundary(self, source):
        bindings = await source.get_device_bindings("org-1", "fac-1", "p1")
        for b in bindings:
            if b.bind_time:
                assert b.bind_time.tzinfo is not None
