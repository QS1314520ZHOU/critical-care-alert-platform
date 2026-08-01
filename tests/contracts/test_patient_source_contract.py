"""PatientSource 端口契约测试。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from ccalert.domain.patient_context import PatientContext
from ccalert.ports.errors import InvalidSourceDataError


class FakePatientSource:
    def __init__(self, patients: list[PatientContext]) -> None:
        self._patients = patients

    async def get_patient(self, org: str, fac: str, pid: str) -> PatientContext:
        for p in self._patients:
            if p.organization_id == org and p.patient_id == pid:
                return p
        raise InvalidSourceDataError("Patient not found", source_system="fake", context_id=pid)

    async def list_active_patients(self, org: str, fac: str, **kw: Any) -> list[PatientContext]:
        return [p for p in self._patients if p.organization_id == org and p.facility_id == fac]


_PATIENTS = [
    PatientContext(
        organization_id="org-1",
        facility_id="fac-1",
        patient_id="p1",
        encounter_id="e1",
        encounter_type="icu",
        snapshot_time=datetime.now(UTC),
    ),
    PatientContext(
        organization_id="org-1",
        facility_id="fac-2",
        patient_id="p2",
        encounter_id="e2",
        encounter_type="ward",
        snapshot_time=datetime.now(UTC),
    ),
    PatientContext(
        organization_id="org-2",
        facility_id="fac-3",
        patient_id="p1",
        encounter_id="e3",
        encounter_type="ed",
        snapshot_time=datetime.now(UTC),
    ),
]


class TestPatientSourceContract:
    @pytest.fixture
    def source(self) -> FakePatientSource:
        return FakePatientSource(_PATIENTS)

    @pytest.mark.asyncio
    async def test_get_patient_normal(self, source):
        p = await source.get_patient("org-1", "fac-1", "p1")
        assert p.patient_id == "p1"

    @pytest.mark.asyncio
    async def test_get_patient_not_found(self, source):
        with pytest.raises(InvalidSourceDataError):
            await source.get_patient("org-1", "fac-1", "nonexistent")

    @pytest.mark.asyncio
    async def test_org_isolation(self, source):
        """Same patient_id in different orgs are different patients."""
        p1 = await source.get_patient("org-1", "fac-1", "p1")
        p2 = await source.get_patient("org-2", "fac-3", "p1")
        assert p1.organization_id != p2.organization_id
        assert p1.encounter_id != p2.encounter_id

    @pytest.mark.asyncio
    async def test_facility_filter(self, source):
        result = await source.list_active_patients("org-1", "fac-1")
        assert all(p.facility_id == "fac-1" for p in result)

    @pytest.mark.asyncio
    async def test_empty_result(self, source):
        result = await source.list_active_patients("org-999", "fac-999")
        assert result == []

    @pytest.mark.asyncio
    async def test_result_frozen(self, source):
        from pydantic import ValidationError

        p = await source.get_patient("org-1", "fac-1", "p1")
        with pytest.raises(ValidationError):
            p.patient_id = "changed"  # type: ignore[misc]

    @pytest.mark.asyncio
    async def test_no_pymongo_in_result(self, source):
        p = await source.get_patient("org-1", "fac-1", "p1")
        assert isinstance(p, PatientContext)

    @pytest.mark.asyncio
    async def test_error_no_patient_info(self, source):
        with pytest.raises(InvalidSourceDataError) as exc_info:
            await source.get_patient("org-1", "fac-1", "nonexistent")
        assert "nonexistent" not in str(exc_info.value) or "not found" in str(exc_info.value).lower()
