"""Converters between domain models and ORM rows."""

from __future__ import annotations

from typing import Any

from ...domain.audit import AuditEvent
from ...domain.clinical_data import ClinicalDataItem
from ...domain.clinical_task import ClinicalTask
from ...domain.data_quality_incident import (
    DataQualityIncident,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
)
from ...domain.data_scope import DataScope
from ...domain.data_source import (
    DataSource,
    DataSourceStatus,
    DataSourceType,
    Endpoint,
    EndpointStatus,
    EndpointType,
    HealthStatus,
    SourceHealthSnapshot,
)
from ...domain.dead_letter import (
    DeadLetterRecord,
    DeadLetterStatus,
    ReplayJob,
    ReplayStatus,
)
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
from ...domain.mapping_rule import (
    FormulaType,
    MappingRule,
    MappingType,
    UnitConversionRule,
)
from ...domain.notification import InAppNotification
from ...domain.patient_record import EncounterRecord, PatientRecord
from ...domain.rbac import Permission, Role, UserRole
from ...domain.risk_event import RiskEvent
from ...domain.rrt import RrtCall, RrtCallStatus, RrtTeamMember, RrtTimelineEntry, RrtTriggerType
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


# ---------------------------------------------------------------------------
# AuditEvent
# ---------------------------------------------------------------------------


def audit_to_row(event: AuditEvent) -> models.AuditEventRow:
    return models.AuditEventRow(
        audit_id=event.audit_id,
        timestamp=event.timestamp,
        actor_id=event.actor_id,
        organization_id=event.organization_id,
        action=event.action.value,
        resource=event.resource.value,
        resource_id=event.resource_id,
        before_state=event.before_state,
        after_state=event.after_state,
        changes=event.changes,
        correlation_id=event.correlation_id,
        ip_address=event.ip_address,
        user_agent=event.user_agent,
        detail=event.detail,
    )


def row_to_audit(row: models.AuditEventRow) -> AuditEvent:
    from ...domain.audit import AuditAction, AuditEvent, AuditResource

    return AuditEvent(
        audit_id=row.audit_id,
        timestamp=row.timestamp,
        actor_id=row.actor_id,
        organization_id=row.organization_id,
        action=AuditAction(row.action),
        resource=AuditResource(row.resource),
        resource_id=row.resource_id,
        before_state=row.before_state,
        after_state=row.after_state,
        changes=row.changes or {},
        correlation_id=row.correlation_id,
        ip_address=row.ip_address,
        user_agent=row.user_agent,
        detail=row.detail,
    )


# ---------------------------------------------------------------------------
# RBAC: Role, UserRole, Permission, DataScope
# ---------------------------------------------------------------------------


def role_to_row(role: Role) -> models.RoleRow:
    return models.RoleRow(
        role_id=role.role_id,
        organization_id=role.organization_id,
        name=role.name,
        display_name=role.display_name,
        description=role.description,
        permission_ids=list(role.permission_ids),
        is_system=role.is_system,
        created_at=role.created_at,
        updated_at=role.updated_at,
    )


def row_to_role(row: models.RoleRow) -> Role:
    return Role(
        role_id=row.role_id,
        organization_id=row.organization_id,
        name=row.name,
        display_name=row.display_name,
        description=row.description or "",
        permission_ids=tuple(row.permission_ids or []),
        is_system=row.is_system or False,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def user_role_to_row(assignment: UserRole) -> models.UserRoleRow:
    return models.UserRoleRow(
        assignment_id=assignment.assignment_id,
        user_id=assignment.user_id,
        organization_id=assignment.organization_id,
        role_id=assignment.role_id,
        assigned_at=assignment.assigned_at,
        assigned_by=assignment.assigned_by,
    )


def row_to_user_role(row: models.UserRoleRow) -> UserRole:
    return UserRole(
        assignment_id=row.assignment_id,
        user_id=row.user_id,
        organization_id=row.organization_id,
        role_id=row.role_id,
        assigned_at=row.assigned_at,
        assigned_by=row.assigned_by or "",
    )


def permission_to_row(perm: Permission) -> models.PermissionRow:
    return models.PermissionRow(
        permission_id=perm.permission_id,
        resource=perm.resource.value,
        action=perm.action.value,
        description=perm.description,
    )


def row_to_permission(row: models.PermissionRow) -> Permission:
    from ...domain.rbac import PermissionAction, PermissionResource

    return Permission(
        permission_id=row.permission_id,
        resource=PermissionResource(row.resource),
        action=PermissionAction(row.action),
        description=row.description or "",
    )


def data_scope_to_row(scope: DataScope) -> models.DataScopeRow:
    return models.DataScopeRow(
        scope_id=scope.scope_id,
        user_id=scope.user_id,
        organization_id=scope.organization_id,
        level=scope.level.value,
        facility_ids=list(scope.facility_ids),
        department_ids=list(scope.department_ids),
        ward_ids=list(scope.ward_ids),
    )


def row_to_data_scope(row: models.DataScopeRow) -> DataScope:
    from ...domain.data_scope import DataScopeLevel

    return DataScope(
        scope_id=row.scope_id,
        user_id=row.user_id,
        organization_id=row.organization_id,
        level=DataScopeLevel(row.level),
        facility_ids=tuple(row.facility_ids or []),
        department_ids=tuple(row.department_ids or []),
        ward_ids=tuple(row.ward_ids or []),
    )


# ---------------------------------------------------------------------------
# RRT/MET
# ---------------------------------------------------------------------------


def rrt_call_to_row(call: RrtCall) -> models.RrtCallRow:
    return models.RrtCallRow(
        call_id=call.call_id,
        organization_id=call.organization_id,
        facility_id=call.facility_id,
        patient_id=call.patient_id,
        encounter_id=call.encounter_id,
        event_id=call.event_id,
        patient_name=call.patient_name,
        patient_age=call.patient_age,
        patient_gender=call.patient_gender,
        bed_code=call.bed_code,
        dept_code=call.dept_code,
        dept_name=call.dept_name,
        trigger_type=call.trigger_type.value,
        trigger_reason=call.trigger_reason,
        severity=call.severity,
        event_type=call.event_type,
        status=call.status.value,
        version=call.version,
        team_leader_id=call.team_leader_id,
        team_members=[m.model_dump(mode="python") for m in call.team_members],
        called_at=call.called_at,
        accepted_at=call.accepted_at,
        en_route_at=call.en_route_at,
        on_scene_at=call.on_scene_at,
        intervention_at=call.intervention_at,
        completed_at=call.completed_at,
        created_at=call.created_at,
        updated_at=call.updated_at,
        elapsed_seconds=call.elapsed_seconds,
        estimated_arrival_seconds=call.estimated_arrival_seconds,
    )


def row_to_rrt_call(row: models.RrtCallRow) -> RrtCall:
    team = [RrtTeamMember(**m) for m in (row.team_members or [])]  # type: ignore[arg-type]
    return RrtCall(
        call_id=row.call_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        event_id=row.event_id,
        patient_name=row.patient_name,
        patient_age=row.patient_age,
        patient_gender=row.patient_gender,
        bed_code=row.bed_code,
        dept_code=row.dept_code,
        dept_name=row.dept_name,
        trigger_type=RrtTriggerType(row.trigger_type),
        trigger_reason=row.trigger_reason,
        severity=row.severity,
        event_type=row.event_type,
        status=RrtCallStatus(row.status),
        version=row.version,
        team_leader_id=row.team_leader_id,
        team_members=team,
        called_at=row.called_at,
        accepted_at=row.accepted_at,
        en_route_at=row.en_route_at,
        on_scene_at=row.on_scene_at,
        intervention_at=row.intervention_at,
        completed_at=row.completed_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        elapsed_seconds=row.elapsed_seconds,
        estimated_arrival_seconds=row.estimated_arrival_seconds,
    )


def rrt_timeline_to_row(entry: RrtTimelineEntry) -> models.RrtTimelineRow:
    return models.RrtTimelineRow(
        entry_id=entry.entry_id,
        call_id=entry.call_id,
        status=entry.status.value,
        actor_id=entry.actor_id,
        actor_name=entry.actor_name,
        timestamp=entry.timestamp,
        note=entry.note,
    )


def row_to_rrt_timeline(row: models.RrtTimelineRow) -> RrtTimelineEntry:
    return RrtTimelineEntry(
        entry_id=row.entry_id,
        call_id=row.call_id,
        status=RrtCallStatus(row.status),
        actor_id=row.actor_id,
        actor_name=row.actor_name,
        timestamp=row.timestamp,
        note=row.note,
    )


# ---------------------------------------------------------------------------
# M7: Data Source converters
# ---------------------------------------------------------------------------


def data_source_to_row(source: DataSource) -> models.DataSourceRow:
    return models.DataSourceRow(
        source_id=source.source_id,
        organization_id=source.organization_id,
        name=source.name,
        source_type=source.source_type.value,
        status=source.status.value,
        protocol_config=source.protocol_config,
        auth_config_ref=source.auth_config_ref,
        description=source.description,
        created_at=source.created_at,
        updated_at=source.updated_at,
        version=source.version,
    )


def row_to_data_source(row: models.DataSourceRow) -> DataSource:
    return DataSource(
        source_id=row.source_id,
        organization_id=row.organization_id,
        name=row.name,
        source_type=DataSourceType(row.source_type),
        status=DataSourceStatus(row.status),
        protocol_config=row.protocol_config or {},
        auth_config_ref=row.auth_config_ref or "",
        description=row.description or "",
        created_at=row.created_at,
        updated_at=row.updated_at,
        version=row.version,
    )


def endpoint_to_row(ep: Endpoint) -> models.EndpointRow:
    return models.EndpointRow(
        endpoint_id=ep.endpoint_id,
        source_id=ep.source_id,
        organization_id=ep.organization_id,
        endpoint_type=ep.endpoint_type.value,
        name=ep.name,
        url=ep.url,
        host=ep.host,
        port=ep.port,
        status=ep.status.value,
        last_check_at=ep.last_check_at,
        last_success_at=ep.last_success_at,
        error_count=ep.error_count,
        consecutive_errors=ep.consecutive_errors,
        metadata_=ep.metadata,
        created_at=ep.created_at,
        updated_at=ep.updated_at,
    )


def row_to_endpoint(row: models.EndpointRow) -> Endpoint:
    return Endpoint(
        endpoint_id=row.endpoint_id,
        source_id=row.source_id,
        organization_id=row.organization_id,
        endpoint_type=EndpointType(row.endpoint_type),
        name=row.name or "",
        url=row.url or "",
        host=row.host or "",
        port=row.port,
        status=EndpointStatus(row.status),
        last_check_at=row.last_check_at,
        last_success_at=row.last_success_at,
        error_count=row.error_count,
        consecutive_errors=row.consecutive_errors,
        metadata=row.metadata_ or {},
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def health_snapshot_to_row(snap: SourceHealthSnapshot) -> models.SourceHealthSnapshotRow:
    return models.SourceHealthSnapshotRow(
        snapshot_id=snap.snapshot_id,
        source_id=snap.source_id,
        organization_id=snap.organization_id,
        checked_at=snap.checked_at,
        status=snap.status.value,
        latency_ms=snap.latency_ms,
        error_rate=snap.error_rate,
        endpoint_statuses={k: v.value for k, v in snap.endpoint_statuses.items()},
        detail=snap.detail,
    )


def row_to_health_snapshot(row: models.SourceHealthSnapshotRow) -> SourceHealthSnapshot:
    return SourceHealthSnapshot(
        snapshot_id=row.snapshot_id,
        source_id=row.source_id,
        organization_id=row.organization_id,
        checked_at=row.checked_at,
        status=HealthStatus(row.status),
        latency_ms=row.latency_ms,
        error_rate=row.error_rate,
        endpoint_statuses={k: EndpointStatus(v) for k, v in (row.endpoint_statuses or {}).items()},
        detail=row.detail or {},
    )


# ---------------------------------------------------------------------------
# M7.2: Mapping Rule converters
# ---------------------------------------------------------------------------


def mapping_rule_to_row(rule: MappingRule) -> models.MappingRuleRow:
    return models.MappingRuleRow(
        rule_id=rule.rule_id,
        organization_id=rule.organization_id,
        source_system=rule.source_system,
        source_code=rule.source_code,
        target_code=rule.target_code,
        source_display=rule.source_display,
        target_display=rule.target_display,
        mapping_type=rule.mapping_type.value,
        transform_config=rule.transform_config,
        active=rule.active,
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


def row_to_mapping_rule(row: models.MappingRuleRow) -> MappingRule:
    return MappingRule(
        rule_id=row.rule_id,
        organization_id=row.organization_id,
        source_system=row.source_system,
        source_code=row.source_code,
        target_code=row.target_code,
        source_display=row.source_display or "",
        target_display=row.target_display or "",
        mapping_type=MappingType(row.mapping_type),
        transform_config=row.transform_config or {},
        active=row.active,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def unit_conversion_to_row(rule: UnitConversionRule) -> models.UnitConversionRuleRow:
    return models.UnitConversionRuleRow(
        rule_id=rule.rule_id,
        organization_id=rule.organization_id,
        from_unit=rule.from_unit,
        to_unit=rule.to_unit,
        concept=rule.concept,
        formula_type=rule.formula_type.value,
        factor=rule.factor,
        offset=rule.offset,
        custom_formula=rule.custom_formula,
        precision=rule.precision,
        reference=rule.reference,
        active=rule.active,
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


def row_to_unit_conversion(row: models.UnitConversionRuleRow) -> UnitConversionRule:
    return UnitConversionRule(
        rule_id=row.rule_id,
        organization_id=row.organization_id,
        from_unit=row.from_unit,
        to_unit=row.to_unit,
        concept=row.concept or "",
        formula_type=FormulaType(row.formula_type),
        factor=row.factor,
        offset=row.offset,
        custom_formula=row.custom_formula or "",
        precision=row.precision,
        reference=row.reference or "",
        active=row.active,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# ---------------------------------------------------------------------------
# M7.3: Dead Letter converters
# ---------------------------------------------------------------------------


def dead_letter_to_row(record: DeadLetterRecord) -> models.DeadLetterRow:
    return models.DeadLetterRow(
        record_id=record.record_id,
        organization_id=record.organization_id,
        source_id=record.source_id,
        source_system=record.source_system,
        message_type=record.message_type,
        original_payload=record.original_payload,
        error_message=record.error_message,
        error_code=record.error_code,
        retry_count=record.retry_count,
        max_retries=record.max_retries,
        status=record.status.value,
        resolution_note=record.resolution_note,
        created_at=record.created_at,
        updated_at=record.updated_at,
        resolved_at=record.resolved_at,
    )


def row_to_dead_letter(row: models.DeadLetterRow) -> DeadLetterRecord:
    return DeadLetterRecord(
        record_id=row.record_id,
        organization_id=row.organization_id,
        source_id=row.source_id or "",
        source_system=row.source_system or "",
        message_type=row.message_type or "",
        original_payload=row.original_payload or {},
        error_message=row.error_message or "",
        error_code=row.error_code or "",
        retry_count=row.retry_count,
        max_retries=row.max_retries,
        status=DeadLetterStatus(row.status),
        resolution_note=row.resolution_note or "",
        created_at=row.created_at,
        updated_at=row.updated_at,
        resolved_at=row.resolved_at,
    )


def replay_job_to_row(job: ReplayJob) -> models.ReplayJobRow:
    return models.ReplayJobRow(
        job_id=job.job_id,
        organization_id=job.organization_id,
        record_ids=job.record_ids,
        status=job.status.value,
        total_count=job.total_count,
        success_count=job.success_count,
        failure_count=job.failure_count,
        error_message=job.error_message,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
    )


def row_to_replay_job(row: models.ReplayJobRow) -> ReplayJob:
    return ReplayJob(
        job_id=row.job_id,
        organization_id=row.organization_id,
        record_ids=row.record_ids or [],
        status=ReplayStatus(row.status),
        total_count=row.total_count,
        success_count=row.success_count,
        failure_count=row.failure_count,
        error_message=row.error_message or "",
        created_at=row.created_at,
        started_at=row.started_at,
        completed_at=row.completed_at,
    )


# ---------------------------------------------------------------------------
# M7.4: Data Quality Incident converters
# ---------------------------------------------------------------------------


def dq_incident_to_row(incident: DataQualityIncident) -> models.DataQualityIncidentRow:
    return models.DataQualityIncidentRow(
        incident_id=incident.incident_id,
        organization_id=incident.organization_id,
        source_id=incident.source_id,
        encounter_id=incident.encounter_id,
        incident_type=incident.incident_type.value,
        severity=incident.severity.value,
        status=incident.status.value,
        title=incident.title,
        description=incident.description,
        affected_code=incident.affected_code,
        root_cause=incident.root_cause,
        resolution=incident.resolution,
        detail=incident.detail,
        detected_at=incident.detected_at,
        updated_at=incident.updated_at,
        resolved_at=incident.resolved_at,
    )


def row_to_dq_incident(row: models.DataQualityIncidentRow) -> DataQualityIncident:
    return DataQualityIncident(
        incident_id=row.incident_id,
        organization_id=row.organization_id,
        source_id=row.source_id or "",
        encounter_id=row.encounter_id or "",
        incident_type=IncidentType(row.incident_type),
        severity=IncidentSeverity(row.severity),
        status=IncidentStatus(row.status),
        title=row.title or "",
        description=row.description or "",
        affected_code=row.affected_code or "",
        root_cause=row.root_cause or "",
        resolution=row.resolution or "",
        detail=row.detail or {},
        detected_at=row.detected_at,
        updated_at=row.updated_at,
        resolved_at=row.resolved_at,
    )


# ---------------------------------------------------------------------------
# Consultation (危急会诊)
# ---------------------------------------------------------------------------


def consultation_to_row(c: object) -> models.ConsultationRow:
    return models.ConsultationRow(
        consultation_id=c.consultation_id,
        organization_id=c.organization_id,
        facility_id=c.facility_id,
        patient_id=c.patient_id,
        encounter_id=c.encounter_id,
        patient_name=c.patient_name,
        patient_age=c.patient_age,
        patient_gender=c.patient_gender,
        bed_code=c.bed_code,
        dept_code=c.dept_code,
        dept_name=c.dept_name,
        diagnosis=c.diagnosis,
        consultation_type=c.consultation_type.value,
        severity=c.severity.value,
        reason=c.reason,
        clinical_summary=c.clinical_summary,
        key_findings=c.key_findings,
        requester_id=c.requester_id,
        requester_name=c.requester_name,
        requester_dept=c.requester_dept,
        requested_at=c.requested_at,
        target_dept=c.target_dept,
        target_dept_name=c.target_dept_name,
        target_doctor_id=c.target_doctor_id,
        target_doctor_name=c.target_doctor_name,
        event_id=c.event_id,
        status=c.status.value,
        version=c.version,
        accepted_by=c.accepted_by,
        accepted_at=c.accepted_at,
        started_at=c.started_at,
        completed_at=c.completed_at,
        rejected_by=c.rejected_by,
        rejected_at=c.rejected_at,
        rejection_reason=c.rejection_reason,
        cancelled_by=c.cancelled_by,
        cancelled_at=c.cancelled_at,
        cancellation_reason=c.cancellation_reason,
        conclusion=c.conclusion,
        recommendations=c.recommendations,
        created_at=c.created_at,
        updated_at=c.updated_at,
        elapsed_minutes=c.elapsed_minutes,
    )


def row_to_consultation(row: models.ConsultationRow) -> object:
    from ...domain.consultation import ConsultationRequest, ConsultationSeverity, ConsultationStatus, ConsultationType

    return ConsultationRequest(
        consultation_id=row.consultation_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        patient_name=row.patient_name,
        patient_age=row.patient_age,
        patient_gender=row.patient_gender,
        bed_code=row.bed_code,
        dept_code=row.dept_code,
        dept_name=row.dept_name,
        diagnosis=row.diagnosis,
        consultation_type=ConsultationType(row.consultation_type),
        severity=ConsultationSeverity(row.severity),
        reason=row.reason,
        clinical_summary=row.clinical_summary,
        key_findings=row.key_findings,
        requester_id=row.requester_id,
        requester_name=row.requester_name,
        requester_dept=row.requester_dept,
        requested_at=row.requested_at,
        target_dept=row.target_dept,
        target_dept_name=row.target_dept_name,
        target_doctor_id=row.target_doctor_id,
        target_doctor_name=row.target_doctor_name,
        event_id=row.event_id,
        status=ConsultationStatus(row.status),
        version=row.version,
        accepted_by=row.accepted_by,
        accepted_at=row.accepted_at,
        started_at=row.started_at,
        completed_at=row.completed_at,
        rejected_by=row.rejected_by,
        rejected_at=row.rejected_at,
        rejection_reason=row.rejection_reason,
        cancelled_by=row.cancelled_by,
        cancelled_at=row.cancelled_at,
        cancellation_reason=row.cancellation_reason,
        conclusion=row.conclusion,
        recommendations=row.recommendations,
        created_at=row.created_at,
        updated_at=row.updated_at,
        elapsed_minutes=row.elapsed_minutes,
    )


def consultation_timeline_to_row(e: object) -> models.ConsultationTimelineRow:
    return models.ConsultationTimelineRow(
        entry_id=e.entry_id,
        consultation_id=e.consultation_id,
        status=e.status.value,
        actor_id=e.actor_id,
        actor_name=e.actor_name,
        timestamp=e.timestamp,
        note=e.note,
    )


def row_to_consultation_timeline(row: models.ConsultationTimelineRow) -> object:
    from ...domain.consultation import ConsultationStatus, ConsultationTimelineEntry

    return ConsultationTimelineEntry(
        entry_id=row.entry_id,
        consultation_id=row.consultation_id,
        status=ConsultationStatus(row.status),
        actor_id=row.actor_id,
        actor_name=row.actor_name,
        timestamp=row.timestamp,
        note=row.note,
    )


# ---------------------------------------------------------------------------
# ICU Transfer
# ---------------------------------------------------------------------------


def icu_transfer_to_row(t: object) -> models.IcuTransferRow:
    return models.IcuTransferRow(
        transfer_id=t.transfer_id,
        organization_id=t.organization_id,
        facility_id=t.facility_id,
        patient_id=t.patient_id,
        encounter_id=t.encounter_id,
        patient_name=t.patient_name,
        patient_age=t.patient_age,
        patient_gender=t.patient_gender,
        bed_code=t.bed_code,
        dept_code=t.dept_code,
        dept_name=t.dept_name,
        diagnosis=t.diagnosis,
        transfer_type=t.transfer_type.value,
        reason=t.reason,
        clinical_summary=t.clinical_summary,
        priority=t.priority,
        target_icu_code=t.target_icu_code,
        target_icu_name=t.target_icu_name,
        target_bed_code=t.target_bed_code,
        requester_id=t.requester_id,
        requester_name=t.requester_name,
        requester_dept=t.requester_dept,
        requested_at=t.requested_at,
        event_id=t.event_id,
        consultation_id=t.consultation_id,
        status=t.status.value,
        version=t.version,
        approved_by=t.approved_by,
        approved_at=t.approved_at,
        rejected_by=t.rejected_by,
        rejected_at=t.rejected_at,
        rejection_reason=t.rejection_reason,
        transfer_team=t.transfer_team,
        started_at=t.started_at,
        arrived_at=t.arrived_at,
        admitted_at=t.admitted_at,
        cancelled_by=t.cancelled_by,
        cancelled_at=t.cancelled_at,
        cancellation_reason=t.cancellation_reason,
        created_at=t.created_at,
        updated_at=t.updated_at,
        elapsed_minutes=t.elapsed_minutes,
    )


def row_to_icu_transfer(row: models.IcuTransferRow) -> object:
    from ...domain.icu_transfer import IcuTransferRequest, IcuTransferStatus, IcuTransferType

    return IcuTransferRequest(
        transfer_id=row.transfer_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        patient_name=row.patient_name,
        patient_age=row.patient_age,
        patient_gender=row.patient_gender,
        bed_code=row.bed_code,
        dept_code=row.dept_code,
        dept_name=row.dept_name,
        diagnosis=row.diagnosis,
        transfer_type=IcuTransferType(row.transfer_type),
        reason=row.reason,
        clinical_summary=row.clinical_summary,
        priority=row.priority,
        target_icu_code=row.target_icu_code,
        target_icu_name=row.target_icu_name,
        target_bed_code=row.target_bed_code,
        requester_id=row.requester_id,
        requester_name=row.requester_name,
        requester_dept=row.requester_dept,
        requested_at=row.requested_at,
        event_id=row.event_id,
        consultation_id=row.consultation_id,
        status=IcuTransferStatus(row.status),
        version=row.version,
        approved_by=row.approved_by,
        approved_at=row.approved_at,
        rejected_by=row.rejected_by,
        rejected_at=row.rejected_at,
        rejection_reason=row.rejection_reason,
        transfer_team=row.transfer_team,
        started_at=row.started_at,
        arrived_at=row.arrived_at,
        admitted_at=row.admitted_at,
        cancelled_by=row.cancelled_by,
        cancelled_at=row.cancelled_at,
        cancellation_reason=row.cancellation_reason,
        created_at=row.created_at,
        updated_at=row.updated_at,
        elapsed_minutes=row.elapsed_minutes,
    )


def icu_transfer_timeline_to_row(e: object) -> models.IcuTransferTimelineRow:
    return models.IcuTransferTimelineRow(
        entry_id=e.entry_id,
        transfer_id=e.transfer_id,
        status=e.status.value,
        actor_id=e.actor_id,
        actor_name=e.actor_name,
        timestamp=e.timestamp,
        note=e.note,
    )


def row_to_icu_transfer_timeline(row: models.IcuTransferTimelineRow) -> object:
    from ...domain.icu_transfer import IcuTransferStatus, IcuTransferTimelineEntry

    return IcuTransferTimelineEntry(
        entry_id=row.entry_id,
        transfer_id=row.transfer_id,
        status=IcuTransferStatus(row.status),
        actor_id=row.actor_id,
        actor_name=row.actor_name,
        timestamp=row.timestamp,
        note=row.note,
    )


# ---------------------------------------------------------------------------
# ICU Bed Pool
# ---------------------------------------------------------------------------


def icu_bed_to_row(b: object) -> models.IcuBedRow:
    return models.IcuBedRow(
        bed_id=b.bed_id,
        organization_id=b.organization_id,
        facility_id=b.facility_id,
        bed_code=b.bed_code,
        bed_name=b.bed_name,
        icu_code=b.icu_code,
        icu_name=b.icu_name,
        bed_type=b.bed_type.value,
        status=b.status.value,
        patient_id=b.patient_id,
        encounter_id=b.encounter_id,
        patient_name=b.patient_name,
        admitted_at=b.admitted_at,
        expected_discharge_at=b.expected_discharge_at,
        has_ventilator=b.has_ventilator,
        has_monitor=b.has_monitor,
        has_infusion_pump=b.has_infusion_pump,
        notes=b.notes,
        created_at=b.created_at,
        updated_at=b.updated_at,
        version=b.version,
    )


def row_to_icu_bed(row: models.IcuBedRow) -> object:
    from ...domain.icu_bed_pool import BedStatus, BedType, IcuBed

    return IcuBed(
        bed_id=row.bed_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        bed_code=row.bed_code,
        bed_name=row.bed_name,
        icu_code=row.icu_code,
        icu_name=row.icu_name,
        bed_type=BedType(row.bed_type),
        status=BedStatus(row.status),
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        patient_name=row.patient_name,
        admitted_at=row.admitted_at,
        expected_discharge_at=row.expected_discharge_at,
        has_ventilator=row.has_ventilator,
        has_monitor=row.has_monitor,
        has_infusion_pump=row.has_infusion_pump,
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
        version=row.version,
    )


# ---------------------------------------------------------------------------
# Transfer Assessment
# ---------------------------------------------------------------------------


def transfer_assessment_to_row(a: object) -> models.TransferAssessmentRow:
    return models.TransferAssessmentRow(
        assessment_id=a.assessment_id,
        organization_id=a.organization_id,
        facility_id=a.facility_id,
        patient_id=a.patient_id,
        encounter_id=a.encounter_id,
        patient_name=a.patient_name,
        patient_age=a.patient_age,
        patient_gender=a.patient_gender,
        bed_code=a.bed_code,
        dept_code=a.dept_code,
        dept_name=a.dept_name,
        diagnosis=a.diagnosis,
        transfer_type=a.transfer_type.value,
        source_location=a.source_location,
        destination_location=a.destination_location,
        transfer_reason=a.transfer_reason,
        vital_signs_score=a.vital_signs_score,
        respiratory_score=a.respiratory_score,
        circulatory_score=a.circulatory_score,
        neurological_score=a.neurological_score,
        medication_score=a.medication_score,
        equipment_score=a.equipment_score,
        total_score=a.total_score,
        risk_level=a.risk_level.value,
        is_transferable=a.is_transferable,
        required_equipment=a.required_equipment,
        required_personnel=a.required_personnel,
        notes=a.notes,
        event_id=a.event_id,
        consultation_id=a.consultation_id,
        assessor_id=a.assessor_id,
        assessor_name=a.assessor_name,
        assessed_at=a.assessed_at,
        reviewer_id=a.reviewer_id,
        reviewer_name=a.reviewer_name,
        reviewed_at=a.reviewed_at,
        review_notes=a.review_notes,
        status=a.status.value,
        version=a.version,
        created_at=a.created_at,
        updated_at=a.updated_at,
    )


def row_to_transfer_assessment(row: models.TransferAssessmentRow) -> object:
    from ...domain.transfer_assessment import AssessmentStatus, TransferAssessment, TransferRiskLevel, TransferType

    return TransferAssessment(
        assessment_id=row.assessment_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        patient_name=row.patient_name,
        patient_age=row.patient_age,
        patient_gender=row.patient_gender,
        bed_code=row.bed_code,
        dept_code=row.dept_code,
        dept_name=row.dept_name,
        diagnosis=row.diagnosis,
        transfer_type=TransferType(row.transfer_type),
        source_location=row.source_location,
        destination_location=row.destination_location,
        transfer_reason=row.transfer_reason,
        vital_signs_score=row.vital_signs_score,
        respiratory_score=row.respiratory_score,
        circulatory_score=row.circulatory_score,
        neurological_score=row.neurological_score,
        medication_score=row.medication_score,
        equipment_score=row.equipment_score,
        total_score=row.total_score,
        risk_level=TransferRiskLevel(row.risk_level),
        is_transferable=row.is_transferable,
        required_equipment=row.required_equipment or [],
        required_personnel=row.required_personnel or [],
        notes=row.notes,
        event_id=row.event_id,
        consultation_id=row.consultation_id,
        assessor_id=row.assessor_id,
        assessor_name=row.assessor_name,
        assessed_at=row.assessed_at,
        reviewer_id=row.reviewer_id,
        reviewer_name=row.reviewer_name,
        reviewed_at=row.reviewed_at,
        review_notes=row.review_notes,
        status=AssessmentStatus(row.status),
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def transfer_assessment_timeline_to_row(e: object) -> models.TransferAssessmentTimelineRow:
    return models.TransferAssessmentTimelineRow(
        entry_id=e.entry_id,
        assessment_id=e.assessment_id,
        status=e.status.value,
        actor_id=e.actor_id,
        actor_name=e.actor_name,
        timestamp=e.timestamp,
        note=e.note,
    )


def row_to_transfer_assessment_timeline(row: models.TransferAssessmentTimelineRow) -> object:
    from ...domain.transfer_assessment import AssessmentStatus, TransferAssessmentTimelineEntry

    return TransferAssessmentTimelineEntry(
        entry_id=row.entry_id,
        assessment_id=row.assessment_id,
        status=AssessmentStatus(row.status),
        actor_id=row.actor_id,
        actor_name=row.actor_name,
        timestamp=row.timestamp,
        note=row.note,
    )


# ---------------------------------------------------------------------------
# Rescue Record
# ---------------------------------------------------------------------------


def rescue_record_to_row(r: object) -> models.RescueRecordRow:
    return models.RescueRecordRow(
        rescue_id=r.rescue_id,
        organization_id=r.organization_id,
        facility_id=r.facility_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        patient_name=r.patient_name,
        patient_age=r.patient_age,
        patient_gender=r.patient_gender,
        bed_code=r.bed_code,
        dept_code=r.dept_code,
        dept_name=r.dept_name,
        diagnosis=r.diagnosis,
        rescue_type=r.rescue_type,
        trigger_reason=r.trigger_reason,
        status=r.status.value,
        event_id=r.event_id,
        rrt_call_id=r.rrt_call_id,
        started_at=r.started_at,
        ended_at=r.ended_at,
        duration_seconds=r.duration_seconds,
        cpr_start_at=r.cpr_start_at,
        cpr_end_at=r.cpr_end_at,
        cpr_duration_seconds=r.cpr_duration_seconds,
        defibrillation_count=r.defibrillation_count,
        intubation_at=r.intubation_at,
        team_leader_id=r.team_leader_id,
        team_leader_name=r.team_leader_name,
        outcome=r.outcome,
        outcome_notes=r.outcome_notes,
        version=r.version,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


def row_to_rescue_record(row: models.RescueRecordRow) -> object:
    from ...domain.rescue_record import RescueRecord, RescueStatus

    return RescueRecord(
        rescue_id=row.rescue_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        patient_name=row.patient_name,
        patient_age=row.patient_age,
        patient_gender=row.patient_gender,
        bed_code=row.bed_code,
        dept_code=row.dept_code,
        dept_name=row.dept_name,
        diagnosis=row.diagnosis,
        rescue_type=row.rescue_type,
        trigger_reason=row.trigger_reason,
        status=RescueStatus(row.status),
        event_id=row.event_id,
        rrt_call_id=row.rrt_call_id,
        started_at=row.started_at,
        ended_at=row.ended_at,
        duration_seconds=row.duration_seconds,
        cpr_start_at=row.cpr_start_at,
        cpr_end_at=row.cpr_end_at,
        cpr_duration_seconds=row.cpr_duration_seconds,
        defibrillation_count=row.defibrillation_count,
        intubation_at=row.intubation_at,
        team_leader_id=row.team_leader_id,
        team_leader_name=row.team_leader_name,
        outcome=row.outcome,
        outcome_notes=row.outcome_notes,
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def rescue_timeline_to_row(e: object) -> models.RescueTimelineRow:
    return models.RescueTimelineRow(
        entry_id=e.entry_id,
        rescue_id=e.rescue_id,
        event_type=e.event_type.value,
        timestamp=e.timestamp,
        title=e.title,
        description=e.description,
        actor_id=e.actor_id,
        actor_name=e.actor_name,
        heart_rate=e.heart_rate,
        blood_pressure_systolic=e.blood_pressure_systolic,
        blood_pressure_diastolic=e.blood_pressure_diastolic,
        spo2=e.spo2,
        respiratory_rate=e.respiratory_rate,
        temperature=e.temperature,
        drug_name=e.drug_name,
        drug_dose=e.drug_dose,
        drug_route=e.drug_route,
        is_acls_action=e.is_acls_action,
    )


def row_to_rescue_timeline(row: models.RescueTimelineRow) -> object:
    from ...domain.rescue_record import RescueEventType, RescueTimelineEntry

    return RescueTimelineEntry(
        entry_id=row.entry_id,
        rescue_id=row.rescue_id,
        event_type=RescueEventType(row.event_type),
        timestamp=row.timestamp,
        title=row.title,
        description=row.description,
        actor_id=row.actor_id,
        actor_name=row.actor_name,
        heart_rate=row.heart_rate,
        blood_pressure_systolic=row.blood_pressure_systolic,
        blood_pressure_diastolic=row.blood_pressure_diastolic,
        spo2=row.spo2,
        respiratory_rate=row.respiratory_rate,
        temperature=row.temperature,
        drug_name=row.drug_name,
        drug_dose=row.drug_dose,
        drug_route=row.drug_route,
        is_acls_action=row.is_acls_action,
    )


def rescue_team_to_row(m: object) -> models.RescueTeamRow:
    return models.RescueTeamRow(
        member_id=m.member_id,
        rescue_id=m.rescue_id,
        actor_id=m.actor_id,
        actor_name=m.actor_name,
        role=m.role,
        joined_at=m.joined_at,
        left_at=m.left_at,
    )


def row_to_rescue_team(row: models.RescueTeamRow) -> object:
    from ...domain.rescue_record import RescueTeamMember

    return RescueTeamMember(
        member_id=row.member_id,
        rescue_id=row.rescue_id,
        actor_id=row.actor_id,
        actor_name=row.actor_name,
        role=row.role,
        joined_at=row.joined_at,
        left_at=row.left_at,
    )


# ---------------------------------------------------------------------------
# Emergency Cart
# ---------------------------------------------------------------------------


def emergency_cart_to_row(c: object) -> models.EmergencyCartRow:
    return models.EmergencyCartRow(
        cart_id=c.cart_id,
        organization_id=c.organization_id,
        facility_id=c.facility_id,
        cart_code=c.cart_code,
        cart_name=c.cart_name,
        location=c.location,
        dept_code=c.dept_code,
        dept_name=c.dept_name,
        status=c.status.value,
        last_checked_at=c.last_checked_at,
        last_checked_by=c.last_checked_by,
        next_check_due_at=c.next_check_due_at,
        version=c.version,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def row_to_emergency_cart(row: models.EmergencyCartRow) -> object:
    from ...domain.emergency_cart import CartStatus, EmergencyCart

    return EmergencyCart(
        cart_id=row.cart_id,
        organization_id=row.organization_id,
        facility_id=row.facility_id,
        cart_code=row.cart_code,
        cart_name=row.cart_name,
        location=row.location,
        dept_code=row.dept_code,
        dept_name=row.dept_name,
        status=CartStatus(row.status),
        last_checked_at=row.last_checked_at,
        last_checked_by=row.last_checked_by,
        next_check_due_at=row.next_check_due_at,
        version=row.version,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def cart_item_to_row(i: object) -> models.CartItemRow:
    return models.CartItemRow(
        item_id=i.item_id,
        cart_id=i.cart_id,
        organization_id=i.organization_id,
        item_type=i.item_type.value,
        name=i.name,
        specification=i.specification,
        quantity=i.quantity,
        required_quantity=i.required_quantity,
        unit=i.unit,
        expiry_date=i.expiry_date,
        batch_number=i.batch_number,
        status=i.status.value,
        created_at=i.created_at,
        updated_at=i.updated_at,
    )


def row_to_cart_item(row: models.CartItemRow) -> object:
    from ...domain.emergency_cart import CartItem, CartItemStatus, CartItemType

    return CartItem(
        item_id=row.item_id,
        cart_id=row.cart_id,
        organization_id=row.organization_id,
        item_type=CartItemType(row.item_type),
        name=row.name,
        specification=row.specification,
        quantity=row.quantity,
        required_quantity=row.required_quantity,
        unit=row.unit,
        expiry_date=row.expiry_date,
        batch_number=row.batch_number,
        status=CartItemStatus(row.status),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def cart_check_record_to_row(r: object) -> models.CartCheckRecordRow:
    return models.CartCheckRecordRow(
        check_id=r.check_id,
        cart_id=r.cart_id,
        organization_id=r.organization_id,
        checked_at=r.checked_at,
        checked_by=r.checked_by,
        checker_name=r.checker_name,
        check_type=r.check_type,
        is_complete=r.is_complete,
        missing_items=r.missing_items,
        expired_items=r.expired_items,
        notes=r.notes,
        version=r.version,
    )


def row_to_cart_check_record(row: models.CartCheckRecordRow) -> object:
    from ...domain.emergency_cart import CartCheckRecord

    return CartCheckRecord(
        check_id=row.check_id,
        cart_id=row.cart_id,
        organization_id=row.organization_id,
        checked_at=row.checked_at,
        checked_by=row.checked_by,
        checker_name=row.checker_name,
        check_type=row.check_type,
        is_complete=row.is_complete,
        missing_items=row.missing_items or [],
        expired_items=row.expired_items or [],
        notes=row.notes,
        version=row.version,
    )
