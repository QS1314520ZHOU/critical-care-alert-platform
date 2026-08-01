"""EventGenerationReceipt: append-only record of processed findings.

Each receipt records that a specific finding (by finding_id) has been
successfully processed for a specific organization. This enables true
idempotency: any finding_id that has been processed before will be
recognized as an exact duplicate, regardless of the current state of
the RiskEvent.

Identity: organization_id + finding_id (unique)

Privacy note: This model does NOT contain direct patient identifiers
(name, ID number, phone) or clinical payload (evidence text, diagnoses).
However, internal scope identifiers (patient_id, encounter_id, facility_id)
are sensitive and require access control and log redaction.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .decisions import EventGenerationAction, EventGenerationReason


class EventGenerationReceipt(BaseModel):
    """Immutable record of a processed finding.

    Frozen and extra=forbid. All datetime fields timezone-aware.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Identity
    receipt_id: str

    # Scope
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str

    # Finding identity
    finding_id: str

    # Result
    event_id: str
    deduplication_key: str
    episode_key: str

    # Decision
    original_action: EventGenerationAction
    original_reason: EventGenerationReason
    event_version: int

    # Timing
    processed_at: datetime

    # Correlation
    correlation_id: str | None = None

    @field_validator(
        "receipt_id",
        "organization_id",
        "finding_id",
        "event_id",
        "deduplication_key",
    )
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID fields cannot be empty")
        return v

    @field_validator("processed_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("processed_at must be timezone-aware")
        return v
