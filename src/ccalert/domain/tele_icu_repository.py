"""Tele-ICU Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .tele_icu import (
    CrossFacilityTransfer,
    FacilityStatus,
    TeleIcuConsult,
    TeleIcuConsultStatus,
    TransferStatus,
)


@runtime_checkable
class TeleIcuConsultRepository(Protocol):
    """远程会诊持久化。"""

    async def save(self, consult: TeleIcuConsult) -> None: ...

    async def find_by_id(self, consult_id: str, organization_id: str) -> TeleIcuConsult | None: ...

    async def list_consults(
        self,
        organization_id: str,
        *,
        facility_id: str | None = None,
        status: TeleIcuConsultStatus | None = None,
        limit: int = 100,
    ) -> list[TeleIcuConsult]: ...


@runtime_checkable
class CrossFacilityTransferRepository(Protocol):
    """跨院转诊持久化。"""

    async def save(self, transfer: CrossFacilityTransfer) -> None: ...

    async def find_by_id(self, transfer_id: str, organization_id: str) -> CrossFacilityTransfer | None: ...

    async def list_transfers(
        self,
        organization_id: str,
        *,
        facility_id: str | None = None,
        status: TransferStatus | None = None,
        limit: int = 100,
    ) -> list[CrossFacilityTransfer]: ...


@runtime_checkable
class FacilityStatusRepository(Protocol):
    """院区状态持久化。"""

    async def save(self, status: FacilityStatus) -> None: ...

    async def find_by_id(self, facility_id: str, organization_id: str) -> FacilityStatus | None: ...

    async def list_facilities(self, organization_id: str) -> list[FacilityStatus]: ...
