"""Timeline fixtures for M4 testing.

All data is synthetic and de-identified. No real patient data.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from ccalert.domain.timeline.models import PatientTimeline, TimelineItem, TimelineItemType

# Base time for all fixtures
BASE = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)


def _obs(
    code: str,
    value: float,
    unit: str = "",
    *,
    observed_at: datetime | None = None,
) -> Observation:
    return Observation(
        category=ObservationCategory.VITAL_SIGN,
        code=code,
        display_name=code,
        value_number=value,
        unit=unit,
        observed_at=observed_at or BASE,
    )


def _item(
    item_id: str,
    obs: Observation,
    *,
    clinical_time: datetime | None = None,
    available_at: datetime | None = None,
    item_type: TimelineItemType = TimelineItemType.OBSERVATION,
    revision: int = 0,
    supersedes_item_id: str | None = None,
) -> TimelineItem:
    return TimelineItem(
        item_id=item_id,
        item_type=item_type,
        clinical_time=clinical_time or obs.observed_at,
        available_at=available_at or obs.observed_at,
        observation=obs,
        revision=revision,
        supersedes_item_id=supersedes_item_id,
    )


def _t(offset_hours: float = 0, offset_minutes: float = 0) -> datetime:
    """Helper to create offset time from BASE."""
    return BASE + timedelta(hours=offset_hours, minutes=offset_minutes)


def _make_items(
    prefix: str,
    obs_list: list[Observation],
    clinical_time: datetime,
    available_offset_minutes: int = 1,
) -> list[TimelineItem]:
    """Helper to create timeline items from observations."""
    avail = clinical_time + timedelta(minutes=available_offset_minutes)
    return [
        _item(f"{prefix}-{i:03d}", obs, clinical_time=clinical_time, available_at=avail)
        for i, obs in enumerate(obs_list)
    ]


# ====================================================================
# SOFA-2 observation helpers
# ====================================================================


def _sofa2_normal(t: datetime) -> list[Observation]:
    """SOFA-2 observations: normal."""
    return [
        _obs("GCS", 15, "score", observed_at=t),
        _obs("PaO2", 400, "mmHg", observed_at=t),
        _obs("FiO2", 0.21, "fraction", observed_at=t),
        _obs("PLT", 200, "10^9/L", observed_at=t),
        _obs("TBIL", 0.8, "mg/dL", observed_at=t),
        _obs("CREA", 0.9, "mg/dL", observed_at=t),
        _obs("MAP", 85, "mmHg", observed_at=t),
    ]


def _sofa2_mild(t: datetime) -> list[Observation]:
    """SOFA-2 observations: mildly abnormal."""
    return [
        _obs("GCS", 13, "score", observed_at=t),
        _obs("PaO2", 300, "mmHg", observed_at=t),
        _obs("FiO2", 0.3, "fraction", observed_at=t),
        _obs("PLT", 150, "10^9/L", observed_at=t),
        _obs("TBIL", 1.5, "mg/dL", observed_at=t),
        _obs("CREA", 1.2, "mg/dL", observed_at=t),
        _obs("MAP", 75, "mmHg", observed_at=t),
    ]


def _sofa2_moderate(t: datetime) -> list[Observation]:
    """SOFA-2 observations: moderately abnormal."""
    return [
        _obs("GCS", 9, "score", observed_at=t),
        _obs("PaO2", 150, "mmHg", observed_at=t),
        _obs("FiO2", 0.5, "fraction", observed_at=t),
        _obs("PLT", 80, "10^9/L", observed_at=t),
        _obs("TBIL", 3.0, "mg/dL", observed_at=t),
        _obs("CREA", 2.5, "mg/dL", observed_at=t),
        _obs("MAP", 65, "mmHg", observed_at=t),
    ]


def _sofa2_severe(t: datetime) -> list[Observation]:
    """SOFA-2 observations: severely abnormal."""
    return [
        _obs("GCS", 5, "score", observed_at=t),
        _obs("PaO2", 80, "mmHg", observed_at=t),
        _obs("FiO2", 0.8, "fraction", observed_at=t),
        _obs("PLT", 40, "10^9/L", observed_at=t),
        _obs("TBIL", 6.0, "mg/dL", observed_at=t),
        _obs("CREA", 4.0, "mg/dL", observed_at=t),
        _obs("MAP", 55, "mmHg", observed_at=t),
    ]


# ====================================================================
# Scenario 1: Gradual Deterioration
# ====================================================================


def gradual_deterioration() -> PatientTimeline:
    """Patient gradually deteriorates from normal to critical.

    T=0h: Normal (SOFA-2 ~0)
    T=2h: Mildly abnormal (SOFA-2 ~2-3)
    T=4h: Moderately abnormal (SOFA-2 ~6-8)
    T=6h: Severely abnormal (SOFA-2 ~10-12)
    """
    items = []
    items.extend(_make_items("gd-0", _sofa2_normal(BASE), BASE))
    items.extend(_make_items("gd-2", _sofa2_mild(_t(2)), _t(2)))
    items.extend(_make_items("gd-4", _sofa2_moderate(_t(4)), _t(4)))
    items.extend(_make_items("gd-6", _sofa2_severe(_t(6)), _t(6)))

    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-gd",
        encounter_id="enc-gd",
        timeline_id="tl-gradual-deterioration",
        items=items,
        evaluation_points=[_t(1), _t(3), _t(5), _t(7)],
        metadata={"weight_kg": "70"},
    )


# ====================================================================
# Scenario 2: Same-Time Data Revision
# ====================================================================


def same_time_revision() -> PatientTimeline:
    """Same clinical time, different available_at (revision).

    T=0h: GCS=15, available_at=T+1min
    T=0h: GCS=12 (revision), available_at=T+5min
    """
    base_obs = [
        _obs("PaO2", 400, "mmHg"),
        _obs("FiO2", 0.21, "fraction"),
        _obs("PLT", 200, "10^9/L"),
        _obs("TBIL", 0.8, "mg/dL"),
        _obs("CREA", 0.9, "mg/dL"),
        _obs("MAP", 85, "mmHg"),
    ]

    items = _make_items("rev-base", base_obs, BASE)

    # Original GCS
    items.append(
        _item(
            "rev-gcs-orig",
            _obs("GCS", 15, "score"),
            clinical_time=BASE,
            available_at=BASE + timedelta(minutes=1),
            revision=0,
        )
    )
    # GCS revision (worse)
    items.append(
        _item(
            "rev-gcs-rev",
            _obs("GCS", 12, "score"),
            clinical_time=BASE,
            available_at=BASE + timedelta(minutes=5),
            revision=1,
            supersedes_item_id="rev-gcs-orig",
        )
    )

    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-rev",
        encounter_id="enc-rev",
        timeline_id="tl-same-time-revision",
        items=items,
        evaluation_points=[_t(0, 3), _t(0, 6)],
        metadata={"weight_kg": "70"},
    )


# ====================================================================
# Scenario 3: Missing Data
# ====================================================================


def missing_data() -> PatientTimeline:
    """Timeline with missing data points. Only GCS available."""
    items = [_item("md-gcs", _obs("GCS", 15, "score"), clinical_time=BASE, available_at=_t(0, 1))]

    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-md",
        encounter_id="enc-md",
        timeline_id="tl-missing-data",
        items=items,
        evaluation_points=[_t(0, 5)],
        metadata={"weight_kg": "70"},
    )


# ====================================================================
# Scenario 4: Future Data Leakage
# ====================================================================


def future_data() -> PatientTimeline:
    """Timeline with data from the future relative to evaluation."""
    items = _make_items("fd-now", _sofa2_normal(BASE), BASE)
    items.extend(_make_items("fd-future", _sofa2_severe(_t(2)), _t(2)))

    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-fd",
        encounter_id="enc-fd",
        timeline_id="tl-future-data",
        items=items,
        evaluation_points=[_t(1)],
        metadata={"weight_kg": "70"},
    )


# ====================================================================
# Scenario 5: Post-Intervention Improvement
# ====================================================================


def post_intervention_improvement() -> PatientTimeline:
    """Patient improves after intervention.

    T=0h: Normal → T=2h: Abnormal → T=4h: Improving → T=6h: Normal
    """
    items = []
    items.extend(_make_items("pi-0", _sofa2_normal(BASE), BASE))
    items.extend(_make_items("pi-2", _sofa2_moderate(_t(2)), _t(2)))
    items.extend(_make_items("pi-4", _sofa2_mild(_t(4)), _t(4)))
    items.extend(_make_items("pi-6", _sofa2_normal(_t(6)), _t(6)))

    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-pi",
        encounter_id="enc-pi",
        timeline_id="tl-post-intervention",
        items=items,
        evaluation_points=[_t(1), _t(3), _t(5), _t(7)],
        metadata={"weight_kg": "70"},
    )


# ====================================================================
# Scenario 6: Relapse After Resolution
# ====================================================================


def relapse_after_resolution() -> PatientTimeline:
    """Patient relapses after resolution.

    Phase 1: Deterioration (SOFA-2 ~8)
    Phase 3A: Relapse within window (SOFA-2 ~7)
    """
    items = []
    items.extend(_make_items("rr-0", _sofa2_moderate(BASE), BASE))
    items.extend(_make_items("rr-24", _sofa2_moderate(_t(24)), _t(24)))

    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-rr",
        encounter_id="enc-rr",
        timeline_id="tl-relapse-after-resolution",
        items=items,
        evaluation_points=[_t(1), _t(25)],
        metadata={"weight_kg": "70"},
    )


# ====================================================================
# Scenario 7: Cross-Patient Isolation
# ====================================================================


def cross_patient_timeline_a() -> PatientTimeline:
    """Patient A timeline for isolation testing."""
    items = [_item("cpa-hr", _obs("HR", 80, "bpm"), clinical_time=BASE, available_at=_t(0, 1))]
    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-A",
        encounter_id="enc-A",
        timeline_id="tl-cross-patient-a",
        items=items,
        evaluation_points=[_t(0, 5)],
    )


def cross_patient_timeline_b() -> PatientTimeline:
    """Patient B timeline for isolation testing."""
    items = [_item("cpb-hr", _obs("HR", 80, "bpm"), clinical_time=BASE, available_at=_t(0, 1))]
    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-B",
        encounter_id="enc-B",
        timeline_id="tl-cross-patient-b",
        items=items,
        evaluation_points=[_t(0, 5)],
    )


# ====================================================================
# Scenario 8: Scope Contamination
# ====================================================================


def scope_contamination() -> PatientTimeline:
    """Timeline with items from different patient scope."""
    from ccalert.domain.scoring.organ_support import (
        RespiratorySupport,
        RespiratorySupportType,
    )

    items = [_item("sc-hr", _obs("HR", 80, "bpm"), clinical_time=BASE, available_at=_t(0, 1))]

    wrong_resp = RespiratorySupport(
        support_id="resp-wrong",
        patient_id="OTHER_PATIENT",
        encounter_id="enc-sc",
        organization_id="org1",
        facility_id="fac1",
        support_type=RespiratorySupportType.IMV,
        started_at=BASE,
    )

    items.append(
        TimelineItem(
            item_id="sc-resp",
            item_type=TimelineItemType.RESPIRATORY_SUPPORT,
            clinical_time=BASE,
            available_at=_t(0, 1),
            respiratory_support=wrong_resp,
        )
    )

    return PatientTimeline(
        organization_id="org1",
        facility_id="fac1",
        patient_id="pat-sc",
        encounter_id="enc-sc",
        timeline_id="tl-scope-contamination",
        items=items,
        evaluation_points=[_t(0, 5)],
    )


# ====================================================================
# All fixtures
# ====================================================================

ALL_FIXTURES = {
    "gradual_deterioration": gradual_deterioration,
    "same_time_revision": same_time_revision,
    "missing_data": missing_data,
    "future_data": future_data,
    "post_intervention_improvement": post_intervention_improvement,
    "relapse_after_resolution": relapse_after_resolution,
    "cross_patient_a": cross_patient_timeline_a,
    "cross_patient_b": cross_patient_timeline_b,
    "scope_contamination": scope_contamination,
}
