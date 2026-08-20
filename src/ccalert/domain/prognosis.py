"""预后分析与长期随访领域模型。

覆盖：
- PrognosisRecord: 预后评估记录
- FollowUpPlan: 随访计划
- FollowUpTask: 随访任务
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class PrognosisStatus(StrEnum):
    """预后状态。"""

    DRAFT = "draft"
    FINALIZED = "finalized"
    UPDATED = "updated"
    ARCHIVED = "archived"


class PrognosisOutcome(StrEnum):
    """预后结局。"""

    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    CRITICAL = "critical"
    DECEASED = "deceased"
    UNKNOWN = "unknown"


class FollowUpPlanStatus(StrEnum):
    """随访计划状态。"""

    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class FollowUpTaskStatus(StrEnum):
    """随访任务状态。"""

    PENDING = "pending"
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    MISSED = "missed"
    CANCELLED = "cancelled"


class FollowUpTaskType(StrEnum):
    """随访任务类型。"""

    PHONE_CALL = "phone_call"
    CLINIC_VISIT = "clinic_visit"
    LAB_TEST = "lab_test"
    IMAGING = "imaging"
    QUESTIONNAIRE = "questionnaire"
    TELEHEALTH = "telehealth"
    OTHER = "other"


# ---------------------------------------------------------------------------
# PrognosisRecord
# ---------------------------------------------------------------------------


class PrognosisRecord(BaseModel):
    """预后评估记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prognosis_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    predicted_outcome: PrognosisOutcome = PrognosisOutcome.UNKNOWN
    predicted_outcome_detail: str = ""
    estimated_survival_months: float | None = None
    quality_of_life_score: float | None = None
    risk_factors: list[str] = Field(default_factory=list)
    contributing_conditions: list[str] = Field(default_factory=list)
    functional_status: str = ""
    discharge_disposition: str = ""
    follow_up_recommended: bool = True
    notes: str = ""
    status: PrognosisStatus = PrognosisStatus.DRAFT
    assessed_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("prognosis_id", "organization_id", "patient_id", "encounter_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def finalize(self) -> PrognosisRecord:
        """定稿。"""
        if self.status == PrognosisStatus.FINALIZED:
            return self
        return self.model_copy(
            update={
                "status": PrognosisStatus.FINALIZED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def update_outcome(
        self,
        predicted_outcome: PrognosisOutcome,
        detail: str = "",
    ) -> PrognosisRecord:
        """更新预后。"""
        return self.model_copy(
            update={
                "predicted_outcome": predicted_outcome,
                "predicted_outcome_detail": detail,
                "status": PrognosisStatus.UPDATED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def archive(self) -> PrognosisRecord:
        """归档。"""
        if self.status == PrognosisStatus.ARCHIVED:
            return self
        return self.model_copy(
            update={
                "status": PrognosisStatus.ARCHIVED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


# ---------------------------------------------------------------------------
# FollowUpPlan
# ---------------------------------------------------------------------------


class FollowUpPlan(BaseModel):
    """随访计划。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    plan_id: str
    organization_id: str
    patient_id: str
    prognosis_id: str = ""
    plan_name: str = ""
    description: str = ""
    status: FollowUpPlanStatus = FollowUpPlanStatus.ACTIVE
    start_date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    end_date: datetime | None = None
    total_tasks: int = 0
    completed_tasks: int = 0
    notes: str = ""
    created_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("plan_id", "organization_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at", "start_date", "end_date")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def pause(self) -> FollowUpPlan:
        """暂停。"""
        if self.status != FollowUpPlanStatus.ACTIVE:
            raise ValueError(f"只有 ACTIVE 状态可以暂停，当前: {self.status}")
        return self.model_copy(
            update={
                "status": FollowUpPlanStatus.PAUSED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def resume(self) -> FollowUpPlan:
        """恢复。"""
        if self.status != FollowUpPlanStatus.PAUSED:
            raise ValueError(f"只有 PAUSED 状态可以恢复，当前: {self.status}")
        return self.model_copy(
            update={
                "status": FollowUpPlanStatus.ACTIVE,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def complete_plan(self) -> FollowUpPlan:
        """完成随访计划。"""
        return self.model_copy(
            update={
                "status": FollowUpPlanStatus.COMPLETED,
                "end_date": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def cancel(self) -> FollowUpPlan:
        """取消。"""
        return self.model_copy(
            update={
                "status": FollowUpPlanStatus.CANCELLED,
                "end_date": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


# ---------------------------------------------------------------------------
# FollowUpTask
# ---------------------------------------------------------------------------


class FollowUpTask(BaseModel):
    """随访任务。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str
    organization_id: str
    patient_id: str
    plan_id: str
    task_type: FollowUpTaskType
    task_name: str = ""
    description: str = ""
    scheduled_date: datetime | None = None
    due_date: datetime | None = None
    completed_date: datetime | None = None
    status: FollowUpTaskStatus = FollowUpTaskStatus.PENDING
    outcome_notes: str = ""
    assigned_to: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("task_id", "organization_id", "patient_id", "plan_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at", "scheduled_date", "due_date", "completed_date")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def schedule(self, scheduled_date: datetime) -> FollowUpTask:
        """安排任务。"""
        return self.model_copy(
            update={
                "status": FollowUpTaskStatus.SCHEDULED,
                "scheduled_date": scheduled_date,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def complete(self, outcome_notes: str = "") -> FollowUpTask:
        """完成任务。"""
        if self.status == FollowUpTaskStatus.COMPLETED:
            raise ValueError("任务已完成")
        return self.model_copy(
            update={
                "status": FollowUpTaskStatus.COMPLETED,
                "completed_date": datetime.now(UTC),
                "outcome_notes": outcome_notes,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def mark_missed(self) -> FollowUpTask:
        """标记为错过。"""
        if self.status == FollowUpTaskStatus.COMPLETED:
            raise ValueError("已完成的任务不能标记为错过")
        return self.model_copy(
            update={
                "status": FollowUpTaskStatus.MISSED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def cancel(self) -> FollowUpTask:
        """取消任务。"""
        if self.status == FollowUpTaskStatus.COMPLETED:
            raise ValueError("已完成的任务不能取消")
        return self.model_copy(
            update={
                "status": FollowUpTaskStatus.CANCELLED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )
