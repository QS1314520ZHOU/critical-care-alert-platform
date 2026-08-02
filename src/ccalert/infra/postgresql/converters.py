"""Converters between domain models and ORM rows."""

from __future__ import annotations

from typing import Any

from ...domain.clinical_data import ClinicalDataItem
from ...domain.clinical_task import ClinicalTask
from ...domain.delivery import DeliveryRecord
from ...domain.enums import (
    AlertDomain,
    AlertSeverity,
    DataQuality,
    DeliveryStatus,
    NotificationStatus,
    NotificationType,
    Priority,
    RiskEventStatus,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from ...domain.event_generation.decisions import EventGenerationAction, EventGenerationReason
from ...domain.event_generation.receipt import EventGenerationReceipt
from ...domain.event_history import (
    EventAcknowledgement,
    EventAction,
    EventEscalation,
    EventReopened,
    EventReview,
)
from ...domain.notification import InAppNotification
from ...domain.patient_record import EncounterRecord, PatientRecord
from ...domain.risk_event import RiskEvent
from . import models

# ---------------------------------------------------------------------------
# RiskEvent
# ---------------------------------------------------------------------------


def risk_event_to_row(event: RiskEvent) -> models.RiskEventRow:
    return models.RiskEventRow(
        event_id=event.event_id,
        schema_version=event.schema_version,
        organization_id=event.organization_id,
        facility_id=event.facility_id,
        patient_id=event.patient_id,
        encounter_id=event.encounter_id,
        dept_code=event.dept_code,
        bed_code=event.bed_code,
        deduplication_key=event.deduplication_key,
        episode_key=event.episode_key,
        source_finding_id=event.source_finding_id,
        event_type=event.event_type,
        event_domain=event.event_domain.value,
        severity=event.severity.value,
        priority=event.priority.value,
        status=event.status.value,
        risk_score=event.risk_score,
        risk_window_hours=event.risk_window_hours,
        confidence=event.confidence,
        first_detected_at=event.first_detected_at,
        last_evaluated_at=event.last_evaluated_at,
        next_review_at=event.next_review_at,
        rule_id=event.rule_id,
        rule_version=event.rule_version,
        model_id=event.model_id,
        model_version=event.model_version,
        assigned_roles=event.assigned_roles,
        version=event.version,
        evidence=[_evidence_to_dict(e) for e in event.evidence],
        missing_data=[_missing_to_dict(m) for m in event.missing_data],
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


def row_to_risk_event(row: models.RiskEventRow) -> RiskEvent:
    evidence = [_dict_to_evidence_item(e) for e in (row.evidence or [])]
    missing = [_dict_to_missing_data_item(m) for m in (row.missing_data or [])]
    return RiskEvent(
        event_id=row.event_id,
        schema_version=row.schema_version,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        dept_code=row.dept_code,
        bed_code=row.bed_code,
        deduplication_key=row.deduplication_key,
        episode_key=row.episode_key,
        source_finding_id=row.source_finding_id,
        event_type=row.event_type,
        event_domain=AlertDomain(row.event_domain),
        severity=AlertSeverity(row.severity),
        priority=Priority(row.priority),
        status=RiskEventStatus(row.status),
        risk_score=row.risk_score,
        risk_window_hours=row.risk_window_hours,
        confidence=row.confidence,
        first_detected_at=row.first_detected_at,
        last_evaluated_at=row.last_evaluated_at,
        next_review_at=row.next_review_at,
        rule_id=row.rule_id,
        rule_version=row.rule_version,
        model_id=row.model_id,
        model_version=row.model_version,
        assigned_roles=row.assigned_roles or [],
        version=row.version,
        evidence=evidence,
        missing_data=missing,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _evidence_to_dict(e: Any) -> dict[str, Any]:
    return {
        "code": e.code,
        "display_name": e.display_name,
        "value_number": e.value_number,
        "value_text": e.value_text,
        "unit": e.unit,
        "observed_at": e.observed_at.isoformat(),
        "source_system": e.source_system,
        "source_record_id": e.source_record_id,
        "data_quality": e.data_quality.value,
        "threshold_operator": e.threshold_operator,
        "threshold_value": e.threshold_value,
        "rationale": e.rationale,
    }


def _dict_to_evidence_item(d: dict[str, object]) -> Any:
    from datetime import datetime

    from ...domain.enums import DataQuality
    from ...domain.risk_finding import EvidenceItem

    val_num = d.get("value_number")
    val_txt = d.get("value_text")
    thresh_op = d.get("threshold_operator")
    thresh_val = d.get("threshold_value")
    return EvidenceItem(
        code=str(d.get("code", "")),
        display_name=str(d.get("display_name", "")),
        value_number=float(str(val_num)) if val_num is not None else None,
        value_text=str(val_txt) if val_txt is not None else None,
        unit=str(d.get("unit", "")),
        observed_at=datetime.fromisoformat(str(d.get("observed_at", ""))),
        source_system=str(d.get("source_system", "")),
        source_record_id=str(d.get("source_record_id", "")),
        data_quality=DataQuality(str(d.get("data_quality", "valid"))),
        threshold_operator=str(thresh_op) if thresh_op is not None else None,
        threshold_value=float(str(thresh_val)) if thresh_val is not None else None,
        rationale=str(d.get("rationale", "")),
    )


def _missing_to_dict(m: Any) -> dict[str, Any]:
    return {
        "code": m.code,
        "display_name": m.display_name,
        "category": m.category.value,
        "reason": m.reason,
        "expected_within_hours": m.expected_within_hours,
        "impact": m.impact,
    }


def _dict_to_missing_data_item(d: dict[str, object]) -> Any:
    from ...domain.enums import ObservationCategory
    from ...domain.risk_finding import MissingDataItem

    exp_hours = d.get("expected_within_hours")
    return MissingDataItem(
        code=str(d.get("code", "")),
        display_name=str(d.get("display_name", "")),
        category=ObservationCategory(str(d.get("category", ""))),
        reason=str(d.get("reason", "missing")),
        expected_within_hours=float(str(exp_hours)) if exp_hours is not None else None,
        impact=str(d.get("impact", "")),
    )


# ---------------------------------------------------------------------------
# Event History
# ---------------------------------------------------------------------------


def ack_to_row(r: EventAcknowledgement) -> models.EventAcknowledgementRow:
    return models.EventAcknowledgementRow(
        ack_id=r.ack_id,
        event_id=r.event_id,
        acknowledged_by=r.acknowledged_by,
        acknowledged_at=r.acknowledged_at,
        note=r.note,
    )


def row_to_ack(row: models.EventAcknowledgementRow) -> EventAcknowledgement:
    return EventAcknowledgement(
        ack_id=row.ack_id,
        event_id=row.event_id,
        acknowledged_by=row.acknowledged_by,
        acknowledged_at=row.acknowledged_at,
        note=row.note,
    )


def action_to_row(r: EventAction) -> models.EventActionRow:
    return models.EventActionRow(
        action_id=r.action_id,
        event_id=r.event_id,
        action_type=r.action_type,
        description=r.description,
        performed_by=r.performed_by,
        performed_at=r.performed_at,
        outcome=r.outcome,
    )


def row_to_action(row: models.EventActionRow) -> EventAction:
    return EventAction(
        action_id=row.action_id,
        event_id=row.event_id,
        action_type=row.action_type,
        description=row.description,
        performed_by=row.performed_by,
        performed_at=row.performed_at,
        outcome=row.outcome,
    )


def review_to_row(r: EventReview) -> models.EventReviewRow:
    return models.EventReviewRow(
        review_id=r.review_id,
        event_id=r.event_id,
        reviewed_by=r.reviewed_by,
        reviewed_at=r.reviewed_at,
        outcome=r.outcome,
        note=r.note,
    )


def row_to_review(row: models.EventReviewRow) -> EventReview:
    return EventReview(
        review_id=row.review_id,
        event_id=row.event_id,
        reviewed_by=row.reviewed_by,
        reviewed_at=row.reviewed_at,
        outcome=row.outcome,
        note=row.note,
    )


def escalation_to_row(r: EventEscalation) -> models.EventEscalationRow:
    return models.EventEscalationRow(
        escalation_id=r.escalation_id,
        event_id=r.event_id,
        previous_priority=r.previous_priority.value,
        new_priority=r.new_priority.value,
        escalation_level=r.escalation_level,
        reason=r.reason,
        escalated_by=r.escalated_by,
        triggered_at=r.triggered_at,
        policy_id=r.policy_id,
        target_roles=r.target_roles,
    )


def row_to_escalation(row: models.EventEscalationRow) -> EventEscalation:
    return EventEscalation(
        escalation_id=row.escalation_id,
        event_id=row.event_id,
        previous_priority=Priority(row.previous_priority),
        new_priority=Priority(row.new_priority),
        escalation_level=row.escalation_level,
        reason=row.reason,
        escalated_by=row.escalated_by,
        triggered_at=row.triggered_at,
        policy_id=row.policy_id,
        target_roles=row.target_roles or [],
    )


def reopen_to_row(r: EventReopened) -> models.EventReopenedRow:
    return models.EventReopenedRow(
        reopen_id=r.reopen_id,
        event_id=r.event_id,
        reason=r.reason,
        reopened_by=r.reopened_by,
        reopened_at=r.reopened_at,
        from_status=r.from_status.value,
    )


def row_to_reopen(row: models.EventReopenedRow) -> EventReopened:
    return EventReopened(
        reopen_id=row.reopen_id,
        event_id=row.event_id,
        reason=row.reason,
        reopened_by=row.reopened_by,
        reopened_at=row.reopened_at,
        from_status=RiskEventStatus(row.from_status),
    )


def delivery_to_row(r: DeliveryRecord) -> models.DeliveryRecordRow:
    return models.DeliveryRecordRow(
        delivery_id=r.delivery_id,
        event_id=r.event_id,
        channel=r.channel,
        recipient_id=r.recipient_id,
        recipient_role=r.recipient_role,
        status=r.status.value,
        sent_at=r.sent_at,
        delivered_at=r.delivered_at,
        read_at=r.read_at,
        failed_reason=r.failed_reason,
        created_at=r.created_at,
    )


def row_to_delivery(row: models.DeliveryRecordRow) -> DeliveryRecord:
    return DeliveryRecord(
        delivery_id=row.delivery_id,
        event_id=row.event_id,
        channel=row.channel,
        recipient_id=row.recipient_id,
        recipient_role=row.recipient_role,
        status=DeliveryStatus(row.status),
        sent_at=row.sent_at,
        delivered_at=row.delivered_at,
        read_at=row.read_at,
        failed_reason=row.failed_reason,
        created_at=row.created_at,
    )


# ---------------------------------------------------------------------------
# EventGenerationReceipt
# ---------------------------------------------------------------------------


def receipt_to_row(r: EventGenerationReceipt) -> models.EventGenerationReceiptRow:
    return models.EventGenerationReceiptRow(
        receipt_id=r.receipt_id,
        organization_id=r.organization_id,
        facility_id=r.facility_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        finding_id=r.finding_id,
        event_id=r.event_id,
        deduplication_key=r.deduplication_key,
        episode_key=r.episode_key,
        original_action=r.original_action.value,
        original_reason=r.original_reason.value,
        event_version=r.event_version,
        processed_at=r.processed_at,
        correlation_id=r.correlation_id,
    )


def row_to_receipt(row: models.EventGenerationReceiptRow) -> EventGenerationReceipt:
    return EventGenerationReceipt(
        receipt_id=row.receipt_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        finding_id=row.finding_id,
        event_id=row.event_id,
        deduplication_key=row.deduplication_key,
        episode_key=row.episode_key,
        original_action=EventGenerationAction(row.original_action),
        original_reason=EventGenerationReason(row.original_reason),
        event_version=row.event_version,
        processed_at=row.processed_at,
        correlation_id=row.correlation_id,
    )


# ---------------------------------------------------------------------------
# ClinicalTask
# ---------------------------------------------------------------------------


def task_to_row(t: ClinicalTask) -> models.ClinicalTaskRow:
    return models.ClinicalTaskRow(
        task_id=t.task_id,
        task_key=t.task_key,
        organization_id=t.organization_id,
        facility_id=t.facility_id,
        patient_id=t.patient_id,
        encounter_id=t.encounter_id,
        event_id=t.event_id,
        episode_key=t.episode_key,
        task_type=t.task_type.value,
        status=t.status.value,
        priority=t.priority.value,
        title=t.title,
        description_code=t.description_code,
        assigned_role=t.assigned_role,
        assigned_actor_id=t.assigned_actor_id,
        created_at=t.created_at,
        due_at=t.due_at,
        started_at=t.started_at,
        completed_at=t.completed_at,
        cancelled_at=t.cancelled_at,
        escalated_at=t.escalated_at,
        source_event_version=t.source_event_version,
        required_event_status=t.required_event_status,
        target_event_status=t.target_event_status,
        correlation_id=t.correlation_id,
        version=t.version,
    )


def row_to_task(row: models.ClinicalTaskRow) -> ClinicalTask:
    return ClinicalTask(
        task_id=row.task_id,
        task_key=row.task_key,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        event_id=row.event_id,
        episode_key=row.episode_key,
        task_type=TaskType(row.task_type),
        status=TaskStatus(row.status),
        priority=TaskPriority(row.priority),
        title=row.title,
        description_code=row.description_code,
        assigned_role=row.assigned_role,
        assigned_actor_id=row.assigned_actor_id,
        created_at=row.created_at,
        due_at=row.due_at,
        started_at=row.started_at,
        completed_at=row.completed_at,
        cancelled_at=row.cancelled_at,
        escalated_at=row.escalated_at,
        source_event_version=row.source_event_version,
        required_event_status=row.required_event_status,
        target_event_status=row.target_event_status,
        correlation_id=row.correlation_id,
        version=row.version,
    )


# ---------------------------------------------------------------------------
# InAppNotification
# ---------------------------------------------------------------------------


def notification_to_row(n: InAppNotification) -> models.InAppNotificationRow:
    return models.InAppNotificationRow(
        notification_id=n.notification_id,
        deduplication_key=n.deduplication_key,
        organization_id=n.organization_id,
        facility_id=n.facility_id,
        recipient_actor_id=n.recipient_actor_id,
        recipient_role=n.recipient_role,
        event_id=n.event_id,
        task_id=n.task_id,
        notification_type=n.notification_type.value,
        severity=n.severity,
        title_code=n.title_code,
        message_code=n.message_code,
        message_params=n.message_params,
        status=n.status.value,
        created_at=n.created_at,
        read_at=n.read_at,
        acknowledged_at=n.acknowledged_at,
        correlation_id=n.correlation_id,
    )


def row_to_notification(row: models.InAppNotificationRow) -> InAppNotification:
    return InAppNotification(
        notification_id=row.notification_id,
        deduplication_key=row.deduplication_key,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        recipient_actor_id=row.recipient_actor_id,
        recipient_role=row.recipient_role,
        event_id=row.event_id,
        task_id=row.task_id,
        notification_type=NotificationType(row.notification_type),
        severity=row.severity,
        title_code=row.title_code,
        message_code=row.message_code,
        message_params=row.message_params or {},
        status=NotificationStatus(row.status),
        created_at=row.created_at,
        read_at=row.read_at,
        acknowledged_at=row.acknowledged_at,
        correlation_id=row.correlation_id,
    )


# ---------------------------------------------------------------------------
# PatientRecord
# ---------------------------------------------------------------------------


def patient_to_row(p: PatientRecord) -> models.PatientRecordRow:
    return models.PatientRecordRow(
        patient_id=p.patient_id,
        organization_id=p.organization_id,
        facility_id=p.facility_id,
        status=p.status,
        created_at=p.created_at,
        archived_at=p.archived_at,
        metadata_=p.metadata,
    )


def row_to_patient(row: models.PatientRecordRow) -> PatientRecord:
    return PatientRecord(
        patient_id=row.patient_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        status=row.status,
        created_at=row.created_at,
        archived_at=row.archived_at,
        metadata=row.metadata_ or {},
    )


# ---------------------------------------------------------------------------
# EncounterRecord
# ---------------------------------------------------------------------------


def encounter_to_row(e: EncounterRecord) -> models.EncounterRecordRow:
    return models.EncounterRecordRow(
        encounter_id=e.encounter_id,
        organization_id=e.organization_id,
        facility_id=e.facility_id,
        patient_id=e.patient_id,
        status=e.status,
        admitted_at=e.admitted_at,
        discharged_at=e.discharged_at,
        care_unit_code=e.care_unit_code,
        created_at=e.created_at,
        version=e.version,
    )


def row_to_encounter(row: models.EncounterRecordRow) -> EncounterRecord:
    return EncounterRecord(
        encounter_id=row.encounter_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        status=row.status,
        admitted_at=row.admitted_at,
        discharged_at=row.discharged_at,
        care_unit_code=row.care_unit_code,
        created_at=row.created_at,
        version=row.version,
    )


# ---------------------------------------------------------------------------
# ClinicalDataItem
# ---------------------------------------------------------------------------


def clinical_data_to_row(c: ClinicalDataItem) -> models.ClinicalDataItemRow:
    value_num: float | None = None
    value_txt: str | None = None
    if isinstance(c.value, (int, float)):
        value_num = float(c.value)
    else:
        value_txt = str(c.value)
    return models.ClinicalDataItemRow(
        item_id=c.item_id,
        organization_id=c.organization_id,
        facility_id=c.facility_id,
        patient_id=c.patient_id,
        encounter_id=c.encounter_id,
        item_type=c.item_type,
        code=c.code,
        value_number=value_num,
        value_text=value_txt,
        unit=c.unit,
        clinical_time=c.clinical_time,
        available_at=c.available_at,
        revision=c.revision,
        supersedes_item_id=c.supersedes_item_id,
        logical_signature=c.logical_signature,
        source_code=c.source_code,
        data_quality=c.data_quality.value,
    )


def row_to_clinical_data(row: models.ClinicalDataItemRow) -> ClinicalDataItem:
    value: float | str = row.value_number if row.value_number is not None else (row.value_text or "")
    return ClinicalDataItem(
        item_id=row.item_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        item_type=row.item_type,
        code=row.code,
        value=value,
        unit=row.unit,
        clinical_time=row.clinical_time,
        available_at=row.available_at,
        revision=row.revision,
        supersedes_item_id=row.supersedes_item_id,
        logical_signature=row.logical_signature,
        source_code=row.source_code,
        data_quality=DataQuality(row.data_quality),
    )
