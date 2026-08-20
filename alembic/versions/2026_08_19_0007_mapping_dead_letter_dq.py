"""Add mapping_rules, unit_conversion_rules, dead_letters, replay_jobs, data_quality_incidents tables.

Revision ID: 0007_mapping_dead_letter_dq
Revises: 0006_data_source
Create Date: 2026-08-19 00:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_mapping_dead_letter_dq"
down_revision: str = "0006_data_source"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Mapping Rules
    op.create_table(
        "mapping_rules",
        sa.Column("rule_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("source_system", sa.String(64), nullable=False),
        sa.Column("source_code", sa.String(128), nullable=False),
        sa.Column("target_code", sa.String(128), nullable=False),
        sa.Column("source_display", sa.String(256), server_default=""),
        sa.Column("target_display", sa.String(256), server_default=""),
        sa.Column("mapping_type", sa.String(32), nullable=False, server_default="direct"),
        sa.Column("transform_config", postgresql.JSONB(), server_default="{}"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "source_system", "source_code", name="uq_mapping_rule_org_sys_code"),
    )
    op.create_index("ix_mapping_rules_org", "mapping_rules", ["organization_id"])
    op.create_index("ix_mapping_rules_org_system", "mapping_rules", ["organization_id", "source_system"])

    # Unit Conversion Rules
    op.create_table(
        "unit_conversion_rules",
        sa.Column("rule_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("from_unit", sa.String(64), nullable=False),
        sa.Column("to_unit", sa.String(64), nullable=False),
        sa.Column("concept", sa.String(64), server_default=""),
        sa.Column("formula_type", sa.String(32), nullable=False, server_default="linear"),
        sa.Column("factor", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("offset", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("custom_formula", sa.Text(), server_default=""),
        sa.Column("precision", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("reference", sa.Text(), server_default=""),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "organization_id",
            "from_unit",
            "to_unit",
            "concept",
            name="uq_unit_conv_org_from_to_concept",
        ),
    )
    op.create_index("ix_unit_conversions_org", "unit_conversion_rules", ["organization_id"])

    # Dead Letters
    op.create_table(
        "dead_letters",
        sa.Column("record_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("source_id", sa.String(64), server_default=""),
        sa.Column("source_system", sa.String(64), server_default=""),
        sa.Column("message_type", sa.String(64), server_default=""),
        sa.Column("original_payload", postgresql.JSONB(), server_default="{}"),
        sa.Column("error_message", sa.Text(), server_default=""),
        sa.Column("error_code", sa.String(64), server_default=""),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("resolution_note", sa.Text(), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_dead_letters_org", "dead_letters", ["organization_id"])
    op.create_index("ix_dead_letters_org_status", "dead_letters", ["organization_id", "status"])

    # Replay Jobs
    op.create_table(
        "replay_jobs",
        sa.Column("job_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("record_ids", postgresql.JSONB(), server_default="[]"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("total_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("success_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failure_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_replay_jobs_org", "replay_jobs", ["organization_id"])

    # Data Quality Incidents
    op.create_table(
        "data_quality_incidents",
        sa.Column("incident_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("source_id", sa.String(64), server_default=""),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("incident_type", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(32), nullable=False, server_default="detected"),
        sa.Column("title", sa.String(256), server_default=""),
        sa.Column("description", sa.Text(), server_default=""),
        sa.Column("affected_code", sa.String(64), server_default=""),
        sa.Column("root_cause", sa.Text(), server_default=""),
        sa.Column("resolution", sa.Text(), server_default=""),
        sa.Column("detail", postgresql.JSONB(), server_default="{}"),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_dq_incidents_org", "data_quality_incidents", ["organization_id"])
    op.create_index("ix_dq_incidents_org_status", "data_quality_incidents", ["organization_id", "status"])


def downgrade() -> None:
    op.drop_table("data_quality_incidents")
    op.drop_table("replay_jobs")
    op.drop_table("dead_letters")
    op.drop_table("unit_conversion_rules")
    op.drop_table("mapping_rules")
