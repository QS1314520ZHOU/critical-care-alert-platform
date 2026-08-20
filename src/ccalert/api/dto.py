"""API request/response DTOs.

All DTOs are frozen and forbid extra fields.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


class HealthResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    service: str = "ccalert-clinical-risk-workbench"
    version: str = "0.1.0"
    storage_mode: str = "memory"
    production_ready: bool = False
    warning: str = "仅用于本地开发和功能演示，服务重启后数据丢失，不可用于临床生产。"


# ---------------------------------------------------------------------------
# Demo / Replay
# ---------------------------------------------------------------------------


class DemoReplayRequest(BaseModel):
    """Request body for demo timeline replay. Currently empty; scenario is in URL path."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ReplayStepDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    evaluation_time: str
    score_total: float | None = None
    event_action: str | None = None
    event_reason: str | None = None
    event_id: str = ""
    deduplication_key: str = ""
    episode_key: str = ""
    event_version: int | None = None
    idempotent_replay: bool = False
    data_quality_flags: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error_category: str = ""


class ReplayReportDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    replay_id: str
    timeline_id: str
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    started_at: str
    completed_at: str
    result_status: str
    total_steps: int
    created_event_count: int
    episode_keys: list[str]
    action_counts: dict[str, int]
    steps: list[ReplayStepDTO]
    replay_hash: str


# ---------------------------------------------------------------------------
# Patient Risk Summary
# ---------------------------------------------------------------------------


class PatientRiskSummaryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    active_event_count: int
    highest_severity: str
    highest_priority: str
    latest_event_at: str | None = None
    data_quality_status: str


class PatientListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    patients: list[PatientRiskSummaryDTO]
    next_cursor: str | None = None
    total_count: int


# ---------------------------------------------------------------------------
# Evidence / MissingData
# ---------------------------------------------------------------------------


class EvidenceItemDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    display_name: str
    value_number: float | None = None
    value_text: str | None = None
    unit: str = ""
    observed_at: str
    data_quality: str = "valid"
    rationale: str = ""


class MissingDataItemDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    display_name: str
    category: str
    reason: str = ""
    impact: str = ""


# ---------------------------------------------------------------------------
# RiskEvent
# ---------------------------------------------------------------------------


class RiskEventDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    schema_version: str
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    dept_code: str
    bed_code: str
    deduplication_key: str
    episode_key: str
    source_finding_id: str
    event_type: str
    event_domain: str
    severity: str
    priority: str
    status: str
    risk_score: float
    risk_window_hours: float
    confidence: float | None = None
    first_detected_at: str
    last_evaluated_at: str
    next_review_at: str | None = None
    rule_id: str
    rule_version: str
    assigned_roles: list[str] = Field(default_factory=list)
    version: int
    evidence: list[EvidenceItemDTO] = Field(default_factory=list[EvidenceItemDTO])
    missing_data: list[MissingDataItemDTO] = Field(default_factory=list[MissingDataItemDTO])
    allowed_actions: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class EventListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    events: list[RiskEventDTO]
    next_cursor: str | None = None
    total_count: int


# ---------------------------------------------------------------------------
# Event History
# ---------------------------------------------------------------------------


class HistoryEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    record_type: str
    timestamp: str
    actor: str
    detail: str


class EventHistoryResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    entries: list[HistoryEntryDTO]


# ---------------------------------------------------------------------------
# Lifecycle Commands
# ---------------------------------------------------------------------------


class LifecycleCommandRequest(BaseModel):
    """Base for all lifecycle command requests.

    Identity (actor_id, organization_id) is injected from auth context via CurrentActor.
    Clients must NOT supply these fields.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    expected_version: int
    occurred_at: datetime | None = None
    correlation_id: str = ""

    @field_validator("occurred_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("occurred_at must be timezone-aware")
        return v


class AcknowledgeRequest(LifecycleCommandRequest):
    note: str = ""


class StartAssessmentRequest(LifecycleCommandRequest):
    pass


class RecordActionRequest(LifecycleCommandRequest):
    action_type: str
    description: str

    @field_validator("action_type")
    @classmethod
    def _non_empty_action(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("action_type cannot be empty")
        return v


class ScheduleReviewRequest(LifecycleCommandRequest):
    pass


class ResolveRequest(LifecycleCommandRequest):
    note: str = ""


class DismissFalsePositiveRequest(LifecycleCommandRequest):
    """Dismiss a risk event as false positive."""

    note: str = ""


class CancelDataErrorRequest(LifecycleCommandRequest):
    """Cancel a risk event due to data error."""

    note: str = ""


class ReopenRequest(LifecycleCommandRequest):
    """Reopen a resolved risk event."""

    reason: str = ""

    @field_validator("reason")
    @classmethod
    def _non_empty_reason(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("reason cannot be empty")
        return v


class EscalateRequest(LifecycleCommandRequest):
    """Escalate a risk event priority."""

    to_priority: str
    reason: str = ""

    @field_validator("to_priority")
    @classmethod
    def _valid_priority(cls, v: str) -> str:
        allowed = {"p0", "p1", "p2", "p3"}
        if v not in allowed:
            raise ValueError(f"to_priority must be one of {allowed}")
        return v


class ErrorResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
    current_status: str = ""
    requested_action: str = ""
