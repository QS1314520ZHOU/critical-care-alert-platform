"""Add composite indexes for monitoring dashboard queries.

Revision ID: 0002_monitoring
Revises: 0001_initial
Create Date: 2026-08-02 12:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_monitoring"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# --- New composite indexes for monitoring dashboard ---
_NEW_INDEXES: list[tuple[str, str, list[str]]] = [
    # encounter_records: organisation-scoped encounter filtering
    ("ix_encounter_org_status", "encounter_records", ["organization_id", "status"]),
    # encounter_records: organisation + facility + ward/unit filtering
    ("ix_encounter_org_facility_unit", "encounter_records", ["organization_id", "facility_id", "care_unit_code"]),
    # clinical_data_items: time-ordered clinical data per organisation+encounter
    (
        "ix_clinical_items_org_encounter_time",
        "clinical_data_items",
        ["organization_id", "encounter_id", "clinical_time"],
    ),
    # risk_events: active events by encounter (superset of ix_risk_events_org_encounter)
    ("ix_risk_events_org_encounter_status", "risk_events", ["organization_id", "encounter_id", "status"]),
    # risk_events: event list with recency (superset of ix_risk_events_status)
    ("ix_risk_events_org_status_updated", "risk_events", ["organization_id", "status", "updated_at"]),
    # clinical_tasks: overdue / upcoming tasks (superset of ix_clinical_tasks_organization_id)
    ("ix_clinical_tasks_org_status_due", "clinical_tasks", ["organization_id", "status", "due_at"]),
    # clinical_tasks: tasks linked to a specific event (superset of ix_clinical_tasks_event_id)
    ("ix_clinical_tasks_org_event_status", "clinical_tasks", ["organization_id", "event_id", "status"]),
]

# Single-column indexes that are now fully covered by the new composites.
_SUPERSEDED_INDEXES: list[tuple[str, str, list[str]]] = [
    ("ix_risk_events_org_encounter", "risk_events", ["organization_id", "encounter_id"]),
    ("ix_risk_events_status", "risk_events", ["status"]),
    ("ix_clinical_tasks_organization_id", "clinical_tasks", ["organization_id"]),
    ("ix_clinical_tasks_event_id", "clinical_tasks", ["event_id"]),
]


def upgrade() -> None:
    # Drop superseded single-column indexes first.
    for name, table, _cols in _SUPERSEDED_INDEXES:
        op.drop_index(name, table_name=table)
    # Create new composite indexes.
    for name, table, cols in _NEW_INDEXES:
        op.create_index(name, table, cols)


def downgrade() -> None:
    # Drop new composite indexes.
    for name, table, _cols in reversed(_NEW_INDEXES):
        op.drop_index(name, table_name=table)
    # Recreate the superseded single-column indexes.
    for name, table, cols in reversed(_SUPERSEDED_INDEXES):
        op.create_index(name, table, cols)
