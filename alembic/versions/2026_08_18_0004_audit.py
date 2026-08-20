"""Add audit_events table.

Revision ID: 0004_audit
Revises: 0003_rbac
Create Date: 2026-08-18 00:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_audit"
down_revision: str = "0003_rbac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "audit_events",
        sa.Column("audit_id", sa.String(64), primary_key=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        # Actor
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        # Action
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("resource", sa.String(32), nullable=False),
        sa.Column("resource_id", sa.String(64), server_default=""),
        # Change details
        sa.Column("before_state", sa.String(256), server_default=""),
        sa.Column("after_state", sa.String(256), server_default=""),
        sa.Column("changes", postgresql.JSONB, server_default="{}"),
        # Context
        sa.Column("correlation_id", sa.String(64), server_default=""),
        sa.Column("ip_address", sa.String(45), server_default=""),
        sa.Column("user_agent", sa.Text, server_default=""),
        sa.Column("detail", sa.Text, server_default=""),
    )
    op.create_index("ix_audit_events_org_timestamp", "audit_events", ["organization_id", "timestamp"])
    op.create_index("ix_audit_events_org_actor", "audit_events", ["organization_id", "actor_id"])
    op.create_index("ix_audit_events_org_resource", "audit_events", ["organization_id", "resource"])


def downgrade() -> None:
    op.drop_index("ix_audit_events_org_resource")
    op.drop_index("ix_audit_events_org_actor")
    op.drop_index("ix_audit_events_org_timestamp")
    op.drop_table("audit_events")
