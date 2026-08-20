"""SQLAlchemy ORM models for PostgreSQL persistence.

Maps all domain aggregates to PostgreSQL tables with proper constraints,
indexes, and foreign keys.
"""

from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    PrimaryKeyConstraint,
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


# ---------------------------------------------------------------------------
# RBAC
# ---------------------------------------------------------------------------


class PermissionRow(Base):
    """Permission catalog row."""

    __tablename__ = "permissions"

    permission_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    resource: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")


class RoleRow(Base):
    """Role row."""

    __tablename__ = "roles"

    role_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    permission_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)
    is_system: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_role_org_name"),)


class UserRoleRow(Base):
    """User-role assignment row."""

    __tablename__ = "user_roles"

    assignment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    role_id: Mapped[str] = mapped_column(String(64), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    assigned_by: Mapped[str] = mapped_column(String(64), default="")

    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", "role_id", name="uq_user_role_org"),
        ForeignKeyConstraint(
            ["organization_id", "role_id"],
            ["roles.organization_id", "roles.role_id"],
            name="fk_user_role_role",
        ),
        Index("ix_user_roles_org_user", "organization_id", "user_id"),
    )


class DataScopeRow(Base):
    """Data scope row for row-level security."""

    __tablename__ = "data_scopes"

    scope_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    facility_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)
    department_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)
    ward_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)

    __table_args__ = (Index("ix_data_scopes_org_user", "organization_id", "user_id"),)


# ---------------------------------------------------------------------------
# Audit Events (append-only)
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# RRT/MET Calls
# ---------------------------------------------------------------------------


class RrtCallRow(Base):
    """RRT/MET call persistent row."""

    __tablename__ = "rrt_calls"

    call_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    # Patient scope
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_id: Mapped[str] = mapped_column(String(64), default="")

    # Patient info (denormalized for list display)
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    dept_code: Mapped[str] = mapped_column(String(32), default="", index=True)
    dept_name: Mapped[str] = mapped_column(String(64), default="")

    # Call info
    trigger_type: Mapped[str] = mapped_column(String(32), nullable=False)
    trigger_reason: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="high")
    event_type: Mapped[str] = mapped_column(String(64), default="")

    # Status
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    # Team
    team_leader_id: Mapped[str] = mapped_column(String(64), default="")
    team_members: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list)

    # Timestamps
    called_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    en_route_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    on_scene_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    intervention_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Computed fields
    elapsed_seconds: Mapped[int] = mapped_column(Integer, default=0)
    estimated_arrival_seconds: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        Index("ix_rrt_calls_org_status", "organization_id", "status"),
        Index("ix_rrt_calls_org_dept", "organization_id", "dept_code"),
    )


class RrtTimelineRow(Base):
    """RRT timeline entry persistent row (append-only)."""

    __tablename__ = "rrt_timeline"

    entry_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    call_id: Mapped[str] = mapped_column(String(64), ForeignKey("rrt_calls.call_id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), default="")
    actor_name: Mapped[str] = mapped_column(String(64), default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")


# ---------------------------------------------------------------------------
# Consultation (危急会诊)
# ---------------------------------------------------------------------------


class ConsultationRow(Base):
    """Consultation request persistent row."""

    __tablename__ = "consultations"

    consultation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    dept_code: Mapped[str] = mapped_column(String(32), default="")
    dept_name: Mapped[str] = mapped_column(String(64), default="")
    diagnosis: Mapped[str] = mapped_column(Text, default="")

    consultation_type: Mapped[str] = mapped_column(String(32), nullable=False, default="critical")
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="emergency")
    reason: Mapped[str] = mapped_column(Text, default="")
    clinical_summary: Mapped[str] = mapped_column(Text, default="")
    key_findings: Mapped[str] = mapped_column(Text, default="")

    requester_id: Mapped[str] = mapped_column(String(64), default="")
    requester_name: Mapped[str] = mapped_column(String(64), default="")
    requester_dept: Mapped[str] = mapped_column(String(64), default="")
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    target_dept: Mapped[str] = mapped_column(String(64), default="")
    target_dept_name: Mapped[str] = mapped_column(String(64), default="")
    target_doctor_id: Mapped[str] = mapped_column(String(64), default="")
    target_doctor_name: Mapped[str] = mapped_column(String(64), default="")

    event_id: Mapped[str] = mapped_column(String(64), default="")

    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    accepted_by: Mapped[str] = mapped_column(String(64), default="")
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_by: Mapped[str] = mapped_column(String(64), default="")
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str] = mapped_column(Text, default="")
    cancelled_by: Mapped[str] = mapped_column(String(64), default="")
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str] = mapped_column(Text, default="")
    conclusion: Mapped[str] = mapped_column(Text, default="")
    recommendations: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    elapsed_minutes: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (
        Index("ix_consultations_org_status", "organization_id", "status"),
        Index("ix_consultations_org_dept", "organization_id", "dept_code"),
    )


class ConsultationTimelineRow(Base):
    __tablename__ = "consultation_timeline"

    entry_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    consultation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("consultations.consultation_id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), default="")
    actor_name: Mapped[str] = mapped_column(String(64), default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")


# ---------------------------------------------------------------------------
# ICU Transfer (ICU 转入)
# ---------------------------------------------------------------------------


class IcuTransferRow(Base):
    __tablename__ = "icu_transfers"

    transfer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    dept_code: Mapped[str] = mapped_column(String(32), default="")
    dept_name: Mapped[str] = mapped_column(String(64), default="")
    diagnosis: Mapped[str] = mapped_column(Text, default="")

    transfer_type: Mapped[str] = mapped_column(String(32), nullable=False, default="emergency")
    reason: Mapped[str] = mapped_column(Text, default="")
    clinical_summary: Mapped[str] = mapped_column(Text, default="")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="high")

    target_icu_code: Mapped[str] = mapped_column(String(32), default="")
    target_icu_name: Mapped[str] = mapped_column(String(64), default="")
    target_bed_code: Mapped[str] = mapped_column(String(32), default="")

    requester_id: Mapped[str] = mapped_column(String(64), default="")
    requester_name: Mapped[str] = mapped_column(String(64), default="")
    requester_dept: Mapped[str] = mapped_column(String(64), default="")
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    event_id: Mapped[str] = mapped_column(String(64), default="")
    consultation_id: Mapped[str] = mapped_column(String(64), default="")

    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    approved_by: Mapped[str] = mapped_column(String(64), default="")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_by: Mapped[str] = mapped_column(String(64), default="")
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str] = mapped_column(Text, default="")
    transfer_team: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[str] = mapped_column(String(64), default="")
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    elapsed_minutes: Mapped[int] = mapped_column(Integer, default=0)

    __table_args__ = (Index("ix_icu_transfers_org_status", "organization_id", "status"),)


class IcuTransferTimelineRow(Base):
    __tablename__ = "icu_transfer_timeline"

    entry_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    transfer_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("icu_transfers.transfer_id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), default="")
    actor_name: Mapped[str] = mapped_column(String(64), default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")


# ---------------------------------------------------------------------------
# ICU Bed Pool (ICU 床位池)
# ---------------------------------------------------------------------------


class IcuBedRow(Base):
    __tablename__ = "icu_beds"

    bed_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    bed_code: Mapped[str] = mapped_column(String(32), nullable=False)
    bed_name: Mapped[str] = mapped_column(String(64), default="")
    icu_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    icu_name: Mapped[str] = mapped_column(String(64), default="")
    bed_type: Mapped[str] = mapped_column(String(32), nullable=False, default="standard")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="available", index=True)

    patient_id: Mapped[str] = mapped_column(String(64), default="")
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    admitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expected_discharge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    has_ventilator: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    has_monitor: Mapped[bool] = mapped_column(sa.Boolean, default=True)
    has_infusion_pump: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    notes: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        UniqueConstraint("organization_id", "bed_code", name="uq_icu_bed_org_code"),
        Index("ix_icu_beds_org_icu", "organization_id", "icu_code"),
    )


# ---------------------------------------------------------------------------
# Transfer Assessment (转运评估)
# ---------------------------------------------------------------------------


class TransferAssessmentRow(Base):
    __tablename__ = "transfer_assessments"

    assessment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    dept_code: Mapped[str] = mapped_column(String(32), default="")
    dept_name: Mapped[str] = mapped_column(String(64), default="")
    diagnosis: Mapped[str] = mapped_column(Text, default="")

    transfer_type: Mapped[str] = mapped_column(String(32), nullable=False, default="intra_hospital")
    source_location: Mapped[str] = mapped_column(String(128), default="")
    destination_location: Mapped[str] = mapped_column(String(128), default="")
    transfer_reason: Mapped[str] = mapped_column(Text, default="")

    vital_signs_score: Mapped[int] = mapped_column(Integer, default=10)
    respiratory_score: Mapped[int] = mapped_column(Integer, default=10)
    circulatory_score: Mapped[int] = mapped_column(Integer, default=10)
    neurological_score: Mapped[int] = mapped_column(Integer, default=10)
    medication_score: Mapped[int] = mapped_column(Integer, default=10)
    equipment_score: Mapped[int] = mapped_column(Integer, default=10)

    total_score: Mapped[int] = mapped_column(Integer, default=60)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    is_transferable: Mapped[bool] = mapped_column(sa.Boolean, default=True)
    required_equipment: Mapped[list[str]] = mapped_column(JSONB, default=list)
    required_personnel: Mapped[list[str]] = mapped_column(JSONB, default=list)
    notes: Mapped[str] = mapped_column(Text, default="")

    event_id: Mapped[str] = mapped_column(String(64), default="")
    consultation_id: Mapped[str] = mapped_column(String(64), default="")

    assessor_id: Mapped[str] = mapped_column(String(64), default="")
    assessor_name: Mapped[str] = mapped_column(String(64), default="")
    assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    reviewer_id: Mapped[str] = mapped_column(String(64), default="")
    reviewer_name: Mapped[str] = mapped_column(String(64), default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str] = mapped_column(Text, default="")

    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_transfer_assessments_org_status", "organization_id", "status"),)


class TransferAssessmentTimelineRow(Base):
    __tablename__ = "transfer_assessment_timeline"

    entry_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    assessment_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("transfer_assessments.assessment_id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), default="")
    actor_name: Mapped[str] = mapped_column(String(64), default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")


# ---------------------------------------------------------------------------
# Rescue Record (抢救记录)
# ---------------------------------------------------------------------------


class RescueRecordRow(Base):
    __tablename__ = "rescue_records"

    rescue_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    dept_code: Mapped[str] = mapped_column(String(32), default="")
    dept_name: Mapped[str] = mapped_column(String(64), default="")
    diagnosis: Mapped[str] = mapped_column(Text, default="")

    rescue_type: Mapped[str] = mapped_column(String(32), nullable=False, default="cardiac_arrest")
    trigger_reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)

    event_id: Mapped[str] = mapped_column(String(64), default="")
    rrt_call_id: Mapped[str] = mapped_column(String(64), default="")

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)

    cpr_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cpr_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cpr_duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    defibrillation_count: Mapped[int] = mapped_column(Integer, default=0)
    intubation_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    team_leader_id: Mapped[str] = mapped_column(String(64), default="")
    team_leader_name: Mapped[str] = mapped_column(String(64), default="")

    outcome: Mapped[str] = mapped_column(String(32), default="")
    outcome_notes: Mapped[str] = mapped_column(Text, default="")

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_rescue_records_org_status", "organization_id", "status"),)


class RescueTimelineRow(Base):
    __tablename__ = "rescue_timeline"

    entry_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rescue_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("rescue_records.rescue_id"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    title: Mapped[str] = mapped_column(Text, default="")
    description: Mapped[str] = mapped_column(Text, default="")
    actor_id: Mapped[str] = mapped_column(String(64), default="")
    actor_name: Mapped[str] = mapped_column(String(64), default="")

    heart_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blood_pressure_systolic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blood_pressure_diastolic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spo2: Mapped[int | None] = mapped_column(Integer, nullable=True)
    respiratory_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)

    drug_name: Mapped[str] = mapped_column(String(64), default="")
    drug_dose: Mapped[str] = mapped_column(String(32), default="")
    drug_route: Mapped[str] = mapped_column(String(16), default="")
    is_acls_action: Mapped[bool] = mapped_column(sa.Boolean, default=False)


class RescueTeamRow(Base):
    __tablename__ = "rescue_team"

    member_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rescue_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("rescue_records.rescue_id"), nullable=False, index=True
    )
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(64), default="")
    role: Mapped[str] = mapped_column(String(64), default="")
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------------------
# Emergency Cart (抢救车管理)
# ---------------------------------------------------------------------------


class EmergencyCartRow(Base):
    __tablename__ = "emergency_carts"

    cart_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    facility_id: Mapped[str] = mapped_column(String(64), nullable=False)

    cart_code: Mapped[str] = mapped_column(String(32), nullable=False)
    cart_name: Mapped[str] = mapped_column(String(64), default="")
    location: Mapped[str] = mapped_column(String(128), default="")
    dept_code: Mapped[str] = mapped_column(String(32), default="")
    dept_name: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ready")

    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_checked_by: Mapped[str] = mapped_column(String(64), default="")
    next_check_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (UniqueConstraint("organization_id", "cart_code", name="uq_cart_org_code"),)


class CartItemRow(Base):
    __tablename__ = "cart_items"

    item_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    cart_id: Mapped[str] = mapped_column(String(64), ForeignKey("emergency_carts.cart_id"), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    item_type: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    specification: Mapped[str] = mapped_column(String(128), default="")
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    required_quantity: Mapped[int] = mapped_column(Integer, default=0)
    unit: Mapped[str] = mapped_column(String(16), default="")

    expiry_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    batch_number: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="available")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CartCheckRecordRow(Base):
    __tablename__ = "cart_check_records"

    check_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    cart_id: Mapped[str] = mapped_column(String(64), ForeignKey("emergency_carts.cart_id"), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)

    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    checked_by: Mapped[str] = mapped_column(String(64), default="")
    checker_name: Mapped[str] = mapped_column(String(64), default="")
    check_type: Mapped[str] = mapped_column(String(16), nullable=False, default="daily")

    is_complete: Mapped[bool] = mapped_column(sa.Boolean, default=True)
    missing_items: Mapped[list[str]] = mapped_column(JSONB, default=list)
    expired_items: Mapped[list[str]] = mapped_column(JSONB, default=list)
    notes: Mapped[str] = mapped_column(Text, default="")

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


# ---------------------------------------------------------------------------
# Audit Events (append-only)
# ---------------------------------------------------------------------------


class AuditEventRow(Base):
    """Audit event persistent row. Append-only: once created, never modified or deleted."""

    __tablename__ = "audit_events"

    audit_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Actor
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)

    # Action
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    resource: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), default="")

    # Change details
    before_state: Mapped[str] = mapped_column(String(256), default="")
    after_state: Mapped[str] = mapped_column(String(256), default="")
    changes: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)

    # Context
    correlation_id: Mapped[str] = mapped_column(String(64), default="")
    ip_address: Mapped[str] = mapped_column(String(45), default="")
    user_agent: Mapped[str] = mapped_column(Text, default="")
    detail: Mapped[str] = mapped_column(Text, default="")

    __table_args__ = (
        Index("ix_audit_events_org_timestamp", "organization_id", "timestamp"),
        Index("ix_audit_events_org_actor", "organization_id", "actor_id"),
        Index("ix_audit_events_org_resource", "organization_id", "resource"),
    )


# ---------------------------------------------------------------------------
# M7: Data Source Management
# ---------------------------------------------------------------------------


class DataSourceRow(Base):
    """数据源 ORM 模型。"""

    __tablename__ = "data_sources"

    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    protocol_config: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    auth_config_ref: Mapped[str] = mapped_column(String(128), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    __table_args__ = (
        Index("ix_data_sources_org", "organization_id"),
        Index("ix_data_sources_org_status", "organization_id", "status"),
        UniqueConstraint("organization_id", "name", name="uq_data_source_org_name"),
    )


class EndpointRow(Base):
    """端点 ORM 模型。"""

    __tablename__ = "endpoints"

    endpoint_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("data_sources.source_id", ondelete="CASCADE"), nullable=False
    )
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    endpoint_type: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(256), default="")
    url: Mapped[str] = mapped_column(String(1024), default="")
    host: Mapped[str] = mapped_column(String(256), default="")
    port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="offline")
    last_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    consecutive_errors: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metadata_: Mapped[dict[str, object]] = mapped_column("metadata", JSONB, default=dict)  # type: ignore[assignment]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_endpoints_source", "source_id"),
        Index("ix_endpoints_org", "organization_id"),
    )


class SourceHealthSnapshotRow(Base):
    """数据源健康快照 ORM 模型。"""

    __tablename__ = "source_health_snapshots"

    snapshot_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("data_sources.source_id", ondelete="CASCADE"), nullable=False
    )
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    latency_ms: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    endpoint_statuses: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    detail: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]

    __table_args__ = (
        Index("ix_health_snapshots_source", "source_id", "checked_at"),
        Index("ix_health_snapshots_org", "organization_id"),
    )


# ---------------------------------------------------------------------------
# M7.2: Mapping Rules
# ---------------------------------------------------------------------------


class MappingRuleRow(Base):
    """编码映射规则 ORM 模型。"""

    __tablename__ = "mapping_rules"

    rule_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_system: Mapped[str] = mapped_column(String(64), nullable=False)
    source_code: Mapped[str] = mapped_column(String(128), nullable=False)
    target_code: Mapped[str] = mapped_column(String(128), nullable=False)
    source_display: Mapped[str] = mapped_column(String(256), default="")
    target_display: Mapped[str] = mapped_column(String(256), default="")
    mapping_type: Mapped[str] = mapped_column(String(32), nullable=False, default="direct")
    transform_config: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_mapping_rules_org", "organization_id"),
        Index("ix_mapping_rules_org_system", "organization_id", "source_system"),
        UniqueConstraint("organization_id", "source_system", "source_code", name="uq_mapping_rule_org_sys_code"),
    )


class UnitConversionRuleRow(Base):
    """单位转换规则 ORM 模型。"""

    __tablename__ = "unit_conversion_rules"

    rule_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    from_unit: Mapped[str] = mapped_column(String(64), nullable=False)
    to_unit: Mapped[str] = mapped_column(String(64), nullable=False)
    concept: Mapped[str] = mapped_column(String(64), default="")
    formula_type: Mapped[str] = mapped_column(String(32), nullable=False, default="linear")
    factor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    offset: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    custom_formula: Mapped[str] = mapped_column(Text, default="")
    precision: Mapped[int] = mapped_column(Integer, nullable=False, default=4)
    reference: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_unit_conversions_org", "organization_id"),
        UniqueConstraint("organization_id", "from_unit", "to_unit", "concept", name="uq_unit_conv_org_from_to_concept"),
    )


# ---------------------------------------------------------------------------
# M7.3: Dead Letter Queue
# ---------------------------------------------------------------------------


class DeadLetterRow(Base):
    """死信记录 ORM 模型。"""

    __tablename__ = "dead_letters"

    record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), default="")
    source_system: Mapped[str] = mapped_column(String(64), default="")
    message_type: Mapped[str] = mapped_column(String(64), default="")
    original_payload: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    error_message: Mapped[str] = mapped_column(Text, default="")
    error_code: Mapped[str] = mapped_column(String(64), default="")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    resolution_note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_dead_letters_org", "organization_id"),
        Index("ix_dead_letters_org_status", "organization_id", "status"),
    )


class ReplayJobRow(Base):
    """重放任务 ORM 模型。"""

    __tablename__ = "replay_jobs"

    job_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    record_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    success_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failure_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (Index("ix_replay_jobs_org", "organization_id"),)


# ---------------------------------------------------------------------------
# M7.4: Data Quality Incidents
# ---------------------------------------------------------------------------


class DataQualityIncidentRow(Base):
    """数据质量事件 ORM 模型。"""

    __tablename__ = "data_quality_incidents"

    incident_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), default="")
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    incident_type: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="detected")
    title: Mapped[str] = mapped_column(String(256), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    affected_code: Mapped[str] = mapped_column(String(64), default="")
    root_cause: Mapped[str] = mapped_column(Text, default="")
    resolution: Mapped[str] = mapped_column(Text, default="")
    detail: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_dq_incidents_org", "organization_id"),
        Index("ix_dq_incidents_org_status", "organization_id", "status"),
    )


# ---------------------------------------------------------------------------
# M6.1: Critical Lab Values
# ---------------------------------------------------------------------------


class CriticalLabValueRow(Base):
    """检验危急值 ORM 模型。"""

    __tablename__ = "critical_lab_values"

    value_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    dept_code: Mapped[str] = mapped_column(String(32), default="")
    dept_name: Mapped[str] = mapped_column(String(64), default="")
    test_item: Mapped[str] = mapped_column(String(128), nullable=False)
    test_code: Mapped[str] = mapped_column(String(64), default="")
    result_value: Mapped[str] = mapped_column(String(64), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), default="")
    reference_range: Mapped[str] = mapped_column(String(64), default="")
    flag: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    specimen_type: Mapped[str] = mapped_column(String(32), default="")
    report_source: Mapped[str] = mapped_column(String(16), default="lis")
    rule_id: Mapped[str] = mapped_column(String(64), default="")
    rule_name: Mapped[str] = mapped_column(String(128), default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    notifier_id: Mapped[str] = mapped_column(String(64), default="")
    notifier_name: Mapped[str] = mapped_column(String(64), default="")
    acknowledged_by: Mapped[str] = mapped_column(String(64), default="")
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    handled_by: Mapped[str] = mapped_column(String(64), default="")
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    handling_note: Mapped[str] = mapped_column(Text, default="")
    recheck_value: Mapped[str] = mapped_column(String(64), default="")
    recheck_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recheck_by: Mapped[str] = mapped_column(String(64), default="")
    recheck_note: Mapped[str] = mapped_column(Text, default="")
    event_id: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_clv_org_status", "organization_id", "status"),
        Index("ix_clv_org_patient", "organization_id", "patient_id"),
        Index("ix_clv_org_dept", "organization_id", "dept_code"),
    )


class CriticalLabTimelineRow(Base):
    """危急值时间轴 ORM 模型。"""

    __tablename__ = "critical_lab_timeline"

    entry_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("critical_lab_values.value_id"), nullable=False, index=True
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), default="")
    actor_name: Mapped[str] = mapped_column(String(64), default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")
    from_status: Mapped[str] = mapped_column(String(32), default="")
    to_status: Mapped[str] = mapped_column(String(32), default="")


# ---------------------------------------------------------------------------
# M6.2: Nursing
# ---------------------------------------------------------------------------


class NursingAssessmentRow(Base):
    """护理评估 ORM 模型。"""

    __tablename__ = "nursing_assessments"

    assessment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    dept_code: Mapped[str] = mapped_column(String(32), default="")
    assessment_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_level: Mapped[str] = mapped_column(String(16), default="")
    details: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    assessed_by: Mapped[str] = mapped_column(String(64), default="")
    assessed_by_name: Mapped[str] = mapped_column(String(64), default="")
    assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_na_org_patient", "organization_id", "patient_id"),
        Index("ix_na_org_type", "organization_id", "assessment_type"),
    )


class NursingObservationRow(Base):
    """护理观察 ORM 模型。"""

    __tablename__ = "nursing_observations"

    observation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    observation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    heart_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    systolic_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    diastolic_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spo2: Mapped[int | None] = mapped_column(Integer, nullable=True)
    respiratory_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    intake_total_ml: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_total_ml: Mapped[int | None] = mapped_column(Integer, nullable=True)
    intake_details: Mapped[dict[str, int]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    output_details: Mapped[dict[str, int]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    drainage_type: Mapped[str] = mapped_column(String(32), default="")
    drainage_ml: Mapped[int | None] = mapped_column(Integer, nullable=True)
    drainage_character: Mapped[str] = mapped_column(String(64), default="")
    gcs_eye: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gcs_verbal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gcs_motor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gcs_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    recorded_by: Mapped[str] = mapped_column(String(64), default="")
    recorded_by_name: Mapped[str] = mapped_column(String(64), default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_no_org_patient_type", "organization_id", "patient_id", "observation_type"),
        Index("ix_no_org_patient_time", "organization_id", "patient_id", "observed_at"),
    )


class NursingMeasureRow(Base):
    """护理措施 ORM 模型。"""

    __tablename__ = "nursing_measures"

    measure_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    items: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    performed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    performed_by: Mapped[str] = mapped_column(String(64), default="")
    performed_by_name: Mapped[str] = mapped_column(String(64), default="")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_nm_org_encounter", "organization_id", "encounter_id"),)


# ---------------------------------------------------------------------------
# M6.3: Perioperative
# ---------------------------------------------------------------------------


class SurgeryRow(Base):
    """手术记录 ORM 模型。"""

    __tablename__ = "surgeries"

    surgery_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    surgery_name: Mapped[str] = mapped_column(String(256), nullable=False)
    surgery_type: Mapped[str] = mapped_column(String(64), default="")
    or_room: Mapped[str] = mapped_column(String(32), default="")
    scheduled_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    anesthesia_type: Mapped[str] = mapped_column(String(32), default="general")
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    surgeon_id: Mapped[str] = mapped_column(String(64), default="")
    surgeon_name: Mapped[str] = mapped_column(String(64), default="")
    anesthesiologist_id: Mapped[str] = mapped_column(String(64), default="")
    anesthesiologist_name: Mapped[str] = mapped_column(String(64), default="")
    team_members: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    bleeding_risk: Mapped[str] = mapped_column(String(16), default="low")
    risk_notes: Mapped[str] = mapped_column(Text, default="")
    event_id: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_surgery_org_date", "organization_id", "scheduled_start"),
        Index("ix_surgery_org_patient", "organization_id", "patient_id"),
    )


class PreOpAssessmentRow(Base):
    """术前评估 ORM 模型。"""

    __tablename__ = "preop_assessments"

    assessment_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    surgery_id: Mapped[str] = mapped_column(String(64), ForeignKey("surgeries.surgery_id"), nullable=False, index=True)
    asa_grade: Mapped[str] = mapped_column(String(8), default="II")
    cardiac_function: Mapped[str] = mapped_column(String(16), default="")
    lee_score: Mapped[int] = mapped_column(Integer, default=0)
    lee_risk: Mapped[str] = mapped_column(String(16), default="low")
    mallampati: Mapped[str] = mapped_column(String(16), default="")
    mouth_opening: Mapped[str] = mapped_column(String(16), default="")
    neck_mobility: Mapped[str] = mapped_column(String(16), default="")
    difficult_airway_risk: Mapped[str] = mapped_column(String(16), default="low")
    platelet_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pt: Mapped[float | None] = mapped_column(Float, nullable=True)
    aptt: Mapped[float | None] = mapped_column(Float, nullable=True)
    bleeding_risk: Mapped[str] = mapped_column(String(16), default="low")
    checklist: Mapped[dict[str, bool]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    assessed_by: Mapped[str] = mapped_column(String(64), default="")
    assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IntraOpRecordRow(Base):
    """术中记录 ORM 模型。"""

    __tablename__ = "intraop_records"

    record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    surgery_id: Mapped[str] = mapped_column(String(64), ForeignKey("surgeries.surgery_id"), nullable=False, index=True)
    anesthesia_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    anesthesia_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    anesthesia_notes: Mapped[str] = mapped_column(Text, default="")
    surgery_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    surgery_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    surgery_notes: Mapped[str] = mapped_column(Text, default="")
    vital_signs: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    blood_loss_ml: Mapped[int] = mapped_column(Integer, default=0)
    urine_output_ml: Mapped[int] = mapped_column(Integer, default=0)
    medications: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PostOpRecoveryRow(Base):
    """术后转归 ORM 模型。"""

    __tablename__ = "postop_recoveries"

    recovery_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    surgery_id: Mapped[str] = mapped_column(String(64), ForeignKey("surgeries.surgery_id"), nullable=False, index=True)
    current_phase: Mapped[str] = mapped_column(String(32), default="pre_op")
    phases: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    aldrete_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    consciousness: Mapped[str] = mapped_column(String(32), default="")
    respiratory_rate: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pain_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    oxygen_therapy: Mapped[str] = mapped_column(String(64), default="")
    extubation_status: Mapped[str] = mapped_column(String(32), default="")
    target_unit: Mapped[str] = mapped_column(String(32), default="")
    transfer_reason: Mapped[str] = mapped_column(Text, default="")
    assessed_by: Mapped[str] = mapped_column(String(64), default="")
    assessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------------------
# M6.4: Tele-ICU
# ---------------------------------------------------------------------------


class TeleIcuConsultRow(Base):
    """远程会诊 ORM 模型。"""

    __tablename__ = "tele_icu_consults"

    consult_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    requesting_facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    requesting_facility_name: Mapped[str] = mapped_column(String(128), default="")
    requesting_doctor_id: Mapped[str] = mapped_column(String(64), default="")
    requesting_doctor_name: Mapped[str] = mapped_column(String(64), default="")
    requesting_dept: Mapped[str] = mapped_column(String(64), default="")
    receiving_facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    receiving_facility_name: Mapped[str] = mapped_column(String(128), default="")
    receiving_doctor_id: Mapped[str] = mapped_column(String(64), default="")
    receiving_doctor_name: Mapped[str] = mapped_column(String(64), default="")
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    bed_code: Mapped[str] = mapped_column(String(32), default="")
    primary_diagnosis: Mapped[str] = mapped_column(Text, default="")
    isbar: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    clinical_summary: Mapped[str] = mapped_column(Text, default="")
    vital_signs: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_tele_icu_org_status", "organization_id", "status"),
        Index("ix_tele_icu_org_patient", "organization_id", "patient_id"),
    )


class CrossFacilityTransferRow(Base):
    """跨院转诊 ORM 模型。"""

    __tablename__ = "cross_facility_transfers"

    transfer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    from_facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    from_facility_name: Mapped[str] = mapped_column(String(128), default="")
    to_facility_id: Mapped[str] = mapped_column(String(64), nullable=False)
    to_facility_name: Mapped[str] = mapped_column(String(128), default="")
    risk_level: Mapped[str] = mapped_column(String(16), default="medium")
    diagnosis: Mapped[str] = mapped_column(Text, default="")
    transfer_reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    eta_minutes: Mapped[int] = mapped_column(Integer, default=0)
    actual_arrival: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    evaluated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    transferred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (Index("ix_cft_org_status", "organization_id", "status"),)


class FacilityStatusRow(Base):
    """院区状态 ORM 模型。"""

    __tablename__ = "facility_statuses"

    facility_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    facility_name: Mapped[str] = mapped_column(String(128), default="")
    icu_total_beds: Mapped[int] = mapped_column(Integer, default=0)
    icu_occupied_beds: Mapped[int] = mapped_column(Integer, default=0)
    icu_occupancy_rate: Mapped[float] = mapped_column(Float, default=0.0)
    critical_patients: Mapped[int] = mapped_column(Integer, default=0)
    experts_on_duty: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------------------
# M6.5: Prehospital
# ---------------------------------------------------------------------------


class PrehospitalCaseRow(Base):
    """院前急救病例 ORM 模型。"""

    __tablename__ = "prehospital_cases"

    case_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_id: Mapped[str] = mapped_column(String(64), default="")
    patient_name: Mapped[str] = mapped_column(String(64), default="")
    patient_age: Mapped[int] = mapped_column(Integer, default=0)
    patient_gender: Mapped[str] = mapped_column(String(8), default="")
    chief_complaint: Mapped[str] = mapped_column(Text, default="")
    ambulance_id: Mapped[str] = mapped_column(String(64), default="")
    ambulance_plate: Mapped[str] = mapped_column(String(32), default="")
    ambulance_type: Mapped[str] = mapped_column(String(32), default="basic")
    distance_km: Mapped[float] = mapped_column(Float, default=0.0)
    eta_minutes: Mapped[int] = mapped_column(Integer, default=0)
    diagnosis: Mapped[str] = mapped_column(Text, default="")
    vital_signs: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    ecg_findings: Mapped[str] = mapped_column(Text, default="")
    medications_given: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    interventions: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    alerts: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    checklist: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)  # type: ignore[assignment]
    target_dept: Mapped[str] = mapped_column(String(64), default="")
    target_bed: Mapped[str] = mapped_column(String(32), default="")
    receiving_team: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    en_route_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    arriving_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rrt_call_id: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        Index("ix_pc_org_status", "organization_id", "status"),
        Index("ix_pc_org_patient", "organization_id", "patient_id"),
    )


class ScoringRuleRow(Base):
    __tablename__ = "scoring_rules"
    rule_id: Mapped[str] = mapped_column(String(64))
    version: Mapped[int] = mapped_column(Integer)
    rule_name: Mapped[str] = mapped_column(String(256), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(64), nullable=False)
    score_system: Mapped[str] = mapped_column(String(64), nullable=False)
    config_json: Mapped[dict] = mapped_column(JSONB, default=dict)
    content_hash: Mapped[str] = mapped_column(String(64), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    authority: Mapped[str] = mapped_column(String(256), default="")
    authority_reference: Mapped[str] = mapped_column(String(512), default="")
    clinical_evidence: Mapped[str] = mapped_column(Text, default="")
    methodology: Mapped[str] = mapped_column(Text, default="")
    organization_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    facility_ids: Mapped[list] = mapped_column(JSONB, default=list)
    lifecycle_status: Mapped[str] = mapped_column(String(32), default="draft", index=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, default=False, index=True)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submitted_by: Mapped[str] = mapped_column(String(64), default="")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[str] = mapped_column(String(64), default="")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[str] = mapped_column(String(64), default="")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_by: Mapped[str] = mapped_column(String(64), default="")
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_comment: Mapped[str] = mapped_column(Text, default="")
    rejection_reason: Mapped[str] = mapped_column(Text, default="")
    verification_status: Mapped[str] = mapped_column(String(32), default="verified")
    blocked_reasons: Mapped[list] = mapped_column(JSONB, default=list)

    __table_args__ = (
        PrimaryKeyConstraint("rule_id", "version"),
        Index("ix_scoring_rules_type", "rule_type"),
    )


class RuleApprovalRow(Base):
    __tablename__ = "rule_approvals"
    record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(128), default="")
    comment: Mapped[str] = mapped_column(Text, default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class GoldStandardCaseRow(Base):
    __tablename__ = "gold_standard_cases"
    case_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rule_version: Mapped[int] = mapped_column(Integer, default=0)
    patient_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict)
    clinical_data: Mapped[list] = mapped_column(JSONB, default=list)
    evaluation_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expected_score: Mapped[float] = mapped_column(Float, default=0.0)
    expected_severity: Mapped[str] = mapped_column(String(32), default="")
    expected_priority: Mapped[str] = mapped_column(String(8), default="")
    expected_event_generated: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    description: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(256), default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_verified_result: Mapped[str] = mapped_column(String(16), default="")
