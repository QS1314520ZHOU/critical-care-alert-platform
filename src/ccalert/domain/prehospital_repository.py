"""院前急救 Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .prehospital import PrehospitalCase, PrehospitalCaseStatus


@runtime_checkable
class PrehospitalCaseRepository(Protocol):
    """院前急救病例持久化。"""

    async def save(self, case: PrehospitalCase) -> None: ...

    async def find_by_id(self, case_id: str, organization_id: str) -> PrehospitalCase | None: ...

    async def list_active(
        self,
        organization_id: str,
        *,
        status: PrehospitalCaseStatus | None = None,
        limit: int = 100,
    ) -> list[PrehospitalCase]: ...

    async def count_active(self, organization_id: str) -> int: ...

    async def count_arriving_soon(self, organization_id: str, within_minutes: int = 5) -> int: ...
