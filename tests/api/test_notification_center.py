"""Notification center API tests.

Tests cover:
1. API identity isolation
2. Client-forged organization_id/actor_id rejected
3. Unauthenticated 401
4. Other user's notifications return 404
5. List filtering, sorting, pagination
6. Unread count
7. Read idempotency
8. Acknowledge idempotency
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app


@pytest.fixture(autouse=True)
def _demo_mode():
    """Enable demo mode for all tests."""
    os.environ["CCALERT_DEMO_MODE"] = "true"
    yield
    os.environ.pop("CCALERT_DEMO_MODE", None)


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app) -> AsyncClient:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
def state(app):
    return app.state.app_state


async def _create_notification(
    state,
    *,
    org="org-demo",
    actor="demo-clinician-001",
    status_val="unread",
    ntype="task_assigned",
):
    """Helper to create a notification in state."""
    from datetime import UTC, datetime

    from ccalert.domain.notification import InAppNotification

    n = InAppNotification(
        notification_id=f"test-notif-{actor}-{ntype}",
        deduplication_key=f"dedup:{actor}:{ntype}:{status_val}",
        organization_id=org,
        facility_id="fac-demo",
        recipient_actor_id=actor,
        recipient_role="nurse",
        event_id="evt-001",
        task_id="task-001",
        notification_type=ntype,
        severity="warning",
        title_code="notification.task_assigned",
        message_code="notification.task_assigned.message",
        message_params={"task_title": "测试任务"},
        status=status_val,
        created_at=datetime.now(tz=UTC),
    )
    await state.notification_repo.save(n)
    return n


# ---------------------------------------------------------------------------
# 1. Unauthenticated 401
# ---------------------------------------------------------------------------


class TestUnauthenticated:
    async def test_list_notifications_401(self, client):
        """Without demo mode headers, should get 401."""
        os.environ.pop("CCALERT_DEMO_MODE", None)
        resp = await client.get("/api/v1/notifications")
        assert resp.status_code == 401

    async def test_unread_count_401(self, client):
        os.environ.pop("CCALERT_DEMO_MODE", None)
        resp = await client.get("/api/v1/notifications/unread-count")
        assert resp.status_code == 401

    async def test_mark_read_401(self, client):
        os.environ.pop("CCALERT_DEMO_MODE", None)
        resp = await client.post("/api/v1/notifications/any-id/read")
        assert resp.status_code == 401

    async def test_acknowledge_401(self, client):
        os.environ.pop("CCALERT_DEMO_MODE", None)
        resp = await client.post("/api/v1/notifications/any-id/acknowledge")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# 2. Identity isolation: client cannot forge org/actor
# ---------------------------------------------------------------------------


class TestIdentityIsolation:
    async def test_list_ignores_query_params(self, client, state):
        """Query params for org/actor are ignored; CurrentActor is used."""
        await _create_notification(state, actor="demo-clinician-001")
        # Try to access as different user via query params (should be ignored)
        resp = await client.get(
            "/api/v1/notifications",
            params={"organization_id": "evil-org", "actor_id": "evil-user"},
        )
        assert resp.status_code == 200
        data = resp.json()
        # Should return notifications for demo user, not evil user
        assert len(data["notifications"]) >= 1

    async def test_unread_count_uses_current_actor(self, client, state):
        await _create_notification(state, actor="demo-clinician-001")
        resp = await client.get(
            "/api/v1/notifications/unread-count",
            params={"organization_id": "evil-org", "actor_id": "evil-user"},
        )
        assert resp.status_code == 200
        assert resp.json()["unread_count"] >= 1


# ---------------------------------------------------------------------------
# 3. Other user's notification returns 404
# ---------------------------------------------------------------------------


class TestOtherUserNotifications:
    async def test_read_other_user_notification_404(self, client, state):
        n = await _create_notification(state, actor="other-user-123")
        resp = await client.post(f"/api/v1/notifications/{n.notification_id}/read")
        assert resp.status_code == 404

    async def test_acknowledge_other_user_notification_404(self, client, state):
        n = await _create_notification(state, actor="other-user-123")
        resp = await client.post(f"/api/v1/notifications/{n.notification_id}/acknowledge")
        assert resp.status_code == 404

    async def test_read_nonexistent_404(self, client):
        resp = await client.post("/api/v1/notifications/nonexistent-id/read")
        assert resp.status_code == 404

    async def test_acknowledge_nonexistent_404(self, client):
        resp = await client.post("/api/v1/notifications/nonexistent-id/acknowledge")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# 4. List filtering, sorting, pagination
# ---------------------------------------------------------------------------


class TestListNotifications:
    async def test_list_empty(self, client):
        resp = await client.get("/api/v1/notifications")
        assert resp.status_code == 200
        data = resp.json()
        assert data["notifications"] == []
        assert data["total_count"] == 0

    async def test_list_with_notifications(self, client, state):
        await _create_notification(state, ntype="task_assigned")
        await _create_notification(state, ntype="task_overdue")
        resp = await client.get("/api/v1/notifications")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["notifications"]) == 2

    async def test_filter_by_status(self, client, state):
        await _create_notification(state, status_val="unread", ntype="task_assigned")
        await _create_notification(state, status_val="read", ntype="task_overdue")
        resp = await client.get("/api/v1/notifications", params={"status": "unread"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["notifications"]) == 1
        assert data["notifications"][0]["status"] == "unread"

    async def test_filter_by_type(self, client, state):
        await _create_notification(state, ntype="task_assigned")
        await _create_notification(state, ntype="task_overdue")
        resp = await client.get("/api/v1/notifications", params={"notification_type": "task_assigned"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["notifications"]) == 1

    async def test_filter_by_severity(self, client, state):
        await _create_notification(state, ntype="task_assigned")
        resp = await client.get("/api/v1/notifications", params={"severity": "warning"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["notifications"]) == 1

    async def test_sorting_created_at_desc(self, client, state):
        """Notifications should be sorted by created_at DESC."""
        from ccalert.domain.enums import NotificationType
        from ccalert.domain.notification import InAppNotification

        n1 = InAppNotification(
            notification_id="old-notif",
            deduplication_key="dedup-old",
            organization_id="org-demo",
            facility_id="fac-demo",
            recipient_actor_id="demo-clinician-001",
            notification_type=NotificationType.TASK_ASSIGNED,
            severity="info",
            title_code="t1",
            message_code="m1",
            created_at=datetime(2025, 1, 1, tzinfo=UTC),
        )
        n2 = InAppNotification(
            notification_id="new-notif",
            deduplication_key="dedup-new",
            organization_id="org-demo",
            facility_id="fac-demo",
            recipient_actor_id="demo-clinician-001",
            notification_type=NotificationType.TASK_OVERDUE,
            severity="critical",
            title_code="t2",
            message_code="m2",
            created_at=datetime(2025, 6, 1, tzinfo=UTC),
        )
        await state.notification_repo.save(n1)
        await state.notification_repo.save(n2)

        resp = await client.get("/api/v1/notifications")
        data = resp.json()
        assert data["notifications"][0]["notification_id"] == "new-notif"
        assert data["notifications"][1]["notification_id"] == "old-notif"

    async def test_pagination_limit(self, client, state):
        """Limit parameter is respected."""
        from datetime import UTC, datetime

        from ccalert.domain.notification import InAppNotification

        for i in range(5):
            n = InAppNotification(
                notification_id=f"page-notif-{i}",
                deduplication_key=f"dedup-page-{i}",
                organization_id="org-demo",
                facility_id="fac-demo",
                recipient_actor_id="demo-clinician-001",
                notification_type="task_assigned",
                severity="info",
                title_code="t",
                message_code="m",
                created_at=datetime.now(tz=UTC),
            )
            await state.notification_repo.save(n)

        resp = await client.get("/api/v1/notifications", params={"limit": 2})
        data = resp.json()
        assert len(data["notifications"]) == 2
        assert data["next_cursor"] is not None


# ---------------------------------------------------------------------------
# 5. Unread count
# ---------------------------------------------------------------------------


class TestUnreadCount:
    async def test_unread_count_zero(self, client):
        resp = await client.get("/api/v1/notifications/unread-count")
        assert resp.status_code == 200
        assert resp.json()["unread_count"] == 0

    async def test_unread_count_with_unread(self, client, state):
        await _create_notification(state, status_val="unread")
        resp = await client.get("/api/v1/notifications/unread-count")
        assert resp.status_code == 200
        assert resp.json()["unread_count"] == 1

    async def test_unread_count_excludes_read(self, client, state):
        await _create_notification(state, status_val="read")
        resp = await client.get("/api/v1/notifications/unread-count")
        assert resp.status_code == 200
        assert resp.json()["unread_count"] == 0


# ---------------------------------------------------------------------------
# 6. Read idempotency
# ---------------------------------------------------------------------------


class TestReadIdempotency:
    async def test_mark_read_success(self, client, state):
        n = await _create_notification(state)
        resp = await client.post(f"/api/v1/notifications/{n.notification_id}/read")
        assert resp.status_code == 200
        assert resp.json()["status"] == "read"
        assert resp.json()["read_at"] is not None

    async def test_mark_read_idempotent(self, client, state):
        n = await _create_notification(state)
        resp1 = await client.post(f"/api/v1/notifications/{n.notification_id}/read")
        assert resp1.status_code == 200
        resp2 = await client.post(f"/api/v1/notifications/{n.notification_id}/read")
        assert resp2.status_code == 200
        assert resp2.json()["status"] == "read"


# ---------------------------------------------------------------------------
# 7. Acknowledge idempotency
# ---------------------------------------------------------------------------


class TestAcknowledgeIdempotency:
    async def test_acknowledge_success(self, client, state):
        n = await _create_notification(state)
        resp = await client.post(f"/api/v1/notifications/{n.notification_id}/acknowledge")
        assert resp.status_code == 200
        assert resp.json()["status"] == "acknowledged"
        assert resp.json()["acknowledged_at"] is not None

    async def test_acknowledge_idempotent(self, client, state):
        n = await _create_notification(state)
        resp1 = await client.post(f"/api/v1/notifications/{n.notification_id}/acknowledge")
        assert resp1.status_code == 200
        resp2 = await client.post(f"/api/v1/notifications/{n.notification_id}/acknowledge")
        assert resp2.status_code == 200
        assert resp2.json()["status"] == "acknowledged"


# ---------------------------------------------------------------------------
# 8. DTO contract: no internal fields leaked
# ---------------------------------------------------------------------------


class TestDTOContract:
    async def test_notification_dto_fields(self, client, state):
        """NotificationDTO should contain expected fields and nothing extra."""
        await _create_notification(state)
        resp = await client.get("/api/v1/notifications")
        data = resp.json()
        assert len(data["notifications"]) == 1
        notif = data["notifications"][0]
        expected_keys = {
            "notification_id",
            "notification_type",
            "severity",
            "title_code",
            "message_code",
            "message_params",
            "status",
            "created_at",
            "read_at",
            "acknowledged_at",
            "event_id",
            "task_id",
            "correlation_id",
            "deduplication_key",
            "organization_id",
            "facility_id",
            "recipient_actor_id",
            "recipient_role",
        }
        assert set(notif.keys()) == expected_keys

    async def test_no_exposed_fields(self, client, state):
        """Response should not contain internal DB fields."""
        await _create_notification(state)
        resp = await client.get("/api/v1/notifications")
        notif = resp.json()["notifications"][0]
        # Should not have internal fields
        for field in ["_sa_instance_state", "internal_id", "password", "token"]:
            assert field not in notif
