"""M7 数据源管理 API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# DataSource
# ---------------------------------------------------------------------------


class CreateDataSourceRequest(BaseModel):
    """创建数据源请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    source_type: str
    description: str = ""
    protocol_config: dict[str, Any] = Field(default_factory=dict)
    auth_config_ref: str = ""

    @field_validator("name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name 不能为空")
        return v

    @field_validator("source_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        valid = {"hl7v2", "fhir", "csv", "json_api", "manual", "database", "custom"}
        if v not in valid:
            raise ValueError(f"source_type 必须是 {valid} 之一")
        return v


class UpdateDataSourceRequest(BaseModel):
    """更新数据源请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str | None = None
    description: str | None = None
    protocol_config: dict[str, Any] | None = None
    auth_config_ref: str | None = None
    status: str | None = None
    expected_version: int | None = None

    @field_validator("status")
    @classmethod
    def _valid_status(cls, v: str | None) -> str | None:
        if v is not None and v not in {"active", "inactive", "maintenance"}:
            raise ValueError("status 必须是 active/inactive/maintenance")
        return v


class DataSourceDTO(BaseModel):
    """数据源响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    organization_id: str
    name: str
    source_type: str
    status: str
    protocol_config: dict[str, Any] = Field(default_factory=dict)
    auth_config_ref: str = ""
    description: str = ""
    created_at: str
    updated_at: str
    version: int
    endpoint_count: int = 0
    latest_health_status: str = ""


class DataSourceListDTO(BaseModel):
    """数据源列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[DataSourceDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


class CreateEndpointRequest(BaseModel):
    """创建端点请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    endpoint_type: str
    name: str = ""
    url: str = ""
    host: str = ""
    port: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("endpoint_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        if v not in {"push", "pull", "stream"}:
            raise ValueError("endpoint_type 必须是 push/pull/stream")
        return v


class UpdateEndpointRequest(BaseModel):
    """更新端点请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str | None = None
    url: str | None = None
    host: str | None = None
    port: int | None = None
    metadata: dict[str, Any] | None = None


class EndpointDTO(BaseModel):
    """端点响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    endpoint_id: str
    source_id: str
    organization_id: str
    endpoint_type: str
    name: str = ""
    url: str = ""
    host: str = ""
    port: int | None = None
    status: str
    last_check_at: str | None = None
    last_success_at: str | None = None
    error_count: int = 0
    consecutive_errors: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class EndpointListDTO(BaseModel):
    """端点列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[EndpointDTO]
    total_count: int


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


class HealthSnapshotDTO(BaseModel):
    """健康快照响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    snapshot_id: str
    source_id: str
    checked_at: str
    status: str
    latency_ms: float | None = None
    error_rate: float = 0.0
    endpoint_statuses: dict[str, str] = Field(default_factory=dict)
    detail: dict[str, Any] = Field(default_factory=dict)


class HealthHistoryDTO(BaseModel):
    """健康历史响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    snapshots: list[HealthSnapshotDTO]


# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------


class DataSourceErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
