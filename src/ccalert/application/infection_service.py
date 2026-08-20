"""Hospital Infection 应用服务。

职责：
- 感染病例 CRUD
- 感染告警管理
- 抗菌药物使用记录管理
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.infection import (
    AntibioticRecord,
    AntibioticRoute,
    InfectionAlert,
    InfectionAlertSeverity,
    InfectionAlertStatus,
    InfectionCase,
    InfectionCaseStatus,
    InfectionType,
)


class InfectionService:
    """医院感染管理服务。"""

    def __init__(
        self,
        case_repo: Any,
        alert_repo: Any,
        antibiotic_repo: Any,
    ) -> None:
        self._case_repo = case_repo
        self._alert_repo = alert_repo
        self._antibiotic_repo = antibiotic_repo

    # ------------------------------------------------------------------
    # Infection Case CRUD
    # ------------------------------------------------------------------

    async def create_case(
        self,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        infection_type: str,
        infection_site: str = "",
        pathogen: str = "",
        pathogen_code: str = "",
        is_multiresistant: bool = False,
        notes: str = "",
        created_by: str = "",
    ) -> InfectionCase:
        now = datetime.now(UTC)
        case = InfectionCase(
            case_id=f"inf-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            infection_type=InfectionType(infection_type),
            infection_site=infection_site,
            pathogen=pathogen,
            pathogen_code=pathogen_code,
            is_multiresistant=is_multiresistant,
            notes=notes,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        await self._case_repo.save(case)
        return case

    async def get_case(self, organization_id: str, case_id: str) -> InfectionCase | None:
        return await self._case_repo.find_by_id(organization_id, case_id)

    async def list_cases(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[InfectionCase], int]:
        case_status = InfectionCaseStatus(status) if status else None
        return await self._case_repo.list_by_patient(
            organization_id=organization_id,
            patient_id=patient_id,
            status=case_status,
            limit=limit,
            offset=offset,
        )

    async def update_case_status(
        self,
        organization_id: str,
        case_id: str,
        action: str,
        expected_version: int | None = None,
    ) -> InfectionCase | None:
        case = await self._case_repo.find_by_id(organization_id, case_id)
        if case is None:
            return None
        if expected_version is not None and case.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {case.version}")

        if action == "confirm":
            case = case.confirm()
        elif action == "start_treatment":
            case = case.start_treatment()
        elif action == "resolve":
            case = case.resolve_case()
        elif action == "rule_out":
            case = case.rule_out()
        else:
            raise ValueError(f"不支持的操作: {action}")

        await self._case_repo.save(case)
        return case

    async def delete_case(self, organization_id: str, case_id: str) -> bool:
        return await self._case_repo.delete(organization_id, case_id)

    # ------------------------------------------------------------------
    # Infection Alert CRUD
    # ------------------------------------------------------------------

    async def create_alert(
        self,
        organization_id: str,
        patient_id: str,
        case_id: str,
        severity: str,
        message: str,
    ) -> InfectionAlert:
        now = datetime.now(UTC)
        alert = InfectionAlert(
            alert_id=f"inf-alrt-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            case_id=case_id,
            severity=InfectionAlertSeverity(severity),
            message=message,
            created_at=now,
        )
        await self._alert_repo.save(alert)
        return alert

    async def get_alert(self, organization_id: str, alert_id: str) -> InfectionAlert | None:
        return await self._alert_repo.find_by_id(organization_id, alert_id)

    async def list_alerts(
        self,
        organization_id: str,
        patient_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[InfectionAlert], int]:
        alert_status = InfectionAlertStatus(status) if status else None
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
    ) -> InfectionAlert | None:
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
    ) -> InfectionAlert | None:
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
    ) -> InfectionAlert | None:
        alert = await self._alert_repo.find_by_id(organization_id, alert_id)
        if alert is None:
            return None
        alert = alert.dismiss(actor_id)
        await self._alert_repo.save(alert)
        return alert

    async def delete_alert(self, organization_id: str, alert_id: str) -> bool:
        return await self._alert_repo.delete(organization_id, alert_id)

    # ------------------------------------------------------------------
    # Antibiotic Record CRUD
    # ------------------------------------------------------------------

    async def create_antibiotic_record(
        self,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        drug_name: str,
        drug_code: str = "",
        dose: float = 0.0,
        dose_unit: str = "mg",
        route: str = "iv",
        frequency: str = "",
        is_prophylactic: bool = False,
        reason: str = "",
        case_id: str = "",
        prescribed_by: str = "",
    ) -> AntibioticRecord:
        now = datetime.now(UTC)
        record = AntibioticRecord(
            antibiotic_id=f"abx-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            case_id=case_id,
            drug_name=drug_name,
            drug_code=drug_code,
            dose=dose,
            dose_unit=dose_unit,
            route=AntibioticRoute(route),
            frequency=frequency,
            is_prophylactic=is_prophylactic,
            reason=reason,
            prescribed_by=prescribed_by,
            created_at=now,
            updated_at=now,
        )
        await self._antibiotic_repo.save(record)
        return record

    async def get_antibiotic_record(self, organization_id: str, antibiotic_id: str) -> AntibioticRecord | None:
        return await self._antibiotic_repo.find_by_id(organization_id, antibiotic_id)

    async def list_antibiotic_records(
        self,
        organization_id: str,
        patient_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AntibioticRecord], int]:
        return await self._antibiotic_repo.list_by_patient(
            organization_id=organization_id,
            patient_id=patient_id,
            limit=limit,
            offset=offset,
        )

    async def stop_antibiotic(
        self,
        organization_id: str,
        antibiotic_id: str,
        expected_version: int | None = None,
    ) -> AntibioticRecord | None:
        record = await self._antibiotic_repo.find_by_id(organization_id, antibiotic_id)
        if record is None:
            return None
        if expected_version is not None and record.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {record.version}")
        record = record.stop()
        await self._antibiotic_repo.save(record)
        return record

    async def de_escalate_antibiotic(
        self,
        organization_id: str,
        antibiotic_id: str,
    ) -> AntibioticRecord | None:
        record = await self._antibiotic_repo.find_by_id(organization_id, antibiotic_id)
        if record is None:
            return None
        record = record.de_escalate()
        await self._antibiotic_repo.save(record)
        return record

    async def delete_antibiotic_record(self, organization_id: str, antibiotic_id: str) -> bool:
        return await self._antibiotic_repo.delete(organization_id, antibiotic_id)


class VersionConflictError(Exception):
    """版本冲突错误。"""

