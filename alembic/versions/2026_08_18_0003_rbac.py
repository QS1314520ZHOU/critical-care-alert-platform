"""Add RBAC tables: roles, user_roles, permissions, data_scopes.

Revision ID: 0003_rbac
Revises: 0002_monitoring
Create Date: 2026-08-18 00:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0003_rbac"
down_revision: str = "0002_monitoring"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- permissions (catalog) ---
    op.create_table(
        "permissions",
        sa.Column("permission_id", sa.String(64), primary_key=True),
        sa.Column("resource", sa.String(32), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
    )

    # --- roles ---
    op.create_table(
        "roles",
        sa.Column("role_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False, index=True),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("permission_ids", postgresql.JSONB, server_default="[]"),
        sa.Column("is_system", sa.Boolean, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("organization_id", "name", name="uq_role_org_name"),
    )

    # --- user_roles (assignments) ---
    op.create_table(
        "user_roles",
        sa.Column("assignment_id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=False, index=True),
        sa.Column("organization_id", sa.String(64), nullable=False, index=True),
        sa.Column("role_id", sa.String(64), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("assigned_by", sa.String(64), server_default=""),
        sa.UniqueConstraint("organization_id", "user_id", "role_id", name="uq_user_role_org"),
        sa.ForeignKeyConstraint(
            ["organization_id", "role_id"],
            ["roles.organization_id", "roles.role_id"],
            name="fk_user_role_role",
        ),
    )

    # --- data_scopes ---
    op.create_table(
        "data_scopes",
        sa.Column("scope_id", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.String(64), nullable=False, index=True),
        sa.Column("organization_id", sa.String(64), nullable=False, index=True),
        sa.Column("level", sa.String(32), nullable=False),
        sa.Column("facility_ids", postgresql.JSONB, server_default="[]"),
        sa.Column("department_ids", postgresql.JSONB, server_default="[]"),
        sa.Column("ward_ids", postgresql.JSONB, server_default="[]"),
        sa.Index("ix_data_scopes_org_user", "organization_id", "user_id"),
    )


def downgrade() -> None:
    op.drop_table("data_scopes")
    op.drop_table("user_roles")
    op.drop_table("roles")
    op.drop_table("permissions")
