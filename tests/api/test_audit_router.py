"""Tests for Audit API Router."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app
from ccalert.domain.audit import AuditAction, AuditResource

DEMO_HEADERS_ORG_A = {
    "X-Demo-Actor-Id": "audit-admin-01",
    "X-Demo-Org-Id": "org-alpha",
    "X-Demo-Facility-Id": "fac-01",
    "X-Demo-Actor-Roles": "admin",
}

DEMO_HEADERS_ORG_B = {
    "X-Demo-Actor-Id": "audit-admin-02",
    "X-Demo-Org-Id": "org-beta",
    "X-Demo-Facility-Id": "fac-02",
    "X-Demo-Actor-Roles": "admin",
}


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_audit_list_and_details(client: AsyncClient, app):
    state = app.state.app_state
    # Record some audit events via AuditService
    audit_service = state.audit_service
    assert audit_service is not None

    event_1 = await audit_service.record(
        actor_id="doc-01",
        organization_id="org-alpha",
        action=AuditAction.CREATE,
        resource=AuditResource.RISK_EVENT,
        resource_id="evt-100",
        detail="Created risk event via evaluator",
    )
    event_2 = await audit_service.record(
        actor_id="doc-02",
        organization_id="org-alpha",
        action=AuditAction.UPDATE,
        resource=AuditResource.CLINICAL_TASK,
        resource_id="task-200",
        detail="Assigned clinical task",
    )

    # List all for org-alpha
    resp = await client.get("/api/v1/audit/events", headers=DEMO_HEADERS_ORG_A)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2
    items = data["items"]
    ids = [item["audit_id"] for item in items]
    assert event_1.audit_id in ids
    assert event_2.audit_id in ids

    # Filter by resource
    filter_resp = await client.get("/api/v1/audit/events?resource=risk_event", headers=DEMO_HEADERS_ORG_A)
    assert filter_resp.status_code == 200
    filter_data = filter_resp.json()
    assert all(item["resource"] == "risk_event" for item in filter_data["items"])
    assert any(item["audit_id"] == event_1.audit_id for item in filter_data["items"])

    # Detail
    detail_resp = await client.get(f"/api/v1/audit/events/{event_1.audit_id}", headers=DEMO_HEADERS_ORG_A)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["audit_id"] == event_1.audit_id
    assert detail["actor_id"] == "doc-01"
    assert detail["resource"] == "risk_event"


@pytest.mark.asyncio
async def test_audit_cross_org_isolation(client: AsyncClient, app):
    state = app.state.app_state
    audit_service = state.audit_service
    assert audit_service is not None

    event_a = await audit_service.record(
        actor_id="doc-a",
        organization_id="org-alpha",
        action=AuditAction.READ,
        resource=AuditResource.SYSTEM,
        resource_id="export-99",
        detail="Exported research dataset",
    )

    # Org-B requests event_a -> 404
    resp_b = await client.get(f"/api/v1/audit/events/{event_a.audit_id}", headers=DEMO_HEADERS_ORG_B)
    assert resp_b.status_code == 404

    # Org-B lists events -> does not contain event_a
    list_b = await client.get("/api/v1/audit/events", headers=DEMO_HEADERS_ORG_B)
    assert list_b.status_code == 200
    ids_b = [i["audit_id"] for i in list_b.json()["items"]]
    assert event_a.audit_id not in ids_b
