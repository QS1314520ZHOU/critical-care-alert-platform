"""M7.3 死信队列与重放 API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateDeadLetterRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    source_id: str = ""
    source_system: str = ""
    message_type: str = ""
    original_payload: dict[str, Any] = Field(default_factory=dict)
    error_message: str = ""
    error_code: str = ""
    retry_count: int = 0


class DeadLetterDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    record_id: str
    organization_id: str
    source_id: str = ""
    source_system: str = ""
    message_type: str = ""
    original_payload: dict[str, Any] = Field(default_factory=dict)
    error_message: str = ""
    error_code: str = ""
    retry_count: int = 0
    max_retries: int = 3
    status: str
    resolution_note: str = ""
    created_at: str
    updated_at: str
    resolved_at: str | None = None


class DeadLetterListDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    items: list[DeadLetterDTO]
    total_count: int


class ResolveDeadLetterRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    note: str = ""


class CreateReplayRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    record_ids: list[str]

    @field_validator("record_ids")
    @classmethod
    def _non_empty(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("record_ids 不能为空")
        return v


class ReplayJobDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    job_id: str
    organization_id: str
    record_ids: list[str] = Field(default_factory=list)
    status: str
    total_count: int = 0
    success_count: int = 0
    failure_count: int = 0
    error_message: str = ""
    created_at: str
    started_at: str | None = None
    completed_at: str | None = None


class ReplayJobListDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    items: list[ReplayJobDTO]
    total_count: int


class DeadLetterErrorResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    error: str
    detail: str = ""
