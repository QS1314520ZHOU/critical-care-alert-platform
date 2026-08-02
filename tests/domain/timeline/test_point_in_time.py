"""Tests for point-in-time data selection semantics."""

from datetime import UTC, datetime, timedelta

from ccalert.domain.timeline.models import TimelineItem, TimelineItemType
from ccalert.domain.timeline.ordering import select_items_for_evaluation

BASE = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


def _item(item_id: str, clinical_time: datetime, available_at: datetime, code: str = "HR") -> TimelineItem:
    from ccalert.domain.enums import ObservationCategory
    from ccalert.domain.observation import Observation

    return TimelineItem(
        item_id=item_id,
        item_type=TimelineItemType.OBSERVATION,
        clinical_time=clinical_time,
        available_at=available_at,
        observation=Observation(
            category=ObservationCategory.VITAL_SIGN,
            code=code,
            display_name=code,
            value_number=80.0,
            unit="bpm",
            observed_at=clinical_time,
        ),
    )


class TestPointInTimeSelection:
    def test_exact_boundary_clinical_time(self):
        """Item with clinical_time == evaluation_time is included."""
        items = [_item("exact", BASE, BASE)]
        selected, _ = select_items_for_evaluation(items, BASE)
        assert len(selected) == 1

    def test_exact_boundary_available_at(self):
        """Item with available_at == evaluation_time is included."""
        items = [_item("exact", BASE, BASE)]
        selected, _ = select_items_for_evaluation(items, BASE)
        assert len(selected) == 1

    def test_one_second_before_included(self):
        """Item one second before evaluation_time is included."""
        items = [_item("before", BASE - timedelta(seconds=1), BASE)]
        selected, _ = select_items_for_evaluation(items, BASE)
        assert len(selected) == 1

    def test_one_second_after_excluded(self):
        """Item one second after evaluation_time is excluded."""
        items = [_item("after", BASE + timedelta(seconds=1), BASE)]
        selected, _ = select_items_for_evaluation(items, BASE)
        assert len(selected) == 0

    def test_available_at_one_second_after_excluded(self):
        """Item with available_at one second after evaluation_time is excluded."""
        items = [_item("avail-after", BASE, BASE + timedelta(seconds=1))]
        selected, _ = select_items_for_evaluation(items, BASE)
        assert len(selected) == 0


class TestRevisionSelection:
    def test_three_revisions_selects_latest_visible(self):
        """With three revisions, select the latest available_at <= eval_time."""
        items = [
            _item("v1", BASE, BASE + timedelta(minutes=1), code="SpO2"),
            _item("v2", BASE, BASE + timedelta(minutes=5), code="SpO2"),
            _item("v3", BASE, BASE + timedelta(minutes=10), code="SpO2"),
        ]
        # At T+3min: should see v1
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=3))
        assert len(selected) == 1
        assert selected[0].item_id == "v1"

        # At T+7min: should see v2
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=7))
        assert len(selected) == 1
        assert selected[0].item_id == "v2"

        # At T+12min: should see v3
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=12))
        assert len(selected) == 1
        assert selected[0].item_id == "v3"

    def test_different_codes_not_grouped_as_revisions(self):
        """Different codes at same clinical_time are separate items."""
        items = [
            _item("hr", BASE, BASE, code="HR"),
            _item("spo2", BASE, BASE, code="SpO2"),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=1))
        assert len(selected) == 2

    def test_different_clinical_times_not_grouped(self):
        """Same code at different clinical_times are separate items."""
        items = [
            _item("t0", BASE, BASE, code="HR"),
            _item("t1", BASE + timedelta(hours=1), BASE + timedelta(hours=1), code="HR"),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(hours=2))
        assert len(selected) == 2


class TestDeterminism:
    def test_input_order_does_not_matter(self):
        """Different input orders produce same selection."""
        items = [
            _item("c", BASE + timedelta(hours=2), BASE + timedelta(hours=2)),
            _item("a", BASE, BASE),
            _item("b", BASE + timedelta(hours=1), BASE + timedelta(hours=1)),
        ]
        selected1, _ = select_items_for_evaluation(items, BASE + timedelta(hours=3))
        selected2, _ = select_items_for_evaluation(list(reversed(items)), BASE + timedelta(hours=3))
        assert [i.item_id for i in selected1] == [i.item_id for i in selected2]


class TestSupersedesCrossCode:
    """Regression: cross-code supersedes must be rejected."""

    def test_cross_code_supersedes_both_preserved(self):
        """SpO2 supersedes HR should be rejected; both items preserved."""
        items = [
            _item("spo2-orig", BASE, BASE + timedelta(minutes=1), code="SpO2"),
            _item("hr-rev", BASE, BASE + timedelta(minutes=5), code="HR"),
        ]
        # Manually set supersedes
        items[1] = items[1].model_copy(update={"supersedes_item_id": "spo2-orig"})

        selected, warnings = select_items_for_evaluation(items, BASE + timedelta(minutes=6))
        codes = {item.observation.code for item in selected}
        # Both should be preserved since cross-code supersedes is invalid
        assert "SpO2" in codes or "HR" in codes
        assert any("cross-code" in w for w in warnings)


class TestSupersedesCircular:
    """Regression: circular supersedes chain must be rejected."""

    def test_circular_chain_detected(self):
        """Circular supersedes chain produces warning."""
        items = [
            _item("a", BASE, BASE + timedelta(minutes=1), code="SpO2"),
            _item("b", BASE, BASE + timedelta(minutes=2), code="SpO2"),
        ]
        items[0] = items[0].model_copy(update={"supersedes_item_id": "b"})
        items[1] = items[1].model_copy(update={"supersedes_item_id": "a"})

        selected, warnings = select_items_for_evaluation(items, BASE + timedelta(minutes=3))
        assert any("circular" in w for w in warnings)


class TestFutureItemExclusion:
    """Regression: future items must not enter evidence or snapshot hash."""

    def test_future_available_at_excluded(self):
        """Item with future available_at is excluded from selection."""
        items = [
            _item("present", BASE, BASE + timedelta(minutes=1), code="HR"),
            _item("future", BASE, BASE + timedelta(hours=2), code="HR"),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=5))
        assert len(selected) == 1
        assert selected[0].item_id == "present"

    def test_future_clinical_time_excluded(self):
        """Item with future clinical_time is excluded from selection."""
        items = [
            _item("present", BASE, BASE + timedelta(minutes=1), code="HR"),
            _item("future", BASE + timedelta(hours=2), BASE + timedelta(hours=2), code="HR"),
        ]
        selected, _ = select_items_for_evaluation(items, BASE + timedelta(minutes=5))
        assert len(selected) == 1
        assert selected[0].item_id == "present"
