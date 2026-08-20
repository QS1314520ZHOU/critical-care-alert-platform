"""转运评估 Repository 协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from .transfer_assessment import TransferAssessment, TransferAssessmentTimelineEntry


@runtime_checkable
class TransferAssessmentRepository(Protocol):
    """转运评估持久化。"""

    async def save(self, assessment: TransferAssessment) -> None: ...

    async def find_by_id(self, assessment_id: str, organization_id: str) -> TransferAssessment | None: ...

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[TransferAssessment]: ...

    async def list_pending_review(self, organization_id: str) -> list[TransferAssessment]: ...

    async def count_by_status(self, organization_id: str) -> dict[str, int]: ...


@runtime_checkable
class TransferAssessmentTimelineRepository(Protocol):
    """转运评估时间轴持久化。"""

    async def append(self, entry: TransferAssessmentTimelineEntry) -> None: ...

    async def list_by_assessment(self, assessment_id: str) -> list[TransferAssessmentTimelineEntry]: ...
