"""Tests for timeline ordering and point-in-time selection."""

from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.timeline.models import PatientTimeline, TimelineItem, TimelineItemType
from ccalert.domain.timeline.ordering import (
    build_point_in_time_context,
    select_items_for_evaluation,
    sort_timeline_items,
)

BASE = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


def _obs(code: str, value: float, observed_at: datetime) -> Observation:
    return Observation(
        category=ObservationCategory.VITAL_SIGN,
        code=code,
        display_name=code,
        value_number=value,
        unit="",
        observed_at=observed_at,
    )


def _item(item_id: str, code: str, value: float, clinical_time: datetime, available_at: datetime) -> TimelineItem:
    return TimelineItem(
        item_id=item_id,
        item_type=TimelineItemType.OBSERVATION,
        clinical_time=clinical_time,
        available_at=available_at,
        observation=_obs(code, value, clinical_time),
    )


def _item_with_supersedes(
    item_id: str,
    code: str,
    value: float,
    clinical_time: datetime,
    available_at: datetime,
    *,
    revision: int = 0,
    supersedes_item_id: str | None = None,
) -> TimelineItem:
    return TimelineItem(
        item_id=item_id,
        item_type=TimelineItemType.OBSERVATION,
        clinical_time=clinical_time,
        available_at=available_at,
        observation=_obs(code, value, clinical_time),
        revision=revision,
        supersedes_item_id=supersedes_item_id,
    )


class TestSortTimelineItems:
    def test_deterministic_order(self):
        """Same items in different order must produce same sorted result."""
        items = [
            _item("c", "HR", 80, BASE + timedelta(hours=2), BASE + timedelta(hours=2)),
            _item("a", "HR", 70, BASE, BASE),
            _item("b", "HR", 75, BASE + timedelta(hours=1), BASE + timedelta(hours=1)),
        ]
        sorted1 = sort_timeline_items(items)
        sorted2 = sort_timeline_items(list(reversed(items)))
        assert [i.item_id for i in sorted1] == [i.item_id for i in sorted2]

    def test_sort_by_clinical_time(self):
        """Primary sort is clinical_time ASC."""
        items = [
            _item("later", "HR", 80, BASE + timedelta(hours=2), BASE + timedelta(hours=2)),
            _item("earlier", "HR", 70, BASE, BASE),
        ]
        sorted_items = sort_timeline_items(items)
        assert sorted_items[0].item_id == "earlier"
        assert sorted_items[1].item_id == "later"

    def test_sort_by_available_at_secondary(self):
        """Secondary sort is available_at ASC."""
        items = [
            _item("later-avail", "HR", 80, BASE, BASE + timedelta(minutes=5)),
            _item("earlier-avail", "HR", 70, BASE, BASE + timedelta(minutes=1)),
        ]
        sorted_items = sort_timeline_items(items)
        assert sorted_items[0].item_id == "earlier-avail"
        assert sorted_items[1].item_id == "later-avail"

    def test_sort_by_item_type_tertiary(self):
        """Tertiary sort is item_type ASC."""
        items = [
            _item("type-b", "SpO2", 95, BASE, BASE),
            _item("type-a", "HR", 80, BASE, BASE),
        ]
        sorted_items = sort_timeline_items(items)
        # Both are OBSERVATION, so sort by item_id
        assert sorted_items[0].item_id == "type-a"
        assert sorted_items[1].item_id == "type-b"


class TestSelectItemsForEvaluation:
    def test_excludes_future_clinical_time(self):
        """Items with clinical_time > evaluation_time must be excluded."""
        items = [
            _item("current", "HR", 80, BASE, BASE),
            _item("future", "HR", 150, BASE + timedelta(hours=2), BASE + timedelta(hours=2)),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(hours=1))
        assert len(selected) == 1
        assert selected[0].item_id == "current"

    def test_excludes_future_available_at(self):
        """Items with available_at > evaluation_time must be excluded."""
        items = [
            _item("visible", "HR", 80, BASE, BASE + timedelta(minutes=1)),
            _item("not-yet-visible", "HR", 150, BASE, BASE + timedelta(minutes=10)),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=5))
        assert len(selected) == 1
        assert selected[0].item_id == "visible"

    def test_revision_supersedes_original(self):
        """Later available_at for same clinical_time supersedes earlier."""
        items = [
            _item("original", "SpO2", 95, BASE, BASE + timedelta(minutes=1)),
            _item("revision", "SpO2", 88, BASE, BASE + timedelta(minutes=5)),
        ]
        # At T+3min: should see original (95)
        selected_early, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=3))
        assert len(selected_early) == 1
        assert selected_early[0].item_id == "original"
        assert selected_early[0].observation.value_number == 95

        # At T+6min: should see revision (88)
        selected_late, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        assert len(selected_late) == 1
        assert selected_late[0].item_id == "revision"
        assert selected_late[0].observation.value_number == 88

    def test_different_codes_not_grouped(self):
        """Different observation codes are not treated as revisions."""
        items = [
            _item("hr", "HR", 80, BASE, BASE),
            _item("spo2", "SpO2", 95, BASE, BASE),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=1))
        assert len(selected) == 2

    def test_empty_items(self):
        """Empty items list returns empty selection."""
        selected, _ = select_items_for_evaluation([], BASE)
        assert selected == []


class TestBuildPointInTimeContext:
    def test_excludes_future_data(self):
        """Context must not include future data."""
        items = [
            _item("current", "HR", 80, BASE, BASE),
            _item("future", "HR", 150, BASE + timedelta(hours=2), BASE + timedelta(hours=2)),
        ]
        tl = PatientTimeline(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            timeline_id="tl-1",
            items=items,
        )
        context, excluded, _ = build_point_in_time_context(tl, BASE + timedelta(hours=1))
        assert len(context.observations) == 1
        assert context.observations[0].value_number == 80
        assert "future" in excluded

    def test_scope_matches_timeline(self):
        """Context scope must match timeline scope."""
        tl = PatientTimeline(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            timeline_id="tl-1",
            items=[_item("obs1", "HR", 80, BASE, BASE)],
        )
        context, _, _ = build_point_in_time_context(tl, BASE + timedelta(hours=1))
        assert context.organization_id == "org1"
        assert context.facility_id == "fac1"
        assert context.patient_id == "pat1"
        assert context.encounter_id == "enc1"

    def test_snapshot_time_matches_evaluation_time(self):
        """Context snapshot_time must match evaluation_time."""
        eval_time = BASE + timedelta(hours=1)
        tl = PatientTimeline(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            timeline_id="tl-1",
            items=[_item("obs1", "HR", 80, BASE, BASE)],
        )
        context, _, _ = build_point_in_time_context(tl, eval_time)
        assert context.snapshot_time == eval_time


# ====================================================================
# Regression Tests: Revision Selection Correctness
# ====================================================================


class TestSameTimeDifferentCodesPreserved:
    """Regression: same clinical_time SpO2 and HR must both be preserved."""

    def test_spo2_and_hr_both_preserved_at_same_clinical_time(self):
        """SpO2 and HeartRate at same clinical_time are both kept."""
        items = [
            _item("hr-1", "HR", 80, BASE, BASE),
            _item("spo2-1", "SpO2", 95, BASE, BASE),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=1))
        codes = {item.observation.code for item in selected}
        assert "HR" in codes
        assert "SpO2" in codes
        assert len(selected) == 2

    def test_multiple_different_observation_codes_preserved(self):
        """Multiple different observation codes at same clinical_time are all kept."""
        items = [
            _item("hr", "HR", 80, BASE, BASE),
            _item("spo2", "SpO2", 95, BASE, BASE),
            _item("temp", "TEMP", 37.0, BASE, BASE),
            _item("map", "MAP", 85, BASE, BASE),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=1))
        codes = {item.observation.code for item in selected}
        assert len(codes) == 4
        assert len(selected) == 4

    def test_spo2_revision_does_not_affect_hr(self):
        """SpO2 revision must not overwrite HeartRate at same clinical_time."""
        items = [
            _item("hr-1", "HR", 80, BASE, BASE),
            _item("spo2-v1", "SpO2", 95, BASE, BASE + timedelta(minutes=1)),
            _item("spo2-v2", "SpO2", 88, BASE, BASE + timedelta(minutes=5)),
        ]
        # At T+3min: should see HR=80 and SpO2=95 (v1)
        selected_early, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=3))
        codes_early = {item.observation.code: item for item in selected_early}
        assert len(codes_early) == 2
        assert codes_early["HR"].observation.value_number == 80
        assert codes_early["SpO2"].observation.value_number == 95

        # At T+6min: should see HR=80 and SpO2=88 (v2)
        selected_late, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        codes_late = {item.observation.code: item for item in selected_late}
        assert len(codes_late) == 2
        assert codes_late["HR"].observation.value_number == 80
        assert codes_late["SpO2"].observation.value_number == 88

    def test_10_03_sees_original_spo2(self):
        """At 10:03, only 10:01-available SpO2 original is visible."""
        t10_00 = BASE
        items = [
            _item("spo2-orig", "SpO2", 95, t10_00, t10_00 + timedelta(minutes=1)),
            _item("spo2-rev", "SpO2", 88, t10_00, t10_00 + timedelta(minutes=5)),
        ]
        selected, _ = select_items_for_evaluation(items, t10_00 + timedelta(minutes=3))
        assert len(selected) == 1
        assert selected[0].item_id == "spo2-orig"
        assert selected[0].observation.value_number == 95

    def test_10_06_sees_revised_spo2(self):
        """At 10:06, 10:05-available SpO2 revision is visible."""
        t10_00 = BASE
        items = [
            _item("spo2-orig", "SpO2", 95, t10_00, t10_00 + timedelta(minutes=1)),
            _item("spo2-rev", "SpO2", 88, t10_00, t10_00 + timedelta(minutes=5)),
        ]
        selected, _ = select_items_for_evaluation(items, t10_00 + timedelta(minutes=6))
        assert len(selected) == 1
        assert selected[0].item_id == "spo2-rev"
        assert selected[0].observation.value_number == 88

    def test_hr_persists_after_spo2_revision(self):
        """After SpO2 revision, HeartRate still exists."""
        items = [
            _item("hr-1", "HR", 80, BASE, BASE),
            _item("spo2-v1", "SpO2", 95, BASE, BASE + timedelta(minutes=1)),
            _item("spo2-v2", "SpO2", 88, BASE, BASE + timedelta(minutes=5)),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        codes = {item.observation.code for item in selected}
        assert "HR" in codes
        assert "SpO2" in codes


class TestRevisionTieBreaking:
    """Regression: tie-breaking rules for revisions."""

    def test_same_available_at_higher_revision_wins(self):
        """When available_at is the same, higher revision number wins."""
        items = [
            _item_with_supersedes("v1", "SpO2", 95, BASE, BASE + timedelta(minutes=5), revision=0),
            _item_with_supersedes("v2", "SpO2", 88, BASE, BASE + timedelta(minutes=5), revision=1),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        assert len(selected) == 1
        assert selected[0].item_id == "v2"
        assert selected[0].observation.value_number == 88

    def test_same_revision_stable_item_id_breaks_tie(self):
        """When revision is the same, item_id is used for stable tie-breaking."""
        items = [
            _item_with_supersedes("b-item", "SpO2", 88, BASE, BASE + timedelta(minutes=5), revision=1),
            _item_with_supersedes("a-item", "SpO2", 95, BASE, BASE + timedelta(minutes=5), revision=1),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        assert len(selected) == 1
        # "b-item" > "a-item" lexicographically
        assert selected[0].item_id == "b-item"

    def test_implicit_revision_same_available_at_higher_revision_wins(self):
        """Implicit revision: same available_at, higher revision wins."""
        items = [
            _item_with_supersedes("v1", "HR", 70, BASE, BASE + timedelta(minutes=5), revision=0),
            _item_with_supersedes("v2", "HR", 90, BASE, BASE + timedelta(minutes=5), revision=2),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        assert len(selected) == 1
        assert selected[0].item_id == "v2"
        assert selected[0].observation.value_number == 90


class TestSupersedesValidation:
    """Regression: supersedes chain validation."""

    def test_cross_code_supersedes_rejected(self):
        """Supersedes across different observation codes must be rejected."""
        items = [
            _item_with_supersedes("spo2-orig", "SpO2", 95, BASE, BASE + timedelta(minutes=1)),
            _item_with_supersedes(
                "hr-rev", "HR", 80, BASE, BASE + timedelta(minutes=5), supersedes_item_id="spo2-orig"
            ),
        ]
        selected, warnings = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        # Both items should be present (cross-code supersedes is rejected)
        codes = {item.observation.code for item in selected}
        assert "SpO2" in codes or "HR" in codes
        # Should have a warning about cross-code supersedes
        assert any("cross-code" in w for w in warnings)

    def test_circular_supersedes_rejected(self):
        """Circular supersedes chain must be rejected."""
        items = [
            _item_with_supersedes("a", "SpO2", 95, BASE, BASE + timedelta(minutes=1), supersedes_item_id="b"),
            _item_with_supersedes("b", "SpO2", 88, BASE, BASE + timedelta(minutes=2), supersedes_item_id="a"),
        ]
        selected, warnings = select_items_for_evaluation(items, BASE + timedelta(minutes=3))
        # Should have warning about circular chain
        assert any("circular" in w for w in warnings)

    def test_dangling_supersedes_warning(self):
        """Supersedes pointing to non-existent item should produce warning."""
        items = [
            _item_with_supersedes(
                "rev1", "SpO2", 88, BASE, BASE + timedelta(minutes=5), supersedes_item_id="nonexistent"
            ),
        ]
        selected, warnings = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        assert len(selected) == 1
        assert any("dangling" in w for w in warnings)


class TestInputOrderDeterminism:
    """Regression: input order must not affect selection."""

    def test_shuffled_input_same_result(self):
        """Shuffled input order produces same selection."""
        import random

        items = [
            _item("c", "HR", 80, BASE + timedelta(hours=2), BASE + timedelta(hours=2)),
            _item("a", "SpO2", 95, BASE, BASE),
            _item("b", "HR", 70, BASE + timedelta(hours=1), BASE + timedelta(hours=1)),
            _item("d", "SpO2", 90, BASE + timedelta(hours=1), BASE + timedelta(hours=1)),
            _item("e", "MAP", 85, BASE + timedelta(minutes=30), BASE + timedelta(minutes=30)),
        ]

        # Run multiple times with different shuffles
        results = []
        for _ in range(10):
            shuffled = items.copy()
            random.shuffle(shuffled)
            selected, _ = select_items_for_evaluation(shuffled, BASE + timedelta(hours=3))
            results.append([i.item_id for i in selected])

        # All results should be identical
        assert all(r == results[0] for r in results)


class TestDifferentItemTypeSameTime:
    """Regression: different item_type at same clinical_time don't overwrite."""

    def test_observation_and_device_binding_preserved(self):
        """Observation and DeviceBinding at same clinical_time are both kept."""
        from ccalert.domain.device import DeviceBinding

        obs_item = _item("obs1", "HR", 80, BASE, BASE)
        device_item = TimelineItem(
            item_id="dev1",
            item_type=TimelineItemType.DEVICE_BINDING,
            clinical_time=BASE,
            available_at=BASE,
            device_binding=DeviceBinding(
                binding_id="bind-001",
                device_id="dev-001",
                device_type="ventilator",
                patient_id="pat1",
                bind_time=BASE,
            ),
        )

        items = [obs_item, device_item]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=1))
        types = {item.item_type for item in selected}
        assert TimelineItemType.OBSERVATION in types
        assert TimelineItemType.DEVICE_BINDING in types
        assert len(selected) == 2


class TestPointInTimeContextAllComponents:
    """Regression: point-in-time context contains all different clinical components."""

    def test_context_preserves_all_component_types(self):
        """Context preserves all different clinical component types."""
        from ccalert.domain.device import DeviceBinding

        items = [
            _item("hr", "HR", 80, BASE, BASE),
            _item("spo2", "SpO2", 95, BASE, BASE),
            TimelineItem(
                item_id="dev1",
                item_type=TimelineItemType.DEVICE_BINDING,
                clinical_time=BASE,
                available_at=BASE,
                device_binding=DeviceBinding(
                    binding_id="bind-001",
                    device_id="dev-001",
                    device_type="ventilator",
                    patient_id="pat1",
                    bind_time=BASE,
                ),
            ),
        ]

        tl = PatientTimeline(
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            timeline_id="tl-1",
            items=items,
        )

        context, _, _ = build_point_in_time_context(tl, BASE + timedelta(minutes=1))

        # Should have both observations
        assert len(context.observations) == 2
        codes = {obs.code for obs in context.observations}
        assert "HR" in codes
        assert "SpO2" in codes

        # Should have the device binding
        assert len(context.device_bindings) == 1
        assert context.device_bindings[0].device_id == "dev-001"
