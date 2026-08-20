"""Memory-based Tele-ICU repository implementations."""

from __future__ import annotations

from ..domain.tele_icu import (
    CrossFacilityTransfer,
    FacilityStatus,
    TeleIcuConsult,
    TeleIcuConsultStatus,
    TransferStatus,
)


class MemoryTeleIcuConsultRepository:
    """In-memory TeleIcuConsult repository."""

    def __init__(self) -> None:
        self._store: dict[str, TeleIcuConsult] = {}

    async def save(self, consult: TeleIcuConsult) -> None:
        self._store[consult.consult_id] = consult

    async def find_by_id(self, consult_id: str, organization_id: str) -> TeleIcuConsult | None:
        c = self._store.get(consult_id)
        if c is not None and c.organization_id == organization_id:
            return c
        return None

    async def list_consults(
        self,
        organization_id: str,
        *,
        facility_id: str | None = None,
        status: TeleIcuConsultStatus | None = None,
        limit: int = 100,
    ) -> list[TeleIcuConsult]:
        results = [c for c in self._store.values() if c.organization_id == organization_id]
        if facility_id is not None:
            results = [
                c for c in results if c.requesting_facility_id == facility_id or c.receiving_facility_id == facility_id
            ]
        if status is not None:
            results = [c for c in results if c.status == status]
        results.sort(key=lambda c: c.created_at or c.requested_at, reverse=True)
        return results[:limit]


class MemoryCrossFacilityTransferRepository:
    """In-memory CrossFacilityTransfer repository."""

    def __init__(self) -> None:
        self._store: dict[str, CrossFacilityTransfer] = {}

    async def save(self, transfer: CrossFacilityTransfer) -> None:
        self._store[transfer.transfer_id] = transfer

    async def find_by_id(self, transfer_id: str, organization_id: str) -> CrossFacilityTransfer | None:
        t = self._store.get(transfer_id)
        if t is not None and t.organization_id == organization_id:
            return t
        return None

    async def list_transfers(
        self,
        organization_id: str,
        *,
        facility_id: str | None = None,
        status: TransferStatus | None = None,
        limit: int = 100,
    ) -> list[CrossFacilityTransfer]:
        results = [t for t in self._store.values() if t.organization_id == organization_id]
        if facility_id is not None:
            results = [t for t in results if t.from_facility_id == facility_id or t.to_facility_id == facility_id]
        if status is not None:
            results = [t for t in results if t.status == status]
        results.sort(key=lambda t: t.created_at or t.requested_at, reverse=True)
        return results[:limit]


class MemoryFacilityStatusRepository:
    """In-memory FacilityStatus repository."""

    def __init__(self) -> None:
        self._store: dict[str, FacilityStatus] = {}

    async def save(self, status: FacilityStatus) -> None:
        self._store[status.facility_id] = status

    async def find_by_id(self, facility_id: str, organization_id: str) -> FacilityStatus | None:
        s = self._store.get(facility_id)
        # FacilityStatus doesn't have organization_id in current model
        if s is not None:
            return s
        return None

    async def list_facilities(self, organization_id: str) -> list[FacilityStatus]:
        return list(self._store.values())
