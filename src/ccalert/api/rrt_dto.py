"""RRT/MET API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class CreateRrtCallRequest(BaseModel):
    """创建 RRT 呼叫请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    event_id: str = ""
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""
    trigger_type: str = "manual_call"
    trigger_reason: str = ""
    severity: str = "high"
    event_type: str = ""

    @field_validator("patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("patient_id cannot be empty")
        return v


class RrtTeamMemberDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_id: str
    name: str
    role: str
    department: str = ""


class RrtTransitionRequest(BaseModel):
    """RRT 状态转换请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_status: str
    expected_version: int
    note: str = ""
    team_leader_id: str = ""
    team_members: list[RrtTeamMemberDTO] = []

    @field_validator("target_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        allowed = {"accepted", "en_route", "on_scene", "intervention", "completed", "cancelled", "timeout_escalted"}
        if v not in allowed:
            raise ValueError(f"target_status must be one of {allowed}")
        return v


class RrtCallDTO(BaseModel):
    """RRT 呼叫响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    event_id: str = ""
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""
    trigger_type: str = ""
    trigger_reason: str = ""
    severity: str = ""
    event_type: str = ""
    status: str = ""
    status_label: str = ""
    version: int = 1
    team_leader_id: str = ""
    team_members: list[RrtTeamMemberDTO] = []
    called_at: str = ""
    accepted_at: str = ""
    en_route_at: str = ""
    on_scene_at: str = ""
    intervention_at: str = ""
    completed_at: str = ""
    elapsed_seconds: int = 0
    estimated_arrival_seconds: int = 0


class RrtTimelineEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    status: str
    actor_id: str = ""
    actor_name: str = ""
    timestamp: str
    note: str = ""


class RrtStatsDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    active_count: int = 0
    avg_response_time_seconds: float = 0.0
    success_rate: float = 0.0


class RrtCallListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    calls: list[RrtCallDTO]
    total_count: int = 0


class RrtTimelineResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str
    entries: list[RrtTimelineEntryDTO]
