"""Memory Infection Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.infection import (
    AntibioticRecord,
    InfectionAlert,
    InfectionAlertStatus,
    InfectionCase,
    InfectionCaseStatus,
)


class MemoryInfectionCaseRepository:
    """内存感染病例 Repository。"""

    def __init__(self) -> None:
        self._cases: dict[str, InfectionCase] = {}

    async def save(self, case: InfectionCase) -> None:
        key = f"{case.organization_id}:{case.case_id}"
        self._cases[key] = case

    async def find_by_id(self, organization_id: str, case_id: str) -> InfectionCase | None:
        return self._cases.get(f"{organization_id}:{case_id}")

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: InfectionCaseStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InfectionCase], int]:
        items = [
            c
            for c in self._cases.values()
            if c.organization_id == organization_id
            and (patient_id is None or c.patient_id == patient_id)
            and (status is None or c.status == status)
        ]
        items.sort(key=lambda c: c.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, case_id: str) -> bool:
        key = f"{organization_id}:{case_id}"
        if key in self._cases:
            del self._cases[key]
            return True
        return False


class MemoryInfectionAlertRepository:
    """内存感染告警 Repository。"""

    def __init__(self) -> None:
        self._alerts: dict[str, InfectionAlert] = {}

    async def save(self, alert: InfectionAlert) -> None:
        key = f"{alert.organization_id}:{alert.alert_id}"
        self._alerts[key] = alert

    async def find_by_id(self, organization_id: str, alert_id: str) -> InfectionAlert | None:
        return self._alerts.get(f"{organization_id}:{alert_id}")

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: InfectionAlertStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InfectionAlert], int]:
        items = [
            a
            for a in self._alerts.values()
            if a.organization_id == organization_id
            and (patient_id is None or a.patient_id == patient_id)
            and (status is None or a.status == status)
        ]
        items.sort(key=lambda a: a.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, alert_id: str) -> bool:
        key = f"{organization_id}:{alert_id}"
        if key in self._alerts:
            del self._alerts[key]
            return True
        return False


class MemoryAntibioticRecordRepository:
    """内存抗菌药物记录 Repository。"""

    def __init__(self) -> None:
        self._records: dict[str, AntibioticRecord] = {}

    async def save(self, record: AntibioticRecord) -> None:
        key = f"{record.organization_id}:{record.antibiotic_id}"
        self._records[key] = record

    async def find_by_id(self, organization_id: str, antibiotic_id: str) -> AntibioticRecord | None:
        return self._records.get(f"{organization_id}:{antibiotic_id}")

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AntibioticRecord], int]:
        items = [
            r for r in self._records.values()
            if r.organization_id == organization_id
            and (patient_id is None or r.patient_id == patient_id)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, antibiotic_id: str) -> bool:
        key = f"{organization_id}:{antibiotic_id}"
        if key in self._records:
            del self._records[key]
            return True
        return False



