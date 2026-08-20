"""抢救记录 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class StartRescueRequest(BaseModel):
    """开始抢救请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""
    diagnosis: str = ""
    rescue_type: str = "cardiac_arrest"
    trigger_reason: str = ""
    event_id: str = ""
    rrt_call_id: str = ""
    team_leader_name: str = ""

    @field_validator("patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("patient_id cannot be empty")
        return v


class AddTimelineEntryRequest(BaseModel):
    """添加时间轴节点请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    event_type: str
    title: str = ""
    description: str = ""
    actor_name: str = ""
    heart_rate: int | None = None
    blood_pressure_systolic: int | None = None
    blood_pressure_diastolic: int | None = None
    spo2: int | None = None
    respiratory_rate: int | None = None
    temperature: float | None = None
    drug_name: str = ""
    drug_dose: str = ""
    drug_route: str = ""
    is_acls_action: bool = False

    @field_validator("event_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        allowed = {"event", "action", "assessment", "drug", "decision", "vital_sign", "team"}
        if v not in allowed:
            raise ValueError(f"event_type must be one of {allowed}")
        return v


class AddTeamMemberRequest(BaseModel):
    """添加团队成员请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_id: str
    actor_name: str = ""
    role: str = ""


class EndRescueRequest(BaseModel):
    """结束抢救请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    outcome: str
    outcome_notes: str = ""
    expected_version: int

    @field_validator("outcome")
    @classmethod
    def _valid_outcome(cls, v: str) -> str:
        allowed = {"rosc", "terminated", "transferred"}
        if v not in allowed:
            raise ValueError(f"outcome must be one of {allowed}")
        return v


class RescueRecordDTO(BaseModel):
    """抢救记录响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rescue_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""
    diagnosis: str = ""
    rescue_type: str = ""
    trigger_reason: str = ""
    status: str = ""
    status_label: str = ""
    event_id: str = ""
    rrt_call_id: str = ""
    started_at: str = ""
    ended_at: str = ""
    duration_seconds: int = 0
    cpr_start_at: str = ""
    cpr_duration_seconds: int = 0
    defibrillation_count: int = 0
    intubation_at: str = ""
    team_leader_id: str = ""
    team_leader_name: str = ""
    outcome: str = ""
    outcome_notes: str = ""
    version: int = 1


class RescueTimelineEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    event_type: str
    timestamp: str
    title: str = ""
    description: str = ""
    actor_id: str = ""
    actor_name: str = ""
    heart_rate: int | None = None
    blood_pressure_systolic: int | None = None
    blood_pressure_diastolic: int | None = None
    spo2: int | None = None
    respiratory_rate: int | None = None
    temperature: float | None = None
    drug_name: str = ""
    drug_dose: str = ""
    drug_route: str = ""
    is_acls_action: bool = False


class RescueTeamMemberDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    member_id: str
    actor_id: str
    actor_name: str
    role: str = ""
    joined_at: str = ""


class RescueListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    records: list[RescueRecordDTO]
    total_count: int = 0


class RescueTimelineResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rescue_id: str
    entries: list[RescueTimelineEntryDTO]


class RescueTeamResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rescue_id: str
    members: list[RescueTeamMemberDTO]
