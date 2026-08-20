"""医院感染管理领域模型。

覆盖：
- InfectionCase: 感染病例
- InfectionAlert: 感染告警
- AntibioticRecord: 抗菌药物使用记录
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class InfectionCaseStatus(StrEnum):
    """感染病例状态。"""

    SUSPECTED = "suspected"
    CONFIRMED = "confirmed"
    RULED_OUT = "ruled_out"
    TREATING = "treating"
    RESOLVED = "resolved"


class InfectionType(StrEnum):
    """感染类型。"""

    NOSOCOMIAL = "nosocomial"
    COMMUNITY = "community"
    DEVICE_RELATED = "device_related"
    SURGICAL_SITE = "surgical_site"
    BLOODSTREAM = "bloodstream"
    URINARY_TRACT = "urinary_tract"
    RESPIRATORY = "respiratory"
    OTHER = "other"


class InfectionAlertSeverity(StrEnum):
    """感染告警严重程度。"""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class InfectionAlertStatus(StrEnum):
    """感染告警状态。"""

    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class AntibioticRoute(StrEnum):
    """给药途径。"""

    ORAL = "oral"
    IV = "iv"
    IM = "im"
    TOPICAL = "topical"
    OTHER = "other"


# ---------------------------------------------------------------------------
# InfectionCase
# ---------------------------------------------------------------------------


class InfectionCase(BaseModel):
    """感染病例。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    infection_type: InfectionType
    infection_site: str = ""
    pathogen: str = ""
    pathogen_code: str = ""
    is_multiresistant: bool = False
    status: InfectionCaseStatus = InfectionCaseStatus.SUSPECTED
    onset_time: datetime | None = None
    confirmed_time: datetime | None = None
    resolved_time: datetime | None = None
    notes: str = ""
    created_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("case_id", "organization_id", "patient_id", "encounter_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at", "onset_time", "confirmed_time", "resolved_time")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def confirm(self) -> InfectionCase:
        """确认感染。"""
        if self.status != InfectionCaseStatus.SUSPECTED:
            raise ValueError(f"只有 SUSPECTED 状态可以确认，当前: {self.status}")
        return self.model_copy(
            update={
                "status": InfectionCaseStatus.CONFIRMED,
                "confirmed_time": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def start_treatment(self) -> InfectionCase:
        """开始治疗。"""
        if self.status != InfectionCaseStatus.CONFIRMED:
            raise ValueError(f"只有 CONFIRMED 状态可以开始治疗，当前: {self.status}")
        return self.model_copy(
            update={
                "status": InfectionCaseStatus.TREATING,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def resolve_case(self) -> InfectionCase:
        """解决感染病例。"""
        if self.status not in (InfectionCaseStatus.TREATING, InfectionCaseStatus.CONFIRMED):
            raise ValueError(f"只有 TREATING 或 CONFIRMED 状态可以解决，当前: {self.status}")
        return self.model_copy(
            update={
                "status": InfectionCaseStatus.RESOLVED,
                "resolved_time": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def rule_out(self) -> InfectionCase:
        """排除感染。"""
        if self.status != InfectionCaseStatus.SUSPECTED:
            raise ValueError(f"只有 SUSPECTED 状态可以排除，当前: {self.status}")
        return self.model_copy(
            update={
                "status": InfectionCaseStatus.RULED_OUT,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


# ---------------------------------------------------------------------------
# InfectionAlert
# ---------------------------------------------------------------------------


class InfectionAlert(BaseModel):
    """感染告警。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    alert_id: str
    organization_id: str
    patient_id: str
    case_id: str
    severity: InfectionAlertSeverity
    message: str
    status: InfectionAlertStatus = InfectionAlertStatus.ACTIVE
    acknowledged_by: str = ""
    resolved_by: str = ""
    resolved_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("alert_id", "organization_id", "patient_id", "case_id", "message")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "resolved_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def acknowledge(self, actor_id: str) -> InfectionAlert:
        """确认告警。"""
        if self.status != InfectionAlertStatus.ACTIVE:
            raise ValueError(f"只有 ACTIVE 状态可以确认，当前: {self.status}")
        return self.model_copy(
            update={
                "status": InfectionAlertStatus.ACKNOWLEDGED,
                "acknowledged_by": actor_id,
                "version": self.version + 1,
            }
        )

    def resolve(self, actor_id: str) -> InfectionAlert:
        """解决告警。"""
        if self.status not in (InfectionAlertStatus.ACTIVE, InfectionAlertStatus.ACKNOWLEDGED):
            raise ValueError(f"只有 ACTIVE 或 ACKNOWLEDGED 状态可以解决，当前: {self.status}")
        return self.model_copy(
            update={
                "status": InfectionAlertStatus.RESOLVED,
                "resolved_by": actor_id,
                "resolved_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def dismiss(self, actor_id: str) -> InfectionAlert:
        """驳回告警。"""
        if self.status == InfectionAlertStatus.DISMISSED:
            raise ValueError("告警已被驳回")
        return self.model_copy(
            update={
                "status": InfectionAlertStatus.DISMISSED,
                "resolved_by": actor_id,
                "resolved_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


# ---------------------------------------------------------------------------
# AntibioticRecord
# ---------------------------------------------------------------------------


class AntibioticRecord(BaseModel):
    """抗菌药物使用记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    antibiotic_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    case_id: str = ""
    drug_name: str
    drug_code: str = ""
    dose: float = 0.0
    dose_unit: str = "mg"
    route: AntibioticRoute = AntibioticRoute.IV
    frequency: str = ""
    start_time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    end_time: datetime | None = None
    is_prophylactic: bool = False
    reason: str = ""
    culture_result: str = ""
    de_escalated: bool = False
    notes: str = ""
    prescribed_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("antibiotic_id", "organization_id", "patient_id", "encounter_id", "drug_name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at", "start_time", "end_time")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def stop(self) -> AntibioticRecord:
        """停止用药。"""
        if self.end_time is not None:
            raise ValueError("药物已停止")
        return self.model_copy(
            update={
                "end_time": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def de_escalate(self) -> AntibioticRecord:
        """降阶梯治疗。"""
        if self.end_time is not None:
            raise ValueError("药物已停止，无法降阶梯")
        return self.model_copy(
            update={
                "de_escalated": True,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )
