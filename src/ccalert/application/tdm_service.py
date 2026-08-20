"""TDM 治疗药物监测应用服务。

职责：
- TDM 检测记录 CRUD
- TDM 监测计划管理
- TDM 浓度告警管理
- 浓度检测结果管理
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.tdm import (
    TdmAlert,
    TdmAlertSeverity,
    TdmAlertStatus,
    TdmConcentrationResult,
    TdmRecord,
    TdmRecordStatus,
    TdmSchedule,
    TdmScheduleFrequency,
)


class TdmService:
    """TDM 服务。"""

    def __init__(
        self,
        record_repo: Any,
        schedule_repo: Any,
        alert_repo: Any,
        result_repo: Any,
    ) -> None:
        self._record_repo = record_repo
        self._schedule_repo = schedule_repo
        self._alert_repo = alert_repo
        self._result_repo = result_repo

    # ------------------------------------------------------------------
    # TDM Record CRUD
    # ------------------------------------------------------------------

    async def create_record(
        self,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        drug_name: str,
        drug_code: str = "",
        dosage: float = 0.0,
        dosage_unit: str = "mg",
        route: str = "",
        notes: str = "",
        created_by: str = "",
    ) -> TdmRecord:
        now = datetime.now(UTC)
        record = TdmRecord(
            record_id=f"tdm-rec-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            drug_name=drug_name,
            drug_code=drug_code,
            dosage=dosage,
            dosage_unit=dosage_unit,
            route=route,
            notes=notes,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        await self._record_repo.save(record)
        return record

    async def get_record(self, organization_id: str, record_id: str) -> TdmRecord | None:
        return await self._record_repo.find_by_id(organization_id, record_id)

    async def list_records(
        self,
        organization_id: str,
        patient_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[TdmRecord], int]:
        record_status = TdmRecordStatus(status) if status else None
        return await self._record_repo.list_by_patient(
            organization_id=organization_id,
            patient_id=patient_id,
            status=record_status,
            limit=limit,
            offset=offset,
        )

    async def update_record_status(
        self,
        organization_id: str,
        record_id: str,
        action: str,
        expected_version: int | None = None,
    ) -> TdmRecord | None:
        record = await self._record_repo.find_by_id(organization_id, record_id)
        if record is None:
            return None

        if expected_version is not None and record.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {record.version}")

        if action == "collect":
            record = record.collect()
        elif action == "analyze":
            record = record.analyze()
        elif action == "review":
            record = record.review()
        elif action == "cancel":
            record = record.cancel()
        else:
            raise ValueError(f"不支持的操作: {action}")

        await self._record_repo.save(record)
        return record

    async def delete_record(self, organization_id: str, record_id: str) -> bool:
        return await self._record_repo.delete(organization_id, record_id)

    # ------------------------------------------------------------------
    # TDM Schedule CRUD
    # ------------------------------------------------------------------

    async def create_schedule(
        self,
        organization_id: str,
        patient_id: str,
        drug_name: str,
        drug_code: str = "",
        frequency: str = "once",
        target_trough: float | None = None,
        target_peak: float | None = None,
        concentration_unit: str = "mg/L",
        notes: str = "",
        created_by: str = "",
    ) -> TdmSchedule:
        now = datetime.now(UTC)
        schedule = TdmSchedule(
            schedule_id=f"tdm-sch-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            drug_name=drug_name,
            drug_code=drug_code,
            frequency=TdmScheduleFrequency(frequency),
            target_trough=target_trough,
            target_peak=target_peak,
            concentration_unit=concentration_unit,
            notes=notes,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        await self._schedule_repo.save(schedule)
        return schedule

    async def get_schedule(self, organization_id: str, schedule_id: str) -> TdmSchedule | None:
        return await self._schedule_repo.find_by_id(organization_id, schedule_id)

    async def list_schedules(
        self,
        organization_id: str,
        patient_id: str,
        active_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[TdmSchedule], int]:
        return await self._schedule_repo.list_by_patient(
            organization_id=organization_id,
            patient_id=patient_id,
            active_only=active_only,
            limit=limit,
            offset=offset,
        )

    async def toggle_schedule(
        self,
        organization_id: str,
        schedule_id: str,
        activate: bool,
        expected_version: int | None = None,
    ) -> TdmSchedule | None:
        schedule = await self._schedule_repo.find_by_id(organization_id, schedule_id)
        if schedule is None:
            return None
        if expected_version is not None and schedule.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {schedule.version}")
        schedule = schedule.activate() if activate else schedule.deactivate()
        await self._schedule_repo.save(schedule)
        return schedule

    async def delete_schedule(self, organization_id: str, schedule_id: str) -> bool:
        return await self._schedule_repo.delete(organization_id, schedule_id)

    # ------------------------------------------------------------------
    # TDM Alert CRUD
    # ------------------------------------------------------------------

    async def create_alert(
        self,
        organization_id: str,
        patient_id: str,
        record_id: str,
        drug_name: str,
        severity: str,
        message: str,
        measured_value: float | None = None,
        target_range_low: float | None = None,
        target_range_high: float | None = None,
        concentration_unit: str = "mg/L",
    ) -> TdmAlert:
        now = datetime.now(UTC)
        alert = TdmAlert(
            alert_id=f"tdm-alrt-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            record_id=record_id,
            drug_name=drug_name,
            severity=TdmAlertSeverity(severity),
            message=message,
            measured_value=measured_value,
            target_range_low=target_range_low,
            target_range_high=target_range_high,
            concentration_unit=concentration_unit,
            created_at=now,
        )
        await self._alert_repo.save(alert)
        return alert

    async def get_alert(self, organization_id: str, alert_id: str) -> TdmAlert | None:
        return await self._alert_repo.find_by_id(organization_id, alert_id)

    async def list_alerts(
        self,
        organization_id: str,
        patient_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[TdmAlert], int]:
        alert_status = TdmAlertStatus(status) if status else None
        return await self._alert_repo.list_by_patient(
            organization_id=organization_id,
            patient_id=patient_id,
            status=alert_status,
            limit=limit,
            offset=offset,
        )

    async def acknowledge_alert(
        self,
        organization_id: str,
        alert_id: str,
        actor_id: str,
        expected_version: int | None = None,
    ) -> TdmAlert | None:
        alert = await self._alert_repo.find_by_id(organization_id, alert_id)
        if alert is None:
            return None
        if expected_version is not None and alert.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {alert.version}")
        alert = alert.acknowledge(actor_id)
        await self._alert_repo.save(alert)
        return alert

    async def resolve_alert(
        self,
        organization_id: str,
        alert_id: str,
        actor_id: str,
        expected_version: int | None = None,
    ) -> TdmAlert | None:
        alert = await self._alert_repo.find_by_id(organization_id, alert_id)
        if alert is None:
            return None
        if expected_version is not None and alert.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {alert.version}")
        alert = alert.resolve(actor_id)
        await self._alert_repo.save(alert)
        return alert

    async def dismiss_alert(
        self,
        organization_id: str,
        alert_id: str,
        actor_id: str,
        expected_version: int | None = None,
    ) -> TdmAlert | None:
        alert = await self._alert_repo.find_by_id(organization_id, alert_id)
        if alert is None:
            return None
        if expected_version is not None and alert.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {alert.version}")
        alert = alert.dismiss(actor_id)
        await self._alert_repo.save(alert)
        return alert

    async def delete_alert(self, organization_id: str, alert_id: str) -> bool:
        return await self._alert_repo.delete(organization_id, alert_id)

    # ------------------------------------------------------------------
    # Concentration Result
    # ------------------------------------------------------------------

    async def create_concentration_result(
        self,
        organization_id: str,
        record_id: str,
        drug_name: str,
        concentration: float,
        concentration_unit: str = "mg/L",
        sample_type: str = "",
        reference_range_low: float | None = None,
        reference_range_high: float | None = None,
        analysis_method: str = "",
    ) -> TdmConcentrationResult:
        now = datetime.now(UTC)
        is_within: bool | None = None
        if reference_range_low is not None and reference_range_high is not None:
            is_within = reference_range_low <= concentration <= reference_range_high

        result = TdmConcentrationResult(
            result_id=f"tdm-res-{uuid_hex()[:12]}",
            record_id=record_id,
            organization_id=organization_id,
            drug_name=drug_name,
            concentration=concentration,
            concentration_unit=concentration_unit,
            sample_type=sample_type,
            reference_range_low=reference_range_low,
            reference_range_high=reference_range_high,
            is_within_range=is_within,
            analysis_method=analysis_method,
            created_at=now,
        )
        await self._result_repo.save(result)

        # Auto-generate alert if outside range
        if is_within is not None and not is_within:
            severity = TdmAlertSeverity.WARNING
            if (
                reference_range_high is not None
                and concentration > reference_range_high * 2
                or reference_range_low is not None
                and concentration < reference_range_low * 0.5
            ):
                severity = TdmAlertSeverity.CRITICAL

            # Look up record to get patient_id
            rec = await self._record_repo.find_by_id(organization_id, record_id)
            if rec is None:
                # Record not found, skip alert creation
                return result

            await self.create_alert(
                organization_id=organization_id,
                patient_id=rec.patient_id,
                record_id=record_id,
                drug_name=drug_name,
                severity=severity.value,
                message=f"{drug_name} 浓度 {concentration} {concentration_unit} 超出目标范围 "
                f"[{reference_range_low}-{reference_range_high} {concentration_unit}]",
                measured_value=concentration,
                target_range_low=reference_range_low,
                target_range_high=reference_range_high,
                concentration_unit=concentration_unit,
            )

        return result

    async def list_concentration_results(
        self,
        organization_id: str,
        record_id: str,
    ) -> list[TdmConcentrationResult]:
        return list(await self._result_repo.list_by_record(organization_id, record_id))


class VersionConflictError(Exception):
    """版本冲突错误。"""

