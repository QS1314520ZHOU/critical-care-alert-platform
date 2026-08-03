"""临床任务和通知 API DTO。

所有 DTO 都是 frozen 且禁止额外字段。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Task DTOs
# ---------------------------------------------------------------------------


class TaskTimeStatusDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    due_soon: bool = False
    overdue: bool = False
    remaining_seconds: float | None = None


class TaskDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    task_id: str
    task_key: str
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    event_id: str
    episode_key: str
    task_type: str
    status: str
    priority: str
    title: str
    description_code: str
    assigned_role: str = ""
    assigned_actor_id: str | None = None
    created_at: str
    due_at: str | None = None
    started_at: str | None = None
    completed_at: str | None = None
    cancelled_at: str | None = None
    escalated_at: str | None = None
    source_event_version: int = 0
    required_event_status: str = ""
    target_event_status: str = ""
    correlation_id: str | None = None
    version: int
    time_status: TaskTimeStatusDTO = Field(default_factory=TaskTimeStatusDTO)


class TaskListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    tasks: list[TaskDTO]
    next_cursor: str | None = None
    total_count: int


class TaskStatusCountsDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    counts: dict[str, int] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Notification DTOs
# ---------------------------------------------------------------------------


class NotificationDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    notification_id: str
    deduplication_key: str
    organization_id: str
    facility_id: str
    recipient_actor_id: str
    recipient_role: str = ""
    event_id: str = ""
    task_id: str = ""
    notification_type: str
    severity: str = "info"
    title_code: str
    message_code: str
    message_params: dict[str, str] = Field(default_factory=dict)
    status: str = "unread"
    created_at: str
    read_at: str | None = None
    acknowledged_at: str | None = None
    correlation_id: str = ""


class NotificationListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    notifications: list[NotificationDTO]
    next_cursor: str | None = None
    total_count: int


class UnreadCountDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    unread_count: int


# ---------------------------------------------------------------------------
# Request DTOs
# ---------------------------------------------------------------------------


class AssignTaskRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    assigned_actor_id: str
    assigned_role: str = ""
    expected_version: int
    occurred_at: str = ""
    correlation_id: str = ""

    @field_validator("organization_id", "assigned_actor_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field cannot be empty")
        return v


class NotificationActionRequest(BaseModel):
    """通知操作请求体（标记已读/确认）。不接受客户端身份信息。"""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ReassignTaskRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    new_actor_id: str
    new_role: str = ""
    expected_version: int
    occurred_at: str = ""
    correlation_id: str = ""

    @field_validator("organization_id", "new_actor_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field cannot be empty")
        return v


class HandoffTaskRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    handoff_to_actor_id: str
    handoff_to_role: str = ""
    handoff_reason: str = ""
    expected_version: int
    occurred_at: str = ""
    correlation_id: str = ""

    @field_validator("organization_id", "handoff_to_actor_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field cannot be empty")
        return v


class ClockAdvanceRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    minutes: int = 5

    @field_validator("minutes")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("minutes must be positive")
        if v > 1440:
            raise ValueError("minutes must be <= 1440 (24 hours)")
        return v


class CompleteTaskRequest(BaseModel):
    """任务完成请求。包含可选的临床操作字段。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    assigned_actor_id: str = ""
    expected_version: int
    # 临床操作字段（根据 task_type 可能需要）
    action_type: str = ""
    description: str = ""
    note: str = ""
    correlation_id: str = ""

    @field_validator("organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Field cannot be empty")
        return v
