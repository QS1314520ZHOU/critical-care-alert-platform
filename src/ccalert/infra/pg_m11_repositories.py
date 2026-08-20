"""PostgreSQL M11 repositories: TDM, Evidence, Infection, Prognosis."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from ..domain.evidence import (
    DataExportRequest,
    DataExportStatus,
    EvidenceRecord,
    EvidenceRecordStatus,
    ResearchDataset,
    ResearchDatasetStatus,
)
from ..domain.infection import (
    AntibioticRecord,
    InfectionAlert,
    InfectionAlertStatus,
    InfectionCase,
    InfectionCaseStatus,
)
from ..domain.prognosis import (
    FollowUpPlan,
    FollowUpPlanStatus,
    FollowUpTask,
    FollowUpTaskStatus,
    PrognosisRecord,
    PrognosisStatus,
)
from ..domain.tdm import (
    TdmAlert,
    TdmAlertSeverity,
    TdmAlertStatus,
    TdmConcentrationResult,
    TdmRecord,
    TdmRecordStatus,
    TdmSchedule,
    TdmScheduleFrequency,
)


class _Base11(DeclarativeBase):
    pass


class TdmRecordRow(_Base11):
    __tablename__ = "tdm_records"
    record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False)
    drug_code: Mapped[str] = mapped_column(String(64), default="")
    dosage: Mapped[float] = mapped_column(Float, default=0.0)
    dosage_unit: Mapped[str] = mapped_column(String(16), default="mg")
    route: Mapped[str] = mapped_column(String(32), default="")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    collection_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analysis_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class TdmScheduleRow(_Base11):
    __tablename__ = "tdm_schedules"
    schedule_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False)
    drug_code: Mapped[str] = mapped_column(String(64), default="")
    frequency: Mapped[str] = mapped_column(String(32), default="once")
    target_trough_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_trough_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_peak_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_peak_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class TdmAlertRow(_Base11):
    __tablename__ = "tdm_alerts"
    alert_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    measured_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_range_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_range_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    concentration_unit: Mapped[str] = mapped_column(String(16), default="mg/L")
    status: Mapped[str] = mapped_column(String(16), default="active")
    acknowledged_by: Mapped[str] = mapped_column(String(64), default="")
    resolved_by: Mapped[str] = mapped_column(String(64), default="")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class TdmConcentrationResultRow(_Base11):
    __tablename__ = "tdm_concentration_results"
    result_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    record_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False)
    concentration: Mapped[float] = mapped_column(Float, nullable=False)
    concentration_unit: Mapped[str] = mapped_column(String(16), default="mg/L")
    sample_type: Mapped[str] = mapped_column(String(64), default="")
    reference_range_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_range_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_within_range: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    analysis_method: Mapped[str] = mapped_column(String(128), default="")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class EvidenceRecordRow(_Base11):
    __tablename__ = "evidence_records"
    evidence_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    source: Mapped[str] = mapped_column(String(256), default="")
    evidence_type: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="pending")
    level_of_evidence: Mapped[str] = mapped_column(String(32), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    patient_id: Mapped[str] = mapped_column(String(64), default="")
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    rule_id: Mapped[str] = mapped_column(String(64), default="")
    recommendation_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    references_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class ResearchDatasetRow(_Base11):
    __tablename__ = "research_datasets"
    dataset_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="draft")
    criteria_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    patient_count: Mapped[int] = mapped_column(Integer, default=0)
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    export_format: Mapped[str] = mapped_column(String(16), default="csv")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class DataExportRequestRow(_Base11):
    __tablename__ = "data_export_requests"
    export_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dataset_id: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="pending")
    format: Mapped[str] = mapped_column(String(16), default="csv")
    fields_json: Mapped[list[str]] = mapped_column(JSONB, default=list)
    filters_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    requested_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    file_path: Mapped[str] = mapped_column(String(512), default="")
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")


class InfectionCaseRow(_Base11):
    __tablename__ = "infection_cases"
    case_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    infection_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="suspected")
    diagnosis: Mapped[str] = mapped_column(Text, default="")
    site: Mapped[str] = mapped_column(String(128), default="")
    onset_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="")
    pathogen: Mapped[str] = mapped_column(String(128), default="")
    antibiotics_json: Mapped[list[str]] = mapped_column(JSONB, default=list)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class InfectionAlertRow(_Base11):
    __tablename__ = "infection_alerts"
    alert_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    case_id: Mapped[str] = mapped_column(String(64), default="")
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="active")
    message: Mapped[str] = mapped_column(Text, default="")
    alert_type: Mapped[str] = mapped_column(String(64), default="")
    acknowledged_by: Mapped[str] = mapped_column(String(64), default="")
    resolved_by: Mapped[str] = mapped_column(String(64), default="")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class AntibioticRecordRow(_Base11):
    __tablename__ = "antibiotic_records"
    antibiotic_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False)
    drug_code: Mapped[str] = mapped_column(String(64), default="")
    dose: Mapped[float] = mapped_column(Float, default=0.0)
    dose_unit: Mapped[str] = mapped_column(String(16), default="")
    route: Mapped[str] = mapped_column(String(32), default="")
    frequency: Mapped[str] = mapped_column(String(32), default="")
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    indication: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class PrognosisRecordRow(_Base11):
    __tablename__ = "prognosis_records"
    prognosis_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    outcome: Mapped[str] = mapped_column(String(32), default="")
    predicted_outcome_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    actual_outcome_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    factors_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class FollowUpPlanRow(_Base11):
    __tablename__ = "follow_up_plans"
    plan_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    prognosis_id: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="active")
    plan_type: Mapped[str] = mapped_column(String(64), default="")
    description_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    start_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    frequency: Mapped[str] = mapped_column(String(32), default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class FollowUpTaskRow(_Base11):
    __tablename__ = "follow_up_tasks"
    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    plan_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    task_type: Mapped[str] = mapped_column(String(64), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_to: Mapped[str] = mapped_column(String(64), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


# ===== TDM Converters =====


def _tdm_rec_from(r: TdmRecordRow) -> TdmRecord:
    return TdmRecord(
        record_id=r.record_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        drug_name=r.drug_name,
        drug_code=r.drug_code,
        dosage=r.dosage,
        dosage_unit=r.dosage_unit,
        route=r.route,
        status=TdmRecordStatus(r.status),
        collection_time=r.collection_time,
        analysis_time=r.analysis_time,
        notes=r.notes,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _tdm_rec_to(m: TdmRecord) -> TdmRecordRow:
    return TdmRecordRow(
        record_id=m.record_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        drug_name=m.drug_name,
        drug_code=m.drug_code,
        dosage=m.dosage,
        dosage_unit=m.dosage_unit,
        route=m.route,
        status=m.status.value,
        collection_time=m.collection_time,
        analysis_time=m.analysis_time,
        notes=m.notes,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _tdm_sched_from(r: TdmScheduleRow) -> TdmSchedule:
    return TdmSchedule(
        schedule_id=r.schedule_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        drug_name=r.drug_name,
        drug_code=r.drug_code,
        frequency=TdmScheduleFrequency(r.frequency),
        target_trough_low=r.target_trough_low,
        target_trough_high=r.target_trough_high,
        target_peak_low=r.target_peak_low,
        target_peak_high=r.target_peak_high,
        start_date=r.start_date,
        end_date=r.end_date,
        is_active=r.is_active,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _tdm_sched_to(m: TdmSchedule) -> TdmScheduleRow:
    return TdmScheduleRow(
        schedule_id=m.schedule_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        drug_name=m.drug_name,
        drug_code=m.drug_code,
        frequency=m.frequency.value,
        target_trough_low=m.target_trough_low,
        target_trough_high=m.target_trough_high,
        target_peak_low=m.target_peak_low,
        target_peak_high=m.target_peak_high,
        start_date=m.start_date,
        end_date=m.end_date,
        is_active=m.is_active,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _tdm_alert_from(r: TdmAlertRow) -> TdmAlert:
    return TdmAlert(
        alert_id=r.alert_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        record_id=r.record_id,
        drug_name=r.drug_name,
        severity=TdmAlertSeverity(r.severity),
        message=r.message,
        measured_value=r.measured_value,
        target_range_low=r.target_range_low,
        target_range_high=r.target_range_high,
        concentration_unit=r.concentration_unit,
        status=TdmAlertStatus(r.status),
        acknowledged_by=r.acknowledged_by,
        resolved_by=r.resolved_by,
        resolved_at=r.resolved_at,
        created_at=r.created_at,
        version=r.version,
    )


def _tdm_alert_to(m: TdmAlert) -> TdmAlertRow:
    return TdmAlertRow(
        alert_id=m.alert_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        record_id=m.record_id,
        drug_name=m.drug_name,
        severity=m.severity.value,
        message=m.message,
        measured_value=m.measured_value,
        target_range_low=m.target_range_low,
        target_range_high=m.target_range_high,
        concentration_unit=m.concentration_unit,
        status=m.status.value,
        acknowledged_by=m.acknowledged_by,
        resolved_by=m.resolved_by,
        resolved_at=m.resolved_at,
        created_at=m.created_at,
        version=m.version,
    )


def _tdm_result_from(r: TdmConcentrationResultRow) -> TdmConcentrationResult:
    return TdmConcentrationResult(
        result_id=r.result_id,
        record_id=r.record_id,
        organization_id=r.organization_id,
        drug_name=r.drug_name,
        concentration=r.concentration,
        concentration_unit=r.concentration_unit,
        sample_type=r.sample_type,
        reference_range_low=r.reference_range_low,
        reference_range_high=r.reference_range_high,
        is_within_range=r.is_within_range,
        analysis_method=r.analysis_method,
        metadata=r.metadata_json,
        created_at=r.created_at,
    )


def _tdm_result_to(m: TdmConcentrationResult) -> TdmConcentrationResultRow:
    return TdmConcentrationResultRow(
        result_id=m.result_id,
        record_id=m.record_id,
        organization_id=m.organization_id,
        drug_name=m.drug_name,
        concentration=m.concentration,
        concentration_unit=m.concentration_unit,
        sample_type=m.sample_type,
        reference_range_low=m.reference_range_low,
        reference_range_high=m.reference_range_high,
        is_within_range=m.is_within_range,
        analysis_method=m.analysis_method,
        metadata_json=m.metadata,
        created_at=m.created_at,
    )


# ===== Evidence Converters =====


def _ev_from(r: EvidenceRecordRow) -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id=r.evidence_id,
        organization_id=r.organization_id,
        title=r.title,
        source=r.source,
        evidence_type=r.evidence_type,
        status=EvidenceRecordStatus(r.status),
        level_of_evidence=r.level_of_evidence,
        summary=r.summary,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        rule_id=r.rule_id,
        recommendation=r.recommendation_json,
        references=r.references_json,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _ev_to(m: EvidenceRecord) -> EvidenceRecordRow:
    return EvidenceRecordRow(
        evidence_id=m.evidence_id,
        organization_id=m.organization_id,
        title=m.title,
        source=m.source,
        evidence_type=m.evidence_type,
        status=m.status.value,
        level_of_evidence=m.level_of_evidence,
        summary=m.summary,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        rule_id=m.rule_id,
        recommendation_json=m.recommendation,
        references_json=m.references,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _ds_from(r: ResearchDatasetRow) -> ResearchDataset:
    return ResearchDataset(
        dataset_id=r.dataset_id,
        organization_id=r.organization_id,
        name=r.name,
        description=r.description,
        status=ResearchDatasetStatus(r.status),
        criteria=r.criteria_json,
        patient_count=r.patient_count,
        record_count=r.record_count,
        export_format=r.export_format,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _ds_to(m: ResearchDataset) -> ResearchDatasetRow:
    return ResearchDatasetRow(
        dataset_id=m.dataset_id,
        organization_id=m.organization_id,
        name=m.name,
        description=m.description,
        status=m.status.value,
        criteria_json=m.criteria,
        patient_count=m.patient_count,
        record_count=m.record_count,
        export_format=m.export_format,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _exp_from(r: DataExportRequestRow) -> DataExportRequest:
    return DataExportRequest(
        export_id=r.export_id,
        organization_id=r.organization_id,
        dataset_id=r.dataset_id,
        status=DataExportStatus(r.status),
        format=r.format,
        fields=r.fields_json,
        filters=r.filters_json,
        requested_by=r.requested_by,
        created_at=r.created_at,
        completed_at=r.completed_at,
        file_path=r.file_path,
        record_count=r.record_count,
        error_message=r.error_message,
    )


def _exp_to(m: DataExportRequest) -> DataExportRequestRow:
    return DataExportRequestRow(
        export_id=m.export_id,
        organization_id=m.organization_id,
        dataset_id=m.dataset_id,
        status=m.status.value,
        format=m.format,
        fields_json=m.fields,
        filters_json=m.filters,
        requested_by=m.requested_by,
        created_at=m.created_at,
        completed_at=m.completed_at,
        file_path=m.file_path,
        record_count=m.record_count,
        error_message=m.error_message,
    )


# ===== Infection Converters =====


def _inf_from(r: InfectionCaseRow) -> InfectionCase:
    return InfectionCase(
        case_id=r.case_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        infection_type=r.infection_type,
        status=InfectionCaseStatus(r.status),
        diagnosis=r.diagnosis,
        site=r.site,
        onset_time=r.onset_time,
        confirmed_time=r.confirmed_time,
        resolution_time=r.resolution_time,
        severity=r.severity,
        pathogen=r.pathogen,
        antibiotics=r.antibiotics_json,
        notes=r.notes,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _inf_to(m: InfectionCase) -> InfectionCaseRow:
    return InfectionCaseRow(
        case_id=m.case_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        infection_type=m.infection_type,
        status=m.status.value,
        diagnosis=m.diagnosis,
        site=m.site,
        onset_time=m.onset_time,
        confirmed_time=m.confirmed_time,
        resolution_time=m.resolution_time,
        severity=m.severity,
        pathogen=m.pathogen,
        antibiotics_json=m.antibiotics,
        notes=m.notes,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _inf_alert_from(r: InfectionAlertRow) -> InfectionAlert:
    return InfectionAlert(
        alert_id=r.alert_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        case_id=r.case_id,
        severity=r.severity,
        status=InfectionAlertStatus(r.status),
        message=r.message,
        alert_type=r.alert_type,
        acknowledged_by=r.acknowledged_by,
        resolved_by=r.resolved_by,
        resolved_at=r.resolved_at,
        created_at=r.created_at,
        version=r.version,
    )


def _inf_alert_to(m: InfectionAlert) -> InfectionAlertRow:
    return InfectionAlertRow(
        alert_id=m.alert_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        case_id=m.case_id,
        severity=m.severity,
        status=m.status.value,
        message=m.message,
        alert_type=m.alert_type,
        acknowledged_by=m.acknowledged_by,
        resolved_by=m.resolved_by,
        resolved_at=m.resolved_at,
        created_at=m.created_at,
        version=m.version,
    )


def _abx_from(r: AntibioticRecordRow) -> AntibioticRecord:
    return AntibioticRecord(
        antibiotic_id=r.antibiotic_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        drug_name=r.drug_name,
        drug_code=r.drug_code,
        dose=r.dose,
        dose_unit=r.dose_unit,
        route=r.route,
        frequency=r.frequency,
        start_time=r.start_time,
        end_time=r.end_time,
        indication=r.indication,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _abx_to(m: AntibioticRecord) -> AntibioticRecordRow:
    return AntibioticRecordRow(
        antibiotic_id=m.antibiotic_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        drug_name=m.drug_name,
        drug_code=m.drug_code,
        dose=m.dose,
        dose_unit=m.dose_unit,
        route=m.route,
        frequency=m.frequency,
        start_time=m.start_time,
        end_time=m.end_time,
        indication=m.indication,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


# ===== Prognosis Converters =====


def _prog_from(r: PrognosisRecordRow) -> PrognosisRecord:
    return PrognosisRecord(
        prognosis_id=r.prognosis_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        status=PrognosisStatus(r.status),
        outcome=r.outcome,
        predicted_outcome=r.predicted_outcome_json,
        actual_outcome=r.actual_outcome_json,
        confidence=r.confidence,
        factors=r.factors_json,
        notes=r.notes,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _prog_to(m: PrognosisRecord) -> PrognosisRecordRow:
    return PrognosisRecordRow(
        prognosis_id=m.prognosis_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        status=m.status.value,
        outcome=m.outcome,
        predicted_outcome_json=m.predicted_outcome,
        actual_outcome_json=m.actual_outcome,
        confidence=m.confidence,
        factors_json=m.factors,
        notes=m.notes,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _plan_from(r: FollowUpPlanRow) -> FollowUpPlan:
    return FollowUpPlan(
        plan_id=r.plan_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        prognosis_id=r.prognosis_id,
        status=FollowUpPlanStatus(r.status),
        plan_type=r.plan_type,
        description=r.description_json,
        start_date=r.start_date,
        end_date=r.end_date,
        frequency=r.frequency,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _plan_to(m: FollowUpPlan) -> FollowUpPlanRow:
    return FollowUpPlanRow(
        plan_id=m.plan_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        prognosis_id=m.prognosis_id,
        status=m.status.value,
        plan_type=m.plan_type,
        description_json=m.description,
        start_date=m.start_date,
        end_date=m.end_date,
        frequency=m.frequency,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _task_from(r: FollowUpTaskRow) -> FollowUpTask:
    return FollowUpTask(
        task_id=r.task_id,
        organization_id=r.organization_id,
        plan_id=r.plan_id,
        patient_id=r.patient_id,
        status=FollowUpTaskStatus(r.status),
        task_type=r.task_type,
        description=r.description,
        due_date=r.due_date,
        completed_date=r.completed_date,
        assigned_to=r.assigned_to,
        notes=r.notes,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _task_to(m: FollowUpTask) -> FollowUpTaskRow:
    return FollowUpTaskRow(
        task_id=m.task_id,
        organization_id=m.organization_id,
        plan_id=m.plan_id,
        patient_id=m.patient_id,
        status=m.status.value,
        task_type=m.task_type,
        description=m.description,
        due_date=m.due_date,
        completed_date=m.completed_date,
        assigned_to=m.assigned_to,
        notes=m.notes,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


# ===== Repositories =====


class PGTdmRecordRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: TdmRecord) -> None:
        existing = await self._session.get(TdmRecordRow, obj.record_id)
        if existing:
            for k, v in _tdm_rec_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_tdm_rec_to(obj))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, id_val: str) -> TdmRecord | None:
        row = await self._session.get(TdmRecordRow, id_val)
        if row and row.organization_id == organization_id:
            return _tdm_rec_from(row)
        return None

    async def list_by_patient(
        self, organization_id: str, patient_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[TdmRecord], int]:
        base = select(TdmRecordRow).where(
            TdmRecordRow.organization_id == organization_id
        )
        cnt = (
            select(func.count())
            .select_from(TdmRecordRow)
            .where(TdmRecordRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(TdmRecordRow.created_at.desc()).offset(offset).limit(limit))
        return [_tdm_rec_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(TdmRecordRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGTdmScheduleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, schedule: TdmSchedule) -> None:
        existing = await self._session.get(TdmScheduleRow, schedule.schedule_id)
        if existing:
            for k, v in _tdm_sched_to(schedule).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_tdm_sched_to(schedule))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, schedule_id: str) -> TdmSchedule | None:
        row = await self._session.get(TdmScheduleRow, schedule_id)
        return _tdm_sched_from(row) if row and row.organization_id == organization_id else None

    async def list_by_patient(
        self, organization_id: str, patient_id: str, active_only: bool = False, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[TdmSchedule], int]:
        base = select(TdmScheduleRow).where(
            TdmScheduleRow.organization_id == organization_id, TdmScheduleRow.patient_id == patient_id
        )
        cnt = (
            select(func.count())
            .select_from(TdmScheduleRow)
            .where(TdmScheduleRow.organization_id == organization_id, TdmScheduleRow.patient_id == patient_id)
        )
        if active_only:
            base = base.where(TdmScheduleRow.is_active == True)  # noqa: E712
            cnt = cnt.where(TdmScheduleRow.is_active == True)  # noqa: E712
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(TdmScheduleRow.created_at.desc()).offset(offset).limit(limit))
        return [_tdm_sched_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, schedule_id: str) -> bool:
        row = await self._session.get(TdmScheduleRow, schedule_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGTdmAlertRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, alert: TdmAlert) -> None:
        existing = await self._session.get(TdmAlertRow, alert.alert_id)
        if existing:
            for k, v in _tdm_alert_to(alert).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_tdm_alert_to(alert))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, alert_id: str) -> TdmAlert | None:
        row = await self._session.get(TdmAlertRow, alert_id)
        return _tdm_alert_from(row) if row and row.organization_id == organization_id else None

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        status: TdmAlertStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[TdmAlert], int]:
        base = select(TdmAlertRow).where(
            TdmAlertRow.organization_id == organization_id, TdmAlertRow.patient_id == patient_id
        )
        cnt = (
            select(func.count())
            .select_from(TdmAlertRow)
            .where(TdmAlertRow.organization_id == organization_id, TdmAlertRow.patient_id == patient_id)
        )
        if status:
            base = base.where(TdmAlertRow.status == status.value)
            cnt = cnt.where(TdmAlertRow.status == status.value)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(TdmAlertRow.created_at.desc()).offset(offset).limit(limit))
        return [_tdm_alert_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, alert_id: str) -> bool:
        row = await self._session.get(TdmAlertRow, alert_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGTdmConcentrationResultRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, result: TdmConcentrationResult) -> None:
        existing = await self._session.get(TdmConcentrationResultRow, result.result_id)
        if existing:
            for k, v in _tdm_result_to(result).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_tdm_result_to(result))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, result_id: str) -> TdmConcentrationResult | None:
        row = await self._session.get(TdmConcentrationResultRow, result_id)
        return _tdm_result_from(row) if row and row.organization_id == organization_id else None

    async def list_by_record(self, organization_id: str, record_id: str) -> Sequence[TdmConcentrationResult]:
        stmt = (
            select(TdmConcentrationResultRow)
            .where(
                TdmConcentrationResultRow.organization_id == organization_id,
                TdmConcentrationResultRow.record_id == record_id,
            )
            .order_by(TdmConcentrationResultRow.created_at.desc())
        )
        res = await self._session.execute(stmt)
        return [_tdm_result_from(r) for r in res.scalars().all()]


class PGEvidenceRecordRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: EvidenceRecord) -> None:
        existing = await self._session.get(EvidenceRecordRow, record.evidence_id)
        if existing:
            for k, v in _ev_to(record).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_ev_to(record))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, evidence_id: str) -> EvidenceRecord | None:
        row = await self._session.get(EvidenceRecordRow, evidence_id)
        return _ev_from(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, status: EvidenceRecordStatus | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[EvidenceRecord], int]:
        base = select(EvidenceRecordRow).where(EvidenceRecordRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(EvidenceRecordRow)
            .where(EvidenceRecordRow.organization_id == organization_id)
        )
        if status:
            base = base.where(EvidenceRecordRow.status == status.value)
            cnt = cnt.where(EvidenceRecordRow.status == status.value)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(EvidenceRecordRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_ev_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, evidence_id: str) -> bool:
        row = await self._session.get(EvidenceRecordRow, evidence_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGResearchDatasetRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, dataset: ResearchDataset) -> None:
        existing = await self._session.get(ResearchDatasetRow, dataset.dataset_id)
        if existing:
            for k, v in _ds_to(dataset).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_ds_to(dataset))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, dataset_id: str) -> ResearchDataset | None:
        row = await self._session.get(ResearchDatasetRow, dataset_id)
        return _ds_from(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, status: ResearchDatasetStatus | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[ResearchDataset], int]:
        base = select(ResearchDatasetRow).where(ResearchDatasetRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(ResearchDatasetRow)
            .where(ResearchDatasetRow.organization_id == organization_id)
        )
        if status:
            base = base.where(ResearchDatasetRow.status == status.value)
            cnt = cnt.where(ResearchDatasetRow.status == status.value)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(ResearchDatasetRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_ds_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, dataset_id: str) -> bool:
        row = await self._session.get(ResearchDatasetRow, dataset_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGDataExportRequestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, request: DataExportRequest) -> None:
        existing = await self._session.get(DataExportRequestRow, request.export_id)
        if existing:
            for k, v in _exp_to(request).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_exp_to(request))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, export_id: str) -> DataExportRequest | None:
        row = await self._session.get(DataExportRequestRow, export_id)
        return _exp_from(row) if row and row.organization_id == organization_id else None

    async def list_by_organization(
        self, organization_id: str, status: DataExportStatus | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[DataExportRequest], int]:
        base = select(DataExportRequestRow).where(DataExportRequestRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(DataExportRequestRow)
            .where(DataExportRequestRow.organization_id == organization_id)
        )
        if status:
            base = base.where(DataExportRequestRow.status == status.value)
            cnt = cnt.where(DataExportRequestRow.status == status.value)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(DataExportRequestRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_exp_from(r) for r in res.scalars().all()], total


class PGInfectionCaseRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: InfectionCase) -> None:
        existing = await self._session.get(InfectionCaseRow, obj.case_id)
        if existing:
            for k, v in _inf_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_inf_to(obj))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, id_val: str) -> InfectionCase | None:
        row = await self._session.get(InfectionCaseRow, id_val)
        if row and row.organization_id == organization_id:
            return _inf_from(row)
        return None

    async def list_by_patient(
        self, organization_id: str, patient_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[InfectionCase], int]:
        base = select(InfectionCaseRow).where(
            InfectionCaseRow.organization_id == organization_id, InfectionCaseRow.patient_id == patient_id
        )
        cnt = (
            select(func.count())
            .select_from(InfectionCaseRow)
            .where(InfectionCaseRow.organization_id == organization_id, InfectionCaseRow.patient_id == patient_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(InfectionCaseRow.created_at.desc()).offset(offset).limit(limit))
        return [_inf_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(InfectionCaseRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGInfectionAlertRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, alert: InfectionAlert) -> None:
        existing = await self._session.get(InfectionAlertRow, alert.alert_id)
        if existing:
            for k, v in _inf_alert_to(alert).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_inf_alert_to(alert))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, alert_id: str) -> InfectionAlert | None:
        row = await self._session.get(InfectionAlertRow, alert_id)
        return _inf_alert_from(row) if row and row.organization_id == organization_id else None

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        status: InfectionAlertStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[InfectionAlert], int]:
        base = select(InfectionAlertRow).where(
            InfectionAlertRow.organization_id == organization_id, InfectionAlertRow.patient_id == patient_id
        )
        cnt = (
            select(func.count())
            .select_from(InfectionAlertRow)
            .where(InfectionAlertRow.organization_id == organization_id, InfectionAlertRow.patient_id == patient_id)
        )
        if status:
            base = base.where(InfectionAlertRow.status == status.value)
            cnt = cnt.where(InfectionAlertRow.status == status.value)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(InfectionAlertRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_inf_alert_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, alert_id: str) -> bool:
        row = await self._session.get(InfectionAlertRow, alert_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGAntibioticRecordRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: AntibioticRecord) -> None:
        existing = await self._session.get(AntibioticRecordRow, obj.antibiotic_id)
        if existing:
            for k, v in _abx_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_abx_to(obj))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, id_val: str) -> AntibioticRecord | None:
        row = await self._session.get(AntibioticRecordRow, id_val)
        if row and row.organization_id == organization_id:
            return _abx_from(row)
        return None

    async def list_by_patient(
        self, organization_id: str, patient_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[AntibioticRecord], int]:
        base = select(AntibioticRecordRow).where(
            AntibioticRecordRow.organization_id == organization_id, AntibioticRecordRow.patient_id == patient_id
        )
        cnt = (
            select(func.count())
            .select_from(AntibioticRecordRow)
            .where(AntibioticRecordRow.organization_id == organization_id, AntibioticRecordRow.patient_id == patient_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(AntibioticRecordRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_abx_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(AntibioticRecordRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGPrognosisRecordRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: PrognosisRecord) -> None:
        existing = await self._session.get(PrognosisRecordRow, obj.prognosis_id)
        if existing:
            for k, v in _prog_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_prog_to(obj))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, id_val: str) -> PrognosisRecord | None:
        row = await self._session.get(PrognosisRecordRow, id_val)
        if row and row.organization_id == organization_id:
            return _prog_from(row)
        return None

    async def list_by_patient(
        self, organization_id: str, patient_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[PrognosisRecord], int]:
        base = select(PrognosisRecordRow).where(
            PrognosisRecordRow.organization_id == organization_id, PrognosisRecordRow.patient_id == patient_id
        )
        cnt = (
            select(func.count())
            .select_from(PrognosisRecordRow)
            .where(PrognosisRecordRow.organization_id == organization_id, PrognosisRecordRow.patient_id == patient_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(PrognosisRecordRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_prog_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(PrognosisRecordRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGFollowUpPlanRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: FollowUpPlan) -> None:
        existing = await self._session.get(FollowUpPlanRow, obj.plan_id)
        if existing:
            for k, v in _plan_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_plan_to(obj))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, id_val: str) -> FollowUpPlan | None:
        row = await self._session.get(FollowUpPlanRow, id_val)
        if row and row.organization_id == organization_id:
            return _plan_from(row)
        return None

    async def list_by_patient(
        self, organization_id: str, patient_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[FollowUpPlan], int]:
        base = select(FollowUpPlanRow).where(
            FollowUpPlanRow.organization_id == organization_id, FollowUpPlanRow.patient_id == patient_id
        )
        cnt = (
            select(func.count())
            .select_from(FollowUpPlanRow)
            .where(FollowUpPlanRow.organization_id == organization_id, FollowUpPlanRow.patient_id == patient_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(FollowUpPlanRow.created_at.desc()).offset(offset).limit(limit))
        return [_plan_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(FollowUpPlanRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGFollowUpTaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, task: FollowUpTask) -> None:
        existing = await self._session.get(FollowUpTaskRow, task.task_id)
        if existing:
            for k, v in _task_to(task).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_task_to(task))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, task_id: str) -> FollowUpTask | None:
        row = await self._session.get(FollowUpTaskRow, task_id)
        return _task_from(row) if row and row.organization_id == organization_id else None

    async def list_by_plan(
        self,
        organization_id: str,
        plan_id: str,
        status: FollowUpTaskStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[FollowUpTask], int]:
        base = select(FollowUpTaskRow).where(
            FollowUpTaskRow.organization_id == organization_id, FollowUpTaskRow.plan_id == plan_id
        )
        cnt = (
            select(func.count())
            .select_from(FollowUpTaskRow)
            .where(FollowUpTaskRow.organization_id == organization_id, FollowUpTaskRow.plan_id == plan_id)
        )
        if status:
            base = base.where(FollowUpTaskRow.status == status.value)
            cnt = cnt.where(FollowUpTaskRow.status == status.value)
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(FollowUpTaskRow.created_at.desc()).offset(offset).limit(limit))
        return [_task_from(r) for r in res.scalars().all()], total

    async def list_by_patient(
        self, organization_id: str, patient_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[FollowUpTask], int]:
        base = select(FollowUpTaskRow).where(
            FollowUpTaskRow.organization_id == organization_id, FollowUpTaskRow.patient_id == patient_id
        )
        cnt = (
            select(func.count())
            .select_from(FollowUpTaskRow)
            .where(FollowUpTaskRow.organization_id == organization_id, FollowUpTaskRow.patient_id == patient_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(FollowUpTaskRow.created_at.desc()).offset(offset).limit(limit))
        return [_task_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, task_id: str) -> bool:
        row = await self._session.get(FollowUpTaskRow, task_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


