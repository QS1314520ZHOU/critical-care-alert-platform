"""Memory-based Nursing repository implementations."""

from __future__ import annotations

from datetime import datetime

from ..domain.nursing import (
    AssessmentStatus,
    AssessmentType,
    NursingAssessment,
    NursingMeasure,
    NursingObservation,
    ObservationType,
)


class MemoryNursingAssessmentRepository:
    """In-memory NursingAssessment repository."""

    def __init__(self) -> None:
        self._store: dict[str, NursingAssessment] = {}

    async def save(self, assessment: NursingAssessment) -> None:
        self._store[assessment.assessment_id] = assessment

    async def find_by_id(self, assessment_id: str, organization_id: str) -> NursingAssessment | None:
        a = self._store.get(assessment_id)
        if a is not None and a.organization_id == organization_id:
            return a
        return None

    async def list_by_patient(
        self,
        patient_id: str,
        organization_id: str,
        *,
        assessment_type: AssessmentType | None = None,
        status: AssessmentStatus | None = None,
    ) -> list[NursingAssessment]:
        results = [
            a for a in self._store.values() if a.patient_id == patient_id and a.organization_id == organization_id
        ]
        if assessment_type is not None:
            results = [a for a in results if a.assessment_type == assessment_type]
        if status is not None:
            results = [a for a in results if a.status == status]
        return results

    async def list_by_encounter(
        self,
        encounter_id: str,
        organization_id: str,
    ) -> list[NursingAssessment]:
        return [
            a for a in self._store.values() if a.encounter_id == encounter_id and a.organization_id == organization_id
        ]


class MemoryNursingObservationRepository:
    """In-memory NursingObservation repository."""

    def __init__(self) -> None:
        self._store: dict[str, NursingObservation] = {}

    async def save(self, observation: NursingObservation) -> None:
        self._store[observation.observation_id] = observation

    async def list_by_patient(
        self,
        patient_id: str,
        organization_id: str,
        *,
        observation_type: ObservationType | None = None,
        since: datetime | None = None,
        limit: int = 100,
    ) -> list[NursingObservation]:
        results = [
            o for o in self._store.values() if o.patient_id == patient_id and o.organization_id == organization_id
        ]
        if observation_type is not None:
            results = [o for o in results if o.observation_type == observation_type]
        if since is not None:
            results = [o for o in results if o.observed_at >= since]
        results.sort(key=lambda o: o.observed_at, reverse=True)
        return results[:limit]

    async def latest_vital_signs(
        self,
        patient_id: str,
        organization_id: str,
        *,
        limit: int = 10,
    ) -> list[NursingObservation]:
        results = [
            o
            for o in self._store.values()
            if o.patient_id == patient_id
            and o.organization_id == organization_id
            and o.observation_type == ObservationType.VITAL_SIGN
        ]
        results.sort(key=lambda o: o.observed_at, reverse=True)
        return results[:limit]


class MemoryNursingMeasureRepository:
    """In-memory NursingMeasure repository."""

    def __init__(self) -> None:
        self._store: dict[str, NursingMeasure] = {}

    async def save(self, measure: NursingMeasure) -> None:
        self._store[measure.measure_id] = measure

    async def list_by_encounter(
        self,
        encounter_id: str,
        organization_id: str,
    ) -> list[NursingMeasure]:
        return [
            m for m in self._store.values() if m.encounter_id == encounter_id and m.organization_id == organization_id
        ]
