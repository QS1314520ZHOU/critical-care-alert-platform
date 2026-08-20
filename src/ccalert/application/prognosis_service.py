"""Prognosis & Follow-up 应用服务。

职责：
- 预后评估记录 CRUD
- 随访计划管理
- 随访任务管理
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.prognosis import (
    FollowUpPlan,
    FollowUpPlanStatus,
    FollowUpTask,
    FollowUpTaskStatus,
    FollowUpTaskType,
    PrognosisOutcome,
    PrognosisRecord,
    PrognosisStatus,
)


class PrognosisService:
    """预后与随访服务。"""

    def __init__(
        self,
        prognosis_repo: Any,
        plan_repo: Any,
        task_repo: Any,
    ) -> None:
        self._prognosis_repo = prognosis_repo
        self._plan_repo = plan_repo
        self._task_repo = task_repo

    # ------------------------------------------------------------------
    # Prognosis Record CRUD
    # ------------------------------------------------------------------

    async def create_prognosis(
        self,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        predicted_outcome: str = "unknown",
        predicted_outcome_detail: str = "",
        estimated_survival_months: float | None = None,
        quality_of_life_score: float | None = None,
        risk_factors: list[str] | None = None,
        notes: str = "",
        assessed_by: str = "",
    ) -> PrognosisRecord:
        now = datetime.now(UTC)
        record = PrognosisRecord(
            prognosis_id=f"prg-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            predicted_outcome=PrognosisOutcome(predicted_outcome),
            predicted_outcome_detail=predicted_outcome_detail,
            estimated_survival_months=estimated_survival_months,
            quality_of_life_score=quality_of_life_score,
            risk_factors=risk_factors or [],
            notes=notes,
            assessed_by=assessed_by,
            created_at=now,
            updated_at=now,
        )
        await self._prognosis_repo.save(record)
        return record

    async def get_prognosis(self, organization_id: str, prognosis_id: str) -> PrognosisRecord | None:
        return await self._prognosis_repo.find_by_id(organization_id, prognosis_id)

    async def list_prognoses(
        self,
        organization_id: str,
        patient_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[PrognosisRecord], int]:
        prog_status = PrognosisStatus(status) if status else None
        return await self._prognosis_repo.list_by_patient(
            organization_id=organization_id,
            patient_id=patient_id,
            status=prog_status,
            limit=limit,
            offset=offset,
        )

    async def finalize_prognosis(
        self,
        organization_id: str,
        prognosis_id: str,
        expected_version: int | None = None,
    ) -> PrognosisRecord | None:
        record = await self._prognosis_repo.find_by_id(organization_id, prognosis_id)
        if record is None:
            return None
        if expected_version is not None and record.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {record.version}")
        record = record.finalize()
        await self._prognosis_repo.save(record)
        return record

    async def update_prognosis_outcome(
        self,
        organization_id: str,
        prognosis_id: str,
        predicted_outcome: str,
        detail: str = "",
    ) -> PrognosisRecord | None:
        record = await self._prognosis_repo.find_by_id(organization_id, prognosis_id)
        if record is None:
            return None
        record = record.update_outcome(PrognosisOutcome(predicted_outcome), detail)
        await self._prognosis_repo.save(record)
        return record

    async def archive_prognosis(
        self,
        organization_id: str,
        prognosis_id: str,
    ) -> PrognosisRecord | None:
        record = await self._prognosis_repo.find_by_id(organization_id, prognosis_id)
        if record is None:
            return None
        record = record.archive()
        await self._prognosis_repo.save(record)
        return record

    async def delete_prognosis(self, organization_id: str, prognosis_id: str) -> bool:
        return await self._prognosis_repo.delete(organization_id, prognosis_id)

    # ------------------------------------------------------------------
    # Follow-Up Plan CRUD
    # ------------------------------------------------------------------

    async def create_plan(
        self,
        organization_id: str,
        patient_id: str,
        plan_name: str = "",
        description: str = "",
        prognosis_id: str = "",
        notes: str = "",
        created_by: str = "",
    ) -> FollowUpPlan:
        now = datetime.now(UTC)
        plan = FollowUpPlan(
            plan_id=f"fup-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            plan_name=plan_name,
            description=description,
            prognosis_id=prognosis_id,
            notes=notes,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        await self._plan_repo.save(plan)
        return plan

    async def get_plan(self, organization_id: str, plan_id: str) -> FollowUpPlan | None:
        return await self._plan_repo.find_by_id(organization_id, plan_id)

    async def list_plans(
        self,
        organization_id: str,
        patient_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[FollowUpPlan], int]:
        plan_status = FollowUpPlanStatus(status) if status else None
        return await self._plan_repo.list_by_patient(
            organization_id=organization_id,
            patient_id=patient_id,
            status=plan_status,
            limit=limit,
            offset=offset,
        )

    async def toggle_plan(
        self,
        organization_id: str,
        plan_id: str,
        action: str,
        expected_version: int | None = None,
    ) -> FollowUpPlan | None:
        plan = await self._plan_repo.find_by_id(organization_id, plan_id)
        if plan is None:
            return None
        if expected_version is not None and plan.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {plan.version}")
        if action == "pause":
            plan = plan.pause()
        elif action == "resume":
            plan = plan.resume()
        elif action == "complete":
            plan = plan.complete_plan()
        elif action == "cancel":
            plan = plan.cancel()
        else:
            raise ValueError(f"不支持的操作: {action}")
        await self._plan_repo.save(plan)
        return plan

    async def delete_plan(self, organization_id: str, plan_id: str) -> bool:
        return await self._plan_repo.delete(organization_id, plan_id)

    # ------------------------------------------------------------------
    # Follow-Up Task CRUD
    # ------------------------------------------------------------------

    async def create_task(
        self,
        organization_id: str,
        patient_id: str,
        plan_id: str,
        task_type: str,
        task_name: str = "",
        description: str = "",
        scheduled_date: datetime | None = None,
        assigned_to: str = "",
    ) -> FollowUpTask:
        now = datetime.now(UTC)
        task = FollowUpTask(
            task_id=f"fut-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            plan_id=plan_id,
            task_type=FollowUpTaskType(task_type),
            task_name=task_name,
            description=description,
            assigned_to=assigned_to,
            created_at=now,
            updated_at=now,
        )
        if scheduled_date is not None:
            task = task.schedule(scheduled_date)
        await self._task_repo.save(task)
        return task

    async def get_task(self, organization_id: str, task_id: str) -> FollowUpTask | None:
        return await self._task_repo.find_by_id(organization_id, task_id)

    async def list_tasks_by_plan(
        self,
        organization_id: str,
        plan_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[FollowUpTask], int]:
        task_status = FollowUpTaskStatus(status) if status else None
        return await self._task_repo.list_by_plan(
            organization_id=organization_id,
            plan_id=plan_id,
            status=task_status,
            limit=limit,
            offset=offset,
        )

    async def list_tasks_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[FollowUpTask], int]:
        return await self._task_repo.list_by_patient(
            organization_id=organization_id,
            patient_id=patient_id,
            limit=limit,
            offset=offset,
        )

    async def complete_task(
        self,
        organization_id: str,
        task_id: str,
        outcome_notes: str = "",
        expected_version: int | None = None,
    ) -> FollowUpTask | None:
        task = await self._task_repo.find_by_id(organization_id, task_id)
        if task is None:
            return None
        if expected_version is not None and task.version != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {task.version}")
        task = task.complete(outcome_notes)
        await self._task_repo.save(task)
        return task

    async def mark_task_missed(
        self,
        organization_id: str,
        task_id: str,
    ) -> FollowUpTask | None:
        task = await self._task_repo.find_by_id(organization_id, task_id)
        if task is None:
            return None
        task = task.mark_missed()
        await self._task_repo.save(task)
        return task

    async def cancel_task(
        self,
        organization_id: str,
        task_id: str,
    ) -> FollowUpTask | None:
        task = await self._task_repo.find_by_id(organization_id, task_id)
        if task is None:
            return None
        task = task.cancel()
        await self._task_repo.save(task)
        return task


class VersionConflictError(Exception):
    """版本冲突错误。"""
