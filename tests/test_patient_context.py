"""PatientContext 测试。"""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ccalert.domain.patient_context import PatientContext


def _base_kwargs(**overrides):
    kw = dict(
        organization_id="org-1",
        facility_id="fac-1",
        patient_id="pat-1",
        encounter_id="enc-1",
        encounter_type="icu",
        snapshot_time=datetime.now(UTC),
    )
    kw.update(overrides)
    return kw


class TestPatientContextConstruction:
    def test_minimal(self):
        ctx = PatientContext(**_base_kwargs())
        assert ctx.patient_id == "pat-1"
        assert ctx.dept_code is None
        assert ctx.bed_code is None
        assert ctx.observations == []

    def test_full(self):
        ctx = PatientContext(
            **_base_kwargs(),
            dept_code="ICU",
            ward_code="W1",
            bed_code="B01",
            age=65,
            sex="M",
            weight_kg=70.0,
        )
        assert ctx.dept_code == "ICU"
        assert ctx.bed_code == "B01"


class TestPatientContextImmutability:
    def test_frozen(self):
        ctx = PatientContext(**_base_kwargs())
        with pytest.raises(ValidationError):
            ctx.patient_id = "changed"  # type: ignore[misc]


class TestPatientContextValidation:
    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            PatientContext(**_base_kwargs(snapshot_time=datetime(2025, 1, 1)))

    def test_empty_organization_id_rejected(self):
        with pytest.raises(ValidationError, match="不能为空"):
            PatientContext(**_base_kwargs(organization_id=""))

    def test_empty_patient_id_rejected(self):
        with pytest.raises(ValidationError, match="不能为空"):
            PatientContext(**_base_kwargs(patient_id=""))

    def test_extra_field_rejected(self):
        with pytest.raises(ValidationError):
            PatientContext(**_base_kwargs(extra_field="bad"))  # type: ignore[arg-type]

    def test_location_fields_can_be_none(self):
        ctx = PatientContext(**_base_kwargs())
        assert ctx.location_id is None
        assert ctx.ward_code is None

    def test_admission_time_tz_aware(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            PatientContext(**_base_kwargs(admission_time=datetime(2025, 1, 1)))
