"""Prognosis & Follow-up API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------


class CreatePrognosisRequest(BaseModel):
    """创建预后评估请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    predicted_outcome: str = "unknown"
    predicted_outcome_detail: str = ""
    estimated_survival_months: float | None = None
    quality_of_life_score: float | None = None
    risk_factors: list[str] = Field(default_factory=list)
    notes: str = ""

    @field_validator("patient_id", "encounter_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("predicted_outcome")
    @classmethod
    def _valid_outcome(cls, v: str) -> str:
        valid = {"good", "fair", "poor", "critical", "deceased", "unknown"}
        if v not in valid:
            raise ValueError(f"predicted_outcome 必须是 {valid} 之一")
        return v


class UpdatePrognosisOutcomeRequest(BaseModel):
    """更新预后结局请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    predicted_outcome: str
    detail: str = ""

    @field_validator("predicted_outcome")
    @classmethod
    def _valid_outcome(cls, v: str) -> str:
        valid = {"good", "fair", "poor", "critical", "deceased", "unknown"}
        if v not in valid:
            raise ValueError(f"predicted_outcome 必须是 {valid} 之一")
        return v


class PrognosisRecordDTO(BaseModel):
    """预后评估响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prognosis_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    predicted_outcome: str
    predicted_outcome_detail: str = ""
    estimated_survival_months: float | None = None
    quality_of_life_score: float | None = None
    risk_factors: list[str] = Field(default_factory=list)
    contributing_conditions: list[str] = Field(default_factory=list)
    functional_status: str = ""
    discharge_disposition: str = ""
    follow_up_recommended: bool = True
    notes: str = ""
    status: str
    assessed_by: str = ""
    created_at: str
    updated_at: str
    version: int


class PrognosisRecordListDTO(BaseModel):
    """预后评估列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[PrognosisRecordDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateFollowUpPlanRequest(BaseModel):
    """创建随访计划请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    plan_name: str = ""
    description: str = ""
    prognosis_id: str = ""
    notes: str = ""

    @field_validator("patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("patient_id 不能为空")
        return v


class FollowUpPlanActionRequest(BaseModel):
    """随访计划操作请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    action: str
    expected_version: int | None = None

    @field_validator("action")
    @classmethod
    def _valid_action(cls, v: str) -> str:
        valid = {"pause", "resume", "complete", "cancel"}
        if v not in valid:
            raise ValueError(f"action 必须是 {valid} 之一")
        return v


class FollowUpPlanDTO(BaseModel):
    """随访计划响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    plan_id: str
    organization_id: str
    patient_id: str
    prognosis_id: str = ""
    plan_name: str = ""
    description: str = ""
    status: str
    start_date: str
    end_date: str | None = None
    total_tasks: int = 0
    completed_tasks: int = 0
    notes: str = ""
    created_by: str = ""
    created_at: str
    updated_at: str
    version: int


class FollowUpPlanListDTO(BaseModel):
    """随访计划列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[FollowUpPlanDTO]
    total_count: int


# ---------------------------------------------------------------------------


class CreateFollowUpTaskRequest(BaseModel):
    """创建随访任务请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    plan_id: str
    task_type: str
    task_name: str = ""
    description: str = ""
    scheduled_date: str | None = None
    assigned_to: str = ""

    @field_validator("patient_id", "plan_id", "task_type")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("task_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        valid = {"phone_call", "clinic_visit", "lab_test", "imaging", "questionnaire", "telehealth", "other"}
        if v not in valid:
            raise ValueError(f"task_type 必须是 {valid} 之一")
        return v


class CompleteTaskRequest(BaseModel):
    """完成任务请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    outcome_notes: str = ""
    expected_version: int | None = None


class FollowUpTaskDTO(BaseModel):
    """随访任务响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str
    organization_id: str
    patient_id: str
    plan_id: str
    task_type: str
    task_name: str = ""
    description: str = ""
    scheduled_date: str | None = None
    due_date: str | None = None
    completed_date: str | None = None
    status: str
    outcome_notes: str = ""
    assigned_to: str = ""
    created_at: str
    updated_at: str
    version: int


class FollowUpTaskListDTO(BaseModel):
    """随访任务列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[FollowUpTaskDTO]
    total_count: int


# ---------------------------------------------------------------------------


class PrognosisErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
