"""TDM Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .tdm import (
    TdmAlert,
    TdmAlertStatus,
    TdmConcentrationResult,
    TdmRecord,
    TdmRecordStatus,
    TdmSchedule,
)


class TdmRecordRepository(Protocol):
    """TDM 检测记录 Repository 接口。"""

    async def save(self, record: TdmRecord) -> None: ...

    async def find_by_id(self, organization_id: str, record_id: str) -> TdmRecord | None: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        status: TdmRecordStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[TdmRecord], int]: ...

    async def delete(self, organization_id: str, record_id: str) -> bool: ...


class TdmScheduleRepository(Protocol):
    """TDM 监测计划 Repository 接口。"""

    async def save(self, schedule: TdmSchedule) -> None: ...

    async def find_by_id(self, organization_id: str, schedule_id: str) -> TdmSchedule | None: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        active_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[TdmSchedule], int]: ...

    async def delete(self, organization_id: str, schedule_id: str) -> bool: ...


class TdmAlertRepository(Protocol):
    """TDM 告警 Repository 接口。"""

    async def save(self, alert: TdmAlert) -> None: ...

    async def find_by_id(self, organization_id: str, alert_id: str) -> TdmAlert | None: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        status: TdmAlertStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[TdmAlert], int]: ...

    async def delete(self, organization_id: str, alert_id: str) -> bool: ...


class TdmConcentrationResultRepository(Protocol):
    """TDM 浓度结果 Repository 接口。"""

    async def save(self, result: TdmConcentrationResult) -> None: ...

    async def find_by_id(self, organization_id: str, result_id: str) -> TdmConcentrationResult | None: ...

    async def list_by_record(
        self,
        organization_id: str,
        record_id: str,
    ) -> Sequence[TdmConcentrationResult]: ...

