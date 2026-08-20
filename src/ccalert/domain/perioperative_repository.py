"""围术期 Repository 协议。"""

from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from .perioperative import (
    IntraOpRecord,
    PostOpRecovery,
    PreOpAssessment,
    Surgery,
    SurgeryStatus,
)


@runtime_checkable
class SurgeryRepository(Protocol):
    """手术记录持久化。"""

    async def save(self, surgery: Surgery) -> None: ...

    async def find_by_id(self, surgery_id: str, organization_id: str) -> Surgery | None: ...

    async def list_by_date(
        self,
        organization_id: str,
        target_date: date,
        *,
        status: SurgeryStatus | None = None,
    ) -> list[Surgery]: ...

    async def list_by_patient(
        self,
        patient_id: str,
        organization_id: str,
    ) -> list[Surgery]: ...


@runtime_checkable
class PreOpAssessmentRepository(Protocol):
    """术前评估持久化。"""

    async def save(self, assessment: PreOpAssessment) -> None: ...

    async def find_by_surgery(self, surgery_id: str, organization_id: str) -> PreOpAssessment | None: ...


@runtime_checkable
class IntraOpRecordRepository(Protocol):
    """术中记录持久化。"""

    async def save(self, record: IntraOpRecord) -> None: ...

    async def find_by_surgery(self, surgery_id: str, organization_id: str) -> IntraOpRecord | None: ...


@runtime_checkable
class PostOpRecoveryRepository(Protocol):
    """术后转归持久化。"""

    async def save(self, recovery: PostOpRecovery) -> None: ...

    async def find_by_surgery(self, surgery_id: str, organization_id: str) -> PostOpRecovery | None: ...
