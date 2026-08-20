"""M7.4 数据质量事件 API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateIncidentRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    incident_type: str
    severity: str = "medium"
    title: str = ""
    description: str = ""
    source_id: str = ""
    encounter_id: str = ""
    affected_code: str = ""
    detail: dict[str, Any] = Field(default_factory=dict)

    @field_validator("incident_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        valid = {
            "missing_data",
            "duplicate_data",
            "out_of_range",
            "late_arrival",
            "stale_data",
            "format_error",
            "encoding_error",
            "unit_mismatch",
            "source_unavailable",
            "other",
        }
        if v not in valid:
            raise ValueError(f"incident_type 必须是 {valid} 之一")
        return v

    @field_validator("severity")
    @classmethod
    def _valid_severity(cls, v: str) -> str:
        if v not in {"low", "medium", "high", "critical"}:
            raise ValueError("severity 必须是 low/medium/high/critical")
        return v


class TransitionIncidentRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    new_status: str
    root_cause: str = ""
    resolution: str = ""

    @field_validator("new_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        valid = {"detected", "analyzing", "root_cause_identified", "fixing", "resolved", "closed", "ignored"}
        if v not in valid:
            raise ValueError(f"new_status 必须是 {valid} 之一")
        return v


class IncidentDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    incident_id: str
    organization_id: str
    source_id: str = ""
    encounter_id: str = ""
    incident_type: str
    severity: str
    status: str
    title: str = ""
    description: str = ""
    affected_code: str = ""
    root_cause: str = ""
    resolution: str = ""
    detail: dict[str, Any] = Field(default_factory=dict)
    detected_at: str
    updated_at: str
    resolved_at: str | None = None


class IncidentListDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    items: list[IncidentDTO]
    total_count: int


class IncidentErrorResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    error: str
    detail: str = ""
