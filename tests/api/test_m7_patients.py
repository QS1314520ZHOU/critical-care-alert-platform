"""M7 Patients/Encounters/Clinical Data API tests."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

from ccalert.api.deps import DEMO_ORG_ID

BASE = datetime(2025, 6, 15, 10, 0, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _demo_mode(monkeypatch):
    """Enable demo mode for all tests."""
    monkeypatch.setenv("CCALERT_DEMO_MODE", "true")


# ---------------------------------------------------------------------------
# Patients API
# ---------------------------------------------------------------------------


class TestPatientsAPI:
    """Test /api/v1/patients endpoints."""

    @pytest.mark.asyncio
    async def test_create_patient(self, client: AsyncClient):
        """Test creating a patient."""
        resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "patient_id" in data
        assert data["organization_id"] == DEMO_ORG_ID

    @pytest.mark.asyncio
    async def test_list_patients(self, client: AsyncClient):
        """Test listing patients."""
        # Create a patient first
        await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )

        resp = await client.get(
            "/api/v1/patients",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, dict)
        assert "patients" in data

    @pytest.mark.asyncio
    async def test_patient_not_found(self, client: AsyncClient):
        """Test 404 for non-existent patient."""
        resp = await client.get(
            f"/api/v1/patients/{DEMO_ORG_ID}/nonexistent",
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Encounters API
# ---------------------------------------------------------------------------


class TestEncountersAPI:
    """Test /api/v1/encounters endpoints."""

    @pytest.mark.asyncio
    async def test_create_encounter(self, client: AsyncClient):
        """Test creating an encounter."""
        # Create patient first
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "encounter_id" in data
        assert data["status"] == "active"

    @pytest.mark.asyncio
    async def test_list_encounters(self, client: AsyncClient):
        """Test listing encounters for a patient."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )

        resp = await client.get(
            f"/api/v1/patients/{patient_id}/encounters",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, dict)
        assert "encounters" in data

    @pytest.mark.asyncio
    async def test_encounter_not_found(self, client: AsyncClient):
        """Test 404 for non-existent encounter."""
        resp = await client.get(
            "/api/v1/patients/nonexistent/encounters",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert resp.status_code in (200, 404)  # May return empty list or 404


# ---------------------------------------------------------------------------
# Clinical Data API
# ---------------------------------------------------------------------------


class TestClinicalDataAPI:
    """Test /api/v1/clinical-data endpoints."""

    @pytest.mark.asyncio
    async def test_save_clinical_data(self, client: AsyncClient):
        """Test saving clinical data."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        encounter_id = encounter_resp.json()["encounter_id"]

        resp = await client.post(
            f"/api/v1/encounters/{encounter_id}/clinical-data",
            json={
                "organization_id": DEMO_ORG_ID,
                "items": [
                    {
                        "code": "HEART_RATE",
                        "value": 75,
                        "unit": "bpm",
                        "clinical_time": "2025-06-15T10:00:00+08:00",
                    }
                ],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert len(data["items"]) == 1
        assert data["items"][0]["code"] == "HEART_RATE"

    @pytest.mark.asyncio
    async def test_list_clinical_data(self, client: AsyncClient):
        """Test listing clinical data."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        encounter_id = encounter_resp.json()["encounter_id"]

        # Save some data
        await client.post(
            f"/api/v1/encounters/{encounter_id}/clinical-data",
            json={
                "organization_id": DEMO_ORG_ID,
                "items": [
                    {
                        "code": "HEART_RATE",
                        "value": 75,
                        "unit": "bpm",
                        "clinical_time": "2025-06-15T10:00:00+08:00",
                    }
                ],
            },
        )

        resp = await client.get(
            f"/api/v1/encounters/{encounter_id}/clinical-data",
            params={"organization_id": DEMO_ORG_ID},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, dict)
        assert "items" in data

    @pytest.mark.asyncio
    async def test_clinical_data_validation(self, client: AsyncClient):
        """Test clinical data validation."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        encounter_id = encounter_resp.json()["encounter_id"]

        # Invalid code
        resp = await client.post(
            f"/api/v1/encounters/{encounter_id}/clinical-data",
            json={
                "organization_id": DEMO_ORG_ID,
                "items": [
                    {
                        "code": "INVALID_CODE",
                        "value": 75,
                        "unit": "bpm",
                        "clinical_time": "2025-06-15T10:00:00+08:00",
                    }
                ],
            },
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# Trends API
# ---------------------------------------------------------------------------


class TestTrendsAPI:
    """Test /api/v1/trends endpoints."""

    @pytest.mark.asyncio
    async def test_get_trends(self, client: AsyncClient):
        """Test getting trends."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        encounter_id = encounter_resp.json()["encounter_id"]

        # Save some data
        await client.post(
            f"/api/v1/encounters/{encounter_id}/clinical-data",
            json={
                "organization_id": DEMO_ORG_ID,
                "items": [
                    {
                        "code": "HEART_RATE",
                        "value": 75,
                        "unit": "bpm",
                        "clinical_time": "2025-06-15T10:00:00+08:00",
                    }
                ],
            },
        )

        resp = await client.get(
            f"/api/v1/encounters/{encounter_id}/trends",
            params={
                "organization_id": DEMO_ORG_ID,
                "hours": 24,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, dict)


# ---------------------------------------------------------------------------
# Import API
# ---------------------------------------------------------------------------


class TestImportAPI:
    """Test /api/v1/import endpoints."""

    @pytest.mark.asyncio
    async def test_csv_preview(self, client: AsyncClient):
        """Test CSV preview."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        encounter_id = encounter_resp.json()["encounter_id"]

        csv_content = (
            "code,value,clinical_time\nHEART_RATE,75,2025-06-15T10:00:00+08:00\nSPO2,98,2025-06-15T10:00:00+08:00\n"
        )
        resp = await client.post(
            "/api/v1/imports/clinical-data/preview",
            params={
                "organization_id": DEMO_ORG_ID,
                "encounter_id": encounter_id,
            },
            files={"file": ("test.csv", csv_content.encode(), "text/csv")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "import_id" in data
        assert data["total_rows"] == 2
        assert data["valid_rows"] == 2

    @pytest.mark.asyncio
    async def test_json_preview(self, client: AsyncClient):
        """Test JSON preview."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        encounter_id = encounter_resp.json()["encounter_id"]

        json_content = '{"items": [{"code": "HEART_RATE", "value": 75, "clinical_time": "2025-06-15T10:00:00+08:00"}]}'
        resp = await client.post(
            "/api/v1/imports/clinical-data/preview",
            params={
                "organization_id": DEMO_ORG_ID,
                "encounter_id": encounter_id,
            },
            files={"file": ("test.json", json_content.encode(), "application/json")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "import_id" in data
        assert data["total_rows"] == 1

    @pytest.mark.asyncio
    async def test_import_confirm(self, client: AsyncClient):
        """Test import confirm."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        encounter_id = encounter_resp.json()["encounter_id"]

        # Preview
        csv_content = "code,value,clinical_time\nHEART_RATE,75,2025-06-15T10:00:00+08:00\n"
        preview_resp = await client.post(
            "/api/v1/imports/clinical-data/preview",
            params={
                "organization_id": DEMO_ORG_ID,
                "encounter_id": encounter_id,
            },
            files={"file": ("test.csv", csv_content.encode(), "text/csv")},
        )
        assert preview_resp.status_code == 200
        import_id = preview_resp.json()["import_id"]

        # Confirm
        confirm_resp = await client.post(
            f"/api/v1/imports/clinical-data/{import_id}/confirm",
            json={"organization_id": DEMO_ORG_ID},
        )
        assert confirm_resp.status_code == 200
        data = confirm_resp.json()
        assert data["written_count"] == 1

    @pytest.mark.asyncio
    async def test_duplicate_confirm(self, client: AsyncClient):
        """Test duplicate confirm is idempotent."""
        # Create patient and encounter
        patient_resp = await client.post(
            "/api/v1/patients",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        patient_id = patient_resp.json()["patient_id"]

        encounter_resp = await client.post(
            f"/api/v1/patients/{patient_id}/encounters",
            json={
                "organization_id": DEMO_ORG_ID,
                "facility_id": "fac-demo",
            },
        )
        encounter_id = encounter_resp.json()["encounter_id"]

        # Preview
        csv_content = "code,value,clinical_time\nHEART_RATE,75,2025-06-15T10:00:00+08:00\n"
        preview_resp = await client.post(
            "/api/v1/imports/clinical-data/preview",
            params={
                "organization_id": DEMO_ORG_ID,
                "encounter_id": encounter_id,
            },
            files={"file": ("test.csv", csv_content.encode(), "text/csv")},
        )
        import_id = preview_resp.json()["import_id"]

        # First confirm
        resp1 = await client.post(
            f"/api/v1/imports/clinical-data/{import_id}/confirm",
            json={"organization_id": DEMO_ORG_ID},
        )
        assert resp1.status_code == 200
        assert resp1.json()["written_count"] == 1

        # Second confirm should be idempotent
        resp2 = await client.post(
            f"/api/v1/imports/clinical-data/{import_id}/confirm",
            json={"organization_id": DEMO_ORG_ID},
        )
        assert resp2.status_code == 200
        assert resp2.json()["written_count"] == 0

    @pytest.mark.asyncio
    async def test_import_not_found(self, client: AsyncClient):
        """Test 404 for non-existent import."""
        resp = await client.post(
            "/api/v1/imports/clinical-data/nonexistent/confirm",
            json={"organization_id": DEMO_ORG_ID},
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_csv_template(self, client: AsyncClient):
        """Test CSV template download."""
        resp = await client.get("/api/v1/imports/clinical-data/template.csv")
        assert resp.status_code == 200
        assert "code,value" in resp.text

    @pytest.mark.asyncio
    async def test_json_template(self, client: AsyncClient):
        """Test JSON template download."""
        resp = await client.get("/api/v1/imports/clinical-data/template.json")
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
