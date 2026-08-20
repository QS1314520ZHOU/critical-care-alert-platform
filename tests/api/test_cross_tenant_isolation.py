"""Comprehensive cross-tenant isolation tests.

Verifies that organization A cannot access, modify, or see data from
organization B through any API endpoint. This is a critical security
requirement for multi-tenant healthcare systems.

Two categories:
1. Query endpoints that still accept organization_id as query param —
   we verify they return correct scoped data.
2. RBAC/Audit/Domain-level isolation — verified at repository level.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient

from ccalert.api.app import create_app
from ccalert.api.deps import AppState
from tests.conftest import make_event


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
def state(app):
    return app.state.app_state


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


NOW = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


# ---------------------------------------------------------------------------
# Helper: create events in two orgs
# ---------------------------------------------------------------------------


async def _seed_events(state: AppState) -> None:
    """Create one event in org-demo and one in org-other."""
    from ccalert.domain.enums import AlertSeverity, RiskEventStatus

    await state.event_repo.save(
        make_event(
            event_id="evt-demo",
            organization_id="org-demo",
            facility_id="fac-demo",
            patient_id="pat-demo",
            encounter_id="enc-demo",
            deduplication_key="dedup-demo",
            severity=AlertSeverity.HIGH,
            status=RiskEventStatus.OPEN,
            now=NOW,
        ),
        expected_version=0,
    )
    await state.event_repo.save(
        make_event(
            event_id="evt-other",
            organization_id="org-other",
            facility_id="fac-other",
            patient_id="pat-other",
            encounter_id="enc-other",
            deduplication_key="dedup-other",
            severity=AlertSeverity.CRITICAL,
            status=RiskEventStatus.OPEN,
            now=NOW,
        ),
        expected_version=0,
    )


# ---------------------------------------------------------------------------
# Risk Events — Query scoped to org
# ---------------------------------------------------------------------------


class TestRiskEventIsolation:
    """Cross-org isolation for risk event queries."""

    @pytest.mark.asyncio
    async def test_list_events_scoped_to_org(self, client, state):
        await _seed_events(state)
        resp = await client.get(
            "/api/v1/risk-events",
            params={"organization_id": "org-demo"},
        )
        assert resp.status_code == 200
        events = resp.json()["events"]
        org_ids = {e["organization_id"] for e in events}
        assert "org-other" not in org_ids

    @pytest.mark.asyncio
    async def test_list_events_other_org_sees_own_only(self, client, state):
        await _seed_events(state)
        resp = await client.get(
            "/api/v1/risk-events",
            params={"organization_id": "org-other"},
        )
        assert resp.status_code == 200
        events = resp.json()["events"]
        org_ids = {e["organization_id"] for e in events}
        assert "org-demo" not in org_ids

    @pytest.mark.asyncio
    async def test_get_event_other_org_not_visible(self, client, state):
        """org-demo queries for org-other's event — the query is scoped."""
        await _seed_events(state)
        resp = await client.get(
            "/api/v1/risk-events/evt-other",
            params={"organization_id": "org-demo"},
        )
        # Should not find it (scoped to org-demo)
        assert resp.status_code in (404, 422)

    @pytest.mark.asyncio
    async def test_get_event_history_other_org_not_visible(self, client, state):
        await _seed_events(state)
        resp = await client.get(
            "/api/v1/risk-events/evt-other/history",
            params={"organization_id": "org-demo"},
        )
        assert resp.status_code in (404, 422)


# ---------------------------------------------------------------------------
# Risk Patients — Query scoped to org
# ---------------------------------------------------------------------------


class TestRiskPatientIsolation:
    """Cross-org isolation for risk patient queries."""

    @pytest.mark.asyncio
    async def test_risk_patients_scoped_to_org(self, client, state):
        await _seed_events(state)
        resp = await client.get(
            "/api/v1/risk-patients",
            params={"organization_id": "org-demo"},
        )
        assert resp.status_code == 200
        patients = resp.json()["patients"]
        org_ids = {p.get("organization_id") for p in patients}
        assert "org-other" not in org_ids

    @pytest.mark.asyncio
    async def test_risk_patients_other_org_sees_own_only(self, client, state):
        await _seed_events(state)
        resp = await client.get(
            "/api/v1/risk-patients",
            params={"organization_id": "org-other"},
        )
        assert resp.status_code == 200
        patients = resp.json()["patients"]
        org_ids = {p.get("organization_id") for p in patients}
        assert "org-demo" not in org_ids


# ---------------------------------------------------------------------------
# Patient Records — Query scoped to org
# ---------------------------------------------------------------------------


class TestPatientRecordIsolation:
    """Cross-org isolation for patient record queries."""

    @pytest.mark.asyncio
    async def test_list_patients_scoped_to_org(self, client, state):
        from ccalert.domain.patient_record import PatientRecord

        await state.patient_record_repo.save(
            PatientRecord(
                organization_id="org-demo",
                facility_id="fac-demo",
                patient_id="pat-demo-1",
                status="active",
                created_at=NOW,
            )
        )
        await state.patient_record_repo.save(
            PatientRecord(
                organization_id="org-other",
                facility_id="fac-other",
                patient_id="pat-other-1",
                status="active",
                created_at=NOW,
            )
        )

        resp = await client.get(
            "/api/v1/patients",
            params={"organization_id": "org-demo"},
        )
        assert resp.status_code == 200
        patients = resp.json()["patients"]
        patient_ids = [p["patient_id"] for p in patients]
        assert "pat-other-1" not in patient_ids
        assert "pat-demo-1" in patient_ids

    @pytest.mark.asyncio
    async def test_list_patients_other_org_sees_own_only(self, client, state):
        from ccalert.domain.patient_record import PatientRecord

        await state.patient_record_repo.save(
            PatientRecord(
                organization_id="org-demo",
                facility_id="fac-demo",
                patient_id="pat-demo-2",
                status="active",
                created_at=NOW,
            )
        )
        await state.patient_record_repo.save(
            PatientRecord(
                organization_id="org-other",
                facility_id="fac-other",
                patient_id="pat-other-2",
                status="active",
                created_at=NOW,
            )
        )

        resp = await client.get(
            "/api/v1/patients",
            params={"organization_id": "org-other"},
        )
        assert resp.status_code == 200
        patients = resp.json()["patients"]
        patient_ids = [p["patient_id"] for p in patients]
        assert "pat-demo-2" not in patient_ids
        assert "pat-other-2" in patient_ids


# ---------------------------------------------------------------------------
# Monitoring Dashboard — Query scoped to org
# ---------------------------------------------------------------------------


class TestMonitoringIsolation:
    """Cross-org isolation for monitoring dashboard."""

    @pytest.mark.asyncio
    async def test_monitoring_only_own_org(self, client, state):
        await _seed_events(state)
        resp = await client.get("/api/v1/monitoring/dashboard")
        assert resp.status_code == 200
        body = resp.json()
        patients = body.get("patients", [])
        orgs = {p.get("organization_id") for p in patients}
        assert "org-other" not in orgs


# ---------------------------------------------------------------------------
# RBAC — Domain-level isolation
# ---------------------------------------------------------------------------


class TestRbacIsolation:
    """Cross-org isolation for RBAC operations."""

    @pytest.mark.asyncio
    async def test_role_scoped_to_org(self):
        from ccalert.domain.rbac import Permission, PermissionAction, PermissionResource, Role
        from ccalert.infra.memory_rbac_repository import (
            MemoryPermissionRepository,
            MemoryRoleRepository,
        )

        perm_repo = MemoryPermissionRepository()
        role_repo = MemoryRoleRepository()

        perm = Permission(
            permission_id="perm-read",
            resource=PermissionResource.RISK_EVENT,
            action=PermissionAction.READ,
        )
        await perm_repo.save(perm)

        role_a = Role(
            role_id="role-a",
            organization_id="org-A",
            name="nurse",
            display_name="护士",
            permission_ids=("perm-read",),
            created_at=NOW,
            updated_at=NOW,
        )
        await role_repo.save(role_a)

        found = await role_repo.find_by_id("org-B", "role-a")
        assert found is None

        roles = await role_repo.list_by_org("org-B")
        assert len(roles) == 0

    @pytest.mark.asyncio
    async def test_user_role_scoped_to_org(self):
        from ccalert.domain.rbac import UserRole
        from ccalert.infra.memory_rbac_repository import MemoryUserRoleRepository

        repo = MemoryUserRoleRepository()

        assignment = UserRole(
            assignment_id="ua-1",
            user_id="user-1",
            organization_id="org-A",
            role_id="role-nurse",
            assigned_at=NOW,
        )
        await repo.assign(assignment)

        assignments = await repo.list_by_user("org-B", "user-1")
        assert len(assignments) == 0


# ---------------------------------------------------------------------------
# Audit — Domain-level isolation
# ---------------------------------------------------------------------------


class TestAuditIsolation:
    """Cross-org isolation for audit log queries."""

    @pytest.mark.asyncio
    async def test_audit_scoped_to_org(self):
        from ccalert.domain.audit import AuditAction, AuditEvent, AuditResource
        from ccalert.infra.memory_audit_repository import MemoryAuditRepository

        repo = MemoryAuditRepository()

        await repo.save(
            AuditEvent(
                audit_id="a1",
                timestamp=NOW,
                actor_id="u1",
                organization_id="org-A",
                action=AuditAction.CREATE,
                resource=AuditResource.RISK_EVENT,
            )
        )
        await repo.save(
            AuditEvent(
                audit_id="a2",
                timestamp=NOW,
                actor_id="u1",
                organization_id="org-B",
                action=AuditAction.CREATE,
                resource=AuditResource.RISK_EVENT,
            )
        )

        events_a = await repo.list_by_org("org-A")
        assert len(events_a) == 1
        assert events_a[0].audit_id == "a1"

        events_b = await repo.list_by_org("org-B")
        assert len(events_b) == 1
        assert events_b[0].audit_id == "a2"

        assert await repo.count_by_org("org-A") == 1
        assert await repo.count_by_org("org-B") == 1


# ---------------------------------------------------------------------------
# DataScope — Domain-level isolation
# ---------------------------------------------------------------------------


class TestDataScopeIsolation:
    """Data scope isolation for repository queries."""

    @pytest.mark.asyncio
    async def test_data_scope_scoped_to_user(self):
        from ccalert.domain.data_scope import DataScope, DataScopeLevel
        from ccalert.infra.memory_rbac_repository import MemoryDataScopeRepository

        repo = MemoryDataScopeRepository()

        await repo.save(
            DataScope(
                scope_id="s1",
                user_id="user-1",
                organization_id="org-A",
                level=DataScopeLevel.ALL_ORG,
            )
        )
        await repo.save(
            DataScope(
                scope_id="s2",
                user_id="user-2",
                organization_id="org-B",
                level=DataScopeLevel.FACILITY,
                facility_ids=("fac-1",),
            )
        )

        scopes_1 = await repo.find_by_user("org-A", "user-1")
        assert len(scopes_1) == 1
        assert scopes_1[0].organization_id == "org-A"

        scopes_2 = await repo.find_by_user("org-B", "user-2")
        assert len(scopes_2) == 1
        assert scopes_2[0].organization_id == "org-B"

        # Cross-user isolation
        scopes_cross = await repo.find_by_user("org-A", "user-2")
        assert len(scopes_cross) == 0
