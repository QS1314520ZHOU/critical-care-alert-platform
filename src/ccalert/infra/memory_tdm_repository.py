"""Memory TDM Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.tdm import (
    TdmAlert,
    TdmAlertStatus,
    TdmConcentrationResult,
    TdmRecord,
    TdmRecordStatus,
    TdmSchedule,
)


class MemoryTdmRecordRepository:
    """内存 TDM 检测记录 Repository。"""

    def __init__(self) -> None:
        self._records: dict[str, TdmRecord] = {}

    async def save(self, record: TdmRecord) -> None:
        key = f"{record.organization_id}:{record.record_id}"
        self._records[key] = record

    async def find_by_id(self, organization_id: str, record_id: str) -> TdmRecord | None:
        return self._records.get(f"{organization_id}:{record_id}")

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        status: TdmRecordStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[TdmRecord], int]:
        items = [
            r
            for r in self._records.values()
            if r.organization_id == organization_id
            and (patient_id is None or r.patient_id == patient_id)
            and (status is None or r.status == status)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, record_id: str) -> bool:
        key = f"{organization_id}:{record_id}"
        if key in self._records:
            del self._records[key]
            return True
        return False


class MemoryTdmScheduleRepository:
    """内存 TDM 监测计划 Repository。"""

    def __init__(self) -> None:
        self._schedules: dict[str, TdmSchedule] = {}

    async def save(self, schedule: TdmSchedule) -> None:
        key = f"{schedule.organization_id}:{schedule.schedule_id}"
        self._schedules[key] = schedule

    async def find_by_id(self, organization_id: str, schedule_id: str) -> TdmSchedule | None:
        return self._schedules.get(f"{organization_id}:{schedule_id}")

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        active_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[TdmSchedule], int]:
        items = [
            s
            for s in self._schedules.values()
            if s.organization_id == organization_id and s.patient_id == patient_id and (not active_only or s.is_active)
        ]
        items.sort(key=lambda s: s.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, schedule_id: str) -> bool:
        key = f"{organization_id}:{schedule_id}"
        if key in self._schedules:
            del self._schedules[key]
            return True
        return False


class MemoryTdmAlertRepository:
    """内存 TDM 告警 Repository。"""

    def __init__(self) -> None:
        self._alerts: dict[str, TdmAlert] = {}

    async def save(self, alert: TdmAlert) -> None:
        key = f"{alert.organization_id}:{alert.alert_id}"
        self._alerts[key] = alert

    async def find_by_id(self, organization_id: str, alert_id: str) -> TdmAlert | None:
        return self._alerts.get(f"{organization_id}:{alert_id}")

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        status: TdmAlertStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[TdmAlert], int]:
        items = [
            a
            for a in self._alerts.values()
            if a.organization_id == organization_id
            and a.patient_id == patient_id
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


class MemoryTdmConcentrationResultRepository:
    """内存 TDM 浓度结果 Repository。"""

    def __init__(self) -> None:
        self._results: dict[str, TdmConcentrationResult] = {}

    async def save(self, result: TdmConcentrationResult) -> None:
        key = f"{result.organization_id}:{result.result_id}"
        self._results[key] = result

    async def find_by_id(self, organization_id: str, result_id: str) -> TdmConcentrationResult | None:
        return self._results.get(f"{organization_id}:{result_id}")

    async def list_by_record(
        self,
        organization_id: str,
        record_id: str,
    ) -> Sequence[TdmConcentrationResult]:
        return [r for r in self._results.values() if r.organization_id == organization_id and r.record_id == record_id]

