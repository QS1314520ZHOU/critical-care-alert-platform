"""Memory Consultation Repository 实现。"""

from __future__ import annotations

from ..domain.consultation import (
    ConsultationRequest,
    ConsultationStatus,
    ConsultationTimelineEntry,
)


class MemoryConsultationRepository:
    """内存会诊请求仓库。"""

    def __init__(self) -> None:
        self._requests: dict[str, ConsultationRequest] = {}

    async def save(self, request: ConsultationRequest) -> None:
        self._requests[request.consultation_id] = request

    async def find_by_id(self, consultation_id: str, organization_id: str) -> ConsultationRequest | None:
        req = self._requests.get(consultation_id)
        if req and req.organization_id == organization_id:
            return req
        return None

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        target_dept: str | None = None,
        severity: str | None = None,
        limit: int = 100,
    ) -> list[ConsultationRequest]:
        terminal = {
            ConsultationStatus.COMPLETED,
            ConsultationStatus.REJECTED,
            ConsultationStatus.CANCELLED,
        }
        results: list[ConsultationRequest] = []
        for req in self._requests.values():
            if req.organization_id != organization_id:
                continue
            if req.status in terminal:
                continue
            if dept_code and req.dept_code != dept_code:
                continue
            if target_dept and req.target_dept != target_dept:
                continue
            if severity and req.severity.value != severity:
                continue
            results.append(req)
            if len(results) >= limit:
                break
        return results

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[ConsultationRequest]:
        return [
            r for r in self._requests.values() if r.organization_id == organization_id and r.patient_id == patient_id
        ]

    async def list_by_event(self, event_id: str) -> list[ConsultationRequest]:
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


class MemoryConsultationTimelineRepository:
    """内存会诊时间轴仓库。"""

    def __init__(self) -> None:
        self._entries: dict[str, list[ConsultationTimelineEntry]] = {}

    async def append(self, entry: ConsultationTimelineEntry) -> None:
        self._entries.setdefault(entry.consultation_id, []).append(entry)

    async def list_by_consultation(self, consultation_id: str) -> list[ConsultationTimelineEntry]:
        return list(self._entries.get(consultation_id, []))
