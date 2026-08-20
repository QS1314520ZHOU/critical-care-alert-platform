"""Hospital Infection Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .infection import (
    AntibioticRecord,
    InfectionAlert,
    InfectionAlertStatus,
    InfectionCase,
    InfectionCaseStatus,
)


class InfectionCaseRepository(Protocol):
    """感染病例 Repository 接口。"""

    async def save(self, case: InfectionCase) -> None: ...

    async def find_by_id(self, organization_id: str, case_id: str) -> InfectionCase | None: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: InfectionCaseStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InfectionCase], int]: ...

    async def delete(self, organization_id: str, case_id: str) -> bool: ...


class InfectionAlertRepository(Protocol):
    """感染告警 Repository 接口。"""

    async def save(self, alert: InfectionAlert) -> None: ...

    async def find_by_id(self, organization_id: str, alert_id: str) -> InfectionAlert | None: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: InfectionAlertStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InfectionAlert], int]: ...

    async def delete(self, organization_id: str, alert_id: str) -> bool: ...


class AntibioticRecordRepository(Protocol):
    """抗菌药物记录 Repository 接口。"""

    async def save(self, record: AntibioticRecord) -> None: ...

    async def find_by_id(self, organization_id: str, antibiotic_id: str) -> AntibioticRecord | None: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AntibioticRecord], int]: ...

    async def delete(self, organization_id: str, antibiotic_id: str) -> bool: ...

