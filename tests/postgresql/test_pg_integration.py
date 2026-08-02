"""PostgreSQL integration tests.

Requires CCALERT_TEST_DATABASE_URL to be set.
Tests cover: PatientRecord, EncounterRecord, ClinicalDataItem,
RiskEvent, EventGenerationReceipt, ClinicalTask, InAppNotification,
EventHistory, CommandLog.

Verifies:
- CRUD operations
- Unique constraints (receipt, task_key, deduplication_key)
- Foreign keys
- Optimistic lock
- Organization isolation
- Idempotency
- Transaction rollback
- Service restart persistence (new instances read same data)
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ccalert.application.lifecycle_service import OptimisticLockError
from ccalert.domain.clinical_data import ClinicalDataItem
from ccalert.domain.clinical_task import ClinicalTask
from ccalert.domain.delivery import DeliveryRecord
from ccalert.domain.enums import (
    AlertDomain,
    AlertSeverity,
    DeliveryStatus,
    NotificationStatus,
    NotificationType,
    Priority,
    RiskEventStatus,
    TaskPriority,
    TaskStatus,
    TaskType,
)
from ccalert.domain.event_generation.decisions import EventGenerationAction, EventGenerationReason
from ccalert.domain.event_generation.receipt import EventGenerationReceipt
from ccalert.domain.event_history import EventAcknowledgement, EventAction
from ccalert.domain.notification import InAppNotification
from ccalert.domain.patient_record import EncounterRecord, PatientRecord
from ccalert.domain.repository import DuplicateNotificationError, DuplicateReceiptError
from ccalert.domain.risk_event import RiskEvent
from ccalert.infra.postgresql.repositories import (
    PGClinicalDataRepository,
    PGClinicalTaskRepository,
    PGCommandLogRepository,
    PGEncounterRecordRepository,
    PGEventGenerationReceiptRepository,
    PGEventHistoryRepository,
    PGInAppNotificationRepository,
    PGPatientRecordRepository,
    PGRiskEventRepository,
)
from ccalert.infra.postgresql.uow import PGFullUnitOfWorkFactory, PGLifecycleUnitOfWorkFactory

# Skip entire module if CCALERT_TEST_DATABASE_URL is not set
pytestmark = pytest.mark.skipif(
    not os.environ.get("CCALERT_TEST_DATABASE_URL"),
    reason="CCALERT_TEST_DATABASE_URL not set",
)


def _now() -> datetime:
    return datetime.now(UTC)


def _make_patient(
    *,
    org: str = "org-1",
    fac: str = "fac-1",
    pid: str = "pat-001",
) -> PatientRecord:
    return PatientRecord(
        organization_id=org,
        facility_id=fac,
        patient_id=pid,
        status="active",
        created_at=_now(),
    )


def _make_encounter(
    *,
    org: str = "org-1",
    fac: str = "fac-1",
    pid: str = "pat-001",
    eid: str = "enc-001",
    version: int = 1,
) -> EncounterRecord:
    return EncounterRecord(
        organization_id=org,
        facility_id=fac,
        patient_id=pid,
        encounter_id=eid,
        status="active",
        admitted_at=_now(),
        created_at=_now(),
        version=version,
    )


def _make_clinical_data(
    *,
    org: str = "org-1",
    fac: str = "fac-1",
    pid: str = "pat-001",
    eid: str = "enc-001",
    item_id: str = "cd-001",
    code: str = "HEART_RATE",
    value: float = 80.0,
    revision: int = 1,
    sig: str = "",
) -> ClinicalDataItem:
    now = _now()
    return ClinicalDataItem(
        item_id=item_id,
        organization_id=org,
        facility_id=fac,
        patient_id=pid,
        encounter_id=eid,
        item_type="observation",
        code=code,
        value=value,
        unit="bpm",
        clinical_time=now,
        available_at=now,
        revision=revision,
        logical_signature=sig or f"sig-{item_id}",
    )


def _make_event(
    *,
    org: str = "org-1",
    fac: str = "fac-1",
    pid: str = "pat-001",
    eid: str = "enc-001",
    event_id: str = "evt-001",
    dedup_key: str = "dedup-001",
    version: int = 1,
    status: RiskEventStatus = RiskEventStatus.OPEN,
) -> RiskEvent:
    now = _now()
    return RiskEvent(
        event_id=event_id,
        organization_id=org,
        facility_id=fac,
        patient_id=pid,
        encounter_id=eid,
        dept_code="ICU",
        bed_code="B01",
        deduplication_key=dedup_key,
        source_finding_id="find-001",
        event_type="vital_sign_high",
        event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
        severity=AlertSeverity.HIGH,
        priority=Priority.P1,
        status=status,
        rule_id="RULE-001",
        rule_version="1.0",
        version=version,
        first_detected_at=now,
        last_evaluated_at=now,
        created_at=now,
        updated_at=now,
    )


def _make_task(
    *,
    org: str = "org-1",
    fac: str = "fac-1",
    pid: str = "pat-001",
    eid: str = "enc-001",
    event_id: str = "evt-001",
    task_id: str = "task-001",
    task_key: str = "task-key-001",
) -> ClinicalTask:
    now = _now()
    return ClinicalTask(
        task_id=task_id,
        task_key=task_key,
        organization_id=org,
        facility_id=fac,
        patient_id=pid,
        encounter_id=eid,
        event_id=event_id,
        episode_key="ep-001",
        task_type=TaskType.ACKNOWLEDGE_EVENT,
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
        title="Acknowledge event",
        description_code="ack_event",
        created_at=now,
    )


def _make_notification(
    *,
    org: str = "org-1",
    fac: str = "fac-1",
    nid: str = "notif-001",
    dedup_key: str = "notif-dedup-001",
    recipient: str = "actor-001",
) -> InAppNotification:
    now = _now()
    return InAppNotification(
        notification_id=nid,
        deduplication_key=dedup_key,
        organization_id=org,
        facility_id=fac,
        recipient_actor_id=recipient,
        notification_type=NotificationType.TASK_ASSIGNED,
        title_code="task_assigned",
        message_code="task_assigned_msg",
        status=NotificationStatus.UNREAD,
        created_at=now,
    )


def _make_receipt(
    *,
    org: str = "org-1",
    fac: str = "fac-1",
    pid: str = "pat-001",
    eid: str = "enc-001",
    finding_id: str = "find-001",
    event_id: str = "evt-001",
    receipt_id: str = "receipt-001",
) -> EventGenerationReceipt:
    now = _now()
    return EventGenerationReceipt(
        receipt_id=receipt_id,
        organization_id=org,
        facility_id=fac,
        patient_id=pid,
        encounter_id=eid,
        finding_id=finding_id,
        event_id=event_id,
        deduplication_key="dedup-001",
        episode_key="ep-001",
        original_action=EventGenerationAction.CREATE,
        original_reason=EventGenerationReason.NEW_EPISODE,
        event_version=1,
        processed_at=now,
    )


# ===========================================================================
# PatientRecord tests (3)
# ===========================================================================


class TestPatientRecord:
    async def test_save_and_find(self, session: AsyncSession) -> None:
        repo = PGPatientRecordRepository(session)
        patient = _make_patient()
        pid = await repo.save(patient)
        assert pid == "pat-001"
        found = await repo.find_by_id("org-1", "pat-001")
        assert found is not None
        assert found.patient_id == "pat-001"
        assert found.organization_id == "org-1"

    async def test_find_nonexistent(self, session: AsyncSession) -> None:
        repo = PGPatientRecordRepository(session)
        found = await repo.find_by_id("org-1", "nonexistent")
        assert found is None

    async def test_list_by_org(self, session: AsyncSession) -> None:
        repo = PGPatientRecordRepository(session)
        await repo.save(_make_patient(pid="pat-001"))
        await repo.save(_make_patient(pid="pat-002"))
        patients = await repo.list_by_org("org-1")
        ids = {p.patient_id for p in patients}
        assert "pat-001" in ids
        assert "pat-002" in ids


# ===========================================================================
# EncounterRecord tests (5)
# ===========================================================================


class TestEncounterRecord:
    async def test_save_and_find(self, session: AsyncSession) -> None:
        patient_repo = PGPatientRecordRepository(session)
        await patient_repo.save(_make_patient())

        repo = PGEncounterRecordRepository(session)
        enc = _make_encounter()
        eid = await repo.save(enc, expected_version=1)
        assert eid == "enc-001"
        found = await repo.find_by_id("org-1", "enc-001")
        assert found is not None
        assert found.encounter_id == "enc-001"

    async def test_optimistic_lock_conflict(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGLifecycleUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            patient_repo = PGPatientRecordRepository(uow.events._session)
            await patient_repo.save(_make_patient())
            enc_repo = PGEncounterRecordRepository(uow.events._session)
            enc = _make_encounter(version=1)
            await enc_repo.save(enc, expected_version=1)
            await uow.commit()

        async with factory() as uow:
            enc_repo = PGEncounterRecordRepository(uow.events._session)
            enc2 = _make_encounter(version=2)
            with pytest.raises(OptimisticLockError):
                await enc_repo.save(enc2, expected_version=0)

    async def test_list_by_patient(self, session: AsyncSession) -> None:
        patient_repo = PGPatientRecordRepository(session)
        await patient_repo.save(_make_patient())

        repo = PGEncounterRecordRepository(session)
        await repo.save(_make_encounter(eid="enc-001"), expected_version=1)
        await repo.save(_make_encounter(eid="enc-002"), expected_version=1)
        encs = await repo.list_by_patient("org-1", "pat-001")
        ids = {e.encounter_id for e in encs}
        assert "enc-001" in ids
        assert "enc-002" in ids

    async def test_organization_isolation(self, session: AsyncSession) -> None:
        patient_repo = PGPatientRecordRepository(session)
        await patient_repo.save(_make_patient(org="org-1"))
        await patient_repo.save(_make_patient(org="org-2", pid="pat-002"))

        repo = PGEncounterRecordRepository(session)
        await repo.save(_make_encounter(org="org-1", eid="enc-001"), expected_version=1)
        await repo.save(_make_encounter(org="org-2", eid="enc-002", pid="pat-002"), expected_version=1)

        encs_org1 = await repo.list_by_patient("org-1", "pat-001")
        assert len(encs_org1) == 1
        assert encs_org1[0].encounter_id == "enc-001"

    async def test_fk_requires_patient(self, session: AsyncSession) -> None:
        repo = PGEncounterRecordRepository(session)
        enc = _make_encounter(pid="nonexistent-patient")
        with pytest.raises(IntegrityError):
            await repo.save(enc, expected_version=1)
        await session.rollback()


# ===========================================================================
# ClinicalDataItem tests (6)
# ===========================================================================


class TestClinicalDataItem:
    async def _setup_prerequisites(
        self, session: AsyncSession, *, org: str = "org-1", pid: str = "pat-001", eid: str = "enc-001"
    ) -> None:
        """Create patient and encounter records required by FK constraints."""
        patient_repo = PGPatientRecordRepository(session)
        await patient_repo.save(_make_patient(org=org, pid=pid))
        enc_repo = PGEncounterRecordRepository(session)
        await enc_repo.save(_make_encounter(org=org, pid=pid, eid=eid), expected_version=1)

    async def test_save_and_find(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        item = _make_clinical_data()
        item_id = await repo.save(item)
        assert item_id == "cd-001"
        found = await repo.find_by_id("org-1", "cd-001")
        assert found is not None
        assert found.code == "HEART_RATE"
        assert found.value == 80.0

    async def test_list_by_encounter(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        await repo.save(_make_clinical_data(item_id="cd-001", code="HEART_RATE", value=80.0))
        await repo.save(_make_clinical_data(item_id="cd-002", code="SPO2", value=98.0))
        items = await repo.list_by_encounter("org-1", "enc-001")
        assert len(items) == 2

    async def test_find_latest_by_code(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        await repo.save(_make_clinical_data(item_id="cd-001", code="HEART_RATE", value=80.0, revision=1, sig="sig-hr"))
        await repo.save(_make_clinical_data(item_id="cd-002", code="HEART_RATE", value=85.0, revision=2, sig="sig-hr"))
        latest = await repo.find_latest_by_code("org-1", "enc-001", "HEART_RATE")
        assert latest is not None
        assert latest.value == 85.0
        assert latest.revision == 2

    async def test_count_by_encounter(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        await repo.save(_make_clinical_data(item_id="cd-001"))
        await repo.save(_make_clinical_data(item_id="cd-002", code="SPO2"))
        count = await repo.count_by_encounter("org-1", "enc-001")
        assert count == 2

    async def test_string_value(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        item = _make_clinical_data(item_id="cd-str", code="RESPIRATORY_SUPPORT", value="high_flow")
        await repo.save(item)
        found = await repo.find_by_id("org-1", "cd-str")
        assert found is not None
        assert found.value == "high_flow"

    async def test_find_by_logical_signature(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        await repo.save(_make_clinical_data(item_id="cd-001", revision=1, sig="sig-hr"))
        await repo.save(_make_clinical_data(item_id="cd-002", revision=2, sig="sig-hr"))
        items = await repo.find_by_logical_signature("org-1", "sig-hr")
        assert len(items) == 2
        assert items[0].revision == 1
        assert items[1].revision == 2


# ===========================================================================
# RiskEvent tests (7)
# ===========================================================================


class TestRiskEvent:
    async def test_save_and_find(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        event = _make_event()
        eid = await repo.save(event, expected_version=0)
        assert eid == "evt-001"
        found = await repo.find_by_id("evt-001")
        assert found is not None
        assert found.event_id == "evt-001"

    async def test_deduplication_returns_existing(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        event1 = _make_event(event_id="evt-001", dedup_key="dedup-001")
        await repo.save(event1, expected_version=0)

        event2 = _make_event(event_id="evt-002", dedup_key="dedup-001")
        eid = await repo.save(event2, expected_version=0)
        assert eid == "evt-001"

    async def test_optimistic_lock_conflict(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGLifecycleUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            await uow.events.save(_make_event(version=1), expected_version=0)
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(OptimisticLockError):
                await uow.events.save(_make_event(version=2), expected_version=0)

    async def test_list_active_filters_terminal(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        await repo.save(_make_event(event_id="evt-001", status=RiskEventStatus.OPEN), expected_version=0)
        await repo.save(_make_event(event_id="evt-002", status=RiskEventStatus.RESOLVED), expected_version=0)

        active = await repo.list_active("org-1")
        assert len(active) == 1
        assert active[0].event_id == "evt-001"

    async def test_organization_isolation(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        await repo.save(_make_event(event_id="evt-001", org="org-1"), expected_version=0)
        await repo.save(_make_event(event_id="evt-002", org="org-2"), expected_version=0)

        events_org1 = await repo.list_active("org-1")
        assert len(events_org1) == 1
        events_org2 = await repo.list_active("org-2")
        assert len(events_org2) == 1

    async def test_find_active_by_patient(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        await repo.save(_make_event(event_id="evt-001", pid="pat-001"), expected_version=0)
        await repo.save(_make_event(event_id="evt-002", pid="pat-002"), expected_version=0)
        events = await repo.find_active_by_patient("org-1", "pat-001")
        assert len(events) == 1
        assert events[0].patient_id == "pat-001"

    async def test_exists_by_deduplication_key(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        await repo.save(_make_event(event_id="evt-001", dedup_key="dedup-001"), expected_version=0)
        found = await repo.exists_by_deduplication_key("org-1", "dedup-001")
        assert found is not None
        not_found = await repo.exists_by_deduplication_key("org-1", "dedup-nonexistent")
        assert not_found is None


# ===========================================================================
# EventGenerationReceipt tests (3)
# ===========================================================================


class TestEventGenerationReceipt:
    async def test_save_and_find(self, session: AsyncSession) -> None:
        repo = PGEventGenerationReceiptRepository(session)
        receipt = _make_receipt()
        await repo.save(receipt)
        found = await repo.find_by_finding_id("org-1", "find-001")
        assert found is not None
        assert found.receipt_id == "receipt-001"

    async def test_duplicate_raises_error(self, session: AsyncSession) -> None:
        repo = PGEventGenerationReceiptRepository(session)
        await repo.save(_make_receipt())
        with pytest.raises(DuplicateReceiptError):
            await repo.save(_make_receipt(receipt_id="receipt-002"))

    async def test_find_nonexistent(self, session: AsyncSession) -> None:
        repo = PGEventGenerationReceiptRepository(session)
        found = await repo.find_by_finding_id("org-1", "nonexistent")
        assert found is None


# ===========================================================================
# ClinicalTask tests (5)
# ===========================================================================


class TestClinicalTask:
    async def test_save_and_find(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        task = _make_task()
        tid = await repo.save(task)
        assert tid == "task-001"
        found = await repo.find_by_id("task-001")
        assert found is not None
        assert found.task_key == "task-key-001"

    async def test_idempotent_by_task_key(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        await repo.save(_make_task(task_id="task-001", task_key="key-001"))
        tid = await repo.save(_make_task(task_id="task-002", task_key="key-001"))
        assert tid == "task-001"

    async def test_find_by_task_key(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        await repo.save(_make_task())
        found = await repo.find_by_task_key("task-key-001")
        assert found is not None

    async def test_count_by_status(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        await repo.save(_make_task(task_id="t1", task_key="k1"))
        await repo.save(_make_task(task_id="t2", task_key="k2"))
        counts = await repo.count_by_status("org-1")
        assert counts.get("pending", 0) == 2

    async def test_list_tasks(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        await repo.save(_make_task(task_id="t1", task_key="k1"))
        await repo.save(_make_task(task_id="t2", task_key="k2"))
        tasks = await repo.list_tasks("org-1")
        assert len(tasks) == 2


# ===========================================================================
# InAppNotification tests (4)
# ===========================================================================


class TestInAppNotification:
    async def test_save_and_find(self, session: AsyncSession) -> None:
        repo = PGInAppNotificationRepository(session)
        notif = _make_notification()
        nid = await repo.save(notif)
        assert nid == "notif-001"
        found = await repo.find_by_id("notif-001")
        assert found is not None

    async def test_duplicate_dedup_key_raises(self, session: AsyncSession) -> None:
        repo = PGInAppNotificationRepository(session)
        await repo.save(_make_notification())
        with pytest.raises(DuplicateNotificationError):
            await repo.save(_make_notification(nid="notif-002", dedup_key="notif-dedup-001"))

    async def test_count_unread(self, session: AsyncSession) -> None:
        repo = PGInAppNotificationRepository(session)
        await repo.save(_make_notification())
        count = await repo.count_unread("org-1", "actor-001")
        assert count == 1

    async def test_list_by_recipient(self, session: AsyncSession) -> None:
        repo = PGInAppNotificationRepository(session)
        await repo.save(_make_notification())
        notifs = await repo.list_by_recipient("org-1", "actor-001")
        assert len(notifs) >= 1


# ===========================================================================
# EventHistory tests (3)
# ===========================================================================


class TestEventHistory:
    async def test_append_and_list(self, session: AsyncSession) -> None:
        event_repo = PGRiskEventRepository(session)
        await event_repo.save(_make_event(), expected_version=0)

        repo = PGEventHistoryRepository(session)
        ack = EventAcknowledgement(
            ack_id="ack-001",
            event_id="evt-001",
            acknowledged_by="actor-001",
            acknowledged_at=_now(),
        )
        await repo.append_acknowledgement(ack)
        history = await repo.list_by_event("evt-001")
        assert len(history["acknowledgements"]) == 1

    async def test_append_multiple_types(self, session: AsyncSession) -> None:
        event_repo = PGRiskEventRepository(session)
        await event_repo.save(_make_event(), expected_version=0)

        repo = PGEventHistoryRepository(session)
        ack = EventAcknowledgement(ack_id="ack-001", event_id="evt-001", acknowledged_by="a1", acknowledged_at=_now())
        action = EventAction(
            action_id="act-001",
            event_id="evt-001",
            action_type="assess",
            description="desc",
            performed_by="a1",
            performed_at=_now(),
        )
        await repo.append_acknowledgement(ack)
        await repo.append_action(action)
        history = await repo.list_by_event("evt-001")
        assert len(history["acknowledgements"]) == 1
        assert len(history["actions"]) == 1

    async def test_append_delivery(self, session: AsyncSession) -> None:
        event_repo = PGRiskEventRepository(session)
        await event_repo.save(_make_event(), expected_version=0)

        repo = PGEventHistoryRepository(session)
        delivery = DeliveryRecord(
            delivery_id="del-001",
            event_id="evt-001",
            channel="in_app",
            recipient_id="actor-001",
            recipient_role="nurse",
            status=DeliveryStatus.DELIVERED,
            created_at=_now(),
        )
        await repo.append_delivery(delivery)
        history = await repo.list_by_event("evt-001")
        assert len(history["deliveries"]) == 1


# ===========================================================================
# CommandLog tests (3)
# ===========================================================================


class TestCommandLog:
    async def test_try_acquire_and_get_result(self, session: AsyncSession) -> None:
        repo = PGCommandLogRepository(session)
        acquired = await repo.try_acquire("cmd-001", "evt-001")
        assert acquired is True
        result = await repo.get_result("cmd-001")
        assert result is not None

    async def test_try_acquire_duplicate(self, session: AsyncSession) -> None:
        repo = PGCommandLogRepository(session)
        await repo.try_acquire("cmd-001", "evt-001")
        acquired = await repo.try_acquire("cmd-001", "evt-002")
        assert acquired is False

    async def test_record_and_get_result(self, session: AsyncSession) -> None:
        repo = PGCommandLogRepository(session)
        await repo.record("cmd-001", "evt-001")
        result = await repo.get_result("cmd-001")
        assert result == "evt-001"


# ===========================================================================
# UnitOfWork tests (5)
# ===========================================================================


class TestUnitOfWork:
    async def test_lifecycle_uow_commit(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGLifecycleUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            event = _make_event()
            await uow.events.save(event, expected_version=0)
            await uow.commit()

        async with factory() as uow:
            found = await uow.events.find_by_id("evt-001")
            assert found is not None

    async def test_lifecycle_uow_rollback(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGLifecycleUnitOfWorkFactory(session_factory)
        try:
            async with factory() as uow:
                event = _make_event(event_id="evt-rollback")
                await uow.events.save(event, expected_version=0)
                raise ValueError("force rollback")
        except ValueError:
            pass

        async with factory() as uow:
            found = await uow.events.find_by_id("evt-rollback")
            assert found is None

    async def test_full_uow_covers_all_repos(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGFullUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            event = _make_event()
            await uow.events.save(event, expected_version=0)
            task = _make_task()
            await uow.tasks.save(task)
            notif = _make_notification()
            await uow.notifications.save(notif)
            await uow.commit()

        async with factory() as uow:
            evt = await uow.events.find_by_id("evt-001")
            t = await uow.tasks.find_by_id("task-001")
            n = await uow.notifications.find_by_id("notif-001")
            assert evt is not None
            assert t is not None
            assert n is not None

    async def test_service_restart_persistence(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Simulate service restart: create data with one factory, read with another."""
        factory1 = PGLifecycleUnitOfWorkFactory(session_factory)
        async with factory1() as uow:
            await uow.events.save(_make_event(), expected_version=0)
            await uow.commit()

        factory2 = PGLifecycleUnitOfWorkFactory(session_factory)
        async with factory2() as uow:
            found = await uow.events.find_by_id("evt-001")
            assert found is not None
            assert found.severity == AlertSeverity.HIGH

    async def test_concurrent_optimistic_lock(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGLifecycleUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            await uow.events.save(_make_event(version=1), expected_version=0)
            await uow.commit()

        async with factory() as uow1:
            evt1 = await uow1.events.find_by_id("evt-001")
            assert evt1 is not None
            async with factory() as uow2:
                evt2 = _make_event(version=2, status=RiskEventStatus.ACKNOWLEDGED)
                await uow2.events.save(evt2, expected_version=1)
                await uow2.commit()

            updated = _make_event(version=2, status=RiskEventStatus.ASSESSING)
            with pytest.raises(OptimisticLockError):
                await uow1.events.save(updated, expected_version=1)


# ===========================================================================
# Idempotency tests (4)
# ===========================================================================


class TestIdempotency:
    async def test_duplicate_receipt_not_created(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGFullUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            await uow.receipts.save(_make_receipt())
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(DuplicateReceiptError):
                await uow.receipts.save(_make_receipt(receipt_id="receipt-002"))

    async def test_duplicate_task_not_created(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGFullUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            await uow.tasks.save(_make_task(task_id="t1", task_key="key-001"))
            await uow.commit()

        async with factory() as uow:
            tid = await uow.tasks.save(_make_task(task_id="t2", task_key="key-001"))
            assert tid == "t1"

    async def test_duplicate_notification_raises(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGFullUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            await uow.notifications.save(_make_notification())
            await uow.commit()

        async with factory() as uow:
            with pytest.raises(DuplicateNotificationError):
                await uow.notifications.save(_make_notification(nid="n2"))

    async def test_duplicate_event_dedup(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGLifecycleUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            await uow.events.save(_make_event(event_id="evt-001"), expected_version=0)
            await uow.commit()

        async with factory() as uow:
            eid = await uow.events.save(_make_event(event_id="evt-002"), expected_version=0)
            assert eid == "evt-001"


# ===========================================================================
# Unique constraint tests (3)
# ===========================================================================


class TestUniqueConstraints:
    async def test_receipt_unique_org_finding(self, session: AsyncSession) -> None:
        repo = PGEventGenerationReceiptRepository(session)
        await repo.save(_make_receipt())
        receipt2 = _make_receipt(receipt_id="receipt-002")
        with pytest.raises(DuplicateReceiptError):
            await repo.save(receipt2)

    async def test_task_unique_task_key(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        await repo.save(_make_task(task_id="t1", task_key="key-001"))
        tid = await repo.save(_make_task(task_id="t2", task_key="key-001"))
        assert tid == "t1"

    async def test_notification_unique_dedup_key(self, session: AsyncSession) -> None:
        repo = PGInAppNotificationRepository(session)
        await repo.save(_make_notification())
        with pytest.raises(DuplicateNotificationError):
            await repo.save(_make_notification(nid="n2"))


# ===========================================================================
# Foreign key constraint tests (1)
# ===========================================================================


class TestForeignKeyConstraints:
    async def test_encounter_requires_patient(self, session: AsyncSession) -> None:
        repo = PGEncounterRecordRepository(session)
        enc = _make_encounter(pid="nonexistent-patient")
        with pytest.raises((IntegrityError, Exception)):
            await repo.save(enc, expected_version=1)
        await session.rollback()

    async def test_clinical_data_requires_encounter(self, session: AsyncSession) -> None:
        repo = PGClinicalDataRepository(session)
        item = _make_clinical_data()
        with pytest.raises((IntegrityError, Exception)):
            await repo.save(item)
        await session.rollback()


# ===========================================================================
# Organization isolation tests (2)
# ===========================================================================


class TestOrganizationIsolation:
    async def test_events_isolated_by_org(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        await repo.save(_make_event(event_id="evt-001", org="org-1"), expected_version=0)
        await repo.save(_make_event(event_id="evt-002", org="org-2"), expected_version=0)

        active1 = await repo.list_active("org-1")
        active2 = await repo.list_active("org-2")
        assert len(active1) == 1
        assert len(active2) == 1
        assert active1[0].organization_id == "org-1"
        assert active2[0].organization_id == "org-2"

    async def test_tasks_isolated_by_org(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        await repo.save(_make_task(task_id="t1", task_key="k1", org="org-1"))
        await repo.save(_make_task(task_id="t2", task_key="k2", org="org-2"))

        tasks1 = await repo.list_tasks("org-1")
        tasks2 = await repo.list_tasks("org-2")
        assert len(tasks1) == 1
        assert len(tasks2) == 1


# ===========================================================================
# UoW edge cases (2)
# ===========================================================================


class TestUnitOfWorkEdgeCases:
    async def test_no_double_enter(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGLifecycleUnitOfWorkFactory(session_factory)
        uow = factory()
        async with uow:
            with pytest.raises(RuntimeError, match="不能重复进入"):
                async with uow:
                    pass

    async def test_no_double_commit(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        factory = PGLifecycleUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            await uow.commit()
            with pytest.raises(RuntimeError, match="不能重复 commit"):
                await uow.commit()


# ===========================================================================
# Extended ClinicalData tests (3)
# ===========================================================================


class TestClinicalDataExtended:
    async def _setup_prerequisites(self, session: AsyncSession) -> None:
        patient_repo = PGPatientRecordRepository(session)
        await patient_repo.save(_make_patient())
        enc_repo = PGEncounterRecordRepository(session)
        await enc_repo.save(_make_encounter(), expected_version=1)

    async def test_list_with_code_filter(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        await repo.save(_make_clinical_data(item_id="cd-001", code="HEART_RATE"))
        await repo.save(_make_clinical_data(item_id="cd-002", code="SPO2"))
        items = await repo.list_by_encounter("org-1", "enc-001", code="HEART_RATE")
        assert len(items) == 1
        assert items[0].code == "HEART_RATE"

    async def test_list_deduplicates_by_logical_signature(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        await repo.save(_make_clinical_data(item_id="cd-001", code="HR", value=80.0, revision=1, sig="sig-hr"))
        await repo.save(_make_clinical_data(item_id="cd-002", code="HR", value=85.0, revision=2, sig="sig-hr"))
        items = await repo.list_by_encounter("org-1", "enc-001", include_history=False)
        assert len(items) == 1
        assert items[0].revision == 2

    async def test_list_with_include_history(self, session: AsyncSession) -> None:
        await self._setup_prerequisites(session)
        repo = PGClinicalDataRepository(session)
        await repo.save(_make_clinical_data(item_id="cd-001", code="HR", value=80.0, revision=1, sig="sig-hr"))
        await repo.save(_make_clinical_data(item_id="cd-002", code="HR", value=85.0, revision=2, sig="sig-hr"))
        items = await repo.list_by_encounter("org-1", "enc-001", include_history=True)
        assert len(items) == 2


# ===========================================================================
# Extended Encounter tests (2)
# ===========================================================================


class TestEncounterExtended:
    async def test_find_nonexistent(self, session: AsyncSession) -> None:
        repo = PGEncounterRecordRepository(session)
        found = await repo.find_by_id("org-1", "nonexistent")
        assert found is None

    async def test_multiple_encounters_per_patient(self, session: AsyncSession) -> None:
        patient_repo = PGPatientRecordRepository(session)
        await patient_repo.save(_make_patient())

        repo = PGEncounterRecordRepository(session)
        await repo.save(_make_encounter(eid="enc-001"), expected_version=1)
        await repo.save(_make_encounter(eid="enc-002"), expected_version=1)
        await repo.save(_make_encounter(eid="enc-003"), expected_version=1)
        encs = await repo.list_by_patient("org-1", "pat-001")
        assert len(encs) == 3


# ===========================================================================
# Extended RiskEvent tests (2)
# ===========================================================================


class TestRiskEventExtended:
    async def test_find_by_encounter(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        await repo.save(_make_event(event_id="evt-001", eid="enc-001"), expected_version=0)
        await repo.save(_make_event(event_id="evt-002", eid="enc-002"), expected_version=0)
        events = await repo.find_by_encounter("org-1", "enc-001")
        assert len(events) == 1

    async def test_find_by_deduplication_key_includes_resolved(self, session: AsyncSession) -> None:
        repo = PGRiskEventRepository(session)
        await repo.save(
            _make_event(event_id="evt-001", dedup_key="dedup-001", status=RiskEventStatus.RESOLVED),
            expected_version=0,
        )
        found = await repo.find_by_deduplication_key("org-1", "dedup-001")
        assert found is not None
        assert found.event_id == "evt-001"


# ===========================================================================
# Extended Notification tests (1)
# ===========================================================================


class TestNotificationExtended:
    async def test_find_by_dedup_key(self, session: AsyncSession) -> None:
        repo = PGInAppNotificationRepository(session)
        await repo.save(_make_notification())
        found = await repo.find_by_dedup_key("notif-dedup-001")
        assert found is not None
        assert found.notification_id == "notif-001"


# ===========================================================================
# Extended Task tests (2)
# ===========================================================================


class TestTaskExtended:
    async def test_find_open_by_event(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        await repo.save(_make_task(task_id="t1", task_key="k1", event_id="evt-001"))
        await repo.save(_make_task(task_id="t2", task_key="k2", event_id="evt-002"))
        tasks = await repo.find_open_by_event("org-1", "evt-001")
        assert len(tasks) == 1
        assert tasks[0].task_id == "t1"

    async def test_find_by_assignee(self, session: AsyncSession) -> None:
        repo = PGClinicalTaskRepository(session)
        task = _make_task(task_id="t1", task_key="k1")
        task = task.model_copy(update={"assigned_actor_id": "nurse-001"})
        await repo.save(task)
        tasks = await repo.find_by_assignee("org-1", "nurse-001")
        assert len(tasks) == 1


# ===========================================================================
# Full chain persistence test (1)
# ===========================================================================


class TestFullChainPersistence:
    async def test_patient_encounter_clinical_data_event_receipt_task_notification(
        self, session_factory: async_sessionmaker[AsyncSession]
    ) -> None:
        """Full chain: patient → encounter → clinical data → event → receipt → task → notification.

        All writes in one transaction, readable from new instance.
        """
        factory = PGFullUnitOfWorkFactory(session_factory)
        async with factory() as uow:
            # 1. Patient
            patient = _make_patient()
            patient_repo = PGPatientRecordRepository(uow.events._session)  # type: ignore[attr-defined]
            await patient_repo.save(patient)

            # 2. Encounter
            enc_repo = PGEncounterRecordRepository(uow.events._session)  # type: ignore[attr-defined]
            await enc_repo.save(_make_encounter(), expected_version=1)

            # 3. Clinical data
            cd_repo = PGClinicalDataRepository(uow.events._session)  # type: ignore[attr-defined]
            await cd_repo.save(_make_clinical_data())

            # 4. Event
            await uow.events.save(_make_event(), expected_version=0)

            # 5. Receipt
            await uow.receipts.save(_make_receipt())

            # 6. Task
            await uow.tasks.save(_make_task())

            # 7. Notification
            await uow.notifications.save(_make_notification())

            await uow.commit()

        # Verify all from new instance
        async with factory() as uow:
            evt = await uow.events.find_by_id("evt-001")
            assert evt is not None
            receipt = await uow.receipts.find_by_finding_id("org-1", "find-001")
            assert receipt is not None
            task = await uow.tasks.find_by_id("task-001")
            assert task is not None
            notif = await uow.notifications.find_by_id("notif-001")
            assert notif is not None

        # Verify patient/encounter/clinical data from standalone repos
        async with session_factory() as sess:
            patient_repo = PGPatientRecordRepository(sess)
            p = await patient_repo.find_by_id("org-1", "pat-001")
            assert p is not None

            enc_repo = PGEncounterRecordRepository(sess)
            e = await enc_repo.find_by_id("org-1", "enc-001")
            assert e is not None

            cd_repo = PGClinicalDataRepository(sess)
            items = await cd_repo.list_by_encounter("org-1", "enc-001")
            assert len(items) >= 1


# ===========================================================================
# Receipt organization isolation (1)
# ===========================================================================


class TestReceiptIsolation:
    async def test_different_org_same_finding_allowed(self, session: AsyncSession) -> None:
        repo = PGEventGenerationReceiptRepository(session)
        await repo.save(_make_receipt(org="org-1"))
        # Same finding_id but different org should be allowed
        r2 = _make_receipt(org="org-2", pid="pat-002", receipt_id="receipt-002")
        await repo.save(r2)
        found1 = await repo.find_by_finding_id("org-1", "find-001")
        found2 = await repo.find_by_finding_id("org-2", "find-001")
        assert found1 is not None
        assert found2 is not None


# ===========================================================================
# EventHistory empty (1)
# ===========================================================================


class TestEventHistoryExtended:
    async def test_list_empty_history(self, session: AsyncSession) -> None:
        repo = PGEventHistoryRepository(session)
        history = await repo.list_by_event("nonexistent")
        assert len(history["acknowledgements"]) == 0
        assert len(history["actions"]) == 0
        assert len(history["reviews"]) == 0


# ===========================================================================
# Patient find cross-org (1)
# ===========================================================================


class TestPatientExtended:
    async def test_cross_org_returns_none(self, session: AsyncSession) -> None:
        repo = PGPatientRecordRepository(session)
        await repo.save(_make_patient(org="org-1"))
        found = await repo.find_by_id("org-2", "pat-001")
        assert found is None
