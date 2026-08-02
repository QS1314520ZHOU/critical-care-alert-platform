"""Demo scenario registry. Loads synthetic de-identified timelines.

All data is synthetic. No real patient names, IDs, or hospital names.
For local development and functional demonstration only.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.timeline.models import PatientTimeline, TimelineItem, TimelineItemType

# ---------------------------------------------------------------------------
# Base time and helpers
# ---------------------------------------------------------------------------

_BASE = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


def _t(offset_hours: float = 0, offset_minutes: float = 0) -> datetime:
    return _BASE + timedelta(hours=offset_hours, minutes=offset_minutes)


def _obs(code: str, value: float, unit: str = "", *, at: datetime | None = None) -> Observation:
    return Observation(
        category=ObservationCategory.VITAL_SIGN,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=at or _BASE,
    )


def _item(
    item_id: str,
    obs: Observation,
    *,
    clinical_time: datetime | None = None,
    available_at: datetime | None = None,
    revision: int = 0,
    supersedes_item_id: str | None = None,
) -> TimelineItem:
    return TimelineItem(
        item_id=item_id,
        item_type=TimelineItemType.OBSERVATION,
        clinical_time=clinical_time or obs.observed_at,
        available_at=available_at or obs.observed_at,
        observation=obs,
        revision=revision,
        supersedes_item_id=supersedes_item_id,
    )


def _make_items(prefix: str, obs_list: list[Observation], t: datetime, delay_min: int = 1) -> list[TimelineItem]:
    avail = t + timedelta(minutes=delay_min)
    return [_item(f"{prefix}-{i:03d}", o, clinical_time=t, available_at=avail) for i, o in enumerate(obs_list)]


# ---------------------------------------------------------------------------
# SOFA-2 observation bundles
# ---------------------------------------------------------------------------


def _sofa2_normal(t: datetime) -> list[Observation]:
    return [
        _obs("GCS", 15, "score", at=t),
        _obs("PaO2", 400, "mmHg", at=t),
        _obs("FiO2", 0.21, "fraction", at=t),
        _obs("PLT", 200, "10^9/L", at=t),
        _obs("TBIL", 0.8, "mg/dL", at=t),
        _obs("CREA", 0.9, "mg/dL", at=t),
        _obs("MAP", 85, "mmHg", at=t),
    ]


def _sofa2_mild(t: datetime) -> list[Observation]:
    return [
        _obs("GCS", 13, "score", at=t),
        _obs("PaO2", 300, "mmHg", at=t),
        _obs("FiO2", 0.3, "fraction", at=t),
        _obs("PLT", 150, "10^9/L", at=t),
        _obs("TBIL", 1.5, "mg/dL", at=t),
        _obs("CREA", 1.2, "mg/dL", at=t),
        _obs("MAP", 75, "mmHg", at=t),
    ]


def _sofa2_moderate(t: datetime) -> list[Observation]:
    return [
        _obs("GCS", 9, "score", at=t),
        _obs("PaO2", 150, "mmHg", at=t),
        _obs("FiO2", 0.5, "fraction", at=t),
        _obs("PLT", 80, "10^9/L", at=t),
        _obs("TBIL", 3.0, "mg/dL", at=t),
        _obs("CREA", 2.5, "mg/dL", at=t),
        _obs("MAP", 65, "mmHg", at=t),
    ]


def _sofa2_severe(t: datetime) -> list[Observation]:
    return [
        _obs("GCS", 5, "score", at=t),
        _obs("PaO2", 80, "mmHg", at=t),
        _obs("FiO2", 0.8, "fraction", at=t),
        _obs("PLT", 40, "10^9/L", at=t),
        _obs("TBIL", 6.0, "mg/dL", at=t),
        _obs("CREA", 4.0, "mg/dL", at=t),
        _obs("MAP", 55, "mmHg", at=t),
    ]


# ---------------------------------------------------------------------------
# Scenario definitions
# ---------------------------------------------------------------------------

SCENARIOS: dict[str, str] = {
    "gradual-deterioration": "Patient gradually deteriorates from normal to critical over 6 hours",
    "same-time-revision": "Same clinical time with data revision (GCS corrected from 15 to 12)",
    "missing-data": "Timeline with only partial data available (GCS only)",
    "future-data": "Timeline with data from the future relative to evaluation point",
    "post-intervention-improvement": "Patient improves after clinical intervention",
    "relapse-after-resolution": "Patient relapses after initial resolution",
}


def load_scenario(name: str) -> PatientTimeline:
    """Load a demo scenario by name. Raises ValueError for unknown scenarios."""
    loaders: dict[str, Callable[[], PatientTimeline]] = {
        "gradual-deterioration": _gradual_deterioration,
        "same-time-revision": _same_time_revision,
        "missing-data": _missing_data,
        "future-data": _future_data,
        "post-intervention-improvement": _post_intervention_improvement,
        "relapse-after-resolution": _relapse_after_resolution,
    }
    loader = loaders.get(name)
    if loader is None:
        raise ValueError(f"Unknown demo scenario: {name}. Available: {list(loaders.keys())}")
    return loader()


def _gradual_deterioration() -> PatientTimeline:
    items: list[TimelineItem] = []
    items.extend(_make_items("gd-0", _sofa2_normal(_BASE), _BASE))
    items.extend(_make_items("gd-2", _sofa2_mild(_t(2)), _t(2)))
    items.extend(_make_items("gd-4", _sofa2_moderate(_t(4)), _t(4)))
    items.extend(_make_items("gd-6", _sofa2_severe(_t(6)), _t(6)))
    return PatientTimeline(
        organization_id="org-demo",
        facility_id="fac-demo",
        patient_id="pat-demo-001",
        encounter_id="enc-demo-001",
        timeline_id="tl-gradual-deterioration",
        items=items,
        evaluation_points=[_t(1), _t(3), _t(5), _t(7)],
        metadata={"weight_kg": "70"},
    )


def _same_time_revision() -> PatientTimeline:
    base_obs = [
        _obs("PaO2", 400, "mmHg"),
        _obs("FiO2", 0.21, "fraction"),
        _obs("PLT", 200, "10^9/L"),
        _obs("TBIL", 0.8, "mg/dL"),
        _obs("CREA", 0.9, "mg/dL"),
        _obs("MAP", 85, "mmHg"),
    ]
    items = _make_items("rev-base", base_obs, _BASE)
    items.append(_item("rev-gcs-orig", _obs("GCS", 15, "score"), clinical_time=_BASE, available_at=_t(0, 1)))
    items.append(
        _item(
            "rev-gcs-rev",
            _obs("GCS", 12, "score"),
            clinical_time=_BASE,
            available_at=_t(0, 5),
            revision=1,
            supersedes_item_id="rev-gcs-orig",
        )
    )
    return PatientTimeline(
        organization_id="org-demo",
        facility_id="fac-demo",
        patient_id="pat-demo-002",
        encounter_id="enc-demo-002",
        timeline_id="tl-same-time-revision",
        items=items,
        evaluation_points=[_t(0, 3), _t(0, 6)],
        metadata={"weight_kg": "70"},
    )


def _missing_data() -> PatientTimeline:
    items = [_item("md-gcs", _obs("GCS", 15, "score"), clinical_time=_BASE, available_at=_t(0, 1))]
    return PatientTimeline(
        organization_id="org-demo",
        facility_id="fac-demo",
        patient_id="pat-demo-003",
        encounter_id="enc-demo-003",
        timeline_id="tl-missing-data",
        items=items,
        evaluation_points=[_t(0, 5)],
        metadata={"weight_kg": "70"},
    )


def _future_data() -> PatientTimeline:
    items = _make_items("fd-now", _sofa2_normal(_BASE), _BASE)
    items.extend(_make_items("fd-future", _sofa2_severe(_t(2)), _t(2)))
    return PatientTimeline(
        organization_id="org-demo",
        facility_id="fac-demo",
        patient_id="pat-demo-004",
        encounter_id="enc-demo-004",
        timeline_id="tl-future-data",
        items=items,
        evaluation_points=[_t(1)],
        metadata={"weight_kg": "70"},
    )


def _post_intervention_improvement() -> PatientTimeline:
    items: list[TimelineItem] = []
    items.extend(_make_items("pi-0", _sofa2_normal(_BASE), _BASE))
    items.extend(_make_items("pi-2", _sofa2_moderate(_t(2)), _t(2)))
    items.extend(_make_items("pi-4", _sofa2_mild(_t(4)), _t(4)))
    items.extend(_make_items("pi-6", _sofa2_normal(_t(6)), _t(6)))
    return PatientTimeline(
        organization_id="org-demo",
        facility_id="fac-demo",
        patient_id="pat-demo-005",
        encounter_id="enc-demo-005",
        timeline_id="tl-post-intervention",
        items=items,
        evaluation_points=[_t(1), _t(3), _t(5), _t(7)],
        metadata={"weight_kg": "70"},
    )


def _relapse_after_resolution() -> PatientTimeline:
    items: list[TimelineItem] = []
    items.extend(_make_items("rr-0", _sofa2_moderate(_BASE), _BASE))
    items.extend(_make_items("rr-24", _sofa2_moderate(_t(24)), _t(24)))
    return PatientTimeline(
        organization_id="org-demo",
        facility_id="fac-demo",
        patient_id="pat-demo-006",
        encounter_id="enc-demo-006",
        timeline_id="tl-relapse-after-resolution",
        items=items,
        evaluation_points=[_t(1), _t(25)],
        metadata={"weight_kg": "70"},
    )
