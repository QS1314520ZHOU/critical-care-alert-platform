"""ICU 床位池 Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .icu_bed_pool import IcuBed, IcuBedPool


@runtime_checkable
class IcuBedRepository(Protocol):
    """ICU 床位持久化。"""

    async def save(self, bed: IcuBed) -> None: ...

    async def find_by_id(self, bed_id: str, organization_id: str) -> IcuBed | None: ...

    async def find_by_code(self, organization_id: str, bed_code: str) -> IcuBed | None: ...

    async def list_by_icu(
        self,
        organization_id: str,
        icu_code: str,
        *,
        status: str | None = None,
    ) -> list[IcuBed]: ...

    async def list_available(
        self,
        organization_id: str,
        *,
        icu_code: str | None = None,
        bed_type: str | None = None,
    ) -> list[IcuBed]: ...

    async def get_pool_stats(self, organization_id: str, icu_code: str) -> IcuBedPool: ...

    async def get_all_pools(self, organization_id: str) -> list[IcuBedPool]: ...
