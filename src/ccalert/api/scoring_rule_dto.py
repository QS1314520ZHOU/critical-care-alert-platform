"""评分规则管理 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator


class CreateScoringRuleRequest(BaseModel):
    """创建评分规则请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_name: str
    rule_type: str
    score_system: str
    config_json: dict = {}
    description: str = ""
    authority: str = ""
    authority_reference: str = ""
    clinical_evidence: str = ""
    methodology: str = ""

    @field_validator("rule_name", "rule_type", "score_system")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class CreateNewVersionRequest(BaseModel):
    """创建新版本请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    config_json: dict | None = None
    rule_name: str = ""
    description: str = ""
    authority: str = ""
    clinical_evidence: str = ""


class TransitionRuleRequest(BaseModel):
    """规则状态转换请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    target_status: str
    comment: str = ""

    @field_validator("target_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        allowed = {"validating", "validated", "pending_review", "approved", "active", "retired", "rejected"}
        if v not in allowed:
            raise ValueError(f"target_status must be one of {allowed}")
        return v


class ScoringRuleDTO(BaseModel):
    """评分规则响应 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    version: int
    rule_name: str
    rule_type: str
    score_system: str
    config_json: dict = {}
    content_hash: str = ""
    description: str = ""
    authority: str = ""
    authority_reference: str = ""
    clinical_evidence: str = ""
    lifecycle_status: str = ""
    is_active: bool = False
    created_by: str = ""
    created_at: str = ""
    submitted_by: str = ""
    submitted_at: str | None = None
    approved_by: str = ""
    approved_at: str | None = None
    review_comment: str = ""
    rejection_reason: str = ""


class ScoringRuleListResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rules: list[ScoringRuleDTO]
    total_count: int = 0


class RuleApprovalDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    rule_id: str
    version: int
    action: str
    actor_id: str
    actor_name: str = ""
    comment: str = ""
    timestamp: str


class GoldStandardCaseDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    organization_id: str
    rule_id: str
    rule_version: int
    description: str = ""
    source: str = ""
    expected_score: float = 0.0
    expected_severity: str = ""
    expected_priority: str = ""
    expected_event_generated: bool = False
    last_verified_result: str = ""
    created_by: str = ""
    created_at: str = ""


class CreateGoldCaseRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    rule_version: int = 0
    patient_snapshot: dict = {}
    clinical_data: list = []
    expected_score: float = 0.0
    expected_severity: str = ""
    expected_priority: str = ""
    expected_event_generated: bool = False
    description: str = ""
    source: str = ""

    @field_validator("rule_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("rule_id 不能为空")
        return v
