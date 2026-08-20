"""ICU 转入 Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .icu_transfer import IcuTransferRequest, IcuTransferTimelineEntry


@runtime_checkable
class IcuTransferRepository(Protocol):
    """ICU 转入请求持久化。"""

    async def save(self, request: IcuTransferRequest) -> None: ...

    async def find_by_id(self, transfer_id: str, organization_id: str) -> IcuTransferRequest | None: ...

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        target_icu_code: str | None = None,
        transfer_type: str | None = None,
        limit: int = 100,
    ) -> list[IcuTransferRequest]: ...

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[IcuTransferRequest]: ...

    async def list_by_event(self, event_id: str) -> list[IcuTransferRequest]: ...

    async def count_active(self, organization_id: str) -> int: ...

    async def count_by_status(self, organization_id: str) -> dict[str, int]: ...


@runtime_checkable
class IcuTransferTimelineRepository(Protocol):
    """ICU 转入时间轴持久化。"""

    async def append(self, entry: IcuTransferTimelineEntry) -> None: ...

    async def list_by_transfer(self, transfer_id: str) -> list[IcuTransferTimelineEntry]: ...
