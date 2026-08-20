"""AI 风险决策支持领域模型。

覆盖：
- AiModelVersion: AI 模型版本管理
- AiInferenceRequest: AI 推理请求
- AiInferenceResult: AI 推理结果
- AiExplanation: AI 输出解释
- AiHumanConfirmation: 人工确认记录
- AiDegradationRecord: AI 降级记录
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AiModelStatus(StrEnum):
    """AI 模型状态。"""

    REGISTERED = "registered"
    VALIDATING = "validating"
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    RETIRED = "retired"


class AiInferenceStatus(StrEnum):
    """AI 推理状态。"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    DEGRADED = "degraded"
    TIMEOUT = "timeout"


class AiConfirmationStatus(StrEnum):
    """人工确认状态。"""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    OVERRIDDEN = "overridden"


class AiExplanationType(StrEnum):
    """解释类型。"""

    FEATURE_IMPORTANCE = "feature_importance"
    RULE_TRACE = "rule_trace"
    SIMILAR_CASES = "similar_cases"
    COUNTERFACTUAL = "counterfactual"
    NATURAL_LANGUAGE = "natural_language"


# ---------------------------------------------------------------------------
# AiModelVersion — AI 模型版本
# ---------------------------------------------------------------------------


class AiModelVersion(BaseModel):
    """AI 模型版本——追踪模型元数据和部署状态。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    model_name: str
    model_type: str  # llm, ml, rule_engine, hybrid
    version: str
    status: AiModelStatus = AiModelStatus.REGISTERED

    # 元数据
    description: str = ""
    framework: str = ""  # pytorch, tensorflow, openai, etc.
    checkpoint_path: str = ""
    config_json: dict[str, Any] = Field(default_factory=dict)
    content_hash: str = ""

    # 能力声明
    supported_domains: list[str] = Field(default_factory=list)  # 预测的临床域
    supported_rule_ids: list[str] = Field(default_factory=list)  # 辅助的规则 ID
    input_schema: dict[str, Any] = Field(default_factory=dict)
    output_schema: dict[str, Any] = Field(default_factory=dict)

    # 性能指标
    accuracy: float | None = None
    sensitivity: float | None = None
    specificity: float | None = None
    auroc: float | None = None

    # 组织
    organization_id: str = ""
    created_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    activated_at: datetime | None = None
    retired_at: datetime | None = None

    # 限制
    max_input_tokens: int = 0
    timeout_seconds: float = 30.0
    rate_limit_rpm: int = 0

    @field_validator("model_id", "model_name", "model_type", "version")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    def activate(self) -> AiModelVersion:
        """激活模型。"""
        return self.model_copy(update={"status": AiModelStatus.ACTIVE, "activated_at": datetime.now(UTC)})

    def deprecate(self) -> AiModelVersion:
        """标记为弃用。"""
        return self.model_copy(update={"status": AiModelStatus.DEPRECATED})

    def retire(self) -> AiModelVersion:
        """退役模型。"""
        return self.model_copy(update={"status": AiModelStatus.RETIRED, "retired_at": datetime.now(UTC)})


# ---------------------------------------------------------------------------
# AiInferenceRequest — 推理请求
# ---------------------------------------------------------------------------


class AiInferenceRequest(BaseModel):
    """AI 推理请求——记录输入快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    request_id: str
    model_id: str
    model_version: str
    organization_id: str

    # 输入
    patient_id: str = ""
    encounter_id: str = ""
    risk_event_id: str = ""
    input_snapshot: dict[str, Any] = Field(default_factory=dict)
    input_snapshot_hash: str = ""

    # 上下文
    requesting_rule_id: str = ""
    evaluation_time: datetime = datetime(2025, 1, 1, tzinfo=UTC)

    # 元数据
    prompt_template_id: str = ""
    prompt_template_version: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    created_by: str = ""

    @field_validator("request_id", "model_id", "model_version", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("evaluation_time", "created_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


# ---------------------------------------------------------------------------
# AiInferenceResult — 推理结果
# ---------------------------------------------------------------------------


class AiInferenceResult(BaseModel):
    """AI 推理结果——包含预测、解释和不确定性。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    result_id: str
    request_id: str
    model_id: str
    model_version: str
    organization_id: str

    # 状态
    status: AiInferenceStatus = AiInferenceStatus.PENDING

    # 输出
    prediction: dict[str, Any] = Field(default_factory=dict)  # 预测结果
    confidence: float = 0.0  # 模型自报告置信度
    uncertainty: float | None = None  # 不确定性度量

    # 解释
    explanations: list[AiExplanation] = Field(default_factory=list)

    # 临床上下文
    patient_id: str = ""
    encounter_id: str = ""
    risk_event_id: str = ""

    # 时间
    started_at: datetime | None = None
    completed_at: datetime | None = None
    latency_ms: float = 0.0

    # 人工确认
    confirmation: AiHumanConfirmation | None = None

    # 降级
    is_degraded: bool = False
    degradation_reason: str = ""

    # 审计
    prompt_template_id: str = ""
    prompt_template_version: str = ""
    input_snapshot_hash: str = ""

    @field_validator("result_id", "request_id", "model_id", "model_version", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    def complete(
        self,
        prediction: dict[str, Any],
        confidence: float,
        uncertainty: float | None = None,
    ) -> AiInferenceResult:
        """标记为完成。"""
        return self.model_copy(
            update={
                "status": AiInferenceStatus.COMPLETED,
                "prediction": prediction,
                "confidence": confidence,
                "uncertainty": uncertainty,
                "completed_at": datetime.now(UTC),
            }
        )

    def fail(self, reason: str = "") -> AiInferenceResult:
        """标记为失败。"""
        return self.model_copy(
            update={
                "status": AiInferenceStatus.FAILED,
                "degradation_reason": reason,
                "completed_at": datetime.now(UTC),
            }
        )

    def degrade(self, reason: str = "") -> AiInferenceResult:
        """标记为降级。"""
        return self.model_copy(
            update={
                "status": AiInferenceStatus.DEGRADED,
                "is_degraded": True,
                "degradation_reason": reason,
                "completed_at": datetime.now(UTC),
            }
        )


# ---------------------------------------------------------------------------
# AiExplanation — AI 解释
# ---------------------------------------------------------------------------


class AiExplanation(BaseModel):
    """AI 输出解释——结构化解释片段。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    explanation_id: str
    result_id: str
    explanation_type: AiExplanationType

    # 内容
    title: str = ""
    description: str = ""
    feature_name: str = ""
    feature_value: Any = None
    importance_score: float = 0.0

    # 规则追踪
    rule_id: str = ""
    rule_version: str = ""
    rule_trace: dict[str, Any] = Field(default_factory=dict)

    # 类似病例
    similar_case_ids: list[str] = Field(default_factory=list)

    # 自然语言
    natural_language: str = ""

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("explanation_id", "result_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


# ---------------------------------------------------------------------------
# AiHumanConfirmation — 人工确认
# ---------------------------------------------------------------------------


class AiHumanConfirmation(BaseModel):
    """人工确认记录——临床医师确认 AI 输出。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    confirmation_id: str
    result_id: str
    organization_id: str

    status: AiConfirmationStatus = AiConfirmationStatus.PENDING
    actor_id: str = ""
    actor_name: str = ""

    # 反馈
    is_agree: bool | None = None
    override_prediction: dict[str, Any] | None = None
    feedback_comment: str = ""

    # 时间
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    confirmed_at: datetime | None = None

    @field_validator("confirmation_id", "result_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    def confirm(self, actor_id: str, is_agree: bool = True, comment: str = "") -> AiHumanConfirmation:
        """确认 AI 输出。"""
        return self.model_copy(
            update={
                "status": AiConfirmationStatus.CONFIRMED if is_agree else AiConfirmationStatus.REJECTED,
                "actor_id": actor_id,
                "is_agree": is_agree,
                "feedback_comment": comment,
                "confirmed_at": datetime.now(UTC),
            }
        )

    def override(
        self,
        actor_id: str,
        override_prediction: dict[str, Any],
        comment: str = "",
    ) -> AiHumanConfirmation:
        """覆盖 AI 输出。"""
        return self.model_copy(
            update={
                "status": AiConfirmationStatus.OVERRIDDEN,
                "actor_id": actor_id,
                "is_agree": False,
                "override_prediction": override_prediction,
                "feedback_comment": comment,
                "confirmed_at": datetime.now(UTC),
            }
        )


# ---------------------------------------------------------------------------
# AiDegradationRecord — 降级记录
# ---------------------------------------------------------------------------


class AiDegradationRecord(BaseModel):
    """AI 降级记录——记录降级事件。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    model_id: str
    organization_id: str
    reason: str
    triggered_by: str = ""  # timeout, error, manual
    fallback_strategy: str = ""  # rule_based, skip, manual
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("record_id", "model_id", "organization_id", "reason")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v
