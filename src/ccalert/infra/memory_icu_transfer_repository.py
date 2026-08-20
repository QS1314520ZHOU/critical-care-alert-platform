"""Memory ICU Transfer Repository 实现。"""

from __future__ import annotations

from ..domain.icu_transfer import (
    IcuTransferRequest,
    IcuTransferStatus,
    IcuTransferTimelineEntry,
)


class MemoryIcuTransferRepository:
    """内存 ICU 转入仓库。"""

    def __init__(self) -> None:
        self._requests: dict[str, IcuTransferRequest] = {}

    async def save(self, request: IcuTransferRequest) -> None:
        self._requests[request.transfer_id] = request

    async def find_by_id(self, transfer_id: str, organization_id: str) -> IcuTransferRequest | None:
        req = self._requests.get(transfer_id)
        if req and req.organization_id == organization_id:
            return req
        return None

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        target_icu_code: str | None = None,
        transfer_type: str | None = None,
        limit: int = 100,
    ) -> list[IcuTransferRequest]:
        terminal = {
            IcuTransferStatus.ADMITTED,
            IcuTransferStatus.REJECTED,
            IcuTransferStatus.CANCELLED,
        }
        results: list[IcuTransferRequest] = []
        for req in self._requests.values():
            if req.organization_id != organization_id:
                continue
            if req.status in terminal:
                continue
            if dept_code and req.dept_code != dept_code:
                continue
            if target_icu_code and req.target_icu_code != target_icu_code:
                continue
            if transfer_type and req.transfer_type.value != transfer_type:
                continue
            results.append(req)
            if len(results) >= limit:
                break
        return results

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[IcuTransferRequest]:
        return [
            r for r in self._requests.values() if r.organization_id == organization_id and r.patient_id == patient_id
        ]

    async def list_by_event(self, event_id: str) -> list[IcuTransferRequest]:
        return [r for r in self._requests.values() if r.event_id == event_id]

    async def count_active(self, organization_id: str) -> int:
        return len(await self.list_active(organization_id))

    async def count_by_status(self, organization_id: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for req in self._requests.values():
            if req.organization_id != organization_id:
                continue
            status_val = req.status.value
            counts[status_val] = counts.get(status_val, 0) + 1
        return counts


class MemoryIcuTransferTimelineRepository:
    """内存 ICU 转入时间轴仓库。"""

    def __init__(self) -> None:
        self._entries: dict[str, list[IcuTransferTimelineEntry]] = {}

    async def append(self, entry: IcuTransferTimelineEntry) -> None:
        self._entries.setdefault(entry.transfer_id, []).append(entry)

    async def list_by_transfer(self, transfer_id: str) -> list[IcuTransferTimelineEntry]:
        return list(self._entries.get(transfer_id, []))
