"""Tests for timeline domain models."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.timeline.models import PatientTimeline, TimelineItem, TimelineItemType

BASE = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


class TestTimelineItem:
    def test_frozen(self):
        """TimelineItem must be frozen."""
        item = TimelineItem(
            item_id="test-1",
            item_type=TimelineItemType.OBSERVATION,
            clinical_time=BASE,
            available_at=BASE,
        )
        with pytest.raises((ValidationError, AttributeError)):
            item.item_id = "changed"  # type: ignore[misc]

    def test_extra_forbid(self):
        """TimelineItem must reject extra fields."""
        with pytest.raises(ValidationError):
            TimelineItem(
                item_id="test-1",
                item_type=TimelineItemType.OBSERVATION,
                clinical_time=BASE,
                available_at=BASE,
                unknown_field="bad",
            )

    def test_naive_clinical_time_rejected(self):
        """naive clinical_time must be rejected."""
        with pytest.raises(ValueError, match="timezone-aware"):
            TimelineItem(
                item_id="test-1",
                item_type=TimelineItemType.OBSERVATION,
                clinical_time=datetime(2025, 6, 15, 8, 0, 0),  # naive
                available_at=BASE,
            )

    def test_naive_available_at_rejected(self):
        """naive available_at must be rejected."""
        with pytest.raises(ValueError, match="timezone-aware"):
            TimelineItem(
                item_id="test-1",
                item_type=TimelineItemType.OBSERVATION,
                clinical_time=BASE,
                available_at=datetime(2025, 6, 15, 8, 0, 0),  # naive
            )

    def test_empty_item_id_rejected(self):
        """Empty item_id must be rejected."""
        with pytest.raises(ValueError, match="item_id"):
            TimelineItem(
                item_id="  ",
                item_type=TimelineItemType.OBSERVATION,
                clinical_time=BASE,
                available_at=BASE,
            )

    def test_with_observation(self):
        """TimelineItem can wrap an Observation."""
        obs = Observation(
            category=ObservationCategory.VITAL_SIGN,
            code="HR",
            display_name="Heart Rate",
            value_number=80,
            unit="bpm",
            observed_at=BASE,
        )
        item = TimelineItem(
            item_id="test-1",
            item_type=TimelineItemType.OBSERVATION,
            clinical_time=BASE,
            available_at=BASE,
            observation=obs,
        )
        assert item.observation is not None
        assert item.observation.code == "HR"


class TestPatientTimeline:
    def test_frozen(self):
        """PatientTimeline must be frozen."""
        tl = PatientTimeline(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            timeline_id="tl-1",
        )
        with pytest.raises((ValidationError, AttributeError)):
            tl.patient_id = "changed"  # type: ignore[misc]

    def test_extra_forbid(self):
        """PatientTimeline must reject extra fields."""
        with pytest.raises(ValidationError):
            PatientTimeline(
                organization_id="org1",
                facility_id="fac1",
                patient_id="pat1",
                encounter_id="enc1",
                timeline_id="tl-1",
                unknown_field="bad",
            )

    def test_empty_scope_rejected(self):
        """Empty scope fields must be rejected."""
        with pytest.raises(ValueError):
            PatientTimeline(
                organization_id="  ",
                facility_id="fac1",
                patient_id="pat1",
                encounter_id="enc1",
                timeline_id="tl-1",
            )

    def test_naive_evaluation_point_rejected(self):
        """naive evaluation_points must be rejected."""
        with pytest.raises(ValueError, match="timezone-aware"):
            PatientTimeline(
                organization_id="org1",
                facility_id="fac1",
                patient_id="pat1",
                encounter_id="enc1",
                timeline_id="tl-1",
                evaluation_points=[datetime(2025, 6, 15, 8, 0, 0)],  # naive
            )
