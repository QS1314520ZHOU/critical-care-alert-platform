"""Add scoring_rules, rule_approvals, gold_standard_cases tables.

Revision ID: 0007_scoring_rules
Revises: 0006_data_source
Create Date: 2026-08-19 12:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_scoring_rules"
down_revision: str = "0006_data_source"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scoring_rules",
        sa.Column("rule_id", sa.String(64), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("rule_name", sa.String(256), nullable=False),
        sa.Column("rule_type", sa.String(64), nullable=False),
        sa.Column("score_system", sa.String(64), nullable=False),
        sa.Column("config_json", postgresql.JSONB(), server_default="{}"),
        sa.Column("content_hash", sa.String(64), server_default=""),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("authority", sa.String(256), server_default=""),
        sa.Column("authority_reference", sa.String(512), server_default=""),
        sa.Column("clinical_evidence", sa.Text, server_default=""),
        sa.Column("methodology", sa.Text, server_default=""),
        sa.Column("organization_id", sa.String(64), server_default=""),
        sa.Column("facility_ids", postgresql.JSONB(), server_default="[]"),
        sa.Column("lifecycle_status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("is_active", sa.Boolean, server_default="false"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("submitted_by", sa.String(64), server_default=""),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", sa.String(64), server_default=""),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by", sa.String(64), server_default=""),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retired_by", sa.String(64), server_default=""),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_comment", sa.Text, server_default=""),
        sa.Column("rejection_reason", sa.Text, server_default=""),
        sa.Column("verification_status", sa.String(32), server_default="verified"),
        sa.Column("blocked_reasons", postgresql.JSONB(), server_default="[]"),
        sa.PrimaryKeyConstraint("rule_id", "version"),
    )
    op.create_index("ix_scoring_rules_org", "scoring_rules", ["organization_id"])
    op.create_index("ix_scoring_rules_status", "scoring_rules", ["lifecycle_status"])
    op.create_index("ix_scoring_rules_type", "scoring_rules", ["rule_type"])
    op.create_index("ix_scoring_rules_active", "scoring_rules", ["is_active"])

    op.create_table(
        "rule_approvals",
        sa.Column("record_id", sa.String(64), primary_key=True),
        sa.Column("rule_id", sa.String(64), nullable=False, index=True),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("actor_name", sa.String(128), server_default=""),
        sa.Column("comment", sa.Text, server_default=""),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rule_approvals_rule_version", "rule_approvals", ["rule_id", "version"])

    op.create_table(
        "gold_standard_cases",
        sa.Column("case_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False, index=True),
        sa.Column("rule_id", sa.String(64), nullable=False, index=True),
        sa.Column("rule_version", sa.Integer, server_default="0"),
        sa.Column("patient_snapshot", postgresql.JSONB(), server_default="{}"),
        sa.Column("clinical_data", postgresql.JSONB(), server_default="[]"),
        sa.Column("evaluation_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expected_score", sa.Float, server_default="0.0"),
        sa.Column("expected_severity", sa.String(32), server_default=""),
        sa.Column("expected_priority", sa.String(8), server_default=""),
        sa.Column("expected_event_generated", sa.Boolean, server_default="false"),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("source", sa.String(256), server_default=""),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_verified_result", sa.String(16), server_default=""),
    )


def downgrade() -> None:
    op.drop_table("gold_standard_cases")
    op.drop_table("rule_approvals")
    op.drop_table("scoring_rules")
