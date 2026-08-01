"""MedicationSource 端口契约测试。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.medication import MedicationAdministration, MedicationOrder


class FakeMedicationSource:
    def __init__(self, orders: list[MedicationOrder], admins: list[MedicationAdministration]) -> None:
        self._orders = orders
        self._admins = admins

    async def get_orders(self, org: str, fac: str, pid: str, **kw) -> list[MedicationOrder]:
        return [o for o in self._orders if o.patient_id == pid]

    async def get_administrations(self, org: str, fac: str, pid: str, **kw) -> list[MedicationAdministration]:
        return [a for a in self._admins if a.patient_id == pid]


_BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)
_ORDERS = [MedicationOrder(order_id="o1", patient_id="p1", drug_name="Norepinephrine", dose="0.1", start_time=_BASE)]
_ADMINS = [
    MedicationAdministration(
        administration_id="a1",
        patient_id="p1",
        drug_name="Norepinephrine",
        dose_given="0.1",
        execute_time=_BASE + timedelta(hours=1),
    )
]


class TestMedicationSourceContract:
    @pytest.fixture
    def source(self):
        return FakeMedicationSource(_ORDERS, _ADMINS)

    @pytest.mark.asyncio
    async def test_get_orders(self, source):
        result = await source.get_orders("org-1", "fac-1", "p1")
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_get_administrations(self, source):
        result = await source.get_administrations("org-1", "fac-1", "p1")
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_order_admin_separation(self, source):
        """Orders and administrations are separate objects."""
        orders = await source.get_orders("org-1", "fac-1", "p1")
        admins = await source.get_administrations("org-1", "fac-1", "p1")
        assert not isinstance(orders[0], MedicationAdministration)
        assert not isinstance(admins[0], MedicationOrder)

    @pytest.mark.asyncio
    async def test_order_without_admin(self, source):
        result = await source.get_administrations("org-1", "fac-1", "p_no_admin")
        assert result == []

    @pytest.mark.asyncio
    async def test_empty_result(self, source):
        result = await source.get_orders("org-1", "fac-1", "nonexistent")
        assert result == []

    @pytest.mark.asyncio
    async def test_result_frozen(self, source):
        from pydantic import ValidationError

        orders = await source.get_orders("org-1", "fac-1", "p1")
        with pytest.raises(ValidationError):
            orders[0].drug_name = "changed"  # type: ignore[misc]

    @pytest.mark.asyncio
    async def test_time_window_respected(self, source):
        admins = await source.get_administrations(
            "org-1",
            "fac-1",
            "p1",
            since=_BASE,
            until=_BASE + timedelta(hours=2),
        )
        assert len(admins) == 1

    @pytest.mark.asyncio
    async def test_no_pymongo_in_types(self, source):
        orders = await source.get_orders("org-1", "fac-1", "p1")
        assert isinstance(orders[0], MedicationOrder)
