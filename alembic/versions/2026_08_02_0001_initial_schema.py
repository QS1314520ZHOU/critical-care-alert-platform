"""Initial schema: all ccalert tables.

Revision ID: 0001_initial
Revises: None
Create Date: 2026-08-02 00:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- risk_events ---
    op.create_table(
        "risk_events",
        sa.Column("event_id", sa.String(64), primary_key=True),
        sa.Column("schema_version", sa.String(16), server_default="1.0"),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("dept_code", sa.String(64), server_default=""),
        sa.Column("bed_code", sa.String(64), server_default=""),
        sa.Column("deduplication_key", sa.String(256), nullable=False),
        sa.Column("episode_key", sa.String(256), server_default=""),
        sa.Column("source_finding_id", sa.String(64), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("event_domain", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("priority", sa.String(8), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("risk_score", sa.Float, server_default="0.0"),
        sa.Column("risk_window_hours", sa.Float, server_default="0.0"),
        sa.Column("confidence", sa.Float, nullable=True),
        sa.Column("first_detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_review_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rule_id", sa.String(64), nullable=False),
        sa.Column("rule_version", sa.String(32), nullable=False),
        sa.Column("model_id", sa.String(64), server_default=""),
        sa.Column("model_version", sa.String(32), server_default=""),
        sa.Column("assigned_roles", postgresql.JSONB, server_default="[]"),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("evidence", postgresql.JSONB, server_default="[]"),
        sa.Column("missing_data", postgresql.JSONB, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_risk_events_org_dedup", "risk_events", ["organization_id", "deduplication_key"])
    op.create_index("ix_risk_events_org_patient", "risk_events", ["organization_id", "patient_id"])
    op.create_index("ix_risk_events_org_encounter", "risk_events", ["organization_id", "encounter_id"])
    op.create_index("ix_risk_events_status", "risk_events", ["status"])

    # --- event_acknowledgements ---
    op.create_table(
        "event_acknowledgements",
        sa.Column("ack_id", sa.String(64), primary_key=True),
        sa.Column("event_id", sa.String(64), sa.ForeignKey("risk_events.event_id"), nullable=False),
        sa.Column("acknowledged_by", sa.String(64), nullable=False),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text, server_default=""),
    )
    op.create_index("ix_event_acknowledgements_event_id", "event_acknowledgements", ["event_id"])

    # --- event_actions ---
    op.create_table(
        "event_actions",
        sa.Column("action_id", sa.String(64), primary_key=True),
        sa.Column("event_id", sa.String(64), sa.ForeignKey("risk_events.event_id"), nullable=False),
        sa.Column("action_type", sa.String(64), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("performed_by", sa.String(64), nullable=False),
        sa.Column("performed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.Text, server_default=""),
    )
    op.create_index("ix_event_actions_event_id", "event_actions", ["event_id"])

    # --- event_reviews ---
    op.create_table(
        "event_reviews",
        sa.Column("review_id", sa.String(64), primary_key=True),
        sa.Column("event_id", sa.String(64), sa.ForeignKey("risk_events.event_id"), nullable=False),
        sa.Column("reviewed_by", sa.String(64), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.Text, nullable=False),
        sa.Column("note", sa.Text, server_default=""),
    )
    op.create_index("ix_event_reviews_event_id", "event_reviews", ["event_id"])

    # --- event_escalations ---
    op.create_table(
        "event_escalations",
        sa.Column("escalation_id", sa.String(64), primary_key=True),
        sa.Column("event_id", sa.String(64), sa.ForeignKey("risk_events.event_id"), nullable=False),
        sa.Column("previous_priority", sa.String(8), nullable=False),
        sa.Column("new_priority", sa.String(8), nullable=False),
        sa.Column("escalation_level", sa.Integer, server_default="1"),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("escalated_by", sa.String(64), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("policy_id", sa.String(64), server_default=""),
        sa.Column("target_roles", postgresql.JSONB, server_default="[]"),
    )
    op.create_index("ix_event_escalations_event_id", "event_escalations", ["event_id"])

    # --- event_reopens ---
    op.create_table(
        "event_reopens",
        sa.Column("reopen_id", sa.String(64), primary_key=True),
        sa.Column("event_id", sa.String(64), sa.ForeignKey("risk_events.event_id"), nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("reopened_by", sa.String(64), nullable=False),
        sa.Column("reopened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("from_status", sa.String(32), nullable=False),
    )
    op.create_index("ix_event_reopens_event_id", "event_reopens", ["event_id"])

    # --- delivery_records ---
    op.create_table(
        "delivery_records",
        sa.Column("delivery_id", sa.String(64), primary_key=True),
        sa.Column("event_id", sa.String(64), sa.ForeignKey("risk_events.event_id"), nullable=False),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("recipient_id", sa.String(64), nullable=False),
        sa.Column("recipient_role", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_reason", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_delivery_records_event_id", "delivery_records", ["event_id"])

    # --- command_log ---
    op.create_table(
        "command_log",
        sa.Column("command_id", sa.String(64), primary_key=True),
        sa.Column("command_type", sa.String(32), nullable=False),
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("request_fingerprint", sa.String(128), nullable=False),
        sa.Column("result_version", sa.Integer, server_default="0"),
        sa.Column("result_snapshot", postgresql.JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # --- event_generation_receipts ---
    op.create_table(
        "event_generation_receipts",
        sa.Column("receipt_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("finding_id", sa.String(64), nullable=False),
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("deduplication_key", sa.String(256), nullable=False),
        sa.Column("episode_key", sa.String(256), server_default=""),
        sa.Column("original_action", sa.String(32), nullable=False),
        sa.Column("original_reason", sa.String(32), nullable=False),
        sa.Column("event_version", sa.Integer, nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("correlation_id", sa.String(64), nullable=True),
        sa.UniqueConstraint("organization_id", "finding_id", name="uq_receipt_org_finding"),
    )

    # --- clinical_tasks ---
    op.create_table(
        "clinical_tasks",
        sa.Column("task_id", sa.String(64), primary_key=True),
        sa.Column("task_key", sa.String(128), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("event_id", sa.String(64), nullable=False),
        sa.Column("episode_key", sa.String(256), server_default=""),
        sa.Column("task_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("priority", sa.String(16), nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("description_code", sa.String(64), nullable=False),
        sa.Column("assigned_role", sa.String(32), server_default=""),
        sa.Column("assigned_actor_id", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_event_version", sa.Integer, server_default="0"),
        sa.Column("required_event_status", sa.String(32), server_default=""),
        sa.Column("target_event_status", sa.String(32), server_default=""),
        sa.Column("correlation_id", sa.String(64), server_default=""),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.UniqueConstraint("organization_id", "task_key", name="uq_task_org_key"),
    )
    op.create_index("ix_clinical_tasks_organization_id", "clinical_tasks", ["organization_id"])
    op.create_index("ix_clinical_tasks_event_id", "clinical_tasks", ["event_id"])
    op.create_index("ix_clinical_tasks_status", "clinical_tasks", ["status"])
    op.create_index("ix_clinical_tasks_assigned_actor_id", "clinical_tasks", ["assigned_actor_id"])

    # --- in_app_notifications ---
    op.create_table(
        "in_app_notifications",
        sa.Column("notification_id", sa.String(64), primary_key=True),
        sa.Column("deduplication_key", sa.String(128), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("recipient_actor_id", sa.String(64), nullable=False),
        sa.Column("recipient_role", sa.String(32), server_default=""),
        sa.Column("event_id", sa.String(64), server_default=""),
        sa.Column("task_id", sa.String(64), server_default=""),
        sa.Column("notification_type", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(16), server_default="info"),
        sa.Column("title_code", sa.String(64), nullable=False),
        sa.Column("message_code", sa.String(64), nullable=False),
        sa.Column("message_params", postgresql.JSONB, server_default="{}"),
        sa.Column("status", sa.String(16), nullable=False, server_default="unread"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("correlation_id", sa.String(64), server_default=""),
        sa.UniqueConstraint("organization_id", "deduplication_key", name="uq_notification_org_dedup"),
    )
    op.create_index("ix_in_app_notifications_organization_id", "in_app_notifications", ["organization_id"])
    op.create_index("ix_in_app_notifications_recipient_actor_id", "in_app_notifications", ["recipient_actor_id"])
    op.create_index("ix_in_app_notifications_status", "in_app_notifications", ["status"])

    # --- patient_records ---
    op.create_table(
        "patient_records",
        sa.Column("organization_id", sa.String(64), primary_key=True),
        sa.Column("patient_id", sa.String(64), primary_key=True),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", postgresql.JSONB, server_default="{}"),
    )

    # --- encounter_records ---
    op.create_table(
        "encounter_records",
        sa.Column("encounter_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("admitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("discharged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("care_unit_code", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.UniqueConstraint("organization_id", "encounter_id", name="uq_encounter_org_id"),
        sa.ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patient_records.organization_id", "patient_records.patient_id"],
            name="fk_encounter_patient_org",
        ),
    )
    op.create_index("ix_encounter_records_patient_id", "encounter_records", ["patient_id"])

    # --- clinical_data_items ---
    op.create_table(
        "clinical_data_items",
        sa.Column("item_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("item_type", sa.String(32), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("value_number", sa.Float, nullable=True),
        sa.Column("value_text", sa.Text, nullable=True),
        sa.Column("unit", sa.String(32), server_default=""),
        sa.Column("clinical_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revision", sa.Integer, nullable=False, server_default="1"),
        sa.Column("supersedes_item_id", sa.String(64), nullable=True),
        sa.Column("logical_signature", sa.String(128), server_default=""),
        sa.Column("source_code", sa.String(32), server_default="manual"),
        sa.Column("data_quality", sa.String(32), server_default="valid"),
        sa.ForeignKeyConstraint(
            ["organization_id", "encounter_id"],
            ["encounter_records.organization_id", "encounter_records.encounter_id"],
            name="fk_clinical_data_encounter_org",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "patient_id"],
            ["patient_records.organization_id", "patient_records.patient_id"],
            name="fk_clinical_data_patient_org",
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_item_id"],
            ["clinical_data_items.item_id"],
            name="fk_clinical_data_supersedes",
        ),
    )
    op.create_index("ix_clinical_items_organization_id", "clinical_data_items", ["organization_id"])
    op.create_index("ix_clinical_items_encounter_id", "clinical_data_items", ["encounter_id"])
    op.create_index("ix_clinical_items_logical_signature", "clinical_data_items", ["logical_signature"])
    op.create_index("ix_clinical_data_encounter_code", "clinical_data_items", ["encounter_id", "code"])
    op.create_index("ix_clinical_data_org_sig", "clinical_data_items", ["organization_id", "logical_signature"])

    # --- clinical_data_imports ---
    op.create_table(
        "clinical_data_imports",
        sa.Column("import_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("source_format", sa.String(8), nullable=False),
        sa.Column("total_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("valid_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("invalid_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("duplicate_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("content_hash", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
    )
    op.create_index("ix_clinical_data_imports_organization_id", "clinical_data_imports", ["organization_id"])
    op.create_index("ix_clinical_data_imports_status", "clinical_data_imports", ["status"])

    # --- clinical_data_import_rows ---
    op.create_table(
        "clinical_data_import_rows",
        sa.Column("row_id", sa.String(64), primary_key=True),
        sa.Column("import_id", sa.String(64), sa.ForeignKey("clinical_data_imports.import_id"), nullable=False),
        sa.Column("row_number", sa.Integer, nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="valid"),
        sa.Column("normalized_data", postgresql.JSONB, server_default="{}"),
        sa.Column("error_message", sa.Text, server_default=""),
    )
    op.create_index("ix_clinical_data_import_rows_import_id", "clinical_data_import_rows", ["import_id"])


def downgrade() -> None:
    op.drop_table("clinical_data_import_rows")
    op.drop_table("clinical_data_imports")
    op.drop_table("clinical_data_items")
    op.drop_table("encounter_records")
    op.drop_table("patient_records")
    op.drop_table("in_app_notifications")
    op.drop_table("clinical_tasks")
    op.drop_table("event_generation_receipts")
    op.drop_table("command_log")
    op.drop_table("delivery_records")
    op.drop_table("event_reopens")
    op.drop_table("event_escalations")
    op.drop_table("event_reviews")
    op.drop_table("event_actions")
    op.drop_table("event_acknowledgements")
    op.drop_table("risk_events")
