"""Memory-based Prehospital repository implementations."""

from __future__ import annotations

from ..domain.prehospital import PrehospitalCase, PrehospitalCaseStatus


class MemoryPrehospitalCaseRepository:
    """In-memory PrehospitalCase repository."""

    def __init__(self) -> None:
        self._store: dict[str, PrehospitalCase] = {}

    async def save(self, case: PrehospitalCase) -> None:
        self._store[case.case_id] = case

    async def find_by_id(self, case_id: str, organization_id: str) -> PrehospitalCase | None:
        c = self._store.get(case_id)
        if c is not None and c.organization_id == organization_id:
            return c
        return None

    async def list_active(
        self,
        organization_id: str,
        *,
        status: PrehospitalCaseStatus | None = None,
        limit: int = 100,
    ) -> list[PrehospitalCase]:
        results = [c for c in self._store.values() if c.organization_id == organization_id]
        if status is not None:
            results = [c for c in results if c.status == status]
        results.sort(key=lambda c: c.created_at or c.dispatched_at, reverse=True)
        return results[:limit]

    async def count_active(self, organization_id: str) -> int:
        terminal = {PrehospitalCaseStatus.COMPLETED, PrehospitalCaseStatus.CANCELLED}
        return sum(1 for c in self._store.values() if c.organization_id == organization_id and c.status not in terminal)

    async def count_arriving_soon(self, organization_id: str, within_minutes: int = 5) -> int:
        return sum(
            1
            for c in self._store.values()
            if c.organization_id == organization_id
            and c.status in {PrehospitalCaseStatus.EN_ROUTE, PrehospitalCaseStatus.ARRIVING}
            and c.eta_minutes <= within_minutes
        )
