"""Memory ICU Bed Pool Repository 实现。"""

from __future__ import annotations

from ..domain.icu_bed_pool import BedStatus, IcuBed, IcuBedPool


class MemoryIcuBedRepository:
    """内存 ICU 床位仓库。"""

    def __init__(self) -> None:
        self._beds: dict[str, IcuBed] = {}

    async def save(self, bed: IcuBed) -> None:
        self._beds[bed.bed_id] = bed

    async def find_by_id(self, bed_id: str, organization_id: str) -> IcuBed | None:
        bed = self._beds.get(bed_id)
        if bed and bed.organization_id == organization_id:
            return bed
        return None

    async def find_by_code(self, organization_id: str, bed_code: str) -> IcuBed | None:
        for bed in self._beds.values():
            if bed.organization_id == organization_id and bed.bed_code == bed_code:
                return bed
        return None

    async def list_by_icu(
        self,
        organization_id: str,
        icu_code: str,
        *,
        status: str | None = None,
    ) -> list[IcuBed]:
        results: list[IcuBed] = []
        for bed in self._beds.values():
            if bed.organization_id != organization_id:
                continue
            if bed.icu_code != icu_code:
                continue
            if status and bed.status.value != status:
                continue
            results.append(bed)
        return results

    async def list_available(
        self,
        organization_id: str,
        *,
        icu_code: str | None = None,
        bed_type: str | None = None,
    ) -> list[IcuBed]:
        results: list[IcuBed] = []
        for bed in self._beds.values():
            if bed.organization_id != organization_id:
                continue
            if bed.status != BedStatus.AVAILABLE:
                continue
            if icu_code and bed.icu_code != icu_code:
                continue
            if bed_type and bed.bed_type.value != bed_type:
                continue
            results.append(bed)
        return results

    async def get_pool_stats(self, organization_id: str, icu_code: str) -> IcuBedPool:
        beds = await self.list_by_icu(organization_id, icu_code)
        total = len(beds)
        available = sum(1 for b in beds if b.status == BedStatus.AVAILABLE)
        occupied = sum(1 for b in beds if b.status == BedStatus.OCCUPIED)
        reserved = sum(1 for b in beds if b.status == BedStatus.RESERVED)
        maintenance = sum(1 for b in beds if b.status == BedStatus.MAINTENANCE)
        cleaning = sum(1 for b in beds if b.status == BedStatus.CLEANING)
        icu_name = beds[0].icu_name if beds else icu_code
        return IcuBedPool(
            icu_code=icu_code,
            icu_name=icu_name,
            total_beds=total,
            available_beds=available,
            occupied_beds=occupied,
            reserved_beds=reserved,
            maintenance_beds=maintenance,
            cleaning_beds=cleaning,
            occupancy_rate=occupied / total if total > 0 else 0.0,
        )

    async def get_all_pools(self, organization_id: str) -> list[IcuBedPool]:
        icu_codes: set[str] = set()
        for bed in self._beds.values():
            if bed.organization_id == organization_id:
                icu_codes.add(bed.icu_code)
        pools: list[IcuBedPool] = []
        for code in sorted(icu_codes):
            pools.append(await self.get_pool_stats(organization_id, code))
        return pools
