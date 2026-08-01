"""Event generation command and result models.

These models define the input (command) and output (result) of the
event generation service.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from ..domain.event_generation.decisions import EventGenerationAction, EventGenerationReason
from ..domain.risk_event import RiskEvent
from ..domain.risk_finding import RiskFinding


class EventGenerationCommand(BaseModel):
    """Command for generating a RiskEvent from a RiskFinding.

    Frozen and extra=forbid to ensure immutability and strict validation.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # The finding to process
    finding: RiskFinding

    # Evaluation result status (complete, partial, insufficient)
    evaluation_result_status: str

    # Organizational scope
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str

    # Location (optional)
    dept_code: str = ""
    bed_code: str = ""

    # Timing
    evaluation_time: datetime

    # Correlation and idempotency
    correlation_id: str | None = None
    idempotency_key: str | None = None

    # Input snapshot hash for deterministic IDs
    input_snapshot_hash: str = ""

    # Rulepack metadata
    rulepack_hash: str = ""
    rulepack_lifecycle_status: str = "production"
    rulepack_approval_status: str = "approved"

    # Execution context
    execution_mode: str = "experimental"

    # Actor identity (system for automated generation)
    actor_id: str = "system"

    @field_validator("organization_id", "facility_id", "patient_id", "encounter_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("scope ID fields cannot be empty")
        return v

    @field_validator("evaluation_time")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("evaluation_time must be timezone-aware")
        return v

    @field_validator("evaluation_result_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        if v not in {"complete", "partial", "insufficient", "error"}:
            raise ValueError(f"invalid evaluation_result_status: {v}")
        return v


class EventGenerationResult(BaseModel):
    """Result of event generation.

    Contains the action taken, the reason, and the resulting event (if any).
    Frozen and extra=forbid for immutability.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Decision
    action: EventGenerationAction
    reason_code: EventGenerationReason

    # The resulting event (None if IGNORE)
    event: RiskEvent | None = None

    # Version tracking
    previous_event_version: int | None = None
    current_event_version: int | None = None

    # Keys
    deduplication_key: str = ""
    episode_key: str = ""

    # Source tracking
    source_finding_id: str = ""

    # Idempotency
    idempotent_replay: bool = False

    # Retryable (for optimistic lock conflicts)
    retryable: bool = False

    # Warnings and data quality
    warnings: list[str] = []
    data_quality_flags: list[str] = []

    # Correlation
    correlation_id: str | None = None

    @field_validator("source_finding_id")
    @classmethod
    def _non_empty_source(cls, v: str) -> str:
        # Allow empty for IGNORE results
        return v

    @property
    def success(self) -> bool:
        """Whether the generation was successful (not IGNORE)."""
        return self.action != EventGenerationAction.IGNORE
