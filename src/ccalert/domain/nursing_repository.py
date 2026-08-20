"""护理评估与记录 Repository 协议。"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from .nursing import (
    AssessmentStatus,
    AssessmentType,
    NursingAssessment,
    NursingMeasure,
    NursingObservation,
    ObservationType,
)


@runtime_checkable
class NursingAssessmentRepository(Protocol):
    """护理评估持久化。"""

    async def save(self, assessment: NursingAssessment) -> None: ...

    async def find_by_id(self, assessment_id: str, organization_id: str) -> NursingAssessment | None: ...

    async def list_by_patient(
        self,
        patient_id: str,
        organization_id: str,
        *,
        assessment_type: AssessmentType | None = None,
        status: AssessmentStatus | None = None,
    ) -> list[NursingAssessment]: ...

    async def list_by_encounter(
        self,
        encounter_id: str,
        organization_id: str,
    ) -> list[NursingAssessment]: ...


@runtime_checkable
class NursingObservationRepository(Protocol):
    """护理观察持久化。"""

    async def save(self, observation: NursingObservation) -> None: ...

    async def list_by_patient(
        self,
        patient_id: str,
        organization_id: str,
        *,
        observation_type: ObservationType | None = None,
        since: datetime | None = None,
        limit: int = 100,
    ) -> list[NursingObservation]: ...

    async def latest_vital_signs(
        self,
        patient_id: str,
        organization_id: str,
        *,
        limit: int = 10,
    ) -> list[NursingObservation]: ...


@runtime_checkable
class NursingMeasureRepository(Protocol):
    """护理措施持久化。"""

    async def save(self, measure: NursingMeasure) -> None: ...

    async def list_by_encounter(
        self,
        encounter_id: str,
        organization_id: str,
    ) -> list[NursingMeasure]: ...
