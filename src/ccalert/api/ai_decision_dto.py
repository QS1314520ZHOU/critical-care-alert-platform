"""M9 AI 决策支持 API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# AI Model Version
# ---------------------------------------------------------------------------


class RegisterModelRequest(BaseModel):
    """注册 AI 模型请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_name: str
    model_type: str
    version: str
    description: str = ""
    framework: str = ""
    supported_domains: list[str] = Field(default_factory=list)
    config_json: dict[str, Any] = Field(default_factory=dict)
    content_hash: str = ""

    @field_validator("model_name", "model_type", "version")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("model_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        valid = {"llm", "ml", "rule_engine", "hybrid"}
        if v not in valid:
            raise ValueError(f"model_type 必须是 {valid} 之一")
        return v


class AiModelDTO(BaseModel):
    """AI 模型响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    model_name: str
    model_type: str
    version: str
    status: str
    description: str = ""
    framework: str = ""
    supported_domains: list[str] = Field(default_factory=list)
    accuracy: float | None = None
    sensitivity: float | None = None
    specificity: float | None = None
    auroc: float | None = None
    organization_id: str = ""
    created_at: str
    activated_at: str | None = None


class AiModelListDTO(BaseModel):
    """AI 模型列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[AiModelDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# AI Inference
# ---------------------------------------------------------------------------


class CreateInferenceRequest(BaseModel):
    """创建推理请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    model_version: str
    input_snapshot: dict[str, Any] = Field(default_factory=dict)
    input_snapshot_hash: str = ""
    patient_id: str = ""
    encounter_id: str = ""
    risk_event_id: str = ""
    requesting_rule_id: str = ""

    @field_validator("model_id", "model_version")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class CompleteInferenceRequest(BaseModel):
    """完成推理请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    prediction: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.0
    uncertainty: float | None = None
    explanations: list[dict[str, Any]] = Field(default_factory=list)


class FailInferenceRequest(BaseModel):
    """记录推理失败请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reason: str = ""


class AiInferenceResultDTO(BaseModel):
    """推理结果响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    result_id: str
    request_id: str
    model_id: str
    model_version: str
    organization_id: str
    status: str
    prediction: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.0
    uncertainty: float | None = None
    explanation_count: int = 0
    patient_id: str = ""
    encounter_id: str = ""
    risk_event_id: str = ""
    started_at: str | None = None
    completed_at: str | None = None
    latency_ms: float = 0.0
    is_degraded: bool = False
    degradation_reason: str = ""
    confirmation_status: str = ""


class AiInferenceResultListDTO(BaseModel):
    """推理结果列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[AiInferenceResultDTO]
    total_count: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Human Confirmation
# ---------------------------------------------------------------------------


class ConfirmAiOutputRequest(BaseModel):
    """确认 AI 输出请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    is_agree: bool = True
    comment: str = ""


class OverrideAiOutputRequest(BaseModel):
    """覆盖 AI 输出请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    override_prediction: dict[str, Any] = Field(default_factory=dict)
    comment: str = ""


class AiConfirmationDTO(BaseModel):
    """确认记录响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    confirmation_id: str
    result_id: str
    organization_id: str
    status: str
    actor_id: str = ""
    is_agree: bool | None = None
    feedback_comment: str = ""
    created_at: str
    confirmed_at: str | None = None


class AiConfirmationListDTO(BaseModel):
    """确认记录列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[AiConfirmationDTO]
    total_count: int


# ---------------------------------------------------------------------------
# Degradation
# ---------------------------------------------------------------------------


class RecordDegradationRequest(BaseModel):
    """记录降级请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    reason: str
    triggered_by: str = "manual"
    fallback_strategy: str = ""


class AiDegradationRecordDTO(BaseModel):
    """降级记录响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    model_id: str
    organization_id: str
    reason: str
    triggered_by: str
    fallback_strategy: str
    created_at: str


class AiDegradationListDTO(BaseModel):
    """降级记录列表响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[AiDegradationRecordDTO]
    total_count: int = 0


# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------


class AiDecisionErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
