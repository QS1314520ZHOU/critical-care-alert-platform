"""Tests for AuditService."""

from __future__ import annotations

import pytest

from ccalert.application.audit_service import AuditService
from ccalert.domain.audit import AuditAction, AuditResource
from ccalert.infra.memory_audit_repository import MemoryAuditRepository


@pytest.fixture
def audit_repo() -> MemoryAuditRepository:
    return MemoryAuditRepository()


@pytest.fixture
def audit_service(audit_repo: MemoryAuditRepository) -> AuditService:
    return AuditService(audit_repo=audit_repo)


class TestAuditServiceRecord:
    """Test AuditService.record() method."""

    async def test_record_creates_audit_event(
        self, audit_service: AuditService, audit_repo: MemoryAuditRepository
    ) -> None:
        event = await audit_service.record(
            actor_id="user-001",
            organization_id="org-001",
            action=AuditAction.CREATE,
            resource=AuditResource.RISK_EVENT,
            resource_id="event-001",
            detail="Created risk event",
        )
        assert event.audit_id
        assert event.actor_id == "user-001"
        assert event.organization_id == "org-001"
        assert event.action == AuditAction.CREATE
        assert event.resource == AuditResource.RISK_EVENT
        assert event.resource_id == "event-001"
        assert event.detail == "Created risk event"
        # Verify it was persisted
        found = await audit_repo.find_by_id(event.audit_id)
        assert found is not None
        assert found.audit_id == event.audit_id

    async def test_record_with_correlation_id(self, audit_service: AuditService) -> None:
        event = await audit_service.record(
            actor_id="user-001",
            organization_id="org-001",
            action=AuditAction.UPDATE,
            resource=AuditResource.CLINICAL_TASK,
            resource_id="task-001",
            correlation_id="corr-123",
            ip_address="192.168.1.1",
            user_agent="Mozilla/5.0",
        )
        assert event.correlation_id == "corr-123"
        assert event.ip_address == "192.168.1.1"
        assert event.user_agent == "Mozilla/5.0"

    async def test_record_with_changes(self, audit_service: AuditService) -> None:
        event = await audit_service.record(
            actor_id="user-001",
            organization_id="org-001",
            action=AuditAction.UPDATE,
            resource=AuditResource.RISK_EVENT,
            resource_id="event-001",
            before_state="open",
            after_state="acknowledged",
            changes={"status": "open -> acknowledged"},
        )
        assert event.before_state == "open"
        assert event.after_state == "acknowledged"
        assert event.changes == {"status": "open -> acknowledged"}


class TestAuditServiceLifecycle:
    """Test lifecycle-specific audit recording."""

    async def test_record_lifecycle_action(self, audit_service: AuditService) -> None:
        event = await audit_service.record_lifecycle_action(
            actor_id="user-001",
            organization_id="org-001",
            event_id="event-001",
            action="acknowledge",
            before_status="open",
            after_status="acknowledged",
            note="Reviewed by clinician",
            correlation_id="corr-456",
        )
        assert event.action == AuditAction.STATE_TRANSITION
        assert event.resource == AuditResource.RISK_EVENT
        assert event.resource_id == "event-001"
        assert event.before_state == "open"
        assert event.after_state == "acknowledged"
        assert event.changes["action"] == "acknowledge"
        assert event.changes["note"] == "Reviewed by clinician"

    async def test_record_lifecycle_action_no_note(self, audit_service: AuditService) -> None:
        event = await audit_service.record_lifecycle_action(
            actor_id="user-001",
            organization_id="org-001",
            event_id="event-001",
            action="acknowledge",
            before_status="open",
            after_status="acknowledged",
        )
        assert event.changes == {"action": "acknowledge"}


class TestAuditServiceTask:
    """Test task-specific audit recording."""

    async def test_record_task_action(self, audit_service: AuditService) -> None:
        event = await audit_service.record_task_action(
            actor_id="user-001",
            organization_id="org-001",
            task_id="task-001",
            action=AuditAction.ASSIGN,
            before_status="pending",
            after_status="assigned",
            detail="Assigned to nurse",
        )
        assert event.action == AuditAction.ASSIGN
        assert event.resource == AuditResource.CLINICAL_TASK
        assert event.resource_id == "task-001"


class TestAuditServiceCreate:
    """Test create audit recording."""

    async def test_record_create(self, audit_service: AuditService) -> None:
        event = await audit_service.record_create(
            actor_id="user-001",
            organization_id="org-001",
            resource=AuditResource.PATIENT_RECORD,
            resource_id="patient-001",
            detail="Created patient record",
        )
        assert event.action == AuditAction.CREATE
        assert event.resource == AuditResource.PATIENT_RECORD
        assert event.after_state == "created"


class TestAuditServicePersistence:
    """Test that audit events are properly persisted."""

    async def test_audit_events_are_append_only(
        self, audit_service: AuditService, audit_repo: MemoryAuditRepository
    ) -> None:
        # Create multiple events
        for i in range(3):
            await audit_service.record(
                actor_id=f"user-{i:03d}",
                organization_id="org-001",
                action=AuditAction.READ,
                resource=AuditResource.RISK_EVENT,
            )

        # Verify all are persisted
        events = await audit_repo.list_by_org("org-001")
        assert len(events) == 3

    async def test_audit_org_isolation(self, audit_service: AuditService, audit_repo: MemoryAuditRepository) -> None:
        await audit_service.record(
            actor_id="user-001",
            organization_id="org-001",
            action=AuditAction.CREATE,
            resource=AuditResource.RISK_EVENT,
        )
        await audit_service.record(
            actor_id="user-002",
            organization_id="org-002",
            action=AuditAction.CREATE,
            resource=AuditResource.RISK_EVENT,
        )

        org1_events = await audit_repo.list_by_org("org-001")
        org2_events = await audit_repo.list_by_org("org-002")
        assert len(org1_events) == 1
        assert len(org2_events) == 1
        assert org1_events[0].organization_id == "org-001"
        assert org2_events[0].organization_id == "org-002"

    async def test_audit_count_by_org(self, audit_service: AuditService, audit_repo: MemoryAuditRepository) -> None:
        for _ in range(5):
            await audit_service.record(
                actor_id="user-001",
                organization_id="org-001",
                action=AuditAction.READ,
                resource=AuditResource.RISK_EVENT,
            )

        count = await audit_repo.count_by_org("org-001")
        assert count == 5
