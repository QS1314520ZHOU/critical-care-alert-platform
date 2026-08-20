"""Add M5 module tables: consultations, icu_transfers, icu_beds, transfer_assessments, rescue_records, emergency_carts.

Revision ID: 0008_m5_modules
Revises: 0007_scoring_rules
Create Date: 2026-08-19 00:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_m5_modules"
down_revision: str = "0007_scoring_rules"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- Consultations ---
    op.create_table(
        "consultations",
        sa.Column("consultation_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("dept_code", sa.String(32), server_default=""),
        sa.Column("dept_name", sa.String(64), server_default=""),
        sa.Column("diagnosis", sa.Text, server_default=""),
        sa.Column("consultation_type", sa.String(32), nullable=False, server_default="critical"),
        sa.Column("severity", sa.String(16), nullable=False, server_default="emergency"),
        sa.Column("reason", sa.Text, server_default=""),
        sa.Column("clinical_summary", sa.Text, server_default=""),
        sa.Column("key_findings", sa.Text, server_default=""),
        sa.Column("requester_id", sa.String(64), server_default=""),
        sa.Column("requester_name", sa.String(64), server_default=""),
        sa.Column("requester_dept", sa.String(64), server_default=""),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("target_dept", sa.String(64), server_default=""),
        sa.Column("target_dept_name", sa.String(64), server_default=""),
        sa.Column("target_doctor_id", sa.String(64), server_default=""),
        sa.Column("target_doctor_name", sa.String(64), server_default=""),
        sa.Column("event_id", sa.String(64), server_default=""),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("accepted_by", sa.String(64), server_default=""),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_by", sa.String(64), server_default=""),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text, server_default=""),
        sa.Column("cancelled_by", sa.String(64), server_default=""),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_reason", sa.Text, server_default=""),
        sa.Column("conclusion", sa.Text, server_default=""),
        sa.Column("recommendations", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("elapsed_minutes", sa.Integer, server_default="0"),
    )
    op.create_index("ix_consultations_org_status", "consultations", ["organization_id", "status"])
    op.create_index("ix_consultations_org_dept", "consultations", ["organization_id", "dept_code"])
    op.create_index("ix_consultations_patient_id", "consultations", ["patient_id"])

    op.create_table(
        "consultation_timeline",
        sa.Column("entry_id", sa.String(64), primary_key=True),
        sa.Column("consultation_id", sa.String(64), sa.ForeignKey("consultations.consultation_id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(64), server_default=""),
        sa.Column("actor_name", sa.String(64), server_default=""),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text, server_default=""),
    )
    op.create_index("ix_consultation_timeline_cid", "consultation_timeline", ["consultation_id"])

    # --- ICU Transfers ---
    op.create_table(
        "icu_transfers",
        sa.Column("transfer_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("dept_code", sa.String(32), server_default=""),
        sa.Column("dept_name", sa.String(64), server_default=""),
        sa.Column("diagnosis", sa.Text, server_default=""),
        sa.Column("transfer_type", sa.String(32), nullable=False, server_default="emergency"),
        sa.Column("reason", sa.Text, server_default=""),
        sa.Column("clinical_summary", sa.Text, server_default=""),
        sa.Column("priority", sa.String(16), nullable=False, server_default="high"),
        sa.Column("target_icu_code", sa.String(32), server_default=""),
        sa.Column("target_icu_name", sa.String(64), server_default=""),
        sa.Column("target_bed_code", sa.String(32), server_default=""),
        sa.Column("requester_id", sa.String(64), server_default=""),
        sa.Column("requester_name", sa.String(64), server_default=""),
        sa.Column("requester_dept", sa.String(64), server_default=""),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("event_id", sa.String(64), server_default=""),
        sa.Column("consultation_id", sa.String(64), server_default=""),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("approved_by", sa.String(64), server_default=""),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_by", sa.String(64), server_default=""),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text, server_default=""),
        sa.Column("transfer_team", sa.Text, server_default=""),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("arrived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_by", sa.String(64), server_default=""),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_reason", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("elapsed_minutes", sa.Integer, server_default="0"),
    )
    op.create_index("ix_icu_transfers_org_status", "icu_transfers", ["organization_id", "status"])
    op.create_index("ix_icu_transfers_patient_id", "icu_transfers", ["patient_id"])

    op.create_table(
        "icu_transfer_timeline",
        sa.Column("entry_id", sa.String(64), primary_key=True),
        sa.Column("transfer_id", sa.String(64), sa.ForeignKey("icu_transfers.transfer_id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(64), server_default=""),
        sa.Column("actor_name", sa.String(64), server_default=""),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text, server_default=""),
    )
    op.create_index("ix_icu_transfer_timeline_tid", "icu_transfer_timeline", ["transfer_id"])

    # --- ICU Beds ---
    op.create_table(
        "icu_beds",
        sa.Column("bed_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("bed_code", sa.String(32), nullable=False),
        sa.Column("bed_name", sa.String(64), server_default=""),
        sa.Column("icu_code", sa.String(32), nullable=False),
        sa.Column("icu_name", sa.String(64), server_default=""),
        sa.Column("bed_type", sa.String(32), nullable=False, server_default="standard"),
        sa.Column("status", sa.String(16), nullable=False, server_default="available"),
        sa.Column("patient_id", sa.String(64), server_default=""),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("admitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expected_discharge_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("has_ventilator", sa.Boolean, server_default="false"),
        sa.Column("has_monitor", sa.Boolean, server_default="true"),
        sa.Column("has_infusion_pump", sa.Boolean, server_default="false"),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
    )
    op.create_index("ix_icu_beds_org_icu", "icu_beds", ["organization_id", "icu_code"])
    op.create_index("ix_icu_beds_org_status", "icu_beds", ["organization_id", "status"])
    op.create_unique_constraint("uq_icu_bed_org_code", "icu_beds", ["organization_id", "bed_code"])

    # --- Transfer Assessments ---
    op.create_table(
        "transfer_assessments",
        sa.Column("assessment_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("dept_code", sa.String(32), server_default=""),
        sa.Column("dept_name", sa.String(64), server_default=""),
        sa.Column("diagnosis", sa.Text, server_default=""),
        sa.Column("transfer_type", sa.String(32), nullable=False, server_default="intra_hospital"),
        sa.Column("source_location", sa.String(128), server_default=""),
        sa.Column("destination_location", sa.String(128), server_default=""),
        sa.Column("transfer_reason", sa.Text, server_default=""),
        sa.Column("vital_signs_score", sa.Integer, server_default="10"),
        sa.Column("respiratory_score", sa.Integer, server_default="10"),
        sa.Column("circulatory_score", sa.Integer, server_default="10"),
        sa.Column("neurological_score", sa.Integer, server_default="10"),
        sa.Column("medication_score", sa.Integer, server_default="10"),
        sa.Column("equipment_score", sa.Integer, server_default="10"),
        sa.Column("total_score", sa.Integer, server_default="60"),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="low"),
        sa.Column("is_transferable", sa.Boolean, server_default="true"),
        sa.Column("required_equipment", postgresql.JSONB, server_default="[]"),
        sa.Column("required_personnel", postgresql.JSONB, server_default="[]"),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("event_id", sa.String(64), server_default=""),
        sa.Column("consultation_id", sa.String(64), server_default=""),
        sa.Column("assessor_id", sa.String(64), server_default=""),
        sa.Column("assessor_name", sa.String(64), server_default=""),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_id", sa.String(64), server_default=""),
        sa.Column("reviewer_name", sa.String(64), server_default=""),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text, server_default=""),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_transfer_assessments_org_status", "transfer_assessments", ["organization_id", "status"])
    op.create_index("ix_transfer_assessments_patient_id", "transfer_assessments", ["patient_id"])

    op.create_table(
        "transfer_assessment_timeline",
        sa.Column("entry_id", sa.String(64), primary_key=True),
        sa.Column("assessment_id", sa.String(64), sa.ForeignKey("transfer_assessments.assessment_id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(64), server_default=""),
        sa.Column("actor_name", sa.String(64), server_default=""),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text, server_default=""),
    )
    op.create_index("ix_transfer_assessment_timeline_aid", "transfer_assessment_timeline", ["assessment_id"])

    # --- Rescue Records ---
    op.create_table(
        "rescue_records",
        sa.Column("rescue_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("dept_code", sa.String(32), server_default=""),
        sa.Column("dept_name", sa.String(64), server_default=""),
        sa.Column("diagnosis", sa.Text, server_default=""),
        sa.Column("rescue_type", sa.String(32), nullable=False, server_default="cardiac_arrest"),
        sa.Column("trigger_reason", sa.Text, server_default=""),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("event_id", sa.String(64), server_default=""),
        sa.Column("rrt_call_id", sa.String(64), server_default=""),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer, server_default="0"),
        sa.Column("cpr_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cpr_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cpr_duration_seconds", sa.Integer, server_default="0"),
        sa.Column("defibrillation_count", sa.Integer, server_default="0"),
        sa.Column("intubation_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("team_leader_id", sa.String(64), server_default=""),
        sa.Column("team_leader_name", sa.String(64), server_default=""),
        sa.Column("outcome", sa.String(32), server_default=""),
        sa.Column("outcome_notes", sa.Text, server_default=""),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rescue_records_org_status", "rescue_records", ["organization_id", "status"])
    op.create_index("ix_rescue_records_patient_id", "rescue_records", ["patient_id"])

    op.create_table(
        "rescue_timeline",
        sa.Column("entry_id", sa.String(64), primary_key=True),
        sa.Column("rescue_id", sa.String(64), sa.ForeignKey("rescue_records.rescue_id"), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("title", sa.Text, server_default=""),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("actor_id", sa.String(64), server_default=""),
        sa.Column("actor_name", sa.String(64), server_default=""),
        sa.Column("heart_rate", sa.Integer, nullable=True),
        sa.Column("blood_pressure_systolic", sa.Integer, nullable=True),
        sa.Column("blood_pressure_diastolic", sa.Integer, nullable=True),
        sa.Column("spo2", sa.Integer, nullable=True),
        sa.Column("respiratory_rate", sa.Integer, nullable=True),
        sa.Column("temperature", sa.Float, nullable=True),
        sa.Column("drug_name", sa.String(64), server_default=""),
        sa.Column("drug_dose", sa.String(32), server_default=""),
        sa.Column("drug_route", sa.String(16), server_default=""),
        sa.Column("is_acls_action", sa.Boolean, server_default="false"),
    )
    op.create_index("ix_rescue_timeline_rid", "rescue_timeline", ["rescue_id"])

    op.create_table(
        "rescue_team",
        sa.Column("member_id", sa.String(64), primary_key=True),
        sa.Column("rescue_id", sa.String(64), sa.ForeignKey("rescue_records.rescue_id"), nullable=False),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("actor_name", sa.String(64), server_default=""),
        sa.Column("role", sa.String(64), server_default=""),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_rescue_team_rid", "rescue_team", ["rescue_id"])

    # --- Emergency Carts ---
    op.create_table(
        "emergency_carts",
        sa.Column("cart_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("facility_id", sa.String(64), nullable=False),
        sa.Column("cart_code", sa.String(32), nullable=False),
        sa.Column("cart_name", sa.String(64), server_default=""),
        sa.Column("location", sa.String(128), server_default=""),
        sa.Column("dept_code", sa.String(32), server_default=""),
        sa.Column("dept_name", sa.String(64), server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="ready"),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_checked_by", sa.String(64), server_default=""),
        sa.Column("next_check_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_emergency_carts_org", "emergency_carts", ["organization_id"])
    op.create_unique_constraint("uq_cart_org_code", "emergency_carts", ["organization_id", "cart_code"])

    op.create_table(
        "cart_items",
        sa.Column("item_id", sa.String(64), primary_key=True),
        sa.Column("cart_id", sa.String(64), sa.ForeignKey("emergency_carts.cart_id"), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("item_type", sa.String(16), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("specification", sa.String(128), server_default=""),
        sa.Column("quantity", sa.Integer, server_default="0"),
        sa.Column("required_quantity", sa.Integer, server_default="0"),
        sa.Column("unit", sa.String(16), server_default=""),
        sa.Column("expiry_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("batch_number", sa.String(64), server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="available"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_cart_items_cart_id", "cart_items", ["cart_id"])
    op.create_index("ix_cart_items_org", "cart_items", ["organization_id"])

    op.create_table(
        "cart_check_records",
        sa.Column("check_id", sa.String(64), primary_key=True),
        sa.Column("cart_id", sa.String(64), sa.ForeignKey("emergency_carts.cart_id"), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checked_by", sa.String(64), server_default=""),
        sa.Column("checker_name", sa.String(64), server_default=""),
        sa.Column("check_type", sa.String(16), nullable=False, server_default="daily"),
        sa.Column("is_complete", sa.Boolean, server_default="true"),
        sa.Column("missing_items", postgresql.JSONB, server_default="[]"),
        sa.Column("expired_items", postgresql.JSONB, server_default="[]"),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
    )
    op.create_index("ix_cart_check_records_cart_id", "cart_check_records", ["cart_id"])


def downgrade() -> None:
    op.drop_table("cart_check_records")
    op.drop_table("cart_items")
    op.drop_table("emergency_carts")
    op.drop_table("rescue_team")
    op.drop_table("rescue_timeline")
    op.drop_table("rescue_records")
    op.drop_table("transfer_assessment_timeline")
    op.drop_table("transfer_assessments")
    op.drop_table("icu_beds")
    op.drop_table("icu_transfer_timeline")
    op.drop_table("icu_transfers")
    op.drop_table("consultation_timeline")
    op.drop_table("consultations")
