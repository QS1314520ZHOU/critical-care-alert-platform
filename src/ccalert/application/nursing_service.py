"""护理评估与记录 Application Service。

负责护理评估的创建、状态流转，以及观察记录和护理措施的管理。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime

from ..application.lifecycle_service import Clock
from ..domain.nursing import (
    AssessmentStatus,
    AssessmentType,
    MeasureCategory,
    NursingAssessment,
    NursingMeasure,
    NursingObservation,
    ObservationType,
    RiskLevel,
)
from ..domain.nursing_repository import (
    NursingAssessmentRepository,
    NursingMeasureRepository,
    NursingObservationRepository,
)


class NursingAssessmentNotFoundError(Exception):
    """评估记录不存在。"""

    def __init__(self, assessment_id: str) -> None:
        self.assessment_id = assessment_id
        super().__init__(f"Nursing assessment not found: {assessment_id}")


class NursingVersionConflictError(Exception):
    """乐观锁版本冲突。"""

    def __init__(self, record_id: str, expected: int, actual: int) -> None:
        self.record_id = record_id
        self.expected = expected
        self.actual = actual
        super().__init__(f"Version conflict for {record_id}: expected {expected}, got {actual}")


@dataclass
class NursingService:
    """护理评估与记录应用服务。"""

    assessment_repo: NursingAssessmentRepository
    observation_repo: NursingObservationRepository
    measure_repo: NursingMeasureRepository
    clock: Clock

    # ------------------------------------------------------------------
    # 评估
    # ------------------------------------------------------------------

    async def create_assessment(
        self,
        *,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        assessment_type: AssessmentType,
        patient_name: str = "",
        bed_code: str = "",
        dept_code: str = "",
        assessed_by: str = "",
        assessed_by_name: str = "",
        score: float | None = None,
        risk_level: RiskLevel | None = None,
        details: dict[str, object] | None = None,
    ) -> NursingAssessment:
        """创建一条护理评估。"""
        now = self.clock.now()
        assessment = NursingAssessment(
            assessment_id=uuid.uuid4().hex,
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            patient_name=patient_name,
            bed_code=bed_code,
            dept_code=dept_code,
            assessment_type=assessment_type,
            status=AssessmentStatus.COMPLETED,
            score=score,
            risk_level=risk_level,
            details=details or {},
            assessed_by=assessed_by,
            assessed_by_name=assessed_by_name,
            assessed_at=now,
            version=1,
            created_at=now,
            updated_at=now,
        )
        await self.assessment_repo.save(assessment)
        return assessment

    async def get_assessment(self, assessment_id: str, organization_id: str) -> NursingAssessment:
        """获取评估详情。"""
        assessment = await self.assessment_repo.find_by_id(assessment_id, organization_id)
        if assessment is None:
            raise NursingAssessmentNotFoundError(assessment_id)
        return assessment

    async def list_patient_assessments(
        self,
        patient_id: str,
        organization_id: str,
        *,
        assessment_type: AssessmentType | None = None,
        status: AssessmentStatus | None = None,
    ) -> list[NursingAssessment]:
        """查询患者评估列表。"""
        return await self.assessment_repo.list_by_patient(
            patient_id,
            organization_id,
            assessment_type=assessment_type,
            status=status,
        )

    async def list_encounter_assessments(
        self,
        encounter_id: str,
        organization_id: str,
    ) -> list[NursingAssessment]:
        """查询就诊评估列表。"""
        return await self.assessment_repo.list_by_encounter(encounter_id, organization_id)

    # ------------------------------------------------------------------
    # 观察记录
    # ------------------------------------------------------------------

    async def record_vital_signs(
        self,
        *,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        observed_at: datetime,
        heart_rate: int | None = None,
        systolic_bp: int | None = None,
        diastolic_bp: int | None = None,
        spo2: int | None = None,
        respiratory_rate: int | None = None,
        temperature: float | None = None,
        recorded_by: str = "",
        recorded_by_name: str = "",
        note: str = "",
    ) -> NursingObservation:
        """记录生命体征。"""
        now = self.clock.now()
        observation = NursingObservation(
            observation_id=uuid.uuid4().hex,
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            observation_type=ObservationType.VITAL_SIGN,
            observed_at=observed_at,
            heart_rate=heart_rate,
            systolic_bp=systolic_bp,
            diastolic_bp=diastolic_bp,
            spo2=spo2,
            respiratory_rate=respiratory_rate,
            temperature=temperature,
            recorded_by=recorded_by,
            recorded_by_name=recorded_by_name,
            note=note,
            version=1,
            created_at=now,
        )
        await self.observation_repo.save(observation)
        return observation

    async def record_intake_output(
        self,
        *,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        observed_at: datetime,
        intake_total_ml: int,
        output_total_ml: int,
        intake_details: dict[str, int] | None = None,
        output_details: dict[str, int] | None = None,
        recorded_by: str = "",
        recorded_by_name: str = "",
        note: str = "",
    ) -> NursingObservation:
        """记录出入量。"""
        now = self.clock.now()
        observation = NursingObservation(
            observation_id=uuid.uuid4().hex,
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            observation_type=ObservationType.INTAKE_OUTPUT,
            observed_at=observed_at,
            intake_total_ml=intake_total_ml,
            output_total_ml=output_total_ml,
            intake_details=intake_details or {},
            output_details=output_details or {},
            recorded_by=recorded_by,
            recorded_by_name=recorded_by_name,
            note=note,
            version=1,
            created_at=now,
        )
        await self.observation_repo.save(observation)
        return observation

    async def record_gcs(
        self,
        *,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        observed_at: datetime,
        gcs_eye: int,
        gcs_verbal: int,
        gcs_motor: int,
        recorded_by: str = "",
        recorded_by_name: str = "",
        note: str = "",
    ) -> NursingObservation:
        """记录 GCS 评分。"""
        now = self.clock.now()
        observation = NursingObservation(
            observation_id=uuid.uuid4().hex,
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            observation_type=ObservationType.GCS,
            observed_at=observed_at,
            gcs_eye=gcs_eye,
            gcs_verbal=gcs_verbal,
            gcs_motor=gcs_motor,
            gcs_total=gcs_eye + gcs_verbal + gcs_motor,
            recorded_by=recorded_by,
            recorded_by_name=recorded_by_name,
            note=note,
            version=1,
            created_at=now,
        )
        await self.observation_repo.save(observation)
        return observation

    async def get_latest_vital_signs(
        self,
        patient_id: str,
        organization_id: str,
        *,
        limit: int = 10,
    ) -> list[NursingObservation]:
        """获取最近的生命体征记录。"""
        return await self.observation_repo.latest_vital_signs(patient_id, organization_id, limit=limit)

    async def list_observations(
        self,
        patient_id: str,
        organization_id: str,
        *,
        observation_type: ObservationType | None = None,
        limit: int = 100,
    ) -> list[NursingObservation]:
        """查询观察记录列表。"""
        return await self.observation_repo.list_by_patient(
            patient_id, organization_id, observation_type=observation_type, limit=limit
        )

    # ------------------------------------------------------------------
    # 护理措施
    # ------------------------------------------------------------------

    async def record_measure(
        self,
        *,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        category: MeasureCategory,
        items: list[str],
        performed_by: str = "",
        performed_by_name: str = "",
    ) -> NursingMeasure:
        """记录护理措施。"""
        now = self.clock.now()
        measure = NursingMeasure(
            measure_id=uuid.uuid4().hex,
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            category=category,
            items=items,
            performed_at=now,
            performed_by=performed_by,
            performed_by_name=performed_by_name,
            version=1,
            created_at=now,
        )
        await self.measure_repo.save(measure)
        return measure

    async def list_measures(
        self,
        encounter_id: str,
        organization_id: str,
    ) -> list[NursingMeasure]:
        """查询护理措施列表。"""
        return await self.measure_repo.list_by_encounter(encounter_id, organization_id)
