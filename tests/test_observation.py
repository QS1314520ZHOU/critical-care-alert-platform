"""Observation 测试。"""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation


class TestObservationConstruction:
    def test_with_value_number(self):
        obs = Observation(
            category=ObservationCategory.VITAL_SIGN,
            code="param_HR",
            display_name="心率",
            value_number=72.0,
            unit="bpm",
            observed_at=datetime.now(UTC),
        )
        assert obs.value_number == 72.0
        assert obs.value_text is None

    def test_with_value_text(self):
        obs = Observation(
            category=ObservationCategory.LABORATORY,
            code="BLOOD_TYPE",
            display_name="血型",
            value_text="A+",
            observed_at=datetime.now(UTC),
        )
        assert obs.value_text == "A+"

    def test_with_both_values(self):
        obs = Observation(
            category=ObservationCategory.CLINICAL_SCORE,
            code="GCS",
            display_name="GCS",
            value_number=15.0,
            value_text="E4V5M6",
            observed_at=datetime.now(UTC),
        )
        assert obs.value_number == 15.0
        assert obs.value_text == "E4V5M6"


class TestObservationValidation:
    def test_no_value_rejected(self):
        with pytest.raises(ValidationError, match="至少需要"):
            Observation(
                category=ObservationCategory.VITAL_SIGN,
                code="param_HR",
                display_name="心率",
                observed_at=datetime.now(UTC),
            )

    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            Observation(
                category=ObservationCategory.VITAL_SIGN,
                code="param_HR",
                display_name="心率",
                value_number=72.0,
                observed_at=datetime(2025, 1, 1),
            )

    def test_extra_field_rejected(self):
        with pytest.raises(ValidationError):
            Observation(
                category=ObservationCategory.VITAL_SIGN,
                code="param_HR",
                display_name="心率",
                value_number=72.0,
                observed_at=datetime.now(UTC),
                bad_field="nope",  # type: ignore[arg-type]
            )

    def test_frozen(self):
        obs = Observation(
            category=ObservationCategory.VITAL_SIGN,
            code="param_HR",
            display_name="心率",
            value_number=72.0,
            observed_at=datetime.now(UTC),
        )
        with pytest.raises(ValidationError):
            obs.value_number = 100.0  # type: ignore[misc]
