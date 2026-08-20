"""数据源管理领域模型。

覆盖：
- DataSource: 外部数据源实体
- Endpoint: 数据接口端点
- SourceHealthSnapshot: 接口健康快照
- DataSourceStatus / EndpointStatus / HealthStatus: 状态枚举
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DataSourceType(StrEnum):
    """数据源类型。"""

    HL7V2 = "hl7v2"
    FHIR = "fhir"
    CSV = "csv"
    JSON_API = "json_api"
    MANUAL = "manual"
    DATABASE = "database"
    CUSTOM = "custom"


class DataSourceStatus(StrEnum):
    """数据源状态。"""

    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"


class EndpointType(StrEnum):
    """端点类型。"""

    PUSH = "push"  # 数据源主动推送
    PULL = "pull"  # 系统主动拉取
    STREAM = "stream"  # 持续流式


class EndpointStatus(StrEnum):
    """端点状态。"""

    ONLINE = "online"
    OFFLINE = "offline"
    DEGRADED = "degraded"


class HealthStatus(StrEnum):
    """健康状态。"""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


# ---------------------------------------------------------------------------
# DataSource 聚合根
# ---------------------------------------------------------------------------


class DataSource(BaseModel):
    """数据源实体。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    organization_id: str
    name: str
    source_type: DataSourceType
    status: DataSourceStatus = DataSourceStatus.ACTIVE
    protocol_config: dict[str, Any] = Field(default_factory=dict)
    auth_config_ref: str = ""  # 凭证引用 ID，不明文存储密钥
    description: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("source_id", "organization_id", "name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def activate(self) -> DataSource:
        """激活数据源。"""
        if self.status == DataSourceStatus.ACTIVE:
            return self
        return self.model_copy(
            update={
                "status": DataSourceStatus.ACTIVE,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def deactivate(self) -> DataSource:
        """停用数据源。"""
        if self.status == DataSourceStatus.INACTIVE:
            return self
        return self.model_copy(
            update={
                "status": DataSourceStatus.INACTIVE,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def set_maintenance(self) -> DataSource:
        """设置为维护模式。"""
        if self.status == DataSourceStatus.MAINTENANCE:
            return self
        return self.model_copy(
            update={
                "status": DataSourceStatus.MAINTENANCE,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def update_info(
        self,
        name: str | None = None,
        description: str | None = None,
        protocol_config: dict[str, Any] | None = None,
        auth_config_ref: str | None = None,
    ) -> DataSource:
        """更新基本信息。"""
        updates: dict[str, Any] = {"updated_at": datetime.now(UTC), "version": self.version + 1}
        if name is not None:
            updates["name"] = name
        if description is not None:
            updates["description"] = description
        if protocol_config is not None:
            updates["protocol_config"] = protocol_config
        if auth_config_ref is not None:
            updates["auth_config_ref"] = auth_config_ref
        return self.model_copy(update=updates)


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


class Endpoint(BaseModel):
    """数据接口端点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    endpoint_id: str
    source_id: str
    organization_id: str
    endpoint_type: EndpointType
    name: str = ""
    url: str = ""
    host: str = ""
    port: int | None = None
    status: EndpointStatus = EndpointStatus.OFFLINE
    last_check_at: datetime | None = None
    last_success_at: datetime | None = None
    error_count: int = 0
    consecutive_errors: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("endpoint_id", "source_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("last_check_at", "last_success_at", "created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def mark_online(self, latency_ms: float | None = None) -> Endpoint:
        """标记为在线。"""
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": EndpointStatus.ONLINE,
                "last_check_at": now,
                "last_success_at": now,
                "consecutive_errors": 0,
                "updated_at": now,
                **({"metadata": {**self.metadata, "last_latency_ms": latency_ms}} if latency_ms is not None else {}),
            }
        )

    def mark_offline(self, error_message: str = "") -> Endpoint:
        """标记为离线。"""
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": EndpointStatus.OFFLINE,
                "last_check_at": now,
                "error_count": self.error_count + 1,
                "consecutive_errors": self.consecutive_errors + 1,
                "updated_at": now,
                **({"metadata": {**self.metadata, "last_error": error_message}} if error_message else {}),
            }
        )

    def mark_degraded(self, latency_ms: float | None = None) -> Endpoint:
        """标记为降级。"""
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": EndpointStatus.DEGRADED,
                "last_check_at": now,
                "updated_at": now,
                **({"metadata": {**self.metadata, "last_latency_ms": latency_ms}} if latency_ms is not None else {}),
            }
        )


# ---------------------------------------------------------------------------
# SourceHealthSnapshot
# ---------------------------------------------------------------------------


class SourceHealthSnapshot(BaseModel):
    """数据源健康快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_id: str
    source_id: str
    organization_id: str
    checked_at: datetime
    status: HealthStatus
    latency_ms: float | None = None
    error_rate: float = 0.0
    endpoint_statuses: dict[str, EndpointStatus] = Field(default_factory=dict)
    detail: dict[str, Any] = Field(default_factory=dict)

    @field_validator("snapshot_id", "source_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("checked_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v
