"""Prognosis & Follow-up Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .prognosis import (
    FollowUpPlan,
    FollowUpPlanStatus,
    FollowUpTask,
    FollowUpTaskStatus,
    PrognosisRecord,
    PrognosisStatus,
)


class PrognosisRecordRepository(Protocol):
    """预后评估 Repository 接口。"""

    async def save(self, record: PrognosisRecord) -> None: ...

    async def find_by_id(self, organization_id: str, prognosis_id: str) -> PrognosisRecord | None: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: PrognosisStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[PrognosisRecord], int]: ...

    async def delete(self, organization_id: str, prognosis_id: str) -> bool: ...


class FollowUpPlanRepository(Protocol):
    """随访计划 Repository 接口。"""

    async def save(self, plan: FollowUpPlan) -> None: ...

    async def find_by_id(self, organization_id: str, plan_id: str) -> FollowUpPlan | None: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        status: FollowUpPlanStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FollowUpPlan], int]: ...

    async def delete(self, organization_id: str, plan_id: str) -> bool: ...


class FollowUpTaskRepository(Protocol):
    """随访任务 Repository 接口。"""

    async def save(self, task: FollowUpTask) -> None: ...

    async def find_by_id(self, organization_id: str, task_id: str) -> FollowUpTask | None: ...

    async def list_by_plan(
        self,
        organization_id: str,
        plan_id: str,
        status: FollowUpTaskStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FollowUpTask], int]: ...

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FollowUpTask], int]: ...

