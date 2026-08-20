"""院前急救衔接 Application Service。

负责院前急救病例的创建、状态流转、预警和转运清单管理。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from ..application.lifecycle_service import Clock
from ..domain.prehospital import (
    AlertSeverity,
    AmbulanceType,
    ChecklistItem,
    ChecklistItemStatus,
    PrehospitalAlert,
    PrehospitalCase,
    PrehospitalCaseStatus,
    TransferChecklist,
)
from ..domain.prehospital_repository import PrehospitalCaseRepository


class PrehospitalCaseNotFoundError(Exception):
    """院前病例不存在。"""

    def __init__(self, case_id: str) -> None:
        self.case_id = case_id
        super().__init__(f"Prehospital case not found: {case_id}")


@dataclass
class PrehospitalService:
    """院前急救衔接应用服务。"""

    case_repo: PrehospitalCaseRepository
    clock: Clock

    # ------------------------------------------------------------------
    # 创建
    # ------------------------------------------------------------------

    async def create_case(
        self,
        *,
        organization_id: str,
        patient_name: str,
        chief_complaint: str,
        ambulance_plate: str = "",
        ambulance_type: AmbulanceType = AmbulanceType.BASIC,
        distance_km: float = 0.0,
        eta_minutes: int = 0,
        diagnosis: str = "",
        vital_signs: dict[str, object] | None = None,
        ecg_findings: str = "",
        medications_given: list[str] | None = None,
        interventions: list[str] | None = None,
        target_dept: str = "",
        patient_id: str = "",
        patient_age: int = 0,
        patient_gender: str = "",
    ) -> PrehospitalCase:
        """创建院前急救病例。"""
        now = self.clock.now()
        case_id = uuid.uuid4().hex

        # 创建默认转运清单
        checklist_items = [
            ChecklistItem(item_id=uuid.uuid4().hex, label="电梯待命"),
            ChecklistItem(item_id=uuid.uuid4().hex, label="急诊床位已分配"),
            ChecklistItem(item_id=uuid.uuid4().hex, label="初步诊断已同步"),
            ChecklistItem(item_id=uuid.uuid4().hex, label="院前记录已同步"),
            ChecklistItem(item_id=uuid.uuid4().hex, label="影像已上传"),
        ]
        checklist = TransferChecklist(
            checklist_id=uuid.uuid4().hex,
            case_id=case_id,
            items=checklist_items,
        )

        case = PrehospitalCase(
            case_id=case_id,
            organization_id=organization_id,
            patient_id=patient_id,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            chief_complaint=chief_complaint,
            ambulance_plate=ambulance_plate,
            ambulance_type=ambulance_type,
            distance_km=distance_km,
            eta_minutes=eta_minutes,
            diagnosis=diagnosis,
            vital_signs=vital_signs or {},
            ecg_findings=ecg_findings,
            medications_given=medications_given or [],
            interventions=interventions or [],
            target_dept=target_dept,
            checklist=checklist,
            status=PrehospitalCaseStatus.DISPATCHED,
            version=1,
            dispatched_at=now,
            created_at=now,
            updated_at=now,
        )
        await self.case_repo.save(case)
        return case

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------

    async def get_case(self, case_id: str, organization_id: str) -> PrehospitalCase:
        """获取病例详情。"""
        case = await self.case_repo.find_by_id(case_id, organization_id)
        if case is None:
            raise PrehospitalCaseNotFoundError(case_id)
        return case

    async def list_active_cases(
        self,
        organization_id: str,
        *,
        status: PrehospitalCaseStatus | None = None,
    ) -> list[PrehospitalCase]:
        """查询活跃病例列表。"""
        return await self.case_repo.list_active(organization_id, status=status)

    async def get_stats(self, organization_id: str) -> dict[str, int]:
        """获取统计数据。"""
        active = await self.case_repo.count_active(organization_id)
        arriving_soon = await self.case_repo.count_arriving_soon(organization_id, within_minutes=5)
        return {
            "active_count": active,
            "arriving_soon": arriving_soon,
        }

    # ------------------------------------------------------------------
    # 状态流转
    # ------------------------------------------------------------------

    async def transition(
        self,
        case_id: str,
        organization_id: str,
        target_status: PrehospitalCaseStatus,
        *,
        expected_version: int,
    ) -> PrehospitalCase:
        """状态转换。"""
        case = await self.get_case(case_id, organization_id)
        now = self.clock.now()
        update: dict[str, object] = {
            "status": target_status,
            "version": case.version + 1,
            "updated_at": now,
        }
        if target_status == PrehospitalCaseStatus.EN_ROUTE:
            update["en_route_at"] = now
        elif target_status == PrehospitalCaseStatus.ARRIVING:
            update["arriving_at"] = now
        elif target_status == PrehospitalCaseStatus.HOSPITAL_RECEIVED:
            update["received_at"] = now
        elif target_status == PrehospitalCaseStatus.COMPLETED:
            update["completed_at"] = now

        new_case = case.model_copy(update=update)
        await self.case_repo.save(new_case)
        return new_case

    # ------------------------------------------------------------------
    # 预警
    # ------------------------------------------------------------------

    async def add_alert(
        self,
        case_id: str,
        organization_id: str,
        *,
        severity: AlertSeverity,
        title: str,
        detail: str = "",
        source: str = "",
    ) -> PrehospitalCase:
        """添加院前预警。"""
        case = await self.get_case(case_id, organization_id)
        now = self.clock.now()
        alert = PrehospitalAlert(
            alert_id=uuid.uuid4().hex,
            case_id=case_id,
            severity=severity,
            title=title,
            detail=detail,
            source=source,
            created_at=now,
        )
        new_alerts = list(case.alerts) + [alert]
        new_case = case.model_copy(update={"alerts": new_alerts, "updated_at": now})
        await self.case_repo.save(new_case)
        return new_case

    # ------------------------------------------------------------------
    # 转运清单
    # ------------------------------------------------------------------

    async def check_item(
        self,
        case_id: str,
        organization_id: str,
        item_id: str,
        *,
        checked_by: str = "",
    ) -> PrehospitalCase:
        """勾选转运清单项。"""
        case = await self.get_case(case_id, organization_id)
        if case.checklist is None:
            raise PrehospitalCaseNotFoundError(case_id)

        now = self.clock.now()
        new_items = []
        for item in case.checklist.items:
            if item.item_id == item_id:
                new_items.append(
                    item.model_copy(
                        update={
                            "status": ChecklistItemStatus.DONE,
                            "checked_by": checked_by,
                            "checked_at": now,
                        }
                    )
                )
            else:
                new_items.append(item)

        new_checklist = case.checklist.model_copy(update={"items": new_items})
        new_case = case.model_copy(update={"checklist": new_checklist, "updated_at": now})
        await self.case_repo.save(new_case)
        return new_case
