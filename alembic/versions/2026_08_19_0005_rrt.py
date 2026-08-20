"""Add rrt_calls and rrt_timeline tables.

Revision ID: 0005_rrt
Revises: 0004_audit
Create Date: 2026-08-19 00:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_rrt"
down_revision: str = "0004_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "rrt_calls",
        sa.Column("call_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        # Patient scope
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("event_id", sa.String(64), server_default=""),
        # Patient info (denormalized)
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("dept_code", sa.String(32), server_default=""),
        sa.Column("dept_name", sa.String(64), server_default=""),
        # Call info
        sa.Column("trigger_type", sa.String(32), nullable=False),
        sa.Column("trigger_reason", sa.Text, server_default=""),
        sa.Column("severity", sa.String(16), nullable=False, server_default="high"),
        sa.Column("event_type", sa.String(64), server_default=""),
        # Status
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        # Team
        sa.Column("team_leader_id", sa.String(64), server_default=""),
        sa.Column("team_members", postgresql.JSONB, server_default="[]"),
        # Timestamps
        sa.Column("called_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("en_route_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("on_scene_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("intervention_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        # Computed
        sa.Column("elapsed_seconds", sa.Integer, server_default="0"),
        sa.Column("estimated_arrival_seconds", sa.Integer, server_default="0"),
    )
    op.create_index("ix_rrt_calls_org_status", "rrt_calls", ["organization_id", "status"])
    op.create_index("ix_rrt_calls_org_dept", "rrt_calls", ["organization_id", "dept_code"])
    op.create_index("ix_rrt_calls_patient_id", "rrt_calls", ["patient_id"])

    op.create_table(
        "rrt_timeline",
        sa.Column("entry_id", sa.String(64), primary_key=True),
        sa.Column("call_id", sa.String(64), sa.ForeignKey("rrt_calls.call_id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(64), server_default=""),
        sa.Column("actor_name", sa.String(64), server_default=""),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text, server_default=""),
    )
    op.create_index("ix_rrt_timeline_call_id", "rrt_timeline", ["call_id"])


def downgrade() -> None:
    op.drop_index("ix_rrt_timeline_call_id")
    op.drop_table("rrt_timeline")
    op.drop_index("ix_rrt_calls_patient_id")
    op.drop_index("ix_rrt_calls_org_dept")
    op.drop_index("ix_rrt_calls_org_status")
    op.drop_table("rrt_calls")
