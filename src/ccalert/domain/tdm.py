"""治疗药物监测（TDM）领域模型。

覆盖：
- TdmRecord: TDM 检测记录
- TdmSchedule: TDM 监测计划
- TdmAlert: TDM 浓度告警
- TdmConcentrationResult: 浓度检测结果
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TdmRecordStatus(StrEnum):
    """TDM 记录状态。"""

    PENDING = "pending"
    COLLECTED = "collected"
    ANALYZED = "analyzed"
    REVIEWED = "reviewed"
    CANCELLED = "cancelled"


class TdmAlertSeverity(StrEnum):
    """TDM 告警严重程度。"""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class TdmAlertStatus(StrEnum):
    """TDM 告警状态。"""

    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class TdmScheduleFrequency(StrEnum):
    """TDM 监测频率。"""

    ONCE = "once"
    DAILY = "daily"
    EVERY_OTHER_DAY = "every_other_day"
    WEEKLY = "weekly"
    CUSTOM = "custom"


# ---------------------------------------------------------------------------
# TdmRecord
# ---------------------------------------------------------------------------


class TdmRecord(BaseModel):
    """TDM 检测记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    drug_name: str
    drug_code: str = ""
    dosage: float = 0.0
    dosage_unit: str = "mg"
    route: str = ""
    status: TdmRecordStatus = TdmRecordStatus.PENDING
    collection_time: datetime | None = None
    analysis_time: datetime | None = None
    notes: str = ""
    created_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("record_id", "organization_id", "patient_id", "encounter_id", "drug_name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at", "collection_time", "analysis_time")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def collect(self) -> TdmRecord:
        """标记为已采集。"""
        if self.status != TdmRecordStatus.PENDING:
            raise ValueError(f"只有 PENDING 状态可以标记为已采集，当前: {self.status}")
        return self.model_copy(
            update={
                "status": TdmRecordStatus.COLLECTED,
                "collection_time": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def analyze(self) -> TdmRecord:
        """标记为已分析。"""
        if self.status != TdmRecordStatus.COLLECTED:
            raise ValueError(f"只有 COLLECTED 状态可以标记为已分析，当前: {self.status}")
        return self.model_copy(
            update={
                "status": TdmRecordStatus.ANALYZED,
                "analysis_time": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def review(self) -> TdmRecord:
        """标记为已审核。"""
        if self.status != TdmRecordStatus.ANALYZED:
            raise ValueError(f"只有 ANALYZED 状态可以标记为已审核，当前: {self.status}")
        return self.model_copy(
            update={
                "status": TdmRecordStatus.REVIEWED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def cancel(self) -> TdmRecord:
        """取消记录。"""
        if self.status in (TdmRecordStatus.REVIEWED, TdmRecordStatus.CANCELLED):
            raise ValueError(f"已审核或已取消的记录不能取消，当前: {self.status}")
        return self.model_copy(
            update={
                "status": TdmRecordStatus.CANCELLED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


# ---------------------------------------------------------------------------
# TdmSchedule
# ---------------------------------------------------------------------------


class TdmSchedule(BaseModel):
    """TDM 监测计划。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schedule_id: str
    organization_id: str
    patient_id: str
    drug_name: str
    drug_code: str = ""
    frequency: TdmScheduleFrequency = TdmScheduleFrequency.ONCE
    target_trough: float | None = None
    target_peak: float | None = None
    concentration_unit: str = "mg/L"
    is_active: bool = True
    start_date: datetime = Field(default_factory=lambda: datetime.now(UTC))
    end_date: datetime | None = None
    notes: str = ""
    created_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("schedule_id", "organization_id", "patient_id", "drug_name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at", "start_date", "end_date")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def deactivate(self) -> TdmSchedule:
        """停用计划。"""
        if not self.is_active:
            return self
        return self.model_copy(
            update={
                "is_active": False,
                "end_date": datetime.now(UTC),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def activate(self) -> TdmSchedule:
        """激活计划。"""
        if self.is_active:
            return self
        return self.model_copy(
            update={
                "is_active": True,
                "start_date": datetime.now(UTC),
                "end_date": None,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


# ---------------------------------------------------------------------------
# TdmAlert
# ---------------------------------------------------------------------------


class TdmAlert(BaseModel):
    """TDM 浓度告警。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    alert_id: str
    organization_id: str
    patient_id: str
    record_id: str
    drug_name: str
    severity: TdmAlertSeverity
    message: str
    measured_value: float | None = None
    target_range_low: float | None = None
    target_range_high: float | None = None
    concentration_unit: str = "mg/L"
    status: TdmAlertStatus = TdmAlertStatus.ACTIVE
    acknowledged_by: str = ""
    resolved_by: str = ""
    resolved_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("alert_id", "organization_id", "patient_id", "record_id", "drug_name", "message")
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

    def acknowledge(self, actor_id: str) -> TdmAlert:
        """确认告警。"""
        if self.status != TdmAlertStatus.ACTIVE:
            raise ValueError(f"只有 ACTIVE 状态可以确认，当前: {self.status}")
        return self.model_copy(
            update={
                "status": TdmAlertStatus.ACKNOWLEDGED,
                "acknowledged_by": actor_id,
                "version": self.version + 1,
            }
        )

    def resolve(self, actor_id: str) -> TdmAlert:
        """解决告警。"""
        if self.status not in (TdmAlertStatus.ACTIVE, TdmAlertStatus.ACKNOWLEDGED):
            raise ValueError(f"只有 ACTIVE 或 ACKNOWLEDGED 状态可以解决，当前: {self.status}")
        return self.model_copy(
            update={
                "status": TdmAlertStatus.RESOLVED,
                "resolved_by": actor_id,
                "resolved_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def dismiss(self, actor_id: str) -> TdmAlert:
        """驳回告警。"""
        if self.status == TdmAlertStatus.DISMISSED:
            raise ValueError("告警已被驳回")
        return self.model_copy(
            update={
                "status": TdmAlertStatus.DISMISSED,
                "resolved_by": actor_id,
                "resolved_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )


# ---------------------------------------------------------------------------
# TdmConcentrationResult
# ---------------------------------------------------------------------------


class TdmConcentrationResult(BaseModel):
    """浓度检测结果。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    result_id: str
    record_id: str
    organization_id: str
    drug_name: str
    concentration: float
    concentration_unit: str = "mg/L"
    sample_type: str = ""
    reference_range_low: float | None = None
    reference_range_high: float | None = None
    is_within_range: bool | None = None
    analysis_method: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("result_id", "record_id", "organization_id", "drug_name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v
