"""ICU 床位池应用服务。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.icu_bed_pool import BED_VALID_TRANSITIONS, BedStatus, BedType, IcuBed, IcuBedPool


class BedInvalidTransitionError(Exception):
    def __init__(self, current: BedStatus, target: BedStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(f"床位非法状态转换: {current.value} -> {target.value}")


class IcuBedPoolService:
    """ICU 床位池服务。"""

    def __init__(self, bed_repo: Any, clock: Any = None) -> None:
        self._repo = bed_repo
        self._clock = clock

    def _now(self) -> datetime:
        if self._clock and hasattr(self._clock, "now"):
            return self._clock.now()
        return datetime.now(UTC)

    async def create_bed(
        self,
        *,
        organization_id: str,
        facility_id: str,
        bed_code: str,
        bed_name: str = "",
        icu_code: str = "",
        icu_name: str = "",
        bed_type: str = "standard",
        has_ventilator: bool = False,
        has_monitor: bool = True,
        has_infusion_pump: bool = False,
        notes: str = "",
    ) -> IcuBed:
        now = self._now()
        bed = IcuBed(
            bed_id=uuid_hex(),
            organization_id=organization_id,
            facility_id=facility_id,
            bed_code=bed_code,
            bed_name=bed_name,
            icu_code=icu_code,
            icu_name=icu_name,
            bed_type=BedType(bed_type),
            status=BedStatus.AVAILABLE,
            has_ventilator=has_ventilator,
            has_monitor=has_monitor,
            has_infusion_pump=has_infusion_pump,
            notes=notes,
            created_at=now,
            updated_at=now,
        )
        await self._repo.save(bed)
        return bed

    async def assign_bed(
        self,
        bed_id: str,
        *,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        patient_name: str = "",
        expected_version: int,
    ) -> IcuBed:
        bed = await self._repo.find_by_id(bed_id, organization_id)
        if bed is None:
            raise ValueError(f"床位不存在: {bed_id}")
        if bed.version != expected_version:
            raise ValueError(f"床位版本冲突: expected=v{expected_version}, actual=v{bed.version}")
        if bed.status != BedStatus.AVAILABLE and bed.status != BedStatus.RESERVED:
            raise BedInvalidTransitionError(bed.status, BedStatus.OCCUPIED)

        now = self._now()
        data = bed.model_dump(mode="python")
        data["status"] = BedStatus.OCCUPIED
        data["patient_id"] = patient_id
        data["encounter_id"] = encounter_id
        data["patient_name"] = patient_name
        data["admitted_at"] = now
        data["version"] = bed.version + 1
        data["updated_at"] = now
        new_bed = IcuBed.model_validate(data)
        await self._repo.save(new_bed)
        return new_bed

    async def release_bed(
        self,
        bed_id: str,
        *,
        organization_id: str,
        expected_version: int,
    ) -> IcuBed:
        bed = await self._repo.find_by_id(bed_id, organization_id)
        if bed is None:
            raise ValueError(f"床位不存在: {bed_id}")
        if bed.version != expected_version:
            raise ValueError(f"床位版本冲突: expected=v{expected_version}, actual=v{bed.version}")

        now = self._now()
        data = bed.model_dump(mode="python")
        data["status"] = BedStatus.CLEANING
        data["patient_id"] = ""
        data["encounter_id"] = ""
        data["patient_name"] = ""
        data["admitted_at"] = None
        data["version"] = bed.version + 1
        data["updated_at"] = now
        new_bed = IcuBed.model_validate(data)
        await self._repo.save(new_bed)
        return new_bed

    async def transition_bed(
        self,
        bed_id: str,
        *,
        organization_id: str,
        target_status: str,
        expected_version: int,
    ) -> IcuBed:
        target = BedStatus(target_status)
        bed = await self._repo.find_by_id(bed_id, organization_id)
        if bed is None:
            raise ValueError(f"床位不存在: {bed_id}")
        if bed.version != expected_version:
            raise ValueError(f"床位版本冲突: expected=v{expected_version}, actual=v{bed.version}")

        allowed = BED_VALID_TRANSITIONS.get(bed.status, set())
        if target not in allowed:
            raise BedInvalidTransitionError(bed.status, target)

        now = self._now()
        data = bed.model_dump(mode="python")
        data["status"] = target
        data["version"] = bed.version + 1
        data["updated_at"] = now
        if target == BedStatus.AVAILABLE:
            data["patient_id"] = ""
            data["encounter_id"] = ""
            data["patient_name"] = ""
            data["admitted_at"] = None
        new_bed = IcuBed.model_validate(data)
        await self._repo.save(new_bed)
        return new_bed

    async def get_bed(self, bed_id: str, organization_id: str) -> IcuBed | None:
        return await self._repo.find_by_id(bed_id, organization_id)

    async def list_beds(
        self,
        organization_id: str,
        icu_code: str,
        *,
        status: str | None = None,
    ) -> list[IcuBed]:
        return await self._repo.list_by_icu(organization_id, icu_code, status=status)

    async def list_available_beds(
        self,
        organization_id: str,
        *,
        icu_code: str | None = None,
        bed_type: str | None = None,
    ) -> list[IcuBed]:
        return await self._repo.list_available(organization_id, icu_code=icu_code, bed_type=bed_type)

    async def get_pool_stats(self, organization_id: str, icu_code: str) -> IcuBedPool:
        return await self._repo.get_pool_stats(organization_id, icu_code)

    async def get_all_pools(self, organization_id: str) -> list[IcuBedPool]:
        return await self._repo.get_all_pools(organization_id)
