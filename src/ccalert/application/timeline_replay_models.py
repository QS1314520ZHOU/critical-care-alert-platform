"""Timeline replay command and result models."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..domain.event_generation.decisions import EventGenerationAction, EventGenerationReason
from ..domain.timeline.models import PatientTimeline


def _empty_str_list() -> list[str]:
    return []


def _empty_str_int_dict() -> dict[str, int]:
    return {}


class ReplayFailurePolicy(StrEnum):
    """Policy for handling failures during replay."""

    FAIL_FAST = "fail_fast"  # Stop on first failure
    CONTINUE_ON_PARTIAL = "continue_on_partial"  # Continue on partial/ineligible
    CONTINUE_ON_ALL = "continue_on_all"  # Continue on all non-fatal errors


class ReplayCommand(BaseModel):
    """Command for historical timeline replay."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # The timeline to replay
    timeline: PatientTimeline

    # Identity
    replay_id: str

    # Time window
    start_at: datetime | None = None
    end_at: datetime | None = None

    # Evaluation configuration
    evaluation_interval_minutes: int = 60
    score_variant: str = "sofa_2_2025"
    execution_mode: str = "experimental"

    # Failure policy
    failure_policy: ReplayFailurePolicy = ReplayFailurePolicy.FAIL_FAST

    # Correlation
    correlation_id: str | None = None

    @field_validator("replay_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("replay_id cannot be empty")
        return v

    @field_validator("start_at", "end_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return v

    @field_validator("evaluation_interval_minutes")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("evaluation_interval_minutes must be positive")
        return v


class ReplayStepResult(BaseModel):
    """Result of one evaluation point during replay."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Timing
    evaluation_time: datetime

    # Input tracking
    input_item_ids: list[str] = Field(default_factory=_empty_str_list)
    excluded_item_ids: list[str] = Field(default_factory=_empty_str_list)
    exclusion_reasons: list[str] = Field(default_factory=_empty_str_list)

    # Evaluation
    evaluation_id: str = ""
    finding_id: str = ""
    result_status: str = ""
    score_total: float | None = None

    # Event generation
    event_action: EventGenerationAction | None = None
    event_reason: EventGenerationReason | None = None
    event_id: str = ""
    deduplication_key: str = ""
    episode_key: str = ""
    event_version: int | None = None
    idempotent_replay: bool = False

    # Data quality
    data_quality_flags: list[str] = Field(default_factory=_empty_str_list)
    warnings: list[str] = Field(default_factory=_empty_str_list)

    # Error handling
    error_category: str = ""
    retryable: bool = False

    # Snapshot hash
    input_snapshot_hash: str = ""

    # Correlation
    correlation_id: str | None = None


def _empty_step_results() -> list[ReplayStepResult]:
    return []


class ReplayStepStatus(StrEnum):
    """Status of a replay step."""

    SUCCESS = "success"
    IGNORED = "ignored"
    ERROR = "error"
    SKIPPED = "skipped"


class TimelineReplayReport(BaseModel):
    """Report of a complete timeline replay."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Identity
    replay_id: str
    timeline_id: str

    # Scope
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str

    # Timing
    started_at: datetime
    completed_at: datetime

    # Results
    result_status: str = "success"
    steps: list[ReplayStepResult] = Field(default_factory=_empty_step_results)

    # Summary
    created_event_ids: list[str] = Field(default_factory=_empty_str_list)
    episode_keys: list[str] = Field(default_factory=_empty_str_list)
    action_counts: dict[str, int] = Field(default_factory=_empty_str_int_dict)
    exclusion_summary: dict[str, int] = Field(default_factory=_empty_str_int_dict)
    data_quality_summary: dict[str, int] = Field(default_factory=_empty_str_int_dict)

    # Failures
    failures: list[str] = Field(default_factory=_empty_str_list)
    retryable_failures: list[str] = Field(default_factory=_empty_str_list)

    # Determinism
    replay_hash: str = ""

    @property
    def total_steps(self) -> int:
        return len(self.steps)

    @property
    def successful_steps(self) -> int:
        return sum(
            1 for s in self.steps if s.event_action is not None and s.event_action != EventGenerationAction.IGNORE
        )

    @property
    def ignored_steps(self) -> int:
        return sum(1 for s in self.steps if s.event_action == EventGenerationAction.IGNORE)

    @property
    def error_steps(self) -> int:
        return sum(1 for s in self.steps if s.error_category)
