"""PostgreSQL repository implementations.

All repositories operate on an injected AsyncSession. The UnitOfWork
manages the session lifecycle (begin/commit/rollback).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...application.lifecycle_service import OptimisticLockError
from ...domain.audit import AuditEvent
from ...domain.clinical_data import ClinicalDataItem
from ...domain.clinical_task import ClinicalTask
from ...domain.data_scope import DataScope
from ...domain.delivery import DeliveryRecord
from ...domain.enums import NotificationStatus, RiskEventStatus, TaskStatus
from ...domain.event_generation.receipt import EventGenerationReceipt
from ...domain.event_history import (
    EventAcknowledgement,
    EventAction,
    EventEscalation,
    EventReopened,
    EventReview,
)
from ...domain.import_session import ImportRow, ImportRowStatus, ImportSession, ImportStatus
from ...domain.notification import InAppNotification
from ...domain.patient_record import EncounterRecord, PatientRecord
from ...domain.rbac import Permission, Role, UserRole
from ...domain.repository import (
    DuplicateNotificationError,
    DuplicateReceiptError,
)
from ...domain.risk_event import RiskEvent
from ...domain.rrt import RrtCall, RrtTimelineEntry
from ...domain.scoring_rule import GoldStandardCase, RuleApprovalRecord, RuleLifecycleStatus, ScoringRuleVersion
from . import models
from .converters import (
    ack_to_row,
    action_to_row,
    audit_to_row,
    cart_check_record_to_row,
    cart_item_to_row,
    clinical_data_to_row,
    consultation_timeline_to_row,
    consultation_to_row,
    data_scope_to_row,
    delivery_to_row,
    emergency_cart_to_row,
    encounter_to_row,
    escalation_to_row,
    icu_bed_to_row,
    icu_transfer_timeline_to_row,
    icu_transfer_to_row,
    notification_to_row,
    patient_to_row,
    permission_to_row,
    receipt_to_row,
    reopen_to_row,
    rescue_record_to_row,
    rescue_team_to_row,
    rescue_timeline_to_row,
    review_to_row,
    risk_event_to_row,
    role_to_row,
    row_to_ack,
    row_to_action,
    row_to_audit,
    row_to_cart_check_record,
    row_to_cart_item,
    row_to_clinical_data,
    row_to_consultation,
    row_to_consultation_timeline,
    row_to_data_scope,
    row_to_delivery,
    row_to_emergency_cart,
    row_to_encounter,
    row_to_escalation,
    row_to_icu_bed,
    row_to_icu_transfer,
    row_to_icu_transfer_timeline,
    row_to_notification,
    row_to_patient,
    row_to_permission,
    row_to_receipt,
    row_to_reopen,
    row_to_rescue_record,
    row_to_rescue_team,
    row_to_rescue_timeline,
    row_to_review,
    row_to_risk_event,
    row_to_role,
    row_to_rrt_call,
    row_to_rrt_timeline,
    row_to_task,
    row_to_transfer_assessment,
    row_to_transfer_assessment_timeline,
    row_to_user_role,
    rrt_call_to_row,
    rrt_timeline_to_row,
    task_to_row,
    transfer_assessment_timeline_to_row,
    transfer_assessment_to_row,
    user_role_to_row,
)

# Terminal statuses for risk events
_TERMINAL = frozenset(
    {
        RiskEventStatus.RESOLVED,
        RiskEventStatus.DISMISSED_FALSE_POSITIVE,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    }
)

_TASK_TERMINAL = frozenset({TaskStatus.COMPLETED, TaskStatus.CANCELLED})


# ---------------------------------------------------------------------------
# RiskEventRepository
# ---------------------------------------------------------------------------


class PGRiskEventRepository:
    """PostgreSQL risk event repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, event: RiskEvent, *, expected_version: int) -> str:
        # Deduplication check: same org + deduplication_key + non-terminal
        stmt = select(models.RiskEventRow).where(
            models.RiskEventRow.organization_id == event.organization_id,
            models.RiskEventRow.deduplication_key == event.deduplication_key,
            models.RiskEventRow.event_id != event.event_id,
            models.RiskEventRow.status.notin_([s.value for s in _TERMINAL]),
        )
        result = await self._session.execute(stmt)
        existing = result.scalar_one_or_none()
        if existing is not None:
            return existing.event_id

        # Optimistic lock: read version from DB before merge (no autoflush)
        from contextlib import contextmanager

        from sqlalchemy import text

        @contextmanager
        def _no_autoflush():
            prev = self._session.autoflush
            self._session.autoflush = False
            try:
                yield
            finally:
                self._session.autoflush = prev

        with _no_autoflush():
            version_row = await self._session.execute(
                text("SELECT version FROM risk_events WHERE event_id = :eid"),
                {"eid": event.event_id},
            )
            stored_version = version_row.scalar_one_or_none()

        if stored_version is not None and stored_version != expected_version:
            raise OptimisticLockError(event.event_id, expected_version, stored_version)

        row = risk_event_to_row(event)
        await self._session.merge(row)
        await self._session.flush()
        return event.event_id

    async def find_by_id(self, event_id: str) -> RiskEvent | None:
        stmt = select(models.RiskEventRow).where(models.RiskEventRow.event_id == event_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_risk_event(row) if row else None

    async def find_active_by_patient(
        self,
        organization_id: str,
        patient_id: str,
    ) -> list[RiskEvent]:
        stmt = select(models.RiskEventRow).where(
            models.RiskEventRow.organization_id == organization_id,
            models.RiskEventRow.patient_id == patient_id,
            models.RiskEventRow.status.notin_([s.value for s in _TERMINAL]),
        )
        result = await self._session.execute(stmt)
        return [row_to_risk_event(r) for r in result.scalars().all()]

    async def find_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> list[RiskEvent]:
        stmt = select(models.RiskEventRow).where(
            models.RiskEventRow.organization_id == organization_id,
            models.RiskEventRow.encounter_id == encounter_id,
        )
        result = await self._session.execute(stmt)
        return [row_to_risk_event(r) for r in result.scalars().all()]

    async def list_active(
        self,
        organization_id: str,
        facility_id: str | None = None,
        dept_code: str | None = None,
    ) -> list[RiskEvent]:
        stmt = select(models.RiskEventRow).where(
            models.RiskEventRow.organization_id == organization_id,
            models.RiskEventRow.status.notin_([s.value for s in _TERMINAL]),
        )
        if facility_id is not None:
            stmt = stmt.where(models.RiskEventRow.facility_id == facility_id)
        if dept_code is not None:
            stmt = stmt.where(models.RiskEventRow.dept_code == dept_code)
        result = await self._session.execute(stmt)
        return [row_to_risk_event(r) for r in result.scalars().all()]

    async def exists_by_deduplication_key(
        self,
        organization_id: str,
        deduplication_key: str,
    ) -> RiskEvent | None:
        stmt = select(models.RiskEventRow).where(
            models.RiskEventRow.organization_id == organization_id,
            models.RiskEventRow.deduplication_key == deduplication_key,
            models.RiskEventRow.status.notin_([s.value for s in _TERMINAL]),
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_risk_event(row) if row else None

    async def find_by_deduplication_key(
        self,
        organization_id: str,
        deduplication_key: str,
    ) -> RiskEvent | None:
        stmt = (
            select(models.RiskEventRow)
            .where(
                models.RiskEventRow.organization_id == organization_id,
                models.RiskEventRow.deduplication_key == deduplication_key,
            )
            .order_by(
                models.RiskEventRow.updated_at.desc(),
                models.RiskEventRow.version.desc(),
                models.RiskEventRow.created_at.desc(),
                models.RiskEventRow.event_id.desc(),
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_risk_event(row) if row else None

    # snapshot/restore are no-ops for PG — DB handles rollback natively
    def snapshot(self) -> dict[str, RiskEvent]:
        return {}

    def restore(self, snapshot: dict[str, RiskEvent]) -> None:
        pass


# ---------------------------------------------------------------------------
# EventHistoryRepository
# ---------------------------------------------------------------------------


class PGEventHistoryRepository:
    """PostgreSQL event history repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append_acknowledgement(self, record: EventAcknowledgement) -> None:
        self._session.add(ack_to_row(record))

    async def append_action(self, record: EventAction) -> None:
        self._session.add(action_to_row(record))

    async def append_review(self, record: EventReview) -> None:
        self._session.add(review_to_row(record))

    async def append_escalation(self, record: EventEscalation) -> None:
        self._session.add(escalation_to_row(record))

    async def append_reopen(self, record: EventReopened) -> None:
        self._session.add(reopen_to_row(record))

    async def append_delivery(self, record: DeliveryRecord) -> None:
        self._session.add(delivery_to_row(record))

    async def list_by_event(self, event_id: str) -> dict[str, list[object]]:
        acks = (
            (
                await self._session.execute(
                    select(models.EventAcknowledgementRow).where(models.EventAcknowledgementRow.event_id == event_id)
                )
            )
            .scalars()
            .all()
        )
        actions = (
            (
                await self._session.execute(
                    select(models.EventActionRow).where(models.EventActionRow.event_id == event_id)
                )
            )
            .scalars()
            .all()
        )
        reviews = (
            (
                await self._session.execute(
                    select(models.EventReviewRow).where(models.EventReviewRow.event_id == event_id)
                )
            )
            .scalars()
            .all()
        )
        escalations = (
            (
                await self._session.execute(
                    select(models.EventEscalationRow).where(models.EventEscalationRow.event_id == event_id)
                )
            )
            .scalars()
            .all()
        )
        reopens = (
            (
                await self._session.execute(
                    select(models.EventReopenedRow).where(models.EventReopenedRow.event_id == event_id)
                )
            )
            .scalars()
            .all()
        )
        deliveries = (
            (
                await self._session.execute(
                    select(models.DeliveryRecordRow).where(models.DeliveryRecordRow.event_id == event_id)
                )
            )
            .scalars()
            .all()
        )
        return {
            "acknowledgements": [row_to_ack(r) for r in acks],
            "actions": [row_to_action(r) for r in actions],
            "reviews": [row_to_review(r) for r in reviews],
            "escalations": [row_to_escalation(r) for r in escalations],
            "reopens": [row_to_reopen(r) for r in reopens],
            "deliveries": [row_to_delivery(r) for r in deliveries],
        }

    def snapshot(self) -> dict[str, Any]:
        return {}

    def restore(self, snapshot: dict[str, Any]) -> None:
        pass


# ---------------------------------------------------------------------------
# CommandLogRepository
# ---------------------------------------------------------------------------


class PGCommandLogRepository:
    """PostgreSQL command log repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def try_acquire(self, command_id: str, event_id: str) -> bool:
        stmt = select(models.CommandLogRow).where(models.CommandLogRow.command_id == command_id)
        result = await self._session.execute(stmt)
        if result.scalar_one_or_none() is not None:
            return False
        self._session.add(
            models.CommandLogRow(
                command_id=command_id,
                command_type="pending",
                event_id=event_id,
                organization_id="",
                request_fingerprint="",
                result_version=0,
                created_at=datetime.now(),
            )
        )
        return True

    async def get_result(self, command_id: str) -> str | None:
        stmt = select(models.CommandLogRow).where(models.CommandLogRow.command_id == command_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row.event_id if row else None

    async def record(self, command_id: str, event_id: str) -> None:
        stmt = select(models.CommandLogRow).where(models.CommandLogRow.command_id == command_id)
        result = await self._session.execute(stmt)
        if result.scalar_one_or_none() is None:
            self._session.add(
                models.CommandLogRow(
                    command_id=command_id,
                    command_type="unknown",
                    event_id=event_id,
                    organization_id="",
                    request_fingerprint="",
                    result_version=0,
                    created_at=datetime.now(),
                )
            )

    async def record_full(self, record: object) -> None:
        from ...infra.memory_repository import CommandRecord

        assert isinstance(record, CommandRecord)
        snapshot_dict: dict[str, object] | None = (
            _risk_event_to_dict(record.result_snapshot) if record.result_snapshot else None
        )
        row = models.CommandLogRow(
            command_id=record.command_id,
            command_type=record.command_type,
            event_id=record.event_id,
            organization_id=record.organization_id,
            request_fingerprint=record.request_fingerprint,
            result_version=record.result_version,
            result_snapshot=snapshot_dict,
            created_at=record.created_at,
        )
        await self._session.merge(row)

    async def check_fingerprint(
        self,
        command_id: str,
        request_fingerprint: str,
    ) -> bool:
        stmt = select(models.CommandLogRow).where(models.CommandLogRow.command_id == command_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return True
        return row.request_fingerprint == request_fingerprint

    async def get_result_snapshot(self, command_id: str) -> RiskEvent | None:
        stmt = select(models.CommandLogRow).where(models.CommandLogRow.command_id == command_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None or row.result_snapshot is None:
            return None
        snapshot_data: dict[str, object] = row.result_snapshot
        return _dict_to_risk_event(snapshot_data)

    def snapshot(self) -> dict[str, Any]:
        return {}

    def restore(self, snapshot: dict[str, Any]) -> None:
        pass


def _risk_event_to_dict(event: RiskEvent) -> dict[str, object]:
    """Serialize RiskEvent to JSON-safe dict for command_log.result_snapshot."""
    return event.model_dump(mode="json")


def _dict_to_risk_event(d: dict[str, object]) -> RiskEvent:
    """Deserialize RiskEvent from JSON dict."""
    return RiskEvent.model_validate(d)


# ---------------------------------------------------------------------------
# EventGenerationReceiptRepository
# ---------------------------------------------------------------------------


class PGEventGenerationReceiptRepository:
    """PostgreSQL event generation receipt repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_finding_id(
        self,
        organization_id: str,
        finding_id: str,
    ) -> EventGenerationReceipt | None:
        stmt = select(models.EventGenerationReceiptRow).where(
            models.EventGenerationReceiptRow.organization_id == organization_id,
            models.EventGenerationReceiptRow.finding_id == finding_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_receipt(row) if row else None

    async def save(self, receipt: EventGenerationReceipt) -> None:
        # Check for duplicate
        existing = await self.find_by_finding_id(receipt.organization_id, receipt.finding_id)
        if existing is not None:
            raise DuplicateReceiptError(receipt.organization_id, receipt.finding_id)
        self._session.add(receipt_to_row(receipt))
        await self._session.flush()

    def snapshot(self) -> dict[str, Any]:
        return {}

    def restore(self, snapshot: dict[str, Any]) -> None:
        pass


# ---------------------------------------------------------------------------
# ClinicalTaskRepository
# ---------------------------------------------------------------------------


class PGClinicalTaskRepository:
    """PostgreSQL clinical task repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, task: ClinicalTask) -> str:
        # Idempotent check by task_key
        stmt = select(models.ClinicalTaskRow).where(
            models.ClinicalTaskRow.task_key == task.task_key,
            models.ClinicalTaskRow.task_id != task.task_id,
        )
        result = await self._session.execute(stmt)
        existing = result.scalar_one_or_none()
        if existing is not None:
            return existing.task_id

        row = task_to_row(task)
        await self._session.merge(row)
        return task.task_id

    async def find_by_id(self, task_id: str) -> ClinicalTask | None:
        stmt = select(models.ClinicalTaskRow).where(models.ClinicalTaskRow.task_id == task_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_task(row) if row else None

    async def find_by_task_key(self, task_key: str) -> ClinicalTask | None:
        stmt = select(models.ClinicalTaskRow).where(models.ClinicalTaskRow.task_key == task_key)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_task(row) if row else None

    async def find_open_by_event(
        self,
        organization_id: str,
        event_id: str,
    ) -> list[ClinicalTask]:
        stmt = select(models.ClinicalTaskRow).where(
            models.ClinicalTaskRow.organization_id == organization_id,
            models.ClinicalTaskRow.event_id == event_id,
            models.ClinicalTaskRow.status.notin_([s.value for s in _TASK_TERMINAL]),
        )
        result = await self._session.execute(stmt)
        return [row_to_task(r) for r in result.scalars().all()]

    async def find_by_assignee(
        self,
        organization_id: str,
        assigned_actor_id: str,
        status: TaskStatus | None = None,
    ) -> list[ClinicalTask]:
        stmt = select(models.ClinicalTaskRow).where(
            models.ClinicalTaskRow.organization_id == organization_id,
            models.ClinicalTaskRow.assigned_actor_id == assigned_actor_id,
        )
        if status is not None:
            stmt = stmt.where(models.ClinicalTaskRow.status == status.value)
        result = await self._session.execute(stmt)
        return [row_to_task(r) for r in result.scalars().all()]

    async def list_tasks(
        self,
        organization_id: str,
        facility_id: str | None = None,
        assigned_actor_id: str | None = None,
        assigned_role: str | None = None,
        status: TaskStatus | None = None,
        task_type: str | None = None,
        event_id: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[ClinicalTask]:
        stmt = select(models.ClinicalTaskRow).where(models.ClinicalTaskRow.organization_id == organization_id)
        if facility_id is not None:
            stmt = stmt.where(models.ClinicalTaskRow.facility_id == facility_id)
        if assigned_actor_id is not None:
            stmt = stmt.where(models.ClinicalTaskRow.assigned_actor_id == assigned_actor_id)
        if assigned_role is not None:
            stmt = stmt.where(models.ClinicalTaskRow.assigned_role == assigned_role)
        if status is not None:
            stmt = stmt.where(models.ClinicalTaskRow.status == status.value)
        if task_type is not None:
            stmt = stmt.where(models.ClinicalTaskRow.task_type == task_type)
        if event_id is not None:
            stmt = stmt.where(models.ClinicalTaskRow.event_id == event_id)

        stmt = stmt.order_by(
            models.ClinicalTaskRow.created_at.desc(),
            models.ClinicalTaskRow.task_id.desc(),
        )

        if cursor:
            # Find the cursor row's created_at for pagination
            cursor_stmt = select(models.ClinicalTaskRow).where(models.ClinicalTaskRow.task_id == cursor)
            cursor_result = await self._session.execute(cursor_stmt)
            cursor_row = cursor_result.scalar_one_or_none()
            if cursor_row:
                stmt = stmt.where(models.ClinicalTaskRow.created_at < cursor_row.created_at)

        stmt = stmt.limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_task(r) for r in result.scalars().all()]

    async def count_by_status(
        self,
        organization_id: str,
        assigned_actor_id: str | None = None,
    ) -> dict[str, int]:
        stmt = (
            select(
                models.ClinicalTaskRow.status,
                func.count().label("count"),
            )
            .where(models.ClinicalTaskRow.organization_id == organization_id)
            .group_by(models.ClinicalTaskRow.status)
        )
        if assigned_actor_id is not None:
            stmt = stmt.where(models.ClinicalTaskRow.assigned_actor_id == assigned_actor_id)
        result = await self._session.execute(stmt)
        counts: dict[str, int] = {}
        for row in result.all():
            counts[str(row.status)] = int(row.count)  # type: ignore[arg-type]
        return counts

    def snapshot(self) -> dict[str, ClinicalTask]:
        return {}

    def restore(self, snapshot: dict[str, ClinicalTask]) -> None:
        pass


# ---------------------------------------------------------------------------
# InAppNotificationRepository
# ---------------------------------------------------------------------------


class PGInAppNotificationRepository:
    """PostgreSQL in-app notification repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, notification: InAppNotification) -> str:
        # Check for duplicate deduplication_key (different notification_id)
        stmt = select(models.InAppNotificationRow).where(
            models.InAppNotificationRow.deduplication_key == notification.deduplication_key,
            models.InAppNotificationRow.notification_id != notification.notification_id,
        )
        result = await self._session.execute(stmt)
        if result.scalar_one_or_none() is not None:
            raise DuplicateNotificationError(notification.deduplication_key)

        row = notification_to_row(notification)
        await self._session.merge(row)
        await self._session.flush()
        return notification.notification_id

    async def find_by_id(self, notification_id: str) -> InAppNotification | None:
        stmt = select(models.InAppNotificationRow).where(models.InAppNotificationRow.notification_id == notification_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_notification(row) if row else None

    async def find_by_dedup_key(self, deduplication_key: str) -> InAppNotification | None:
        stmt = select(models.InAppNotificationRow).where(
            models.InAppNotificationRow.deduplication_key == deduplication_key
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_notification(row) if row else None

    async def list_by_recipient(
        self,
        organization_id: str,
        recipient_actor_id: str,
        status: NotificationStatus | None = None,
        notification_type: str | None = None,
        severity: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[InAppNotification]:
        stmt = select(models.InAppNotificationRow).where(
            models.InAppNotificationRow.organization_id == organization_id,
            models.InAppNotificationRow.recipient_actor_id == recipient_actor_id,
        )
        if status is not None:
            stmt = stmt.where(models.InAppNotificationRow.status == status.value)
        if notification_type is not None:
            stmt = stmt.where(models.InAppNotificationRow.notification_type == notification_type)
        if severity is not None:
            stmt = stmt.where(models.InAppNotificationRow.severity == severity)

        stmt = stmt.order_by(
            models.InAppNotificationRow.created_at.desc(),
            models.InAppNotificationRow.notification_id.desc(),
        )

        if cursor:
            cursor_stmt = select(models.InAppNotificationRow).where(
                models.InAppNotificationRow.notification_id == cursor
            )
            cursor_result = await self._session.execute(cursor_stmt)
            cursor_row = cursor_result.scalar_one_or_none()
            if cursor_row:
                stmt = stmt.where(models.InAppNotificationRow.created_at < cursor_row.created_at)

        stmt = stmt.limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_notification(r) for r in result.scalars().all()]

    async def count_unread(
        self,
        organization_id: str,
        recipient_actor_id: str,
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(models.InAppNotificationRow)
            .where(
                models.InAppNotificationRow.organization_id == organization_id,
                models.InAppNotificationRow.recipient_actor_id == recipient_actor_id,
                models.InAppNotificationRow.status == NotificationStatus.UNREAD.value,
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one()

    def snapshot(self) -> dict[str, InAppNotification]:
        return {}

    def restore(self, snapshot: dict[str, InAppNotification]) -> None:
        pass


# ---------------------------------------------------------------------------
# PatientRecordRepository
# ---------------------------------------------------------------------------


class PGPatientRecordRepository:
    """PostgreSQL patient record repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: PatientRecord) -> str:
        # Use explicit get-or-create to respect composite PK (organization_id, patient_id)
        stmt = select(models.PatientRecordRow).where(
            models.PatientRecordRow.organization_id == record.organization_id,
            models.PatientRecordRow.patient_id == record.patient_id,
        )
        result = await self._session.execute(stmt)
        existing = result.scalar_one_or_none()
        row = patient_to_row(record)
        if existing is not None:
            # Update existing row in-place
            for col in models.PatientRecordRow.__table__.columns:
                if col.name not in ("organization_id", "patient_id"):
                    setattr(existing, col.name, getattr(row, col.name))
            return record.patient_id
        self._session.add(row)
        return record.patient_id

    async def find_by_id(
        self,
        organization_id: str,
        patient_id: str,
    ) -> PatientRecord | None:
        stmt = select(models.PatientRecordRow).where(
            models.PatientRecordRow.organization_id == organization_id,
            models.PatientRecordRow.patient_id == patient_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_patient(row) if row else None

    async def list_by_org(
        self,
        organization_id: str,
        facility_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
        cursor: str | None = None,
    ) -> list[PatientRecord]:
        stmt = select(models.PatientRecordRow).where(models.PatientRecordRow.organization_id == organization_id)
        if facility_id is not None:
            stmt = stmt.where(models.PatientRecordRow.facility_id == facility_id)
        if status is not None:
            stmt = stmt.where(models.PatientRecordRow.status == status)

        stmt = stmt.order_by(
            models.PatientRecordRow.created_at.desc(),
            models.PatientRecordRow.patient_id.desc(),
        )

        if cursor:
            cursor_stmt = select(models.PatientRecordRow).where(models.PatientRecordRow.patient_id == cursor)
            cursor_result = await self._session.execute(cursor_stmt)
            cursor_row = cursor_result.scalar_one_or_none()
            if cursor_row:
                stmt = stmt.where(models.PatientRecordRow.created_at < cursor_row.created_at)

        stmt = stmt.limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_patient(r) for r in result.scalars().all()]


# ---------------------------------------------------------------------------
# EncounterRecordRepository
# ---------------------------------------------------------------------------


class PGEncounterRecordRepository:
    """PostgreSQL encounter record repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: EncounterRecord, *, expected_version: int) -> str:
        # Optimistic lock: read version from DB before merge (no autoflush)
        from contextlib import contextmanager

        from sqlalchemy import text

        @contextmanager
        def _no_autoflush():
            prev = self._session.autoflush
            self._session.autoflush = False
            try:
                yield
            finally:
                self._session.autoflush = prev

        with _no_autoflush():
            version_row = await self._session.execute(
                text("SELECT version FROM encounter_records WHERE organization_id = :org AND encounter_id = :eid"),
                {"org": record.organization_id, "eid": record.encounter_id},
            )
            stored_version = version_row.scalar_one_or_none()

        if stored_version is not None and stored_version != expected_version:
            raise OptimisticLockError(record.encounter_id, expected_version, stored_version)

        row = encounter_to_row(record)
        await self._session.merge(row)
        await self._session.flush()
        return record.encounter_id

    async def find_by_id(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> EncounterRecord | None:
        stmt = select(models.EncounterRecordRow).where(
            models.EncounterRecordRow.organization_id == organization_id,
            models.EncounterRecordRow.encounter_id == encounter_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_encounter(row) if row else None

    async def list_by_patient(
        self,
        organization_id: str,
        patient_id: str,
        status: str | None = None,
        limit: int = 50,
    ) -> list[EncounterRecord]:
        stmt = select(models.EncounterRecordRow).where(
            models.EncounterRecordRow.organization_id == organization_id,
            models.EncounterRecordRow.patient_id == patient_id,
        )
        if status is not None:
            stmt = stmt.where(models.EncounterRecordRow.status == status)
        stmt = stmt.order_by(
            models.EncounterRecordRow.admitted_at.desc(),
            models.EncounterRecordRow.encounter_id.desc(),
        ).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_encounter(r) for r in result.scalars().all()]


# ---------------------------------------------------------------------------
# ClinicalDataRepository
# ---------------------------------------------------------------------------


class PGClinicalDataRepository:
    """PostgreSQL clinical data repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, item: ClinicalDataItem) -> str:
        row = clinical_data_to_row(item)
        await self._session.merge(row)
        await self._session.flush()
        return item.item_id

    async def find_by_id(
        self,
        organization_id: str,
        item_id: str,
    ) -> ClinicalDataItem | None:
        stmt = select(models.ClinicalDataItemRow).where(
            models.ClinicalDataItemRow.organization_id == organization_id,
            models.ClinicalDataItemRow.item_id == item_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_clinical_data(row) if row else None

    async def list_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
        code: str | None = None,
        start_time: object | None = None,
        end_time: object | None = None,
        limit: int = 200,
        include_history: bool = False,
    ) -> list[ClinicalDataItem]:
        stmt = select(models.ClinicalDataItemRow).where(
            models.ClinicalDataItemRow.organization_id == organization_id,
            models.ClinicalDataItemRow.encounter_id == encounter_id,
        )
        if code is not None:
            stmt = stmt.where(models.ClinicalDataItemRow.code == code)
        if start_time is not None:
            stmt = stmt.where(models.ClinicalDataItemRow.clinical_time >= start_time)
        if end_time is not None:
            stmt = stmt.where(models.ClinicalDataItemRow.clinical_time <= end_time)

        result = await self._session.execute(stmt)
        items = [row_to_clinical_data(r) for r in result.scalars().all()]

        if not include_history:
            # Deduplicate: keep latest revision per logical_signature
            sig_map: dict[str, ClinicalDataItem] = {}
            for item in items:
                sig = item.logical_signature or item.item_id
                existing = sig_map.get(sig)
                if existing is None or item.revision > existing.revision:
                    sig_map[sig] = item
            items = list(sig_map.values())

        items.sort(key=lambda i: (i.clinical_time, i.item_id))
        return items[:limit]

    async def find_latest_by_code(
        self,
        organization_id: str,
        encounter_id: str,
        code: str,
    ) -> ClinicalDataItem | None:
        stmt = (
            select(models.ClinicalDataItemRow)
            .where(
                models.ClinicalDataItemRow.organization_id == organization_id,
                models.ClinicalDataItemRow.encounter_id == encounter_id,
                models.ClinicalDataItemRow.code == code,
            )
            .order_by(
                models.ClinicalDataItemRow.revision.desc(),
                models.ClinicalDataItemRow.clinical_time.desc(),
            )
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_clinical_data(row) if row else None

    async def find_by_logical_signature(
        self,
        organization_id: str,
        logical_signature: str,
    ) -> list[ClinicalDataItem]:
        stmt = (
            select(models.ClinicalDataItemRow)
            .where(
                models.ClinicalDataItemRow.organization_id == organization_id,
                models.ClinicalDataItemRow.logical_signature == logical_signature,
            )
            .order_by(models.ClinicalDataItemRow.revision.asc())
        )
        result = await self._session.execute(stmt)
        return [row_to_clinical_data(r) for r in result.scalars().all()]

    async def count_by_encounter(
        self,
        organization_id: str,
        encounter_id: str,
    ) -> int:
        stmt = (
            select(func.count())
            .select_from(models.ClinicalDataItemRow)
            .where(
                models.ClinicalDataItemRow.organization_id == organization_id,
                models.ClinicalDataItemRow.encounter_id == encounter_id,
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one()


# ---------------------------------------------------------------------------
# ImportSessionRepository
# ---------------------------------------------------------------------------


class PGImportSessionRepository:
    """PostgreSQL import session repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_session(self, session: ImportSession) -> str:
        row = models.ImportSessionRow(
            import_id=session.import_id,
            organization_id=session.organization_id,
            facility_id=session.facility_id,
            encounter_id=session.encounter_id,
            actor_id=session.actor_id,
            status=session.status.value,
            source_format=session.source_format,
            total_count=session.total_count,
            valid_count=session.valid_count,
            invalid_count=session.invalid_count,
            duplicate_count=session.duplicate_count,
            content_hash=session.content_hash,
            created_at=session.created_at,
            expires_at=session.expires_at,
            confirmed_at=session.confirmed_at,
            version=session.version,
        )
        self._session.add(row)
        return session.import_id

    async def find_session_by_id(self, import_id: str) -> ImportSession | None:
        stmt = select(models.ImportSessionRow).where(
            models.ImportSessionRow.import_id == import_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return ImportSession(
            import_id=row.import_id,
            organization_id=row.organization_id,
            facility_id=row.facility_id,
            encounter_id=row.encounter_id,
            actor_id=row.actor_id,
            status=ImportStatus(row.status),
            source_format=row.source_format,
            total_count=row.total_count,
            valid_count=row.valid_count,
            invalid_count=row.invalid_count,
            duplicate_count=row.duplicate_count,
            content_hash=row.content_hash,
            created_at=row.created_at,
            expires_at=row.expires_at,
            confirmed_at=row.confirmed_at,
            version=row.version,
        )

    async def save_rows(self, rows: list[ImportRow]) -> None:
        for row in rows:
            db_row = models.ImportRowRow(
                row_id=row.row_id,
                import_id=row.import_id,
                row_number=row.row_number,
                status=row.status.value,
                normalized_data=row.normalized_data,
                error_message=row.error_message,
            )
            self._session.add(db_row)

    async def find_rows_by_import(self, import_id: str) -> list[ImportRow]:
        stmt = (
            select(models.ImportRowRow)
            .where(models.ImportRowRow.import_id == import_id)
            .order_by(models.ImportRowRow.row_number)
        )
        result = await self._session.execute(stmt)
        return [
            ImportRow(
                row_id=r.row_id,
                import_id=r.import_id,
                row_number=r.row_number,
                status=ImportRowStatus(r.status),
                normalized_data=r.normalized_data,
                error_message=r.error_message,
            )
            for r in result.scalars().all()
        ]

    async def update_session_status(
        self,
        import_id: str,
        status: str,
        *,
        confirmed_at: datetime | None = None,
        version: int | None = None,
    ) -> None:
        stmt = select(models.ImportSessionRow).where(
            models.ImportSessionRow.import_id == import_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is not None:
            row.status = status
            if confirmed_at is not None:
                row.confirmed_at = confirmed_at
            if version is not None:
                row.version = version


# ---------------------------------------------------------------------------
# RBAC PG Repositories
# ---------------------------------------------------------------------------


class PGDataScopeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, scope: DataScope) -> str:
        row = data_scope_to_row(scope)
        await self._session.merge(row)
        await self._session.flush()
        return scope.scope_id

    async def find_by_id(self, scope_id: str) -> DataScope | None:
        stmt = select(models.DataScopeRow).where(
            models.DataScopeRow.scope_id == scope_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_data_scope(row) if row else None

    async def list_by_organization(self, org_id: str) -> list[DataScope]:
        stmt = (
            select(models.DataScopeRow)
            .where(
                models.DataScopeRow.organization_id == org_id,
            )
            .order_by(models.DataScopeRow.created_at)
        )
        result = await self._session.execute(stmt)
        return [row_to_data_scope(r) for r in result.scalars().all()]

    async def delete(self, scope_id: str) -> bool:
        stmt = select(models.DataScopeRow).where(
            models.DataScopeRow.scope_id == scope_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGRoleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, role: Role) -> str:
        row = role_to_row(role)
        await self._session.merge(row)
        await self._session.flush()
        return role.role_id

    async def find_by_id(self, role_id: str) -> Role | None:
        stmt = select(models.RoleRow).where(models.RoleRow.role_id == role_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_role(row) if row else None

    async def list_all(self, org_id: str = "") -> list[Role]:
        stmt = select(models.RoleRow)
        if org_id:
            stmt = stmt.where(models.RoleRow.organization_id == org_id)
        stmt = stmt.order_by(models.RoleRow.name)
        result = await self._session.execute(stmt)
        return [row_to_role(r) for r in result.scalars().all()]

    async def delete(self, role_id: str) -> bool:
        stmt = select(models.RoleRow).where(models.RoleRow.role_id == role_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGUserRoleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, assignment: UserRole) -> str:
        row = user_role_to_row(assignment)
        await self._session.merge(row)
        await self._session.flush()
        return assignment.assignment_id

    async def list_by_user(self, user_id: str) -> list[UserRole]:
        stmt = select(models.UserRoleRow).where(
            models.UserRoleRow.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return [row_to_user_role(r) for r in result.scalars().all()]

    async def list_by_role(self, role_id: str) -> list[UserRole]:
        stmt = select(models.UserRoleRow).where(
            models.UserRoleRow.role_id == role_id,
        )
        result = await self._session.execute(stmt)
        return [row_to_user_role(r) for r in result.scalars().all()]

    async def delete(self, assignment_id: str) -> bool:
        stmt = select(models.UserRoleRow).where(
            models.UserRoleRow.assignment_id == assignment_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGPermissionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, perm: Permission) -> str:
        row = permission_to_row(perm)
        await self._session.merge(row)
        await self._session.flush()
        return perm.permission_id

    async def find_by_id(self, perm_id: str) -> Permission | None:
        stmt = select(models.PermissionRow).where(
            models.PermissionRow.permission_id == perm_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_permission(row) if row else None

    async def list_by_role(self, role_id: str) -> list[Permission]:
        stmt = select(models.PermissionRow).where(
            models.PermissionRow.role_id == role_id,
        )
        result = await self._session.execute(stmt)
        return [row_to_permission(r) for r in result.scalars().all()]

    async def list_all(self) -> list[Permission]:
        stmt = select(models.PermissionRow).order_by(models.PermissionRow.code)
        result = await self._session.execute(stmt)
        return [row_to_permission(r) for r in result.scalars().all()]


class PGAuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, event: AuditEvent) -> str:
        row = audit_to_row(event)
        await self._session.merge(row)
        await self._session.flush()
        return event.event_id

    async def find_by_id(self, event_id: str) -> AuditEvent | None:
        stmt = select(models.AuditEventRow).where(
            models.AuditEventRow.event_id == event_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_audit(row) if row else None

    async def list_events(
        self,
        organization_id: str = "",
        actor_id: str = "",
        action: str = "",
        resource_type: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditEvent]:
        stmt = select(models.AuditEventRow)
        if organization_id:
            stmt = stmt.where(models.AuditEventRow.organization_id == organization_id)
        if actor_id:
            stmt = stmt.where(models.AuditEventRow.actor_id == actor_id)
        if action:
            stmt = stmt.where(models.AuditEventRow.action == action)
        if resource_type:
            stmt = stmt.where(models.AuditEventRow.resource_type == resource_type)
        stmt = stmt.order_by(models.AuditEventRow.timestamp.desc())
        stmt = stmt.offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_audit(r) for r in result.scalars().all()]


# ---------------------------------------------------------------------------
# M5 RRT/MET PG Repositories
# ---------------------------------------------------------------------------


class PGRrtCallRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, call: RrtCall) -> str:
        row = rrt_call_to_row(call)
        await self._session.merge(row)
        await self._session.flush()
        return call.call_id

    async def find_by_id(self, call_id: str) -> RrtCall | None:
        stmt = select(models.RrtCallRow).where(
            models.RrtCallRow.call_id == call_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_rrt_call(row) if row else None

    async def list_by_organization(
        self,
        org_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[RrtCall]:
        stmt = select(models.RrtCallRow).where(
            models.RrtCallRow.organization_id == org_id,
        )
        if status:
            stmt = stmt.where(models.RrtCallRow.status == status)
        stmt = stmt.order_by(models.RrtCallRow.created_at.desc())
        stmt = stmt.offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_rrt_call(r) for r in result.scalars().all()]

    async def update(self, call: RrtCall) -> None:
        row = rrt_call_to_row(call)
        await self._session.merge(row)
        await self._session.flush()

    async def delete(self, call_id: str) -> bool:
        stmt = select(models.RrtCallRow).where(
            models.RrtCallRow.call_id == call_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGRrtTimelineRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, entry: RrtTimelineEntry) -> str:
        row = rrt_timeline_to_row(entry)
        await self._session.merge(row)
        await self._session.flush()
        return entry.entry_id

    async def list_by_call(self, call_id: str) -> list[RrtTimelineEntry]:
        stmt = (
            select(models.RrtTimelineRow)
            .where(
                models.RrtTimelineRow.call_id == call_id,
            )
            .order_by(models.RrtTimelineRow.timestamp)
        )
        result = await self._session.execute(stmt)
        return [row_to_rrt_timeline(r) for r in result.scalars().all()]

    async def delete(self, entry_id: str) -> bool:
        stmt = select(models.RrtTimelineRow).where(
            models.RrtTimelineRow.entry_id == entry_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


# ---------------------------------------------------------------------------
# M5 Consultation PG Repositories
# ---------------------------------------------------------------------------


class PGConsultationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, consultation: object) -> str:
        row = consultation_to_row(consultation)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(consultation, "consultation_id", "")

    async def find_by_id(self, consultation_id: str) -> object | None:
        stmt = select(models.ConsultationRow).where(
            models.ConsultationRow.consultation_id == consultation_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_consultation(row) if row else None

    async def list_by_organization(
        self,
        org_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[object]:
        stmt = select(models.ConsultationRow).where(
            models.ConsultationRow.organization_id == org_id,
        )
        if status:
            stmt = stmt.where(models.ConsultationRow.status == status)
        stmt = stmt.order_by(models.ConsultationRow.created_at.desc())
        stmt = stmt.offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_consultation(r) for r in result.scalars().all()]

    async def update(self, consultation: object) -> None:
        row = consultation_to_row(consultation)
        await self._session.merge(row)
        await self._session.flush()

    async def delete(self, consultation_id: str) -> bool:
        stmt = select(models.ConsultationRow).where(
            models.ConsultationRow.consultation_id == consultation_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGConsultationTimelineRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, entry: object) -> str:
        row = consultation_timeline_to_row(entry)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(entry, "entry_id", "")

    async def list_by_consultation(self, cid: str) -> list[object]:
        stmt = (
            select(models.ConsultationTimelineRow)
            .where(
                models.ConsultationTimelineRow.consultation_id == cid,
            )
            .order_by(models.ConsultationTimelineRow.timestamp)
        )
        result = await self._session.execute(stmt)
        return [row_to_consultation_timeline(r) for r in result.scalars().all()]

    async def delete(self, entry_id: str) -> bool:
        stmt = select(models.ConsultationTimelineRow).where(
            models.ConsultationTimelineRow.entry_id == entry_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


# ---------------------------------------------------------------------------
# M5 ICU Transfer PG Repositories
# ---------------------------------------------------------------------------


class PGIcuTransferRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, transfer: object) -> str:
        row = icu_transfer_to_row(transfer)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(transfer, "transfer_id", "")

    async def find_by_id(self, transfer_id: str) -> object | None:
        stmt = select(models.IcuTransferRow).where(
            models.IcuTransferRow.transfer_id == transfer_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_icu_transfer(row) if row else None

    async def list_by_organization(
        self,
        org_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[object]:
        stmt = select(models.IcuTransferRow).where(
            models.IcuTransferRow.organization_id == org_id,
        )
        if status:
            stmt = stmt.where(models.IcuTransferRow.status == status)
        stmt = stmt.order_by(models.IcuTransferRow.created_at.desc())
        stmt = stmt.offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_icu_transfer(r) for r in result.scalars().all()]

    async def update(self, transfer: object) -> None:
        row = icu_transfer_to_row(transfer)
        await self._session.merge(row)
        await self._session.flush()

    async def delete(self, transfer_id: str) -> bool:
        stmt = select(models.IcuTransferRow).where(
            models.IcuTransferRow.transfer_id == transfer_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGIcuTransferTimelineRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, entry: object) -> str:
        row = icu_transfer_timeline_to_row(entry)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(entry, "entry_id", "")

    async def list_by_transfer(self, tid: str) -> list[object]:
        stmt = (
            select(models.IcuTransferTimelineRow)
            .where(
                models.IcuTransferTimelineRow.transfer_id == tid,
            )
            .order_by(models.IcuTransferTimelineRow.timestamp)
        )
        result = await self._session.execute(stmt)
        return [row_to_icu_transfer_timeline(r) for r in result.scalars().all()]

    async def delete(self, entry_id: str) -> bool:
        stmt = select(models.IcuTransferTimelineRow).where(
            models.IcuTransferTimelineRow.entry_id == entry_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


# ---------------------------------------------------------------------------
# M5 ICU Bed Pool PG Repository
# ---------------------------------------------------------------------------


class PGIcuBedRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, bed: object) -> str:
        row = icu_bed_to_row(bed)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(bed, "bed_id", "")

    async def find_by_id(self, bed_id: str) -> object | None:
        stmt = select(models.IcuBedRow).where(
            models.IcuBedRow.bed_id == bed_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_icu_bed(row) if row else None

    async def list_by_facility(
        self,
        facility_id: str,
        status: str | None = None,
    ) -> list[object]:
        stmt = select(models.IcuBedRow).where(
            models.IcuBedRow.facility_id == facility_id,
        )
        if status:
            stmt = stmt.where(models.IcuBedRow.status == status)
        stmt = stmt.order_by(models.IcuBedRow.bed_number)
        result = await self._session.execute(stmt)
        return [row_to_icu_bed(r) for r in result.scalars().all()]

    async def update(self, bed: object) -> None:
        row = icu_bed_to_row(bed)
        await self._session.merge(row)
        await self._session.flush()

    async def delete(self, bed_id: str) -> bool:
        stmt = select(models.IcuBedRow).where(models.IcuBedRow.bed_id == bed_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


# ---------------------------------------------------------------------------
# M5 Transfer Assessment PG Repositories
# ---------------------------------------------------------------------------


class PGTransferAssessmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, assessment: object) -> str:
        row = transfer_assessment_to_row(assessment)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(assessment, "assessment_id", "")

    async def find_by_id(self, assessment_id: str) -> object | None:
        stmt = select(models.TransferAssessmentRow).where(
            models.TransferAssessmentRow.assessment_id == assessment_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_transfer_assessment(row) if row else None

    async def list_by_organization(
        self,
        org_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[object]:
        stmt = select(models.TransferAssessmentRow).where(
            models.TransferAssessmentRow.organization_id == org_id,
        )
        if status:
            stmt = stmt.where(models.TransferAssessmentRow.status == status)
        stmt = stmt.order_by(models.TransferAssessmentRow.created_at.desc())
        stmt = stmt.offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_transfer_assessment(r) for r in result.scalars().all()]

    async def update(self, assessment: object) -> None:
        row = transfer_assessment_to_row(assessment)
        await self._session.merge(row)
        await self._session.flush()

    async def delete(self, assessment_id: str) -> bool:
        stmt = select(models.TransferAssessmentRow).where(
            models.TransferAssessmentRow.assessment_id == assessment_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGTransferAssessmentTimelineRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, entry: object) -> str:
        row = transfer_assessment_timeline_to_row(entry)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(entry, "entry_id", "")

    async def list_by_assessment(self, aid: str) -> list[object]:
        stmt = (
            select(models.TransferAssessmentTimelineRow)
            .where(
                models.TransferAssessmentTimelineRow.assessment_id == aid,
            )
            .order_by(models.TransferAssessmentTimelineRow.timestamp)
        )
        result = await self._session.execute(stmt)
        return [row_to_transfer_assessment_timeline(r) for r in result.scalars().all()]

    async def delete(self, entry_id: str) -> bool:
        stmt = select(models.TransferAssessmentTimelineRow).where(
            models.TransferAssessmentTimelineRow.entry_id == entry_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


# ---------------------------------------------------------------------------
# M5 Rescue Record PG Repositories
# ---------------------------------------------------------------------------


class PGRescueRecordRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: object) -> str:
        row = rescue_record_to_row(record)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(record, "record_id", "")

    async def find_by_id(self, record_id: str) -> object | None:
        stmt = select(models.RescueRecordRow).where(
            models.RescueRecordRow.record_id == record_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_rescue_record(row) if row else None

    async def list_by_organization(
        self,
        org_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[object]:
        stmt = select(models.RescueRecordRow).where(
            models.RescueRecordRow.organization_id == org_id,
        )
        if status:
            stmt = stmt.where(models.RescueRecordRow.status == status)
        stmt = stmt.order_by(models.RescueRecordRow.created_at.desc())
        stmt = stmt.offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return [row_to_rescue_record(r) for r in result.scalars().all()]

    async def update(self, record: object) -> None:
        row = rescue_record_to_row(record)
        await self._session.merge(row)
        await self._session.flush()

    async def delete(self, record_id: str) -> bool:
        stmt = select(models.RescueRecordRow).where(
            models.RescueRecordRow.record_id == record_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGRescueTimelineRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, entry: object) -> str:
        row = rescue_timeline_to_row(entry)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(entry, "entry_id", "")

    async def list_by_record(self, record_id: str) -> list[object]:
        stmt = (
            select(models.RescueTimelineRow)
            .where(
                models.RescueTimelineRow.record_id == record_id,
            )
            .order_by(models.RescueTimelineRow.timestamp)
        )
        result = await self._session.execute(stmt)
        return [row_to_rescue_timeline(r) for r in result.scalars().all()]

    async def delete(self, entry_id: str) -> bool:
        stmt = select(models.RescueTimelineRow).where(
            models.RescueTimelineRow.entry_id == entry_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGRescueTeamRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, member: object) -> str:
        row = rescue_team_to_row(member)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(member, "member_id", "")

    async def list_by_record(self, record_id: str) -> list[object]:
        stmt = (
            select(models.RescueTeamRow)
            .where(
                models.RescueTeamRow.record_id == record_id,
            )
            .order_by(models.RescueTeamRow.joined_at)
        )
        result = await self._session.execute(stmt)
        return [row_to_rescue_team(r) for r in result.scalars().all()]

    async def delete(self, member_id: str) -> bool:
        stmt = select(models.RescueTeamRow).where(
            models.RescueTeamRow.member_id == member_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


# ---------------------------------------------------------------------------
# M5 Emergency Cart PG Repositories
# ---------------------------------------------------------------------------


class PGEmergencyCartRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, cart: object) -> str:
        row = emergency_cart_to_row(cart)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(cart, "cart_id", "")

    async def find_by_id(self, cart_id: str) -> object | None:
        stmt = select(models.EmergencyCartRow).where(
            models.EmergencyCartRow.cart_id == cart_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return row_to_emergency_cart(row) if row else None

    async def list_by_facility(
        self,
        facility_id: str,
        status: str | None = None,
    ) -> list[object]:
        stmt = select(models.EmergencyCartRow).where(
            models.EmergencyCartRow.facility_id == facility_id,
        )
        if status:
            stmt = stmt.where(models.EmergencyCartRow.status == status)
        stmt = stmt.order_by(models.EmergencyCartRow.cart_number)
        result = await self._session.execute(stmt)
        return [row_to_emergency_cart(r) for r in result.scalars().all()]

    async def update(self, cart: object) -> None:
        row = emergency_cart_to_row(cart)
        await self._session.merge(row)
        await self._session.flush()

    async def delete(self, cart_id: str) -> bool:
        stmt = select(models.EmergencyCartRow).where(
            models.EmergencyCartRow.cart_id == cart_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGCartItemRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, item: object) -> str:
        row = cart_item_to_row(item)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(item, "item_id", "")

    async def list_by_cart(self, cart_id: str) -> list[object]:
        stmt = (
            select(models.CartItemRow)
            .where(
                models.CartItemRow.cart_id == cart_id,
            )
            .order_by(models.CartItemRow.item_name)
        )
        result = await self._session.execute(stmt)
        return [row_to_cart_item(r) for r in result.scalars().all()]

    async def update(self, item: object) -> None:
        row = cart_item_to_row(item)
        await self._session.merge(row)
        await self._session.flush()

    async def delete(self, item_id: str) -> bool:
        stmt = select(models.CartItemRow).where(
            models.CartItemRow.item_id == item_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


class PGCartCheckRecordRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: object) -> str:
        row = cart_check_record_to_row(record)
        await self._session.merge(row)
        await self._session.flush()
        return getattr(record, "record_id", "")

    async def list_by_cart(self, cart_id: str) -> list[object]:
        stmt = (
            select(models.CartCheckRecordRow)
            .where(
                models.CartCheckRecordRow.cart_id == cart_id,
            )
            .order_by(models.CartCheckRecordRow.checked_at.desc())
        )
        result = await self._session.execute(stmt)
        return [row_to_cart_check_record(r) for r in result.scalars().all()]

    async def delete(self, record_id: str) -> bool:
        stmt = select(models.CartCheckRecordRow).where(
            models.CartCheckRecordRow.record_id == record_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        return True


# ---------------------------------------------------------------------------
# M8 Scoring Rule PG Repositories
# ---------------------------------------------------------------------------


class PGScoringRuleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, rule: ScoringRuleVersion) -> str:
        row = models.ScoringRuleRow(
            rule_id=rule.rule_id,
            version=rule.version,
            rule_name=rule.rule_name,
            rule_type=rule.rule_type,
            score_system=rule.score_system,
            config_json=rule.config_json,
            content_hash=rule.content_hash,
            description=rule.description,
            authority=rule.authority,
            authority_reference=rule.authority_reference,
            clinical_evidence=rule.clinical_evidence,
            methodology=rule.methodology,
            organization_id=rule.organization_id,
            facility_ids=rule.facility_ids,
            lifecycle_status=rule.lifecycle_status.value,
            is_active=rule.is_active,
            created_by=rule.created_by,
            created_at=rule.created_at,
            submitted_by=rule.submitted_by,
            submitted_at=rule.submitted_at,
            reviewed_by=rule.reviewed_by,
            reviewed_at=rule.reviewed_at,
            approved_by=rule.approved_by,
            approved_at=rule.approved_at,
            retired_by=rule.retired_by,
            retired_at=rule.retired_at,
            review_comment=rule.review_comment,
            rejection_reason=rule.rejection_reason,
            verification_status=rule.verification_status,
            blocked_reasons=rule.blocked_reasons,
        )
        await self._session.merge(row)
        await self._session.flush()
        return rule.rule_id

    async def find_by_id(
        self,
        rule_id: str,
        version: int,
    ) -> ScoringRuleVersion | None:
        stmt = select(models.ScoringRuleRow).where(
            models.ScoringRuleRow.rule_id == rule_id,
            models.ScoringRuleRow.version == version,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return _row_to_scoring_rule(row) if row else None

    async def find_active_version(
        self,
        rule_id: str,
    ) -> ScoringRuleVersion | None:
        stmt = select(models.ScoringRuleRow).where(
            models.ScoringRuleRow.rule_id == rule_id,
            models.ScoringRuleRow.is_active,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return _row_to_scoring_rule(row) if row else None

    async def list_rules(
        self,
        organization_id: str = "",
        status: str | None = None,
        rule_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ScoringRuleVersion]:
        stmt = select(models.ScoringRuleRow)
        if organization_id:
            stmt = stmt.where(
                models.ScoringRuleRow.organization_id == organization_id,
            )
        if status:
            stmt = stmt.where(models.ScoringRuleRow.lifecycle_status == status)
        if rule_type:
            stmt = stmt.where(models.ScoringRuleRow.rule_type == rule_type)
        stmt = (
            stmt.order_by(
                models.ScoringRuleRow.created_at.desc(),
                models.ScoringRuleRow.version.desc(),
            )
            .offset(offset)
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return [_row_to_scoring_rule(r) for r in result.scalars().all()]

    async def count_rules(
        self,
        organization_id: str = "",
        status: str | None = None,
    ) -> int:
        stmt = select(func.count()).select_from(models.ScoringRuleRow)
        if organization_id:
            stmt = stmt.where(
                models.ScoringRuleRow.organization_id == organization_id,
            )
        if status:
            stmt = stmt.where(models.ScoringRuleRow.lifecycle_status == status)
        result = await self._session.execute(stmt)
        return result.scalar_one()

    async def list_versions(self, rule_id: str) -> list[ScoringRuleVersion]:
        stmt = (
            select(models.ScoringRuleRow)
            .where(models.ScoringRuleRow.rule_id == rule_id)
            .order_by(models.ScoringRuleRow.version)
        )
        result = await self._session.execute(stmt)
        return [_row_to_scoring_rule(r) for r in result.scalars().all()]


class PGRuleApprovalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: RuleApprovalRecord) -> str:
        row = models.RuleApprovalRow(
            record_id=record.record_id,
            rule_id=record.rule_id,
            version=record.version,
            action=record.action,
            actor_id=record.actor_id,
            actor_name=record.actor_name,
            comment=record.comment,
            timestamp=record.timestamp,
        )
        await self._session.merge(row)
        await self._session.flush()
        return record.record_id

    async def list_by_rule(
        self,
        rule_id: str,
        version: int | None = None,
    ) -> list[RuleApprovalRecord]:
        stmt = select(models.RuleApprovalRow).where(
            models.RuleApprovalRow.rule_id == rule_id,
        )
        if version is not None:
            stmt = stmt.where(models.RuleApprovalRow.version == version)
        stmt = stmt.order_by(models.RuleApprovalRow.timestamp)
        result = await self._session.execute(stmt)
        return [_row_to_approval(r) for r in result.scalars().all()]


class PGGoldStandardCaseRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, case: GoldStandardCase) -> str:
        row = models.GoldStandardCaseRow(
            case_id=case.case_id,
            organization_id=case.organization_id,
            rule_id=case.rule_id,
            rule_version=case.rule_version,
            patient_snapshot=case.patient_snapshot,
            clinical_data=case.clinical_data,
            evaluation_time=case.evaluation_time,
            expected_score=case.expected_score,
            expected_severity=case.expected_severity,
            expected_priority=case.expected_priority,
            expected_event_generated=case.expected_event_generated,
            description=case.description,
            source=case.source,
            created_by=case.created_by,
            created_at=case.created_at,
            last_verified_at=case.last_verified_at,
            last_verified_result=case.last_verified_result,
        )
        await self._session.merge(row)
        await self._session.flush()
        return case.case_id

    async def find_by_id(self, case_id: str) -> GoldStandardCase | None:
        stmt = select(models.GoldStandardCaseRow).where(
            models.GoldStandardCaseRow.case_id == case_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return _row_to_gold_case(row) if row else None

    async def list_by_rule(self, rule_id: str) -> list[GoldStandardCase]:
        stmt = (
            select(models.GoldStandardCaseRow)
            .where(models.GoldStandardCaseRow.rule_id == rule_id)
            .order_by(models.GoldStandardCaseRow.created_at)
        )
        result = await self._session.execute(stmt)
        return [_row_to_gold_case(r) for r in result.scalars().all()]

    async def list_all(
        self,
        organization_id: str = "",
        limit: int = 50,
    ) -> list[GoldStandardCase]:
        stmt = select(models.GoldStandardCaseRow)
        if organization_id:
            stmt = stmt.where(
                models.GoldStandardCaseRow.organization_id == organization_id,
            )
        stmt = stmt.order_by(
            models.GoldStandardCaseRow.created_at.desc(),
        ).limit(limit)
        result = await self._session.execute(stmt)
        return [_row_to_gold_case(r) for r in result.scalars().all()]


def _row_to_scoring_rule(row: models.ScoringRuleRow) -> ScoringRuleVersion:
    return ScoringRuleVersion(
        rule_id=row.rule_id,
        version=row.version,
        rule_name=row.rule_name,
        rule_type=row.rule_type,
        score_system=row.score_system,
        config_json=row.config_json or {},
        content_hash=row.content_hash,
        description=row.description or "",
        authority=row.authority or "",
        authority_reference=row.authority_reference or "",
        clinical_evidence=row.clinical_evidence or "",
        methodology=row.methodology or "",
        organization_id=row.organization_id or "",
        facility_ids=row.facility_ids or [],
        lifecycle_status=RuleLifecycleStatus(row.lifecycle_status),
        is_active=row.is_active,
        created_by=row.created_by or "",
        created_at=row.created_at,
        submitted_by=row.submitted_by or "",
        submitted_at=row.submitted_at,
        reviewed_by=row.reviewed_by or "",
        reviewed_at=row.reviewed_at,
        approved_by=row.approved_by or "",
        approved_at=row.approved_at,
        retired_by=row.retired_by or "",
        retired_at=row.retired_at,
        review_comment=row.review_comment or "",
        rejection_reason=row.rejection_reason or "",
        verification_status=row.verification_status or "verified",
        blocked_reasons=row.blocked_reasons or [],
    )


def _row_to_approval(row: models.RuleApprovalRow) -> RuleApprovalRecord:
    return RuleApprovalRecord(
        record_id=row.record_id,
        rule_id=row.rule_id,
        version=row.version,
        action=row.action,
        actor_id=row.actor_id,
        actor_name=row.actor_name or "",
        comment=row.comment or "",
        timestamp=row.timestamp,
    )


def _row_to_gold_case(row: models.GoldStandardCaseRow) -> GoldStandardCase:
    return GoldStandardCase(
        case_id=row.case_id,
        organization_id=row.organization_id,
        rule_id=row.rule_id,
        rule_version=row.rule_version,
        patient_snapshot=row.patient_snapshot or {},
        clinical_data=row.clinical_data or [],
        evaluation_time=row.evaluation_time,
        expected_score=row.expected_score,
        expected_severity=row.expected_severity or "",
        expected_priority=row.expected_priority or "",
        expected_event_generated=row.expected_event_generated,
        description=row.description or "",
        source=row.source or "",
        created_by=row.created_by or "",
        created_at=row.created_at,
        last_verified_at=row.last_verified_at,
        last_verified_result=row.last_verified_result or "",
    )
