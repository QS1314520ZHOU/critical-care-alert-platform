"""Memory-based Perioperative repository implementations."""

from __future__ import annotations

from datetime import date, datetime

from ..domain.perioperative import (
    IntraOpRecord,
    PostOpRecovery,
    PreOpAssessment,
    Surgery,
    SurgeryStatus,
)


class MemorySurgeryRepository:
    """In-memory Surgery repository."""

    def __init__(self) -> None:
        self._store: dict[str, Surgery] = {}

    async def save(self, surgery: Surgery) -> None:
        self._store[surgery.surgery_id] = surgery

    async def find_by_id(self, surgery_id: str, organization_id: str) -> Surgery | None:
        s = self._store.get(surgery_id)
        if s is not None and s.organization_id == organization_id:
            return s
        return None

    async def list_by_date(
        self,
        organization_id: str,
        target_date: date,
        *,
        status: SurgeryStatus | None = None,
    ) -> list[Surgery]:
        results = []
        for s in self._store.values():
            if s.organization_id != organization_id:
                continue
            # Match by scheduled start date
            if s.scheduled_start and s.scheduled_start.date() == target_date and (status is None or s.status == status):
                results.append(s)
        results.sort(key=lambda s: s.scheduled_start or datetime.min)
        return results

    async def list_by_patient(
        self,
        patient_id: str,
        organization_id: str,
    ) -> list[Surgery]:
        return [s for s in self._store.values() if s.patient_id == patient_id and s.organization_id == organization_id]


class MemoryPreOpAssessmentRepository:
    """In-memory PreOpAssessment repository."""

    def __init__(self) -> None:
        self._store: dict[str, PreOpAssessment] = {}

    async def save(self, assessment: PreOpAssessment) -> None:
        self._store[assessment.surgery_id] = assessment

    async def find_by_surgery(self, surgery_id: str, organization_id: str) -> PreOpAssessment | None:
        a = self._store.get(surgery_id)
        if a is not None and a.organization_id == organization_id:
            return a
        return None


class MemoryIntraOpRecordRepository:
    """In-memory IntraOpRecord repository."""

    def __init__(self) -> None:
        self._store: dict[str, IntraOpRecord] = {}

    async def save(self, record: IntraOpRecord) -> None:
        self._store[record.surgery_id] = record

    async def find_by_surgery(self, surgery_id: str, organization_id: str) -> IntraOpRecord | None:
        r = self._store.get(surgery_id)
        if r is not None and r.organization_id == organization_id:
            return r
        return None


class MemoryPostOpRecoveryRepository:
    """In-memory PostOpRecovery repository."""

    def __init__(self) -> None:
        self._store: dict[str, PostOpRecovery] = {}

    async def save(self, recovery: PostOpRecovery) -> None:
        self._store[recovery.surgery_id] = recovery

    async def find_by_surgery(self, surgery_id: str, organization_id: str) -> PostOpRecovery | None:
        r = self._store.get(surgery_id)
        if r is not None and r.organization_id == organization_id:
            return r
        return None
