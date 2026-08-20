"""Add data_sources, endpoints, and source_health_snapshots tables.

Revision ID: 0006_data_source
Revises: 0005_rrt
Create Date: 2026-08-19 00:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_data_source"
down_revision: str = "0005_rrt"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "data_sources",
        sa.Column("source_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("protocol_config", postgresql.JSONB(), server_default="{}"),
        sa.Column("auth_config_ref", sa.String(128), server_default=""),
        sa.Column("description", sa.Text(), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.UniqueConstraint("organization_id", "name", name="uq_data_source_org_name"),
    )
    op.create_index("ix_data_sources_org", "data_sources", ["organization_id"])
    op.create_index("ix_data_sources_org_status", "data_sources", ["organization_id", "status"])

    op.create_table(
        "endpoints",
        sa.Column("endpoint_id", sa.String(64), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(64),
            sa.ForeignKey("data_sources.source_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("endpoint_type", sa.String(32), nullable=False),
        sa.Column("name", sa.String(256), server_default=""),
        sa.Column("url", sa.String(1024), server_default=""),
        sa.Column("host", sa.String(256), server_default=""),
        sa.Column("port", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="offline"),
        sa.Column("last_check_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("consecutive_errors", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("metadata", postgresql.JSONB(), server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_endpoints_source", "endpoints", ["source_id"])
    op.create_index("ix_endpoints_org", "endpoints", ["organization_id"])

    op.create_table(
        "source_health_snapshots",
        sa.Column("snapshot_id", sa.String(64), primary_key=True),
        sa.Column(
            "source_id",
            sa.String(64),
            sa.ForeignKey("data_sources.source_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=True),
        sa.Column("error_rate", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("endpoint_statuses", postgresql.JSONB(), server_default="{}"),
        sa.Column("detail", postgresql.JSONB(), server_default="{}"),
    )
    op.create_index(
        "ix_health_snapshots_source",
        "source_health_snapshots",
        ["source_id", "checked_at"],
    )
    op.create_index("ix_health_snapshots_org", "source_health_snapshots", ["organization_id"])


def downgrade() -> None:
    op.drop_table("source_health_snapshots")
    op.drop_table("endpoints")
    op.drop_table("data_sources")
