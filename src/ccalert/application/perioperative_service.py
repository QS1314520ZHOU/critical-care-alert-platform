"""围术期与手麻协同 Application Service。

负责手术排程、术前评估、术中记录和术后转归的管理。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime

from ..application.lifecycle_service import Clock
from ..domain.perioperative import (
    AnesthesiaType,
    ASAGrade,
    IntraOpRecord,
    IntraOpVitalSign,
    PostOpRecovery,
    PreOpAssessment,
    RecoveryPhase,
    RiskLevel,
    Surgery,
    SurgeryStatus,
    SurgeryTeamMember,
)
from ..domain.perioperative_repository import (
    IntraOpRecordRepository,
    PostOpRecoveryRepository,
    PreOpAssessmentRepository,
    SurgeryRepository,
)


class SurgeryNotFoundError(Exception):
    """手术记录不存在。"""

    def __init__(self, surgery_id: str) -> None:
        self.surgery_id = surgery_id
        super().__init__(f"Surgery not found: {surgery_id}")


class PreOpAssessmentExistsError(Exception):
    """术前评估已存在。"""

    def __init__(self, surgery_id: str) -> None:
        self.surgery_id = surgery_id
        super().__init__(f"Pre-op assessment already exists for surgery: {surgery_id}")


@dataclass
class PerioperativeService:
    """围术期与手麻协同应用服务。"""

    surgery_repo: SurgeryRepository
    preop_repo: PreOpAssessmentRepository
    intraop_repo: IntraOpRecordRepository
    postop_repo: PostOpRecoveryRepository
    clock: Clock

    # ------------------------------------------------------------------
    # 手术排程
    # ------------------------------------------------------------------

    async def schedule_surgery(
        self,
        *,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        surgery_name: str,
        or_room: str,
        scheduled_start: datetime,
        scheduled_end: datetime,
        anesthesia_type: AnesthesiaType = AnesthesiaType.GENERAL,
        patient_name: str = "",
        patient_age: int = 0,
        patient_gender: str = "",
        bed_code: str = "",
        surgery_type: str = "",
        surgeon_id: str = "",
        surgeon_name: str = "",
        anesthesiologist_id: str = "",
        anesthesiologist_name: str = "",
        bleeding_risk: RiskLevel = RiskLevel.LOW,
        risk_notes: str = "",
    ) -> Surgery:
        """排程一台手术。"""
        now = self.clock.now()
        surgery = Surgery(
            surgery_id=uuid.uuid4().hex,
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            bed_code=bed_code,
            surgery_name=surgery_name,
            surgery_type=surgery_type,
            or_room=or_room,
            scheduled_start=scheduled_start,
            scheduled_end=scheduled_end,
            anesthesia_type=anesthesia_type,
            status=SurgeryStatus.SCHEDULED,
            version=1,
            surgeon_id=surgeon_id,
            surgeon_name=surgeon_name,
            anesthesiologist_id=anesthesiologist_id,
            anesthesiologist_name=anesthesiologist_name,
            bleeding_risk=bleeding_risk,
            risk_notes=risk_notes,
            created_at=now,
            updated_at=now,
        )
        await self.surgery_repo.save(surgery)
        return surgery

    async def get_surgery(self, surgery_id: str, organization_id: str) -> Surgery:
        """获取手术详情。"""
        surgery = await self.surgery_repo.find_by_id(surgery_id, organization_id)
        if surgery is None:
            raise SurgeryNotFoundError(surgery_id)
        return surgery

    async def list_surgeries_by_date(
        self,
        organization_id: str,
        target_date: date,
        *,
        status: SurgeryStatus | None = None,
    ) -> list[Surgery]:
        """按日期查询手术列表。"""
        return await self.surgery_repo.list_by_date(organization_id, target_date, status=status)

    async def transition_surgery(
        self,
        surgery_id: str,
        organization_id: str,
        target_status: SurgeryStatus,
        *,
        expected_version: int,
    ) -> Surgery:
        """手术状态转换。"""
        surgery = await self.surgery_repo.find_by_id(surgery_id, organization_id)
        if surgery is None:
            raise SurgeryNotFoundError(surgery_id)

        now = self.clock.now()
        update: dict[str, object] = {
            "status": target_status,
            "version": surgery.version + 1,
            "updated_at": now,
        }
        if target_status == SurgeryStatus.IN_PROGRESS:
            update["actual_start"] = now
        elif target_status == SurgeryStatus.COMPLETED:
            update["actual_end"] = now

        new_surgery = surgery.model_copy(update=update)
        await self.surgery_repo.save(new_surgery)
        return new_surgery

    async def add_team_member(
        self,
        surgery_id: str,
        organization_id: str,
        actor_id: str,
        name: str,
        role: str,
    ) -> Surgery:
        """添加团队成员。"""
        surgery = await self.surgery_repo.find_by_id(surgery_id, organization_id)
        if surgery is None:
            raise SurgeryNotFoundError(surgery_id)

        member = SurgeryTeamMember(actor_id=actor_id, name=name, role=role)
        new_members = list(surgery.team_members) + [member]
        new_surgery = surgery.model_copy(update={"team_members": new_members, "updated_at": self.clock.now()})
        await self.surgery_repo.save(new_surgery)
        return new_surgery

    # ------------------------------------------------------------------
    # 术前评估
    # ------------------------------------------------------------------

    async def create_preop_assessment(
        self,
        *,
        organization_id: str,
        surgery_id: str,
        asa_grade: ASAGrade,
        cardiac_function: str = "",
        lee_score: int = 0,
        lee_risk: RiskLevel = RiskLevel.LOW,
        mallampati: str = "",
        mouth_opening: str = "",
        neck_mobility: str = "",
        difficult_airway_risk: RiskLevel = RiskLevel.LOW,
        platelet_count: int | None = None,
        pt: float | None = None,
        aptt: float | None = None,
        bleeding_risk: RiskLevel = RiskLevel.LOW,
        checklist: dict[str, bool] | None = None,
        assessed_by: str = "",
    ) -> PreOpAssessment:
        """创建术前评估。"""
        now = self.clock.now()
        assessment = PreOpAssessment(
            assessment_id=uuid.uuid4().hex,
            organization_id=organization_id,
            surgery_id=surgery_id,
            asa_grade=asa_grade,
            cardiac_function=cardiac_function,
            lee_score=lee_score,
            lee_risk=lee_risk,
            mallampati=mallampati,
            mouth_opening=mouth_opening,
            neck_mobility=neck_mobility,
            difficult_airway_risk=difficult_airway_risk,
            platelet_count=platelet_count,
            pt=pt,
            aptt=aptt,
            bleeding_risk=bleeding_risk,
            checklist=checklist or {},
            assessed_by=assessed_by,
            assessed_at=now,
            created_at=now,
        )
        await self.preop_repo.save(assessment)
        return assessment

    async def get_preop_assessment(
        self,
        surgery_id: str,
        organization_id: str,
    ) -> PreOpAssessment | None:
        """获取术前评估。"""
        return await self.preop_repo.find_by_surgery(surgery_id, organization_id)

    # ------------------------------------------------------------------
    # 术中记录
    # ------------------------------------------------------------------

    async def create_intraop_record(
        self,
        *,
        organization_id: str,
        surgery_id: str,
    ) -> IntraOpRecord:
        """创建术中记录。"""
        now = self.clock.now()
        record = IntraOpRecord(
            record_id=uuid.uuid4().hex,
            organization_id=organization_id,
            surgery_id=surgery_id,
            created_at=now,
            updated_at=now,
        )
        await self.intraop_repo.save(record)
        return record

    async def add_vital_signs(
        self,
        surgery_id: str,
        organization_id: str,
        vitals: IntraOpVitalSign,
    ) -> IntraOpRecord:
        """添加术中生命体征。"""
        record = await self.intraop_repo.find_by_surgery(surgery_id, organization_id)
        if record is None:
            raise SurgeryNotFoundError(surgery_id)

        new_vitals = list(record.vital_signs) + [vitals]
        new_record = record.model_copy(update={"vital_signs": new_vitals, "updated_at": self.clock.now()})
        await self.intraop_repo.save(new_record)
        return new_record

    async def get_intraop_record(
        self,
        surgery_id: str,
        organization_id: str,
    ) -> IntraOpRecord | None:
        """获取术中记录。"""
        return await self.intraop_repo.find_by_surgery(surgery_id, organization_id)

    # ------------------------------------------------------------------
    # 术后转归
    # ------------------------------------------------------------------

    async def create_postop_recovery(
        self,
        *,
        organization_id: str,
        surgery_id: str,
    ) -> PostOpRecovery:
        """创建术后转归记录。"""
        now = self.clock.now()
        recovery = PostOpRecovery(
            recovery_id=uuid.uuid4().hex,
            organization_id=organization_id,
            surgery_id=surgery_id,
            current_phase=RecoveryPhase.PRE_OP,
            phases=[],
            created_at=now,
            updated_at=now,
        )
        await self.postop_repo.save(recovery)
        return recovery

    async def advance_phase(
        self,
        surgery_id: str,
        organization_id: str,
        target_phase: RecoveryPhase,
        *,
        aldrete_score: int | None = None,
        consciousness: str = "",
        respiratory_rate: int | None = None,
        pain_score: int | None = None,
        oxygen_therapy: str = "",
        extubation_status: str = "",
        assessed_by: str = "",
    ) -> PostOpRecovery:
        """推进术后转归阶段。"""
        recovery = await self.postop_repo.find_by_surgery(surgery_id, organization_id)
        if recovery is None:
            raise SurgeryNotFoundError(surgery_id)

        now = self.clock.now()
        new_phases = list(recovery.phases) + [recovery.current_phase]
        update: dict[str, object] = {
            "current_phase": target_phase,
            "phases": new_phases,
            "updated_at": now,
        }
        if aldrete_score is not None:
            update["aldrete_score"] = aldrete_score
        if consciousness:
            update["consciousness"] = consciousness
        if respiratory_rate is not None:
            update["respiratory_rate"] = respiratory_rate
        if pain_score is not None:
            update["pain_score"] = pain_score
        if oxygen_therapy:
            update["oxygen_therapy"] = oxygen_therapy
        if extubation_status:
            update["extubation_status"] = extubation_status
        if assessed_by:
            update["assessed_by"] = assessed_by
            update["assessed_at"] = now

        new_recovery = recovery.model_copy(update=update)
        await self.postop_repo.save(new_recovery)
        return new_recovery

    async def get_postop_recovery(
        self,
        surgery_id: str,
        organization_id: str,
    ) -> PostOpRecovery | None:
        """获取术后转归记录。"""
        return await self.postop_repo.find_by_surgery(surgery_id, organization_id)
