"""Memory Transfer Assessment Repository 实现。"""

from __future__ import annotations

from ..domain.transfer_assessment import (
    AssessmentStatus,
    TransferAssessment,
    TransferAssessmentTimelineEntry,
)


class MemoryTransferAssessmentRepository:
    """内存转运评估仓库。"""

    def __init__(self) -> None:
        self._assessments: dict[str, TransferAssessment] = {}

    async def save(self, assessment: TransferAssessment) -> None:
        self._assessments[assessment.assessment_id] = assessment

    async def find_by_id(self, assessment_id: str, organization_id: str) -> TransferAssessment | None:
        a = self._assessments.get(assessment_id)
        if a and a.organization_id == organization_id:
            return a
        return None

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[TransferAssessment]:
        return [
            a for a in self._assessments.values() if a.organization_id == organization_id and a.patient_id == patient_id
        ]

    async def list_pending_review(self, organization_id: str) -> list[TransferAssessment]:
        return [
            a
            for a in self._assessments.values()
            if a.organization_id == organization_id and a.status == AssessmentStatus.SUBMITTED
        ]

    async def count_by_status(self, organization_id: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for a in self._assessments.values():
            if a.organization_id != organization_id:
                continue
            status_val = a.status.value
            counts[status_val] = counts.get(status_val, 0) + 1
        return counts


class MemoryTransferAssessmentTimelineRepository:
    """内存转运评估时间轴仓库。"""

    def __init__(self) -> None:
        self._entries: dict[str, list[TransferAssessmentTimelineEntry]] = {}

    async def append(self, entry: TransferAssessmentTimelineEntry) -> None:
        self._entries.setdefault(entry.assessment_id, []).append(entry)

    async def list_by_assessment(self, assessment_id: str) -> list[TransferAssessmentTimelineEntry]:
        return list(self._entries.get(assessment_id, []))
