"""Timeline domain models for historical patient replay.

PatientTimeline and TimelineItem represent a patient's clinical history
for deterministic replay through the evaluation pipeline.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..clinical_event import ClinicalEvent, DataQualityIssue
from ..device import DeviceBinding
from ..medication import MedicationAdministration, MedicationOrder
from ..observation import Observation
from ..procedure import ProcedureRecord
from ..scoring.organ_support import (
    CeilingOfTreatmentContext,
    DeliriumTreatmentAdministration,
    GCSAssessment,
    MechanicalCirculatorySupport,
    MotorResponseAssessment,
    RenalReplacementTherapy,
    RespiratorySupport,
    SedationEpisode,
)


class TimelineItemType(StrEnum):
    """Type of timeline item."""

    OBSERVATION = "observation"
    RESPIRATORY_SUPPORT = "respiratory_support"
    CIRCULATORY_SUPPORT = "circulatory_support"
    RRT = "rrt"
    GCS = "gcs"
    MOTOR = "motor"
    SEDATION = "sedation"
    DELIRIUM = "delirium"
    CEILING = "ceiling"
    MEDICATION_ORDER = "medication_order"
    MEDICATION_ADMINISTRATION = "medication_administration"
    PROCEDURE = "procedure"
    DEVICE_BINDING = "device_binding"
    CLINICAL_EVENT = "clinical_event"
    DATA_QUALITY_ISSUE = "data_quality_issue"


class TimelineItem(BaseModel):
    """A single clinical data item with dual timestamps.

    clinical_time: When the clinical event actually occurred.
    available_at: When this data became visible to the evaluation system.

    For revisions of the same clinical event:
    - Same clinical_time, different available_at
    - Later available_at supersedes earlier ones
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Identity
    item_id: str
    item_type: TimelineItemType

    # Dual timestamps
    clinical_time: datetime
    available_at: datetime

    # The actual clinical data (one of these will be set based on item_type)
    observation: Observation | None = None
    respiratory_support: RespiratorySupport | None = None
    circulatory_support: MechanicalCirculatorySupport | None = None
    rrt: RenalReplacementTherapy | None = None
    gcs: GCSAssessment | None = None
    motor: MotorResponseAssessment | None = None
    sedation: SedationEpisode | None = None
    delirium: DeliriumTreatmentAdministration | None = None
    ceiling: CeilingOfTreatmentContext | None = None
    medication_order: MedicationOrder | None = None
    medication_administration: MedicationAdministration | None = None
    procedure: ProcedureRecord | None = None
    device_binding: DeviceBinding | None = None
    clinical_event: ClinicalEvent | None = None
    data_quality_issue: DataQualityIssue | None = None

    # Revision tracking (optional)
    revision: int = 0
    supersedes_item_id: str | None = None

    @field_validator("clinical_time", "available_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return v

    @field_validator("item_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("item_id cannot be empty")
        return v


def _empty_timeline_items() -> list[TimelineItem]:
    return []


def _empty_datetime_list() -> list[datetime]:
    return []


def _empty_str_str_dict() -> dict[str, str]:
    return {}


class PatientTimeline(BaseModel):
    """A patient's clinical timeline for one encounter.

    Contains all clinical data items and evaluation points for replay.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # Scope
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str

    # Identity
    timeline_id: str

    # Clinical data items
    items: list[TimelineItem] = Field(default_factory=_empty_timeline_items)

    # Evaluation points (when to evaluate)
    evaluation_points: list[datetime] = Field(default_factory=_empty_datetime_list)

    # Metadata (non-sensitive, structured)
    metadata: dict[str, str] = Field(default_factory=_empty_str_str_dict)

    @field_validator("organization_id", "facility_id", "patient_id", "encounter_id", "timeline_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("scope fields cannot be empty")
        return v

    @field_validator("evaluation_points", mode="before")
    @classmethod
    def _validate_evaluation_points(cls, v: list[datetime]) -> list[datetime]:
        for dt in v:
            if dt.tzinfo is None:
                raise ValueError("evaluation_points must be timezone-aware")
        return v
