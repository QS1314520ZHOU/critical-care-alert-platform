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
from ...domain.clinical_data import ClinicalDataItem
from ...domain.clinical_task import ClinicalTask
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
from ...domain.repository import (
    DuplicateNotificationError,
    DuplicateReceiptError,
)
from ...domain.risk_event import RiskEvent
from . import models
from .converters import (
    ack_to_row,
    action_to_row,
    clinical_data_to_row,
    delivery_to_row,
    encounter_to_row,
    escalation_to_row,
    notification_to_row,
    patient_to_row,
    receipt_to_row,
    reopen_to_row,
    review_to_row,
    risk_event_to_row,
    row_to_ack,
    row_to_action,
    row_to_clinical_data,
    row_to_delivery,
    row_to_encounter,
    row_to_escalation,
    row_to_notification,
    row_to_patient,
    row_to_receipt,
    row_to_reopen,
    row_to_review,
    row_to_risk_event,
    row_to_task,
    task_to_row,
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
