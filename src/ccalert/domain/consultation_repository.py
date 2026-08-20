"""危急会诊 Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .consultation import ConsultationRequest, ConsultationTimelineEntry


@runtime_checkable
class ConsultationRepository(Protocol):
    """会诊请求持久化。"""

    async def save(self, request: ConsultationRequest) -> None: ...

    async def find_by_id(self, consultation_id: str, organization_id: str) -> ConsultationRequest | None: ...

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        target_dept: str | None = None,
        severity: str | None = None,
        limit: int = 100,
    ) -> list[ConsultationRequest]: ...

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[ConsultationRequest]: ...

    async def list_by_event(self, event_id: str) -> list[ConsultationRequest]: ...

    async def count_active(self, organization_id: str) -> int: ...

    async def count_by_status(self, organization_id: str) -> dict[str, int]: ...


@runtime_checkable
class ConsultationTimelineRepository(Protocol):
    """会诊时间轴持久化。"""

    async def append(self, entry: ConsultationTimelineEntry) -> None: ...

    async def list_by_consultation(self, consultation_id: str) -> list[ConsultationTimelineEntry]: ...
