"""Tests for audit event domain model and repository."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ccalert.domain.audit import AuditAction, AuditEvent, AuditResource, create_audit_event
from ccalert.infra.memory_audit_repository import MemoryAuditRepository


def _now() -> datetime:
    return datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


# ---------------------------------------------------------------------------
# AuditEvent domain
# ---------------------------------------------------------------------------


class TestAuditEvent:
    def test_basic_creation(self):
        event = AuditEvent(
            audit_id="audit-1",
            timestamp=_now(),
            actor_id="user-1",
            organization_id="org-1",
            action=AuditAction.CREATE,
            resource=AuditResource.RISK_EVENT,
            resource_id="evt-1",
        )
        assert event.audit_id == "audit-1"
        assert event.action == AuditAction.CREATE

    def test_frozen(self):
        event = AuditEvent(
            audit_id="audit-1",
            timestamp=_now(),
            actor_id="user-1",
            organization_id="org-1",
            action=AuditAction.READ,
            resource=AuditResource.RISK_EVENT,
        )
        with pytest.raises(ValidationError):
            event.audit_id = "changed"  # type: ignore[misc]

    def test_empty_actor_rejected(self):
        with pytest.raises(ValidationError):
            AuditEvent(
                audit_id="audit-1",
                timestamp=_now(),
                actor_id="",
                organization_id="org-1",
                action=AuditAction.READ,
                resource=AuditResource.RISK_EVENT,
            )

    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError):
            AuditEvent(
                audit_id="audit-1",
                timestamp=datetime(2025, 6, 15, 8, 0, 0),
                actor_id="user-1",
                organization_id="org-1",
                action=AuditAction.READ,
                resource=AuditResource.RISK_EVENT,
            )

    def test_factory_function(self):
        event = create_audit_event(
            audit_id="audit-1",
            actor_id="user-1",
            organization_id="org-1",
            action=AuditAction.UPDATE,
            resource=AuditResource.CLINICAL_TASK,
            resource_id="task-1",
            before_state="pending",
            after_state="completed",
            changes={"status": "pending -> completed"},
        )
        assert event.timestamp.tzinfo is not None
        assert event.before_state == "pending"
        assert event.after_state == "completed"


# ---------------------------------------------------------------------------
# MemoryAuditRepository
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_audit_save_and_find():
    repo = MemoryAuditRepository()
    event = AuditEvent(
        audit_id="audit-1",
        timestamp=_now(),
        actor_id="user-1",
        organization_id="org-1",
        action=AuditAction.CREATE,
        resource=AuditResource.RISK_EVENT,
    )
    await repo.save(event)
    found = await repo.find_by_id("audit-1")
    assert found is not None
    assert found.actor_id == "user-1"


@pytest.mark.asyncio
async def test_audit_org_isolation():
    repo = MemoryAuditRepository()
    await repo.save(
        AuditEvent(
            audit_id="a1",
            timestamp=_now(),
            actor_id="u1",
            organization_id="org-1",
            action=AuditAction.READ,
            resource=AuditResource.RISK_EVENT,
        )
    )
    await repo.save(
        AuditEvent(
            audit_id="a2",
            timestamp=_now(),
            actor_id="u1",
            organization_id="org-2",
            action=AuditAction.READ,
            resource=AuditResource.RISK_EVENT,
        )
    )

    org1_events = await repo.list_by_org("org-1")
    assert len(org1_events) == 1
    assert org1_events[0].audit_id == "a1"

    org2_events = await repo.list_by_org("org-2")
    assert len(org2_events) == 1


@pytest.mark.asyncio
async def test_audit_filter_by_actor():
    repo = MemoryAuditRepository()
    now = _now()
    await repo.save(
        AuditEvent(
            audit_id="a1",
            timestamp=now,
            actor_id="user-1",
            organization_id="org-1",
            action=AuditAction.CREATE,
            resource=AuditResource.RISK_EVENT,
        )
    )
    await repo.save(
        AuditEvent(
            audit_id="a2",
            timestamp=now,
            actor_id="user-2",
            organization_id="org-1",
            action=AuditAction.CREATE,
            resource=AuditResource.RISK_EVENT,
        )
    )

    events = await repo.list_by_org("org-1", actor_id="user-1")
    assert len(events) == 1
    assert events[0].actor_id == "user-1"


@pytest.mark.asyncio
async def test_audit_filter_by_resource():
    repo = MemoryAuditRepository()
    now = _now()
    await repo.save(
        AuditEvent(
            audit_id="a1",
            timestamp=now,
            actor_id="u1",
            organization_id="org-1",
            action=AuditAction.READ,
            resource=AuditResource.RISK_EVENT,
        )
    )
    await repo.save(
        AuditEvent(
            audit_id="a2",
            timestamp=now,
            actor_id="u1",
            organization_id="org-1",
            action=AuditAction.READ,
            resource=AuditResource.CLINICAL_TASK,
        )
    )

    events = await repo.list_by_org("org-1", resource="risk_event")
    assert len(events) == 1


@pytest.mark.asyncio
async def test_audit_time_range_filter():
    repo = MemoryAuditRepository()
    t1 = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)
    t2 = datetime(2025, 6, 15, 12, 0, 0, tzinfo=UTC)
    t3 = datetime(2025, 6, 15, 16, 0, 0, tzinfo=UTC)

    await repo.save(
        AuditEvent(
            audit_id="a1",
            timestamp=t1,
            actor_id="u1",
            organization_id="org-1",
            action=AuditAction.READ,
            resource=AuditResource.RISK_EVENT,
        )
    )
    await repo.save(
        AuditEvent(
            audit_id="a2",
            timestamp=t2,
            actor_id="u1",
            organization_id="org-1",
            action=AuditAction.READ,
            resource=AuditResource.RISK_EVENT,
        )
    )
    await repo.save(
        AuditEvent(
            audit_id="a3",
            timestamp=t3,
            actor_id="u1",
            organization_id="org-1",
            action=AuditAction.READ,
            resource=AuditResource.RISK_EVENT,
        )
    )

    events = await repo.list_by_org("org-1", start_time=t2, end_time=t3)
    assert len(events) == 2

    events = await repo.list_by_org("org-1", end_time=t1)
    assert len(events) == 1


@pytest.mark.asyncio
async def test_audit_count():
    repo = MemoryAuditRepository()
    now = _now()
    for i in range(5):
        await repo.save(
            AuditEvent(
                audit_id=f"a{i}",
                timestamp=now,
                actor_id="u1",
                organization_id="org-1",
                action=AuditAction.READ,
                resource=AuditResource.RISK_EVENT,
            )
        )
    count = await repo.count_by_org("org-1")
    assert count == 5

    count_other = await repo.count_by_org("org-2")
    assert count_other == 0


@pytest.mark.asyncio
async def test_audit_cursor_pagination():
    repo = MemoryAuditRepository()
    now = _now()
    for i in range(5):
        await repo.save(
            AuditEvent(
                audit_id=f"a{i:03d}",
                timestamp=now,
                actor_id="u1",
                organization_id="org-1",
                action=AuditAction.READ,
                resource=AuditResource.RISK_EVENT,
            )
        )

    page1 = await repo.list_by_org("org-1", limit=2)
    assert len(page1) == 2

    page2 = await repo.list_by_org("org-1", limit=2, cursor=page1[-1].audit_id)
    assert len(page2) == 2
    assert page2[0].audit_id != page1[0].audit_id
