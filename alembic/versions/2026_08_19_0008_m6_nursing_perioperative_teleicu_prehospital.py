"""Add M6 tables: critical_lab, nursing, perioperative, tele_icu, prehospital.

Revision ID: 0008_m6
Revises: 0007_mapping_dead_letter_dq
Create Date: 2026-08-19 00:00:00 UTC
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008_m6"
down_revision: str = "0007_mapping_dead_letter_dq"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- Critical Lab Values ---
    op.create_table(
        "critical_lab_values",
        sa.Column("value_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("dept_code", sa.String(32), server_default=""),
        sa.Column("dept_name", sa.String(64), server_default=""),
        sa.Column("test_item", sa.String(128), nullable=False),
        sa.Column("test_code", sa.String(64), server_default=""),
        sa.Column("result_value", sa.String(64), nullable=False),
        sa.Column("unit", sa.String(32), server_default=""),
        sa.Column("reference_range", sa.String(64), server_default=""),
        sa.Column("flag", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("specimen_type", sa.String(32), server_default=""),
        sa.Column("report_source", sa.String(16), server_default="lis"),
        sa.Column("rule_id", sa.String(64), server_default=""),
        sa.Column("rule_name", sa.String(128), server_default=""),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("notifier_id", sa.String(64), server_default=""),
        sa.Column("notifier_name", sa.String(64), server_default=""),
        sa.Column("acknowledged_by", sa.String(64), server_default=""),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("handled_by", sa.String(64), server_default=""),
        sa.Column("handled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("handling_note", sa.Text, server_default=""),
        sa.Column("recheck_value", sa.String(64), server_default=""),
        sa.Column("recheck_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recheck_by", sa.String(64), server_default=""),
        sa.Column("recheck_note", sa.Text, server_default=""),
        sa.Column("event_id", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clv_org_status", "critical_lab_values", ["organization_id", "status"])
    op.create_index("ix_clv_org_patient", "critical_lab_values", ["organization_id", "patient_id"])
    op.create_index("ix_clv_org_dept", "critical_lab_values", ["organization_id", "dept_code"])

    op.create_table(
        "critical_lab_timeline",
        sa.Column("entry_id", sa.String(64), primary_key=True),
        sa.Column("value_id", sa.String(64), sa.ForeignKey("critical_lab_values.value_id"), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("actor_id", sa.String(64), server_default=""),
        sa.Column("actor_name", sa.String(64), server_default=""),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("note", sa.Text, server_default=""),
        sa.Column("from_status", sa.String(32), server_default=""),
        sa.Column("to_status", sa.String(32), server_default=""),
    )
    op.create_index("ix_clt_value_id", "critical_lab_timeline", ["value_id"])

    # --- Nursing Assessments ---
    op.create_table(
        "nursing_assessments",
        sa.Column("assessment_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("dept_code", sa.String(32), server_default=""),
        sa.Column("assessment_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="completed"),
        sa.Column("score", sa.Float, nullable=True),
        sa.Column("risk_level", sa.String(16), server_default=""),
        sa.Column("details", postgresql.JSONB, server_default="{}"),
        sa.Column("assessed_by", sa.String(64), server_default=""),
        sa.Column("assessed_by_name", sa.String(64), server_default=""),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_na_org_patient", "nursing_assessments", ["organization_id", "patient_id"])
    op.create_index("ix_na_org_type", "nursing_assessments", ["organization_id", "assessment_type"])

    # --- Nursing Observations ---
    op.create_table(
        "nursing_observations",
        sa.Column("observation_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("observation_type", sa.String(32), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("heart_rate", sa.Integer, nullable=True),
        sa.Column("systolic_bp", sa.Integer, nullable=True),
        sa.Column("diastolic_bp", sa.Integer, nullable=True),
        sa.Column("spo2", sa.Integer, nullable=True),
        sa.Column("respiratory_rate", sa.Integer, nullable=True),
        sa.Column("temperature", sa.Float, nullable=True),
        sa.Column("intake_total_ml", sa.Integer, nullable=True),
        sa.Column("output_total_ml", sa.Integer, nullable=True),
        sa.Column("intake_details", postgresql.JSONB, server_default="{}"),
        sa.Column("output_details", postgresql.JSONB, server_default="{}"),
        sa.Column("drainage_type", sa.String(32), server_default=""),
        sa.Column("drainage_ml", sa.Integer, nullable=True),
        sa.Column("drainage_character", sa.String(64), server_default=""),
        sa.Column("gcs_eye", sa.Integer, nullable=True),
        sa.Column("gcs_verbal", sa.Integer, nullable=True),
        sa.Column("gcs_motor", sa.Integer, nullable=True),
        sa.Column("gcs_total", sa.Integer, nullable=True),
        sa.Column("note", sa.Text, server_default=""),
        sa.Column("recorded_by", sa.String(64), server_default=""),
        sa.Column("recorded_by_name", sa.String(64), server_default=""),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_no_org_patient_type", "nursing_observations", ["organization_id", "patient_id", "observation_type"]
    )
    op.create_index("ix_no_org_patient_time", "nursing_observations", ["organization_id", "patient_id", "observed_at"])

    # --- Nursing Measures ---
    op.create_table(
        "nursing_measures",
        sa.Column("measure_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("items", postgresql.JSONB, server_default="[]"),
        sa.Column("performed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("performed_by", sa.String(64), server_default=""),
        sa.Column("performed_by_name", sa.String(64), server_default=""),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_nm_org_encounter", "nursing_measures", ["organization_id", "encounter_id"])

    # --- Surgeries ---
    op.create_table(
        "surgeries",
        sa.Column("surgery_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("surgery_name", sa.String(256), nullable=False),
        sa.Column("surgery_type", sa.String(64), server_default=""),
        sa.Column("or_room", sa.String(32), server_default=""),
        sa.Column("scheduled_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("scheduled_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("actual_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anesthesia_type", sa.String(32), server_default="general"),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("surgeon_id", sa.String(64), server_default=""),
        sa.Column("surgeon_name", sa.String(64), server_default=""),
        sa.Column("anesthesiologist_id", sa.String(64), server_default=""),
        sa.Column("anesthesiologist_name", sa.String(64), server_default=""),
        sa.Column("team_members", postgresql.JSONB, server_default="[]"),
        sa.Column("bleeding_risk", sa.String(16), server_default="low"),
        sa.Column("risk_notes", sa.Text, server_default=""),
        sa.Column("event_id", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_surgery_org_date", "surgeries", ["organization_id", "scheduled_start"])
    op.create_index("ix_surgery_org_patient", "surgeries", ["organization_id", "patient_id"])

    # --- PreOp Assessments ---
    op.create_table(
        "preop_assessments",
        sa.Column("assessment_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("surgery_id", sa.String(64), sa.ForeignKey("surgeries.surgery_id"), nullable=False),
        sa.Column("asa_grade", sa.String(8), server_default="II"),
        sa.Column("cardiac_function", sa.String(16), server_default=""),
        sa.Column("lee_score", sa.Integer, server_default="0"),
        sa.Column("lee_risk", sa.String(16), server_default="low"),
        sa.Column("mallampati", sa.String(16), server_default=""),
        sa.Column("mouth_opening", sa.String(16), server_default=""),
        sa.Column("neck_mobility", sa.String(16), server_default=""),
        sa.Column("difficult_airway_risk", sa.String(16), server_default="low"),
        sa.Column("platelet_count", sa.Integer, nullable=True),
        sa.Column("pt", sa.Float, nullable=True),
        sa.Column("aptt", sa.Float, nullable=True),
        sa.Column("bleeding_risk", sa.String(16), server_default="low"),
        sa.Column("checklist", postgresql.JSONB, server_default="{}"),
        sa.Column("assessed_by", sa.String(64), server_default=""),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_preop_surgery_id", "preop_assessments", ["surgery_id"])

    # --- IntraOp Records ---
    op.create_table(
        "intraop_records",
        sa.Column("record_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("surgery_id", sa.String(64), sa.ForeignKey("surgeries.surgery_id"), nullable=False),
        sa.Column("anesthesia_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anesthesia_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("anesthesia_notes", sa.Text, server_default=""),
        sa.Column("surgery_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("surgery_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("surgery_notes", sa.Text, server_default=""),
        sa.Column("vital_signs", postgresql.JSONB, server_default="[]"),
        sa.Column("blood_loss_ml", sa.Integer, server_default="0"),
        sa.Column("urine_output_ml", sa.Integer, server_default="0"),
        sa.Column("medications", postgresql.JSONB, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_intraop_surgery_id", "intraop_records", ["surgery_id"])

    # --- PostOp Recoveries ---
    op.create_table(
        "postop_recoveries",
        sa.Column("recovery_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("surgery_id", sa.String(64), sa.ForeignKey("surgeries.surgery_id"), nullable=False),
        sa.Column("current_phase", sa.String(32), server_default="pre_op"),
        sa.Column("phases", postgresql.JSONB, server_default="[]"),
        sa.Column("aldrete_score", sa.Integer, nullable=True),
        sa.Column("consciousness", sa.String(32), server_default=""),
        sa.Column("respiratory_rate", sa.Integer, nullable=True),
        sa.Column("pain_score", sa.Integer, nullable=True),
        sa.Column("oxygen_therapy", sa.String(64), server_default=""),
        sa.Column("extubation_status", sa.String(32), server_default=""),
        sa.Column("target_unit", sa.String(32), server_default=""),
        sa.Column("transfer_reason", sa.Text, server_default=""),
        sa.Column("assessed_by", sa.String(64), server_default=""),
        sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_postop_surgery_id", "postop_recoveries", ["surgery_id"])

    # --- Tele-ICU Consults ---
    op.create_table(
        "tele_icu_consults",
        sa.Column("consult_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("requesting_facility_id", sa.String(64), nullable=False),
        sa.Column("requesting_facility_name", sa.String(128), server_default=""),
        sa.Column("requesting_doctor_id", sa.String(64), server_default=""),
        sa.Column("requesting_doctor_name", sa.String(64), server_default=""),
        sa.Column("requesting_dept", sa.String(64), server_default=""),
        sa.Column("receiving_facility_id", sa.String(64), nullable=False),
        sa.Column("receiving_facility_name", sa.String(128), server_default=""),
        sa.Column("receiving_doctor_id", sa.String(64), server_default=""),
        sa.Column("receiving_doctor_name", sa.String(64), server_default=""),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("bed_code", sa.String(32), server_default=""),
        sa.Column("primary_diagnosis", sa.Text, server_default=""),
        sa.Column("isbar", postgresql.JSONB, server_default="{}"),
        sa.Column("clinical_summary", sa.Text, server_default=""),
        sa.Column("vital_signs", postgresql.JSONB, server_default="{}"),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tele_icu_org_status", "tele_icu_consults", ["organization_id", "status"])
    op.create_index("ix_tele_icu_org_patient", "tele_icu_consults", ["organization_id", "patient_id"])

    # --- Cross Facility Transfers ---
    op.create_table(
        "cross_facility_transfers",
        sa.Column("transfer_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("from_facility_id", sa.String(64), nullable=False),
        sa.Column("from_facility_name", sa.String(128), server_default=""),
        sa.Column("to_facility_id", sa.String(64), nullable=False),
        sa.Column("to_facility_name", sa.String(128), server_default=""),
        sa.Column("risk_level", sa.String(16), server_default="medium"),
        sa.Column("diagnosis", sa.Text, server_default=""),
        sa.Column("transfer_reason", sa.Text, server_default=""),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("eta_minutes", sa.Integer, server_default="0"),
        sa.Column("actual_arrival", sa.DateTime(timezone=True), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("transferred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_cft_org_status", "cross_facility_transfers", ["organization_id", "status"])

    # --- Facility Statuses ---
    op.create_table(
        "facility_statuses",
        sa.Column("facility_id", sa.String(64), primary_key=True),
        sa.Column("facility_name", sa.String(128), server_default=""),
        sa.Column("icu_total_beds", sa.Integer, server_default="0"),
        sa.Column("icu_occupied_beds", sa.Integer, server_default="0"),
        sa.Column("icu_occupancy_rate", sa.Float, server_default="0"),
        sa.Column("critical_patients", sa.Integer, server_default="0"),
        sa.Column("experts_on_duty", sa.Integer, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    # --- Prehospital Cases ---
    op.create_table(
        "prehospital_cases",
        sa.Column("case_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), server_default=""),
        sa.Column("patient_name", sa.String(64), server_default=""),
        sa.Column("patient_age", sa.Integer, server_default="0"),
        sa.Column("patient_gender", sa.String(8), server_default=""),
        sa.Column("chief_complaint", sa.Text, server_default=""),
        sa.Column("ambulance_id", sa.String(64), server_default=""),
        sa.Column("ambulance_plate", sa.String(32), server_default=""),
        sa.Column("ambulance_type", sa.String(32), server_default="basic"),
        sa.Column("distance_km", sa.Float, server_default="0"),
        sa.Column("eta_minutes", sa.Integer, server_default="0"),
        sa.Column("diagnosis", sa.Text, server_default=""),
        sa.Column("vital_signs", postgresql.JSONB, server_default="{}"),
        sa.Column("ecg_findings", sa.Text, server_default=""),
        sa.Column("medications_given", postgresql.JSONB, server_default="[]"),
        sa.Column("interventions", postgresql.JSONB, server_default="[]"),
        sa.Column("alerts", postgresql.JSONB, server_default="[]"),
        sa.Column("checklist", postgresql.JSONB, nullable=True),
        sa.Column("target_dept", sa.String(64), server_default=""),
        sa.Column("target_bed", sa.String(32), server_default=""),
        sa.Column("receiving_team", postgresql.JSONB, server_default="[]"),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("en_route_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("arriving_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rrt_call_id", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_pc_org_status", "prehospital_cases", ["organization_id", "status"])
    op.create_index("ix_pc_org_patient", "prehospital_cases", ["organization_id", "patient_id"])


def downgrade() -> None:
    op.drop_index("ix_pc_org_patient")
    op.drop_index("ix_pc_org_status")
    op.drop_table("prehospital_cases")

    op.drop_table("facility_statuses")
    op.drop_index("ix_cft_org_status")
    op.drop_table("cross_facility_transfers")
    op.drop_index("ix_tele_icu_org_patient")
    op.drop_index("ix_tele_icu_org_status")
    op.drop_table("tele_icu_consults")

    op.drop_index("ix_postop_surgery_id")
    op.drop_table("postop_recoveries")
    op.drop_index("ix_intraop_surgery_id")
    op.drop_table("intraop_records")
    op.drop_index("ix_preop_surgery_id")
    op.drop_table("preop_assessments")
    op.drop_index("ix_surgery_org_patient")
    op.drop_index("ix_surgery_org_date")
    op.drop_table("surgeries")

    op.drop_index("ix_nm_org_encounter")
    op.drop_table("nursing_measures")
    op.drop_index("ix_no_org_patient_time")
    op.drop_index("ix_no_org_patient_type")
    op.drop_table("nursing_observations")
    op.drop_index("ix_na_org_type")
    op.drop_index("ix_na_org_patient")
    op.drop_table("nursing_assessments")

    op.drop_index("ix_clt_value_id")
    op.drop_table("critical_lab_timeline")
    op.drop_index("ix_clv_org_dept")
    op.drop_index("ix_clv_org_patient")
    op.drop_index("ix_clv_org_status")
    op.drop_table("critical_lab_values")
