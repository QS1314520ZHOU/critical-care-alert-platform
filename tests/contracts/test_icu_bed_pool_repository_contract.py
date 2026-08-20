"""Contract tests for IcuBedRepository implementations."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.commands import uuid_hex
from ccalert.domain.icu_bed_pool import BedStatus, BedType, IcuBed
from ccalert.infra.memory_icu_bed_pool_repository import MemoryIcuBedRepository


def _make_bed(
    bed_id: str | None = None,
    org_id: str = "org-001",
    bed_code: str = "MICU-01",
    icu_code: str = "MICU",
    status: BedStatus = BedStatus.AVAILABLE,
) -> IcuBed:
    now = datetime.now(UTC)
    return IcuBed(
        bed_id=bed_id or uuid_hex(),
        organization_id=org_id,
        facility_id="fac-001",
        bed_code=bed_code,
        icu_code=icu_code,
        icu_name="内科ICU",
        bed_type=BedType.STANDARD,
        status=status,
        created_at=now,
        updated_at=now,
    )


class TestMemoryIcuBedRepository:
    @pytest.fixture
    def repo(self) -> MemoryIcuBedRepository:
        return MemoryIcuBedRepository()

    async def test_save_and_find(self, repo: MemoryIcuBedRepository) -> None:
        bed = _make_bed(bed_id="b-001")
        await repo.save(bed)
        found = await repo.find_by_id("b-001", "org-001")
        assert found is not None
        assert found.bed_code == "MICU-01"

    async def test_find_by_code(self, repo: MemoryIcuBedRepository) -> None:
        await repo.save(_make_bed(bed_id="b-001", bed_code="MICU-01"))
        found = await repo.find_by_code("org-001", "MICU-01")
        assert found is not None
        assert found.bed_id == "b-001"

    async def test_list_by_icu(self, repo: MemoryIcuBedRepository) -> None:
        await repo.save(_make_bed(bed_code="MICU-01", icu_code="MICU"))
        await repo.save(_make_bed(bed_code="MICU-02", icu_code="MICU"))
        await repo.save(_make_bed(bed_code="SICU-01", icu_code="SICU"))
        beds = await repo.list_by_icu("org-001", "MICU")
        assert len(beds) == 2

    async def test_list_available(self, repo: MemoryIcuBedRepository) -> None:
        await repo.save(_make_bed(bed_code="MICU-01", status=BedStatus.AVAILABLE))
        await repo.save(_make_bed(bed_code="MICU-02", status=BedStatus.OCCUPIED))
        beds = await repo.list_available("org-001")
        assert len(beds) == 1
        assert beds[0].bed_code == "MICU-01"

    async def test_list_available_filter_by_icu(self, repo: MemoryIcuBedRepository) -> None:
        await repo.save(_make_bed(bed_code="MICU-01", icu_code="MICU"))
        await repo.save(_make_bed(bed_code="SICU-01", icu_code="SICU"))
        beds = await repo.list_available("org-001", icu_code="MICU")
        assert len(beds) == 1

    async def test_get_pool_stats(self, repo: MemoryIcuBedRepository) -> None:
        await repo.save(_make_bed(bed_code="MICU-01", icu_code="MICU", status=BedStatus.AVAILABLE))
        await repo.save(_make_bed(bed_code="MICU-02", icu_code="MICU", status=BedStatus.OCCUPIED))
        await repo.save(_make_bed(bed_code="MICU-03", icu_code="MICU", status=BedStatus.RESERVED))
        pool = await repo.get_pool_stats("org-001", "MICU")
        assert pool.total_beds == 3
        assert pool.available_beds == 1
        assert pool.occupied_beds == 1
        assert pool.reserved_beds == 1
        assert pool.occupancy_rate == pytest.approx(1 / 3)

    async def test_get_all_pools(self, repo: MemoryIcuBedRepository) -> None:
        await repo.save(_make_bed(bed_code="MICU-01", icu_code="MICU"))
        await repo.save(_make_bed(bed_code="SICU-01", icu_code="SICU"))
        pools = await repo.get_all_pools("org-001")
        assert len(pools) == 2

    async def test_org_isolation(self, repo: MemoryIcuBedRepository) -> None:
        await repo.save(_make_bed(bed_code="MICU-01", org_id="org-001"))
        await repo.save(_make_bed(bed_code="MICU-01", org_id="org-002"))
        beds = await repo.list_by_icu("org-001", "MICU")
        assert len(beds) == 1
