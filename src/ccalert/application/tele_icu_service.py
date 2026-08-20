"""Tele-ICU 远程协同 Application Service。

负责远程会诊、跨院转诊和院区状态管理。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from ..application.lifecycle_service import Clock
from ..domain.tele_icu import (
    CrossFacilityTransfer,
    FacilityStatus,
    ISBARRecord,
    TeleIcuConsult,
    TeleIcuConsultStatus,
    TransferRiskLevel,
    TransferStatus,
)
from ..domain.tele_icu_repository import (
    CrossFacilityTransferRepository,
    FacilityStatusRepository,
    TeleIcuConsultRepository,
)


class TeleIcuConsultNotFoundError(Exception):
    """会诊记录不存在。"""

    def __init__(self, consult_id: str) -> None:
        self.consult_id = consult_id
        super().__init__(f"Tele-ICU consult not found: {consult_id}")


class TransferNotFoundError(Exception):
    """转诊记录不存在。"""

    def __init__(self, transfer_id: str) -> None:
        self.transfer_id = transfer_id
        super().__init__(f"Transfer not found: {transfer_id}")


@dataclass
class TeleIcuService:
    """Tele-ICU 远程协同应用服务。"""

    consult_repo: TeleIcuConsultRepository
    transfer_repo: CrossFacilityTransferRepository
    facility_repo: FacilityStatusRepository
    clock: Clock

    # ------------------------------------------------------------------
    # 远程会诊
    # ------------------------------------------------------------------

    async def request_consult(
        self,
        *,
        organization_id: str,
        requesting_facility_id: str,
        requesting_facility_name: str,
        requesting_doctor_id: str,
        requesting_doctor_name: str,
        requesting_dept: str,
        receiving_facility_id: str,
        receiving_facility_name: str,
        patient_id: str,
        patient_name: str,
        patient_age: int,
        patient_gender: str,
        bed_code: str,
        primary_diagnosis: str,
        isbar: ISBARRecord | None = None,
        clinical_summary: str = "",
        vital_signs: dict[str, object] | None = None,
    ) -> TeleIcuConsult:
        """申请远程会诊。"""
        now = self.clock.now()
        consult = TeleIcuConsult(
            consult_id=uuid.uuid4().hex,
            organization_id=organization_id,
            requesting_facility_id=requesting_facility_id,
            requesting_facility_name=requesting_facility_name,
            requesting_doctor_id=requesting_doctor_id,
            requesting_doctor_name=requesting_doctor_name,
            requesting_dept=requesting_dept,
            receiving_facility_id=receiving_facility_id,
            receiving_facility_name=receiving_facility_name,
            patient_id=patient_id,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            bed_code=bed_code,
            primary_diagnosis=primary_diagnosis,
            isbar=isbar or ISBARRecord(),
            clinical_summary=clinical_summary,
            vital_signs=vital_signs or {},
            status=TeleIcuConsultStatus.REQUESTED,
            version=1,
            requested_at=now,
            created_at=now,
            updated_at=now,
        )
        await self.consult_repo.save(consult)
        return consult

    async def get_consult(self, consult_id: str, organization_id: str) -> TeleIcuConsult:
        """获取会诊详情。"""
        consult = await self.consult_repo.find_by_id(consult_id, organization_id)
        if consult is None:
            raise TeleIcuConsultNotFoundError(consult_id)
        return consult

    async def list_consults(
        self,
        organization_id: str,
        *,
        facility_id: str | None = None,
        status: TeleIcuConsultStatus | None = None,
    ) -> list[TeleIcuConsult]:
        """查询会诊列表。"""
        return await self.consult_repo.list_consults(organization_id, facility_id=facility_id, status=status)

    async def accept_consult(
        self,
        consult_id: str,
        organization_id: str,
        receiving_doctor_id: str,
        receiving_doctor_name: str,
    ) -> TeleIcuConsult:
        """接受会诊。"""
        consult = await self.get_consult(consult_id, organization_id)
        now = self.clock.now()
        new_consult = consult.model_copy(
            update={
                "status": TeleIcuConsultStatus.ACCEPTED,
                "receiving_doctor_id": receiving_doctor_id,
                "receiving_doctor_name": receiving_doctor_name,
                "accepted_at": now,
                "version": consult.version + 1,
                "updated_at": now,
            }
        )
        await self.consult_repo.save(new_consult)
        return new_consult

    async def start_consult(self, consult_id: str, organization_id: str) -> TeleIcuConsult:
        """开始会诊。"""
        consult = await self.get_consult(consult_id, organization_id)
        now = self.clock.now()
        new_consult = consult.model_copy(
            update={
                "status": TeleIcuConsultStatus.IN_PROGRESS,
                "version": consult.version + 1,
                "updated_at": now,
            }
        )
        await self.consult_repo.save(new_consult)
        return new_consult

    async def complete_consult(
        self,
        consult_id: str,
        organization_id: str,
        *,
        isbar: ISBARRecord | None = None,
        clinical_summary: str = "",
    ) -> TeleIcuConsult:
        """完成会诊。"""
        consult = await self.get_consult(consult_id, organization_id)
        now = self.clock.now()
        update: dict[str, object] = {
            "status": TeleIcuConsultStatus.COMPLETED,
            "completed_at": now,
            "version": consult.version + 1,
            "updated_at": now,
        }
        if isbar is not None:
            update["isbar"] = isbar
        if clinical_summary:
            update["clinical_summary"] = clinical_summary
        new_consult = consult.model_copy(update=update)
        await self.consult_repo.save(new_consult)
        return new_consult

    # ------------------------------------------------------------------
    # 跨院转诊
    # ------------------------------------------------------------------

    async def request_transfer(
        self,
        *,
        organization_id: str,
        patient_id: str,
        patient_name: str,
        patient_age: int,
        patient_gender: str,
        from_facility_id: str,
        from_facility_name: str,
        to_facility_id: str,
        to_facility_name: str,
        risk_level: TransferRiskLevel = TransferRiskLevel.MEDIUM,
        diagnosis: str = "",
        transfer_reason: str = "",
        eta_minutes: int = 0,
    ) -> CrossFacilityTransfer:
        """申请跨院转诊。"""
        now = self.clock.now()
        transfer = CrossFacilityTransfer(
            transfer_id=uuid.uuid4().hex,
            organization_id=organization_id,
            patient_id=patient_id,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            from_facility_id=from_facility_id,
            from_facility_name=from_facility_name,
            to_facility_id=to_facility_id,
            to_facility_name=to_facility_name,
            risk_level=risk_level,
            diagnosis=diagnosis,
            transfer_reason=transfer_reason,
            eta_minutes=eta_minutes,
            status=TransferStatus.REQUESTED,
            version=1,
            requested_at=now,
            created_at=now,
            updated_at=now,
        )
        await self.transfer_repo.save(transfer)
        return transfer

    async def get_transfer(self, transfer_id: str, organization_id: str) -> CrossFacilityTransfer:
        """获取转诊详情。"""
        transfer = await self.transfer_repo.find_by_id(transfer_id, organization_id)
        if transfer is None:
            raise TransferNotFoundError(transfer_id)
        return transfer

    async def list_transfers(
        self,
        organization_id: str,
        *,
        facility_id: str | None = None,
        status: TransferStatus | None = None,
    ) -> list[CrossFacilityTransfer]:
        """查询转诊列表。"""
        return await self.transfer_repo.list_transfers(organization_id, facility_id=facility_id, status=status)

    async def transition_transfer(
        self,
        transfer_id: str,
        organization_id: str,
        target_status: TransferStatus,
    ) -> CrossFacilityTransfer:
        """转诊状态转换。"""
        transfer = await self.get_transfer(transfer_id, organization_id)
        now = self.clock.now()
        update: dict[str, object] = {
            "status": target_status,
            "version": transfer.version + 1,
            "updated_at": now,
        }
        if target_status == TransferStatus.EVALUATING:
            update["evaluated_at"] = now
        elif target_status == TransferStatus.ACCEPTED:
            update["accepted_at"] = now
        elif target_status == TransferStatus.TRANSFERRING:
            update["transferred_at"] = now
        elif target_status == TransferStatus.RECEIVED:
            update["received_at"] = now
            update["actual_arrival"] = now
        new_transfer = transfer.model_copy(update=update)
        await self.transfer_repo.save(new_transfer)
        return new_transfer

    # ------------------------------------------------------------------
    # 院区状态
    # ------------------------------------------------------------------

    async def update_facility_status(
        self,
        *,
        organization_id: str,
        facility_id: str,
        facility_name: str,
        icu_total_beds: int,
        icu_occupied_beds: int,
        critical_patients: int,
        experts_on_duty: int,
    ) -> FacilityStatus:
        """更新院区 ICU 状态。"""
        now = self.clock.now()
        status = FacilityStatus(
            facility_id=facility_id,
            facility_name=facility_name,
            icu_total_beds=icu_total_beds,
            icu_occupied_beds=icu_occupied_beds,
            icu_occupancy_rate=icu_occupied_beds / icu_total_beds if icu_total_beds > 0 else 0.0,
            critical_patients=critical_patients,
            experts_on_duty=experts_on_duty,
            updated_at=now,
        )
        await self.facility_repo.save(status)
        return status

    async def list_facilities(self, organization_id: str) -> list[FacilityStatus]:
        """获取所有院区状态。"""
        return await self.facility_repo.list_facilities(organization_id)
