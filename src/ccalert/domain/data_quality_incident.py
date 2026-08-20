"""数据质量事件领域模型。

覆盖：
- DataQualityIncident: 数据质量事件
- IncidentStatus / IncidentSeverity: 枚举
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class IncidentStatus(StrEnum):
    """事件状态。"""

    DETECTED = "detected"  # 已检测
    ANALYZING = "analyzing"  # 分析中
    ROOT_CAUSE_IDENTIFIED = "root_cause_identified"  # 已定位根因
    FIXING = "fixing"  # 修复中
    RESOLVED = "resolved"  # 已解决
    CLOSED = "closed"  # 已关闭
    IGNORED = "ignored"  # 已忽略


class IncidentSeverity(StrEnum):
    """事件严重程度。"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class IncidentType(StrEnum):
    """事件类型。"""

    MISSING_DATA = "missing_data"  # 数据缺失
    DUPLICATE_DATA = "duplicate_data"  # 数据重复
    OUT_OF_RANGE = "out_of_range"  # 超出范围
    LATE_ARRIVAL = "late_arrival"  # 数据迟到
    STALE_DATA = "stale_data"  # 数据过期
    FORMAT_ERROR = "format_error"  # 格式错误
    ENCODING_ERROR = "encoding_error"  # 编码错误
    UNIT_MISMATCH = "unit_mismatch"  # 单位不匹配
    SOURCE_UNAVAILABLE = "source_unavailable"  # 数据源不可用
    OTHER = "other"


class DataQualityIncident(BaseModel):
    """数据质量事件。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    incident_id: str
    organization_id: str
    source_id: str = ""  # 数据源 ID
    encounter_id: str = ""  # 关联住院记录
    incident_type: IncidentType
    severity: IncidentSeverity = IncidentSeverity.MEDIUM
    status: IncidentStatus = IncidentStatus.DETECTED
    title: str = ""  # 事件标题
    description: str = ""  # 事件描述
    affected_code: str = ""  # 受影响的临床编码
    affected_time_range: str = ""  # 受影响的时间范围
    root_cause: str = ""  # 根因分析
    resolution: str = ""  # 解决方案
    detail: dict[str, Any] = Field(default_factory=dict)  # 附加详情
    detected_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    resolved_at: datetime | None = None

    @field_validator("incident_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("detected_at", "updated_at", "resolved_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def transition(self, new_status: IncidentStatus, **kwargs: Any) -> DataQualityIncident:
        """状态转换。"""
        now = datetime.now(UTC)
        updates: dict[str, Any] = {"status": new_status, "updated_at": now}
        if "root_cause" in kwargs:
            updates["root_cause"] = kwargs["root_cause"]
        if "resolution" in kwargs:
            updates["resolution"] = kwargs["resolution"]
        if new_status in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED):
            updates["resolved_at"] = now
        return self.model_copy(update=updates)
