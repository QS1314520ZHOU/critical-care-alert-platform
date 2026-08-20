"""Memory Prognosis Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.prognosis import (
    FollowUpPlan,
    FollowUpPlanStatus,
    FollowUpTask,
    FollowUpTaskStatus,
    PrognosisRecord,
    PrognosisStatus,
)


class MemoryPrognosisRecordRepository:
    """内存预后评估 Repository。"""

    def __init__(self) -> None:
        self._records: dict[str, PrognosisRecord] = {}

    async def save(self, record: PrognosisRecord) -> None:
        key = f"{record.organization_id}:{record.prognosis_id}"
        self._records[key] = record

    async def find_by_id(self, organization_id: str, prognosis_id: str) -> PrognosisRecord | None:
        return self._records.get(f"{organization_id}:{prognosis_id}")

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: PrognosisStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[PrognosisRecord], int]:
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

    async def delete(self, organization_id: str, prognosis_id: str) -> bool:
        key = f"{organization_id}:{prognosis_id}"
        if key in self._records:
            del self._records[key]
            return True
        return False


class MemoryFollowUpPlanRepository:
    """内存随访计划 Repository。"""

    def __init__(self) -> None:
        self._plans: dict[str, FollowUpPlan] = {}

    async def save(self, plan: FollowUpPlan) -> None:
        key = f"{plan.organization_id}:{plan.plan_id}"
        self._plans[key] = plan

    async def find_by_id(self, organization_id: str, plan_id: str) -> FollowUpPlan | None:
        return self._plans.get(f"{organization_id}:{plan_id}")

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: FollowUpPlanStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FollowUpPlan], int]:
        items = [
            p
            for p in self._plans.values()
            if p.organization_id == organization_id
            and (patient_id is None or p.patient_id == patient_id)
            and (status is None or p.status == status)
        ]
        items.sort(key=lambda p: p.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, plan_id: str) -> bool:
        key = f"{organization_id}:{plan_id}"
        if key in self._plans:
            del self._plans[key]
            return True
        return False


class MemoryFollowUpTaskRepository:
    """内存随访任务 Repository。"""

    def __init__(self) -> None:
        self._tasks: dict[str, FollowUpTask] = {}

    async def save(self, task: FollowUpTask) -> None:
        key = f"{task.organization_id}:{task.task_id}"
        self._tasks[key] = task

    async def find_by_id(self, organization_id: str, task_id: str) -> FollowUpTask | None:
        return self._tasks.get(f"{organization_id}:{task_id}")

    async def list_by_plan(
        self,
        organization_id: str,
        plan_id: str,
        status: FollowUpTaskStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FollowUpTask], int]:
        items = [
            t
            for t in self._tasks.values()
            if t.organization_id == organization_id and t.plan_id == plan_id and (status is None or t.status == status)
        ]
        items.sort(key=lambda t: t.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FollowUpTask], int]:
        items = [
            t for t in self._tasks.values()
            if t.organization_id == organization_id
            and (patient_id is None or t.patient_id == patient_id)
        ]
        items.sort(key=lambda t: t.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total




