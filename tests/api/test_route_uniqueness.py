"""Tests for route uniqueness and patient/risk-patient separation.

Verifies:
- No duplicate GET /api/v1/patients routes
- GET /api/v1/patients returns PatientListDTO (patient records)
- GET /api/v1/risk-patients returns PatientListResponse (risk summaries)
- Full patient lifecycle: create → list → encounter → clinical data
- Non-existent patient returns 404 for encounter queries
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from ccalert.api.deps import DEMO_ORG_ID
from tests.route_utils import get_all_api_routes


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    """Enable demo mode for all tests."""
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


# ---------------------------------------------------------------------------
# Route Uniqueness
# ---------------------------------------------------------------------------


class TestRouteUniqueness:
    """Verify no duplicate routes exist."""

    def test_no_duplicate_patient_routes(self, app: FastAPI):
        """GET /api/v1/patients should only be registered once."""
        all_routes = get_all_api_routes(app)
        patient_get_routes = [
            (r.path, r.methods) for r in all_routes if r.path == "/api/v1/patients" and "GET" in r.methods
        ]
        assert len(patient_get_routes) == 1, (
            f"Expected 1 GET /api/v1/patients route, found {len(patient_get_routes)}: {patient_get_routes}"
        )

    def test_no_duplicate_patient_post_routes(self, app: FastAPI):
        """POST /api/v1/patients should only be registered once."""
        all_routes = get_all_api_routes(app)
        patient_post_routes = [
            (r.path, r.methods) for r in all_routes if r.path == "/api/v1/patients" and "POST" in r.methods
        ]
        assert len(patient_post_routes) == 1, (
            f"Expected 1 POST /api/v1/patients route, found {len(patient_post_routes)}: {patient_post_routes}"
        )

    def test_risk_patients_route_exists(self, app: FastAPI):
        """GET /api/v1/risk-patients should exist."""
        all_routes = get_all_api_routes(app)
        risk_routes = [
            (r.path, r.methods) for r in all_routes if r.path == "/api/v1/risk-patients" and "GET" in r.methods
        ]
        assert len(risk_routes) == 1, (
            f"Expected 1 GET /api/v1/risk-patients route, found {len(risk_routes)}: {risk_routes}"
        )


# ---------------------------------------------------------------------------
# Data Contract Separation
# ---------------------------------------------------------------------------


class TestDataContractSeparation:
    """Verify /patients and /risk-patients return different DTOs."""

    @pytest.mark.asyncio
    async def test_patients_returns_patient_list_dto(self, client: AsyncClient):
        """GET /api/v1/patients returns PatientListDTO with patient records."""
        resp = await client.get(
            "/api/v1/patients",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "patients" in data
        assert "total_count" in data
        if data["patients"]:
            patient = data["patients"][0]
            assert "patient_id" in patient
            assert "status" in patient
            assert "created_at" in patient
            assert "active_event_count" not in patient
            assert "highest_severity" not in patient

    @pytest.mark.asyncio
    async def test_risk_patients_returns_risk_summaries(self, client: AsyncClient):
        """GET /api/v1/risk-patients returns PatientListResponse with risk summaries."""
        resp = await client.get(
            "/api/v1/risk-patients",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "patients" in data
        assert "total_count" in data
        if data["patients"]:
            patient = data["patients"][0]
            assert "patient_id" in patient
            assert "active_event_count" in patient
            assert "highest_severity" in patient
            assert "status" not in patient or patient.get("status") is None


# ---------------------------------------------------------------------------
# Patient Lifecycle
# ---------------------------------------------------------------------------


class TestPatientLifecycle:
    """Full patient lifecycle: create → list → encounter → clinical data."""

    @pytest.mark.asyncio
    async def test_create_and_list_patient(self, client: AsyncClient):
        """Create a patient and verify it appears in the list."""
        create_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-test",
            },
        )
        assert create_resp.status_code == 200
        created = create_resp.json()
        patient_id = created["patient_id"]

        list_resp = await client.get(
            "/api/v1/patients",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert list_resp.status_code == 200
        data = list_resp.json()
        patient_ids = [p["patient_id"] for p in data["patients"]]
        assert patient_id in patient_ids

    @pytest.mark.asyncio
    async def test_create_patient_then_encounter(self, client: AsyncClient):
        """After creating a patient, can create and query encounters."""
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-test",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-test",
                "care_unit_code": "ICU",
            },
        )
        assert encounter_resp.status_code == 200
        encounter = encounter_resp.json()
        encounter_id = encounter["encounter_id"]
        assert encounter["status"] == "active"
        assert encounter["care_unit_code"] == "ICU"

        list_resp = await client.get(
            f"/api/v1/patients/{patient_id}/encounters",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert list_resp.status_code == 200
        data = list_resp.json()
        encounter_ids = [e["encounter_id"] for e in data["encounters"]]
        assert encounter_id in encounter_ids

    @pytest.mark.asyncio
    async def test_nonexistent_patient_returns_404(self, client: AsyncClient):
        """Querying encounters for a non-existent patient returns 404."""
        resp = await client.get(
            "/api/v1/patients/nonexistent-patient/encounters",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert resp.status_code == 404
        data = resp.json()
        assert data["error"] == "not_found"

    @pytest.mark.asyncio
    async def test_nonexistent_patient_encounter_create_returns_404(self, client: AsyncClient):
        """Creating encounter for non-existent patient returns 404."""
        resp = await client.post(
            "/api/v1/patients/nonexistent-patient/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-test",
            },
        )
        assert resp.status_code == 404
        data = resp.json()
        assert data["error"] == "not_found"


# ---------------------------------------------------------------------------
# Risk Patients vs Patient Records Separation
# ---------------------------------------------------------------------------


class TestRiskVsPatientSeparation:
    """Verify risk-patients and patients endpoints serve different data."""

    @pytest.mark.asyncio
    async def test_risk_patients_affected_by_demo_replay(self, client: AsyncClient):
        """Risk patients endpoint is affected by demo replay (risk events)."""
        before_resp = await client.get(
            "/api/v1/risk-patients",
            params={"organization_id": DEMO_ORG_ID},
        )
        before_count = before_resp.json()["total_count"]

        await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")

        after_resp = await client.get(
            "/api/v1/risk-patients",
            params={"organization_id": DEMO_ORG_ID},
        )
        after_count = after_resp.json()["total_count"]
        assert after_count > before_count

    @pytest.mark.asyncio
    async def test_patients_not_affected_by_demo_replay(self, client: AsyncClient):
        """Patient records endpoint is NOT affected by demo replay."""
        before_resp = await client.get(
            "/api/v1/patients",
            params={"organization_id": DEMO_ORG_ID},
        )
        before_count = before_resp.json()["total_count"]

        await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")

        after_resp = await client.get(
            "/api/v1/patients",
            params={"organization_id": DEMO_ORG_ID},
        )
        after_count = after_resp.json()["total_count"]
        assert after_count == before_count
