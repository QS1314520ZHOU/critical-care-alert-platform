"""患者临床上下文：扫描器唯一允许接收的输入。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .clinical_event import ClinicalEvent, DataQualityIssue
from .device import DeviceBinding
from .medication import MedicationAdministration, MedicationOrder
from .observation import Observation
from .procedure import ProcedureRecord
from .scoring.organ_support import (
    CeilingOfTreatmentContext,
    DeliriumTreatmentAdministration,
    GCSAssessment,
    MechanicalCirculatorySupport,
    MotorResponseAssessment,
    RenalReplacementTherapy,
    RespiratorySupport,
    SedationEpisode,
)


class PatientContext(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    # 组织范围
    organization_id: str
    facility_id: str

    # 患者标识
    patient_id: str
    encounter_id: str

    # 就诊类型
    encounter_type: str

    # 位置（允许为空，院前或转运中可能无固定位置）
    location_id: str | None = None
    location_type: str | None = None
    dept_code: str | None = None
    ward_code: str | None = None
    bed_code: str | None = None

    # 时间线
    admission_time: datetime | None = None
    location_admission_time: datetime | None = None
    snapshot_time: datetime

    # 患者基本信息
    age: int | None = None
    sex: str | None = None
    weight_kg: float | None = None

    # 临床数据
    observations: list[Observation] = []
    medication_orders: list[MedicationOrder] = []
    medication_administrations: list[MedicationAdministration] = []
    procedures: list[ProcedureRecord] = []
    device_bindings: list[DeviceBinding] = []
    clinical_events: list[ClinicalEvent] = []

    # 器官支持数据（SOFA-2 等高级评分所需）
    respiratory_supports: list[RespiratorySupport] = []
    circulatory_supports: list[MechanicalCirculatorySupport] = []
    rrt_records: list[RenalReplacementTherapy] = []
    gcs_assessments: list[GCSAssessment] = []
    motor_assessments: list[MotorResponseAssessment] = []
    sedation_episodes: list[SedationEpisode] = []
    delirium_administrations: list[DeliriumTreatmentAdministration] = []
    ceiling_contexts: list[CeilingOfTreatmentContext] = []

    # 数据质量
    data_quality_issues: list[DataQualityIssue] = []

    @field_validator("organization_id", "facility_id", "patient_id", "encounter_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("snapshot_time", "admission_time", "location_admission_time")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v
