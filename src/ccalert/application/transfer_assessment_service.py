"""转运评估应用服务。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.transfer_assessment import (
    ASSESSMENT_VALID_TRANSITIONS,
    AssessmentStatus,
    TransferAssessment,
    TransferAssessmentTimelineEntry,
    TransferRiskLevel,
    TransferType,
    calculate_risk_level,
    calculate_total_score,
)


class AssessmentInvalidTransitionError(Exception):
    def __init__(self, current: AssessmentStatus, target: AssessmentStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(f"评估非法状态转换: {current.value} -> {target.value}")


class AssessmentOptimisticLockError(Exception):
    def __init__(self, assessment_id: str, expected: int, actual: int) -> None:
        super().__init__(f"评估乐观锁冲突: {assessment_id}, expected=v{expected}, actual=v{actual}")


class TransferAssessmentService:
    """转运评估服务。"""

    def __init__(
        self,
        assessment_repo: Any,
        assessment_timeline_repo: Any,
        clock: Any = None,
    ) -> None:
        self._repo = assessment_repo
        self._timeline_repo = assessment_timeline_repo
        self._clock = clock

    def _now(self) -> datetime:
        if self._clock and hasattr(self._clock, "now"):
            return self._clock.now()
        return datetime.now(UTC)

    async def create_assessment(
        self,
        *,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
        patient_name: str = "",
        patient_age: int = 0,
        patient_gender: str = "",
        bed_code: str = "",
        dept_code: str = "",
        dept_name: str = "",
        diagnosis: str = "",
        transfer_type: str = "intra_hospital",
        source_location: str = "",
        destination_location: str = "",
        transfer_reason: str = "",
        vital_signs_score: int = 10,
        respiratory_score: int = 10,
        circulatory_score: int = 10,
        neurological_score: int = 10,
        medication_score: int = 10,
        equipment_score: int = 10,
        required_equipment: list[str] | None = None,
        required_personnel: list[str] | None = None,
        notes: str = "",
        assessor_id: str = "",
        assessor_name: str = "",
        event_id: str = "",
        consultation_id: str = "",
    ) -> TransferAssessment:
        now = self._now()
        total = calculate_total_score(
            vital_signs_score,
            respiratory_score,
            circulatory_score,
            neurological_score,
            medication_score,
            equipment_score,
        )
        risk_level = calculate_risk_level(total)
        is_transferable = risk_level != TransferRiskLevel.CRITICAL

        assessment = TransferAssessment(
            assessment_id=uuid_hex(),
            organization_id=organization_id,
            facility_id=facility_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            bed_code=bed_code,
            dept_code=dept_code,
            dept_name=dept_name,
            diagnosis=diagnosis,
            transfer_type=TransferType(transfer_type),
            source_location=source_location,
            destination_location=destination_location,
            transfer_reason=transfer_reason,
            vital_signs_score=vital_signs_score,
            respiratory_score=respiratory_score,
            circulatory_score=circulatory_score,
            neurological_score=neurological_score,
            medication_score=medication_score,
            equipment_score=equipment_score,
            total_score=total,
            risk_level=risk_level,
            is_transferable=is_transferable,
            required_equipment=required_equipment or [],
            required_personnel=required_personnel or [],
            notes=notes,
            assessor_id=assessor_id,
            assessor_name=assessor_name,
            assessed_at=now,
            event_id=event_id,
            consultation_id=consultation_id,
            status=AssessmentStatus.DRAFT,
            created_at=now,
            updated_at=now,
        )
        await self._repo.save(assessment)

        await self._timeline_repo.append(
            TransferAssessmentTimelineEntry(
                entry_id=uuid_hex(),
                assessment_id=assessment.assessment_id,
                status=AssessmentStatus.DRAFT,
                actor_id=assessor_id,
                actor_name=assessor_name,
                timestamp=now,
                note=f"转运评估已创建: 风险等级={risk_level.value}, 总分={total}",
            )
        )
        return assessment

    async def transition(
        self,
        assessment_id: str,
        *,
        organization_id: str,
        target_status: str,
        actor_id: str,
        actor_name: str = "",
        note: str = "",
        expected_version: int,
        review_notes: str = "",
    ) -> TransferAssessment:
        target = AssessmentStatus(target_status)

        assessment = await self._repo.find_by_id(assessment_id, organization_id)
        if assessment is None:
            raise ValueError(f"转运评估不存在: {assessment_id}")

        if assessment.version != expected_version:
            raise AssessmentOptimisticLockError(assessment_id, expected_version, assessment.version)

        allowed = ASSESSMENT_VALID_TRANSITIONS.get(assessment.status, set())
        if target not in allowed:
            raise AssessmentInvalidTransitionError(assessment.status, target)

        now = self._now()
        data = assessment.model_dump(mode="python")
        data["status"] = target
        data["version"] = assessment.version + 1
        data["updated_at"] = now

        if target == AssessmentStatus.SUBMITTED:
            data["assessed_at"] = now
        elif target in (AssessmentStatus.REVIEWED, AssessmentStatus.APPROVED, AssessmentStatus.REJECTED):
            data["reviewer_id"] = actor_id
            data["reviewer_name"] = actor_name
            data["reviewed_at"] = now
            data["review_notes"] = review_notes

        new_assessment = TransferAssessment.model_validate(data)
        await self._repo.save(new_assessment)

        await self._timeline_repo.append(
            TransferAssessmentTimelineEntry(
                entry_id=uuid_hex(),
                assessment_id=assessment_id,
                status=target,
                actor_id=actor_id,
                actor_name=actor_name,
                timestamp=now,
                note=note or f"状态变更: {assessment.status.value} -> {target.value}",
            )
        )
        return new_assessment

    async def get_assessment(self, assessment_id: str, organization_id: str) -> TransferAssessment | None:
        return await self._repo.find_by_id(assessment_id, organization_id)

    async def list_by_patient(self, organization_id: str, patient_id: str) -> list[TransferAssessment]:
        return await self._repo.list_by_patient(organization_id, patient_id)

    async def list_pending_review(self, organization_id: str) -> list[TransferAssessment]:
        return await self._repo.list_pending_review(organization_id)

    async def get_timeline(self, assessment_id: str) -> list[TransferAssessmentTimelineEntry]:
        return await self._timeline_repo.list_by_assessment(assessment_id)

    async def get_stats(self, organization_id: str) -> dict[str, Any]:
        counts = await self._repo.count_by_status(organization_id)
        return {
            "total_count": sum(counts.values()),
            "draft_count": counts.get("draft", 0),
            "submitted_count": counts.get("submitted", 0),
            "reviewed_count": counts.get("reviewed", 0),
            "approved_count": counts.get("approved", 0),
            "rejected_count": counts.get("rejected", 0),
        }
