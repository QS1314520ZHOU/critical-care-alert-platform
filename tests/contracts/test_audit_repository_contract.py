"""Contract tests for AuditRepository implementations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.domain.audit import AuditAction, AuditEvent, AuditResource, create_audit_event
from ccalert.infra.memory_audit_repository import MemoryAuditRepository


def _make_event(
    audit_id: str = "audit-001",
    org_id: str = "org-001",
    actor_id: str = "user-001",
    action: AuditAction = AuditAction.CREATE,
    resource: AuditResource = AuditResource.RISK_EVENT,
    timestamp: datetime | None = None,
) -> AuditEvent:
    return create_audit_event(
        audit_id=audit_id,
        actor_id=actor_id,
        organization_id=org_id,
        action=action,
        resource=resource,
    )


class TestMemoryAuditRepository:
    """Contract tests for MemoryAuditRepository."""

    @pytest.fixture
    def repo(self) -> MemoryAuditRepository:
        return MemoryAuditRepository()

    async def test_save_and_find_by_id(self, repo: MemoryAuditRepository) -> None:
        event = _make_event()
        await repo.save(event)
        found = await repo.find_by_id("audit-001")
        assert found is not None
        assert found.audit_id == "audit-001"

    async def test_find_nonexistent_returns_none(self, repo: MemoryAuditRepository) -> None:
        found = await repo.find_by_id("nonexistent")
        assert found is None

    async def test_list_by_org_filters_correctly(self, repo: MemoryAuditRepository) -> None:
        await repo.save(_make_event(audit_id="a1", org_id="org-001"))
        await repo.save(_make_event(audit_id="a2", org_id="org-002"))
        await repo.save(_make_event(audit_id="a3", org_id="org-001"))

        org1_events = await repo.list_by_org("org-001")
        assert len(org1_events) == 2
        org2_events = await repo.list_by_org("org-002")
        assert len(org2_events) == 1

    async def test_list_by_org_filters_by_actor(self, repo: MemoryAuditRepository) -> None:
        await repo.save(_make_event(audit_id="a1", actor_id="user-001"))
        await repo.save(_make_event(audit_id="a2", actor_id="user-002"))

        events = await repo.list_by_org("org-001", actor_id="user-001")
        assert len(events) == 1
        assert events[0].actor_id == "user-001"

    async def test_list_by_org_filters_by_resource(self, repo: MemoryAuditRepository) -> None:
        await repo.save(_make_event(audit_id="a1", resource=AuditResource.RISK_EVENT))
        await repo.save(_make_event(audit_id="a2", resource=AuditResource.CLINICAL_TASK))

        events = await repo.list_by_org("org-001", resource="risk_event")
        assert len(events) == 1

    async def test_list_by_org_filters_by_time(self, repo: MemoryAuditRepository) -> None:
        now = datetime.now(UTC)
        e1 = _make_event(audit_id="a1")
        e2 = _make_event(audit_id="a2")
        await repo.save(e1)
        await repo.save(e2)

        # Filter to only after now+1h should return nothing
        events = await repo.list_by_org("org-001", start_time=now + timedelta(hours=1))
        assert len(events) == 0

    async def test_list_by_org_cursor_pagination(self, repo: MemoryAuditRepository) -> None:
        for i in range(5):
            await repo.save(_make_event(audit_id=f"a{i:03d}"))

        first_page = await repo.list_by_org("org-001", limit=2)
        assert len(first_page) == 2
        # Use last item's audit_id as cursor
        cursor = first_page[-1].audit_id
        second_page = await repo.list_by_org("org-001", limit=2, cursor=cursor)
        assert len(second_page) == 2
        assert all(e.audit_id != cursor for e in second_page)

    async def test_count_by_org(self, repo: MemoryAuditRepository) -> None:
        for i in range(3):
            await repo.save(_make_event(audit_id=f"a{i:03d}"))

        count = await repo.count_by_org("org-001")
        assert count == 3

    async def test_count_by_org_empty(self, repo: MemoryAuditRepository) -> None:
        count = await repo.count_by_org("org-nonexistent")
        assert count == 0
