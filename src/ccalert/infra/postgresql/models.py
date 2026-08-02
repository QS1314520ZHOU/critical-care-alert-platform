"""SQLAlchemy ORM models for PostgreSQL persistence.

Maps all domain aggregates to PostgreSQL tables with proper constraints,
indexes, and foreign keys.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all ORM models."""

    pass


# ---------------------------------------------------------------------------
# Risk Events
# ---------------------------------------------------------------------------


class RiskEventRow(Base):
    """Risk event persistent row."""

    __tablename__ = "risk_events"

    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(16), default="1.0")

    # Organization scope
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    # Patient scope
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dept_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    bed_code: Mapped[str] = mapped_column(String(64), nullable=False, default="")

    # Deduplication
    deduplication_key: Mapped[str] = mapped_column(String(256), nullable=False)
    episode_key: Mapped[str] = mapped_column(String(256), nullable=False, default="")

    # Source
    source_finding_id: Mapped[str] = mapped_column(String(64), nullable=False)

    # Classification
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    event_domain: Mapped[str] = mapped_column(String(32), nullable=False)

    # Severity & priority
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    priority: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)

    # Score
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    risk_window_hours: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Timeline
    first_detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Rule/model
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False)
    model_id: Mapped[str] = mapped_column(String(64), default="")
    model_version: Mapped[str] = mapped_column(String(32), default="")

    # Roles
    assigned_roles: Mapped[list[str]] = mapped_column(JSONB, default=list)

    # Optimistic lock
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Evidence snapshot (JSONB)
    evidence: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list)
    missing_data: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_risk_events_org_dedup", "organization_id", "deduplication_key"),
        Index("ix_risk_events_org_patient", "organization_id", "patient_id"),
        Index("ix_risk_events_org_encounter", "organization_id", "encounter_id"),
    )


# ---------------------------------------------------------------------------
# Event History (append-only)
# ---------------------------------------------------------------------------


class EventAcknowledgementRow(Base):
    __tablename__ = "event_acknowledgements"

    ack_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), ForeignKey("risk_events.event_id"), nullable=False, index=True)
    acknowledged_by: Mapped[str] = mapped_column(String(64), nullable=False)
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")


class EventActionRow(Base):
    __tablename__ = "event_actions"

    action_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), ForeignKey("risk_events.event_id"), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    performed_by: Mapped[str] = mapped_column(String(64), nullable=False)
    performed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    outcome: Mapped[str] = mapped_column(Text, default="")


class EventReviewRow(Base):
    __tablename__ = "event_reviews"

    review_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), ForeignKey("risk_events.event_id"), nullable=False, index=True)
    reviewed_by: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    outcome: Mapped[str] = mapped_column(Text, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")


class EventEscalationRow(Base):
    __tablename__ = "event_escalations"

    escalation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), ForeignKey("risk_events.event_id"), nullable=False, index=True)
    previous_priority: Mapped[str] = mapped_column(String(8), nullable=False)
    new_priority: Mapped[str] = mapped_column(String(8), nullable=False)
    escalation_level: Mapped[int] = mapped_column(Integer, default=1)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    escalated_by: Mapped[str] = mapped_column(String(64), nullable=False)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    policy_id: Mapped[str] = mapped_column(String(64), default="")
    target_roles: Mapped[list[str]] = mapped_column(JSONB, default=list)


class EventReopenedRow(Base):
    __tablename__ = "event_reopens"

    reopen_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), ForeignKey("risk_events.event_id"), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    reopened_by: Mapped[str] = mapped_column(String(64), nullable=False)
    reopened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    from_status: Mapped[str] = mapped_column(String(32), nullable=False)


class DeliveryRecordRow(Base):
    __tablename__ = "delivery_records"

    delivery_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(64), ForeignKey("risk_events.event_id"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    recipient_role: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_reason: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------------------
# Command Log
# ---------------------------------------------------------------------------


class CommandLogRow(Base):
    __tablename__ = "command_log"

    command_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    command_type: Mapped[str] = mapped_column(String(32), nullable=False)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    result_version: Mapped[int] = mapped_column(Integer, default=0)
    result_snapshot: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------------------
# Event Generation Receipts
# ---------------------------------------------------------------------------


class EventGenerationReceiptRow(Base):
    __tablename__ = "event_generation_receipts"

    receipt_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    finding_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    deduplication_key: Mapped[str] = mapped_column(String(256), nullable=False)
    episode_key: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    original_action: Mapped[str] = mapped_column(String(32), nullable=False)
    original_reason: Mapped[str] = mapped_column(String(32), nullable=False)
    event_version: Mapped[int] = mapped_column(Integer, nullable=False)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (UniqueConstraint("organization_id", "finding_id", name="uq_receipt_org_finding"),)


# ---------------------------------------------------------------------------
# Clinical Tasks
# ---------------------------------------------------------------------------


class ClinicalTaskRow(Base):
    __tablename__ = "clinical_tasks"

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_key: Mapped[str] = mapped_column(String(128), nullable=False)

    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)

    event_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    episode_key: Mapped[str] = mapped_column(String(256), nullable=False, default="")

    task_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description_code: Mapped[str] = mapped_column(String(64), nullable=False)

    assigned_role: Mapped[str] = mapped_column(String(32), default="")
    assigned_actor_id: Mapped[str] = mapped_column(String(64), default="", index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    source_event_version: Mapped[int] = mapped_column(Integer, default=0)
    required_event_status: Mapped[str] = mapped_column(String(32), default="")
    target_event_status: Mapped[str] = mapped_column(String(32), default="")

    correlation_id: Mapped[str] = mapped_column(String(64), default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (UniqueConstraint("organization_id", "task_key", name="uq_task_org_key"),)


# ---------------------------------------------------------------------------
# In-App Notifications
# ---------------------------------------------------------------------------


class InAppNotificationRow(Base):
    __tablename__ = "in_app_notifications"

    notification_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    deduplication_key: Mapped[str] = mapped_column(String(128), nullable=False)

    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    recipient_actor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    recipient_role: Mapped[str] = mapped_column(String(32), default="")

    event_id: Mapped[str] = mapped_column(String(64), default="")
    task_id: Mapped[str] = mapped_column(String(64), default="")

    notification_type: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="info")
    title_code: Mapped[str] = mapped_column(String(64), nullable=False)
    message_code: Mapped[str] = mapped_column(String(64), nullable=False)
    message_params: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]

    status: Mapped[str] = mapped_column(String(16), nullable=False, default="unread", index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    correlation_id: Mapped[str] = mapped_column(String(64), default="")

    __table_args__ = (UniqueConstraint("organization_id", "deduplication_key", name="uq_notification_org_dedup"),)


# ---------------------------------------------------------------------------
# Patient Records
# ---------------------------------------------------------------------------


class PatientRecordRow(Base):
    __tablename__ = "patient_records"

    organization_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    patient_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_: Mapped[dict[str, str]] = mapped_column("metadata", JSONB, default=dict)  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Encounter Records
# ---------------------------------------------------------------------------


class EncounterRecordRow(Base):
    __tablename__ = "encounter_records"

    encounter_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    admitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    discharged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    care_unit_code: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        UniqueConstraint("organization_id", "encounter_id", name="uq_encounter_org_id"),
        ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patient_records.organization_id", "patient_records.patient_id"],
            name="fk_encounter_patient_org",
        ),
    )


# ---------------------------------------------------------------------------
# Clinical Data Items
# ---------------------------------------------------------------------------


class ClinicalDataItemRow(Base):
    __tablename__ = "clinical_data_items"

    item_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    item_type: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    value_number: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str] = mapped_column(String(32), default="")

    clinical_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    supersedes_item_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    logical_signature: Mapped[str] = mapped_column(String(128), default="", index=True)

    source_code: Mapped[str] = mapped_column(String(32), default="manual")
    data_quality: Mapped[str] = mapped_column(String(32), default="valid")

    __table_args__ = (
        Index("ix_clinical_data_encounter_code", "encounter_id", "code"),
        Index("ix_clinical_data_org_sig", "organization_id", "logical_signature"),
        ForeignKeyConstraint(
            ["organization_id", "encounter_id"],
            ["encounter_records.organization_id", "encounter_records.encounter_id"],
            name="fk_clinical_data_encounter_org",
        ),
        ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patient_records.organization_id", "patient_records.patient_id"],
            name="fk_clinical_data_patient_org",
        ),
        ForeignKeyConstraint(
            ["supersedes_item_id"],
            ["clinical_data_items.item_id"],
            name="fk_clinical_data_supersedes",
        ),
    )


# ---------------------------------------------------------------------------
# Import Sessions
# ---------------------------------------------------------------------------


class ImportSessionRow(Base):
    """Import session persistent row."""

    __tablename__ = "clinical_data_imports"

    import_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)
    source_format: Mapped[str] = mapped_column(String(8), nullable=False)
    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class ImportRowRow(Base):
    """Import row persistent row."""

    __tablename__ = "clinical_data_import_rows"

    row_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    import_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("clinical_data_imports.import_id"), nullable=False, index=True
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="valid")
    normalized_data: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)
    error_message: Mapped[str] = mapped_column(Text, default="")
