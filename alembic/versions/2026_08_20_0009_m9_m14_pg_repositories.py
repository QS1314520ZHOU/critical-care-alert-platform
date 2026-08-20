"""Add M9-M14 PostgreSQL tables for AI Decision, Quality Ops, TDM, Evidence, Infection, Prognosis, DigitalTwin, Insurance, Research, ClosedLoop."""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_m9_m14_pg_repos"
down_revision: str = "0008_m6_nursing_perioperative_teleicu_prehospital"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ===== M9: AI Decision Support =====
    op.create_table(
        "ai_model_versions",
        sa.Column("model_id", sa.String(64)),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("model_name", sa.String(256), nullable=False),
        sa.Column("model_type", sa.String(64), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), server_default="registered"),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("framework", sa.String(64), server_default=""),
        sa.Column("checkpoint_path", sa.String(512), server_default=""),
        sa.Column("config_json", postgresql.JSONB, server_default="{}"),
        sa.Column("content_hash", sa.String(128), server_default=""),
        sa.Column("supported_domains", postgresql.JSONB, server_default="[]"),
        sa.Column("supported_rule_ids", postgresql.JSONB, server_default="[]"),
        sa.Column("input_schema", postgresql.JSONB, server_default="{}"),
        sa.Column("output_schema", postgresql.JSONB, server_default="{}"),
        sa.Column("accuracy", sa.Float, nullable=True),
        sa.Column("sensitivity", sa.Float, nullable=True),
        sa.Column("specificity", sa.Float, nullable=True),
        sa.Column("auroc", sa.Float, nullable=True),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("max_input_tokens", sa.Integer, server_default="0"),
        sa.Column("timeout_seconds", sa.Float, server_default="30"),
        sa.Column("rate_limit_rpm", sa.Integer, server_default="0"),
        sa.PrimaryKeyConstraint("model_id", "organization_id"),
    )
    op.create_index("ix_ai_model_versions_org", "ai_model_versions", ["organization_id"])

    op.create_table(
        "ai_inference_requests",
        sa.Column("request_id", sa.String(64), primary_key=True),
        sa.Column("model_id", sa.String(64), nullable=False),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), server_default=""),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("risk_event_id", sa.String(64), server_default=""),
        sa.Column("input_snapshot", postgresql.JSONB, server_default="{}"),
        sa.Column("input_snapshot_hash", sa.String(128), server_default=""),
        sa.Column("requesting_rule_id", sa.String(64), server_default=""),
        sa.Column("evaluation_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("prompt_template_id", sa.String(64), server_default=""),
        sa.Column("prompt_template_version", sa.String(32), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(64), server_default=""),
    )
    op.create_index("ix_ai_inference_requests_org", "ai_inference_requests", ["organization_id"])

    op.create_table(
        "ai_inference_results",
        sa.Column("result_id", sa.String(64), primary_key=True),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("model_id", sa.String(64), nullable=False),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), server_default=""),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("risk_event_id", sa.String(64), server_default=""),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("prediction", postgresql.JSONB, server_default="{}"),
        sa.Column("confidence", sa.Float, server_default="0"),
        sa.Column("uncertainty", postgresql.JSONB, server_default="{}"),
        sa.Column("is_degraded", sa.Boolean, server_default="false"),
        sa.Column("degradation_reason", sa.Text, server_default=""),
        sa.Column("latency_ms", sa.Float, server_default="0"),
        sa.Column("tokens_used", sa.Integer, server_default="0"),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_inference_results_org", "ai_inference_results", ["organization_id"])
    op.create_index("ix_ai_inference_results_request", "ai_inference_results", ["request_id"])
    op.create_index("ix_ai_inference_results_status", "ai_inference_results", ["status"])

    op.create_table(
        "ai_human_confirmations",
        sa.Column("confirmation_id", sa.String(64), primary_key=True),
        sa.Column("result_id", sa.String(64), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), server_default="pending"),
        sa.Column("actor_id", sa.String(64), server_default=""),
        sa.Column("actor_name", sa.String(128), server_default=""),
        sa.Column("is_agree", sa.Boolean, nullable=True),
        sa.Column("override_prediction", postgresql.JSONB, nullable=True),
        sa.Column("feedback_comment", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_ai_human_confirmations_result", "ai_human_confirmations", ["result_id"])

    op.create_table(
        "ai_degradation_records",
        sa.Column("record_id", sa.String(64), primary_key=True),
        sa.Column("model_id", sa.String(64), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("triggered_by", sa.String(32), server_default=""),
        sa.Column("fallback_strategy", sa.String(32), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_degradation_records_model", "ai_degradation_records", ["model_id"])

    # ===== M10: Quality Operations =====
    op.create_table(
        "quality_indicators",
        sa.Column("indicator_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("indicator_type", sa.String(32), nullable=False),
        sa.Column("name", sa.String(256), server_default=""),
        sa.Column("value", sa.Float, server_default="0"),
        sa.Column("target_value", sa.Float, nullable=True),
        sa.Column("unit", sa.String(32), server_default=""),
        sa.Column("period", sa.String(16), server_default="monthly"),
        sa.Column("department_code", sa.String(64), server_default=""),
        sa.Column("facility_id", sa.String(64), server_default=""),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("numerator", sa.Integer, server_default="0"),
        sa.Column("denominator", sa.Integer, server_default="0"),
        sa.Column("previous_value", sa.Float, nullable=True),
        sa.Column("trend", sa.String(16), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_quality_indicators_org", "quality_indicators", ["organization_id"])

    op.create_table(
        "sla_metrics",
        sa.Column("metric_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("metric_name", sa.String(256), server_default=""),
        sa.Column("avg_acknowledge_minutes", sa.Float, server_default="0"),
        sa.Column("avg_assessment_minutes", sa.Float, server_default="0"),
        sa.Column("avg_resolution_minutes", sa.Float, server_default="0"),
        sa.Column("p90_acknowledge_minutes", sa.Float, server_default="0"),
        sa.Column("p90_assessment_minutes", sa.Float, server_default="0"),
        sa.Column("p90_resolution_minutes", sa.Float, server_default="0"),
        sa.Column("sla_target_minutes", sa.Float, server_default="30"),
        sa.Column("sla_compliance_rate", sa.Float, server_default="0"),
        sa.Column("total_events", sa.Integer, server_default="0"),
        sa.Column("compliant_events", sa.Integer, server_default="0"),
        sa.Column("breached_events", sa.Integer, server_default="0"),
        sa.Column("escalation_count", sa.Integer, server_default="0"),
        sa.Column("escalation_rate", sa.Float, server_default="0"),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("department_code", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sla_metrics_org", "sla_metrics", ["organization_id"])

    op.create_table(
        "rule_effect_analyses",
        sa.Column("analysis_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("rule_id", sa.String(64), nullable=False),
        sa.Column("rule_version", sa.String(32), server_default=""),
        sa.Column("rule_name", sa.String(256), server_default=""),
        sa.Column("total_evaluations", sa.Integer, server_default="0"),
        sa.Column("total_events_generated", sa.Integer, server_default="0"),
        sa.Column("events_per_evaluation", sa.Float, server_default="0"),
        sa.Column("true_positives", sa.Integer, server_default="0"),
        sa.Column("false_positives", sa.Integer, server_default="0"),
        sa.Column("true_negatives", sa.Integer, server_default="0"),
        sa.Column("false_negatives", sa.Integer, server_default="0"),
        sa.Column("sensitivity", sa.Float, server_default="0"),
        sa.Column("specificity", sa.Float, server_default="0"),
        sa.Column("ppv", sa.Float, server_default="0"),
        sa.Column("npv", sa.Float, server_default="0"),
        sa.Column("gold_standard_pass", sa.Integer, server_default="0"),
        sa.Column("gold_standard_fail", sa.Integer, server_default="0"),
        sa.Column("gold_standard_accuracy", sa.Float, server_default="0"),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_rule_effect_analyses_org", "rule_effect_analyses", ["organization_id"])
    op.create_index("ix_rule_effect_analyses_rule", "rule_effect_analyses", ["rule_id"])

    op.create_table(
        "false_positive_analyses",
        sa.Column("analysis_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("false_positive_count", sa.Integer, server_default="0"),
        sa.Column("false_positive_rate", sa.Float, server_default="0"),
        sa.Column("top_fp_reasons", postgresql.JSONB, server_default="[]"),
        sa.Column("missed_event_count", sa.Integer, server_default="0"),
        sa.Column("missed_event_rate", sa.Float, server_default="0"),
        sa.Column("top_missed_reasons", postgresql.JSONB, server_default="[]"),
        sa.Column("dismissed_as_fp", sa.Integer, server_default="0"),
        sa.Column("cancelled_data_error", sa.Integer, server_default="0"),
        sa.Column("data_error_events", sa.Integer, server_default="0"),
        sa.Column("missing_data_events", sa.Integer, server_default="0"),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_false_positive_analyses_org", "false_positive_analyses", ["organization_id"])

    op.create_table(
        "department_comparisons",
        sa.Column("comparison_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("departments", postgresql.JSONB, server_default="[]"),
        sa.Column("sort_by", sa.String(64), server_default="event_count"),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_department_comparisons_org", "department_comparisons", ["organization_id"])

    op.create_table(
        "operation_reports",
        sa.Column("report_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("report_type", sa.String(32), server_default="comprehensive"),
        sa.Column("total_events", sa.Integer, server_default="0"),
        sa.Column("open_events", sa.Integer, server_default="0"),
        sa.Column("resolved_events", sa.Integer, server_default="0"),
        sa.Column("avg_resolution_minutes", sa.Float, server_default="0"),
        sa.Column("total_alerts", sa.Integer, server_default="0"),
        sa.Column("acknowledged_alerts", sa.Integer, server_default="0"),
        sa.Column("escalated_alerts", sa.Integer, server_default="0"),
        sa.Column("sla_compliance_rate", sa.Float, server_default="0"),
        sa.Column("quality_indicators", postgresql.JSONB, server_default="[]"),
        sa.Column("ai_inference_count", sa.Integer, server_default="0"),
        sa.Column("ai_confidence_avg", sa.Float, server_default="0"),
        sa.Column("ai_override_rate", sa.Float, server_default="0"),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period", sa.String(16), server_default="monthly"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_operation_reports_org", "operation_reports", ["organization_id"])

    # ===== M11: TDM =====
    op.create_table("tdm_records",
        sa.Column("record_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("drug_name", sa.String(256), nullable=False),
        sa.Column("drug_code", sa.String(64), server_default=""),
        sa.Column("dosage", sa.Float, server_default="0"),
        sa.Column("dosage_unit", sa.String(16), server_default="mg"),
        sa.Column("route", sa.String(32), server_default=""),
        sa.Column("status", sa.String(16), server_default="pending"),
        sa.Column("collection_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("analysis_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_tdm_records_org", "tdm_records", ["organization_id"])
    op.create_index("ix_tdm_records_patient", "tdm_records", ["patient_id"])

    op.create_table("tdm_schedules",
        sa.Column("schedule_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("drug_name", sa.String(256), nullable=False),
        sa.Column("drug_code", sa.String(64), server_default=""),
        sa.Column("frequency", sa.String(32), server_default="once"),
        sa.Column("target_trough_low", sa.Float, nullable=True),
        sa.Column("target_trough_high", sa.Float, nullable=True),
        sa.Column("target_peak_low", sa.Float, nullable=True),
        sa.Column("target_peak_high", sa.Float, nullable=True),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_tdm_schedules_org", "tdm_schedules", ["organization_id"])
    op.create_index("ix_tdm_schedules_patient", "tdm_schedules", ["patient_id"])

    op.create_table("tdm_alerts",
        sa.Column("alert_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("record_id", sa.String(64), nullable=False),
        sa.Column("drug_name", sa.String(256), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("measured_value", sa.Float, nullable=True),
        sa.Column("target_range_low", sa.Float, nullable=True),
        sa.Column("target_range_high", sa.Float, nullable=True),
        sa.Column("concentration_unit", sa.String(16), server_default="mg/L"),
        sa.Column("status", sa.String(16), server_default="active"),
        sa.Column("acknowledged_by", sa.String(64), server_default=""),
        sa.Column("resolved_by", sa.String(64), server_default=""),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_tdm_alerts_org", "tdm_alerts", ["organization_id"])
    op.create_index("ix_tdm_alerts_patient", "tdm_alerts", ["patient_id"])

    op.create_table("tdm_concentration_results",
        sa.Column("result_id", sa.String(64), primary_key=True),
        sa.Column("record_id", sa.String(64), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("drug_name", sa.String(256), nullable=False),
        sa.Column("concentration", sa.Float, nullable=False),
        sa.Column("concentration_unit", sa.String(16), server_default="mg/L"),
        sa.Column("sample_type", sa.String(64), server_default=""),
        sa.Column("reference_range_low", sa.Float, nullable=True),
        sa.Column("reference_range_high", sa.Float, nullable=True),
        sa.Column("is_within_range", sa.Boolean, nullable=True),
        sa.Column("analysis_method", sa.String(128), server_default=""),
        sa.Column("metadata_json", postgresql.JSONB, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tdm_concentration_results_record", "tdm_concentration_results", ["record_id"])

    # M11: Evidence
    op.create_table("evidence_records",
        sa.Column("evidence_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("source", sa.String(256), server_default=""),
        sa.Column("evidence_type", sa.String(64), server_default=""),
        sa.Column("status", sa.String(32), server_default="pending"),
        sa.Column("level_of_evidence", sa.String(32), server_default=""),
        sa.Column("summary", sa.Text, server_default=""),
        sa.Column("patient_id", sa.String(64), server_default=""),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("rule_id", sa.String(64), server_default=""),
        sa.Column("recommendation_json", postgresql.JSONB, server_default="{}"),
        sa.Column("references_json", postgresql.JSONB, server_default="[]"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_evidence_records_org", "evidence_records", ["organization_id"])

    op.create_table("research_datasets",
        sa.Column("dataset_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("status", sa.String(32), server_default="draft"),
        sa.Column("criteria_json", postgresql.JSONB, server_default="{}"),
        sa.Column("patient_count", sa.Integer, server_default="0"),
        sa.Column("record_count", sa.Integer, server_default="0"),
        sa.Column("export_format", sa.String(16), server_default="csv"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_research_datasets_org", "research_datasets", ["organization_id"])

    op.create_table("data_export_requests",
        sa.Column("export_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("dataset_id", sa.String(64), server_default=""),
        sa.Column("status", sa.String(32), server_default="pending"),
        sa.Column("format", sa.String(16), server_default="csv"),
        sa.Column("fields_json", postgresql.JSONB, server_default="[]"),
        sa.Column("filters_json", postgresql.JSONB, server_default="{}"),
        sa.Column("requested_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("file_path", sa.String(512), server_default=""),
        sa.Column("record_count", sa.Integer, server_default="0"),
        sa.Column("error_message", sa.Text, server_default=""),
    )
    op.create_index("ix_data_export_requests_org", "data_export_requests", ["organization_id"])

    # M11: Infection
    op.create_table("infection_cases",
        sa.Column("case_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("infection_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), server_default="suspected"),
        sa.Column("diagnosis", sa.Text, server_default=""),
        sa.Column("site", sa.String(128), server_default=""),
        sa.Column("onset_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("severity", sa.String(16), server_default=""),
        sa.Column("pathogen", sa.String(128), server_default=""),
        sa.Column("antibiotics_json", postgresql.JSONB, server_default="[]"),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_infection_cases_org", "infection_cases", ["organization_id"])
    op.create_index("ix_infection_cases_patient", "infection_cases", ["patient_id"])

    op.create_table("infection_alerts",
        sa.Column("alert_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("case_id", sa.String(64), server_default=""),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), server_default="active"),
        sa.Column("message", sa.Text, server_default=""),
        sa.Column("alert_type", sa.String(64), server_default=""),
        sa.Column("acknowledged_by", sa.String(64), server_default=""),
        sa.Column("resolved_by", sa.String(64), server_default=""),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_infection_alerts_org", "infection_alerts", ["organization_id"])
    op.create_index("ix_infection_alerts_patient", "infection_alerts", ["patient_id"])

    op.create_table("antibiotic_records",
        sa.Column("antibiotic_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("drug_name", sa.String(256), nullable=False),
        sa.Column("drug_code", sa.String(64), server_default=""),
        sa.Column("dose", sa.Float, server_default="0"),
        sa.Column("dose_unit", sa.String(16), server_default=""),
        sa.Column("route", sa.String(32), server_default=""),
        sa.Column("frequency", sa.String(32), server_default=""),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("indication", sa.Text, server_default=""),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_antibiotic_records_org", "antibiotic_records", ["organization_id"])
    op.create_index("ix_antibiotic_records_patient", "antibiotic_records", ["patient_id"])

    # M11: Prognosis
    op.create_table("prognosis_records",
        sa.Column("prognosis_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), server_default="pending"),
        sa.Column("outcome", sa.String(32), server_default=""),
        sa.Column("predicted_outcome_json", postgresql.JSONB, server_default="{}"),
        sa.Column("actual_outcome_json", postgresql.JSONB, nullable=True),
        sa.Column("confidence", sa.Float, server_default="0"),
        sa.Column("factors_json", postgresql.JSONB, server_default="{}"),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_prognosis_records_org", "prognosis_records", ["organization_id"])
    op.create_index("ix_prognosis_records_patient", "prognosis_records", ["patient_id"])

    op.create_table("follow_up_plans",
        sa.Column("plan_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("prognosis_id", sa.String(64), server_default=""),
        sa.Column("status", sa.String(32), server_default="active"),
        sa.Column("plan_type", sa.String(64), server_default=""),
        sa.Column("description_json", postgresql.JSONB, server_default="{}"),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("frequency", sa.String(32), server_default=""),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_follow_up_plans_org", "follow_up_plans", ["organization_id"])
    op.create_index("ix_follow_up_plans_patient", "follow_up_plans", ["patient_id"])

    op.create_table("follow_up_tasks",
        sa.Column("task_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("plan_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), server_default="pending"),
        sa.Column("task_type", sa.String(64), server_default=""),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_to", sa.String(64), server_default=""),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_follow_up_tasks_org", "follow_up_tasks", ["organization_id"])
    op.create_index("ix_follow_up_tasks_plan", "follow_up_tasks", ["plan_id"])
    op.create_index("ix_follow_up_tasks_patient", "follow_up_tasks", ["patient_id"])

    # ===== M12: Digital Twin =====
    op.create_table("digital_twin_simulations",
        sa.Column("simulation_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), server_default=""),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("simulation_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), server_default="created"),
        sa.Column("name", sa.String(256), server_default=""),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("config_json", postgresql.JSONB, server_default="{}"),
        sa.Column("parameters_json", postgresql.JSONB, server_default="{}"),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Float, server_default="0"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_digital_twin_simulations_org", "digital_twin_simulations", ["organization_id"])

    op.create_table("simulation_results",
        sa.Column("result_id", sa.String(64), primary_key=True),
        sa.Column("simulation_id", sa.String(64), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metrics_json", postgresql.JSONB, server_default="{}"),
        sa.Column("events_json", postgresql.JSONB, server_default="[]"),
        sa.Column("interventions_json", postgresql.JSONB, server_default="[]"),
        sa.Column("vital_signs_json", postgresql.JSONB, server_default="{}"),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_simulation_results_sim", "simulation_results", ["simulation_id"])

    op.create_table("simulation_scenarios",
        sa.Column("scenario_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("simulation_type", sa.String(64), nullable=False),
        sa.Column("config_json", postgresql.JSONB, server_default="{}"),
        sa.Column("parameters_json", postgresql.JSONB, server_default="{}"),
        sa.Column("is_template", sa.Boolean, server_default="false"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_simulation_scenarios_org", "simulation_scenarios", ["organization_id"])

    # M12: Insurance
    op.create_table("insurance_claims",
        sa.Column("claim_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), server_default=""),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("claim_type", sa.String(64), server_default=""),
        sa.Column("status", sa.String(32), server_default="draft"),
        sa.Column("total_amount", sa.Float, server_default="0"),
        sa.Column("items_json", postgresql.JSONB, server_default="[]"),
        sa.Column("diagnosis_codes_json", postgresql.JSONB, server_default="[]"),
        sa.Column("procedure_codes_json", postgresql.JSONB, server_default="[]"),
        sa.Column("insurance_type", sa.String(64), server_default=""),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_insurance_claims_org", "insurance_claims", ["organization_id"])

    op.create_table("cost_analyses",
        sa.Column("analysis_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("encounter_id", sa.String(64), nullable=False),
        sa.Column("total_cost", sa.Float, server_default="0"),
        sa.Column("daily_costs_json", postgresql.JSONB, server_default="[]"),
        sa.Column("cost_by_category_json", postgresql.JSONB, server_default="{}"),
        sa.Column("comparison_baseline_json", postgresql.JSONB, server_default="{}"),
        sa.Column("notes", sa.Text, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_cost_analyses_encounter", "cost_analyses", ["encounter_id"])

    op.create_table("insurance_mappings",
        sa.Column("mapping_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("internal_code", sa.String(64), nullable=False),
        sa.Column("internal_name", sa.String(256), server_default=""),
        sa.Column("insurance_code", sa.String(64), nullable=False),
        sa.Column("insurance_name", sa.String(256), server_default=""),
        sa.Column("insurance_type", sa.String(64), server_default=""),
        sa.Column("category", sa.String(64), server_default=""),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_insurance_mappings_org", "insurance_mappings", ["organization_id"])

    # M12: Research
    op.create_table("research_topics",
        sa.Column("topic_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("status", sa.String(32), server_default="draft"),
        sa.Column("keywords_json", postgresql.JSONB, server_default="[]"),
        sa.Column("domain", sa.String(128), server_default=""),
        sa.Column("hypothesis", sa.Text, server_default=""),
        sa.Column("methodology", sa.Text, server_default=""),
        sa.Column("patient_criteria_json", postgresql.JSONB, server_default="{}"),
        sa.Column("estimated_patients", sa.Integer, server_default="0"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_research_topics_org", "research_topics", ["organization_id"])

    op.create_table("research_recommendations",
        sa.Column("recommendation_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("topic_id", sa.String(64), nullable=False),
        sa.Column("recommendation_type", sa.String(32), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("description_json", postgresql.JSONB, server_default="{}"),
        sa.Column("evidence_json", postgresql.JSONB, server_default="[]"),
        sa.Column("confidence", sa.Float, server_default="0"),
        sa.Column("feasibility_score", sa.Float, server_default="0"),
        sa.Column("priority", sa.Integer, server_default="0"),
        sa.Column("status", sa.String(32), server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_research_recommendations_topic", "research_recommendations", ["topic_id"])

    # ===== M13: Closed-Loop Control =====
    op.create_table("closed_loop_simulations",
        sa.Column("simulation_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("patient_id", sa.String(64), server_default=""),
        sa.Column("encounter_id", sa.String(64), server_default=""),
        sa.Column("device_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), server_default="created"),
        sa.Column("name", sa.String(256), server_default=""),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("config_json", postgresql.JSONB, server_default="{}"),
        sa.Column("parameters_json", postgresql.JSONB, server_default="{}"),
        sa.Column("target_values_json", postgresql.JSONB, server_default="{}"),
        sa.Column("current_values_json", postgresql.JSONB, server_default="{}"),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Float, server_default="0"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_closed_loop_simulations_org", "closed_loop_simulations", ["organization_id"])

    op.create_table("simulation_policies",
        sa.Column("policy_id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("description", sa.Text, server_default=""),
        sa.Column("device_type", sa.String(64), nullable=False),
        sa.Column("rules_json", postgresql.JSONB, server_default="{}"),
        sa.Column("parameters_json", postgresql.JSONB, server_default="{}"),
        sa.Column("is_active", sa.Boolean, server_default="true"),
        sa.Column("created_by", sa.String(64), server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer, server_default="1"),
    )
    op.create_index("ix_simulation_policies_org", "simulation_policies", ["organization_id"])

    op.create_table("emergency_stops",
        sa.Column("stop_id", sa.String(64), primary_key=True),
        sa.Column("simulation_id", sa.String(64), nullable=False),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("reason", sa.Text, nullable=False),
        sa.Column("triggered_by", sa.String(64), server_default=""),
        sa.Column("reason_detail_json", postgresql.JSONB, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_emergency_stops_sim", "emergency_stops", ["simulation_id"])


def downgrade() -> None:
    op.drop_table("emergency_stops")
    op.drop_table("simulation_policies")
    op.drop_table("closed_loop_simulations")
    op.drop_table("research_recommendations")
    op.drop_table("research_topics")
    op.drop_table("insurance_mappings")
    op.drop_table("cost_analyses")
    op.drop_table("insurance_claims")
    op.drop_table("simulation_scenarios")
    op.drop_table("simulation_results")
    op.drop_table("digital_twin_simulations")
    op.drop_table("follow_up_tasks")
    op.drop_table("follow_up_plans")
    op.drop_table("prognosis_records")
    op.drop_table("antibiotic_records")
    op.drop_table("infection_alerts")
    op.drop_table("infection_cases")
    op.drop_table("data_export_requests")
    op.drop_table("research_datasets")
    op.drop_table("evidence_records")
    op.drop_table("tdm_concentration_results")
    op.drop_table("tdm_alerts")
    op.drop_table("tdm_schedules")
    op.drop_table("tdm_records")
    op.drop_table("operation_reports")
    op.drop_table("department_comparisons")
    op.drop_table("false_positive_analyses")
    op.drop_table("rule_effect_analyses")
    op.drop_table("sla_metrics")
    op.drop_table("quality_indicators")
    op.drop_table("ai_degradation_records")
    op.drop_table("ai_human_confirmations")
    op.drop_table("ai_inference_results")
    op.drop_table("ai_inference_requests")
    op.drop_table("ai_model_versions")
