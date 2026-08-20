"""评分规则版本化模型。

规则生命周期：
DRAFT → VALIDATING → VALIDATED → PENDING_REVIEW → APPROVED → ACTIVE → RETIRED
                                    ↓
                                 REJECTED

支持：
- 内容哈希（不可变审计）
- 版本号自增
- 审批记录
- 金标准关联
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class RuleLifecycleStatus(StrEnum):
    """规则生命周期状态。"""

    DRAFT = "draft"
    VALIDATING = "validating"
    VALIDATED = "validated"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    ACTIVE = "active"
    RETIRED = "retired"
    REJECTED = "rejected"


# 合法状态转换表
_RULE_TRANSITIONS: dict[RuleLifecycleStatus, set[RuleLifecycleStatus]] = {
    RuleLifecycleStatus.DRAFT: {RuleLifecycleStatus.VALIDATING, RuleLifecycleStatus.REJECTED},
    RuleLifecycleStatus.VALIDATING: {RuleLifecycleStatus.VALIDATED, RuleLifecycleStatus.REJECTED},
    RuleLifecycleStatus.VALIDATED: {RuleLifecycleStatus.PENDING_REVIEW, RuleLifecycleStatus.REJECTED},
    RuleLifecycleStatus.PENDING_REVIEW: {RuleLifecycleStatus.APPROVED, RuleLifecycleStatus.REJECTED},
    RuleLifecycleStatus.APPROVED: {RuleLifecycleStatus.ACTIVE, RuleLifecycleStatus.REJECTED},
    RuleLifecycleStatus.ACTIVE: {RuleLifecycleStatus.RETIRED},
    RuleLifecycleStatus.RETIRED: set(),
    RuleLifecycleStatus.REJECTED: set(),
}


class ScoringRuleVersion(BaseModel):
    """评分规则版本——不可变快照。

    每次修改创建新版本，旧版本保留。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 标识
    rule_id: str  # 规则唯一 ID（跨版本不变）
    version: int  # 版本号，自增
    rule_name: str  # 规则显示名
    rule_type: str  # sofa, news2, qsofa, custom, etc.
    score_system: str  # 评分体系标识

    # 内容
    config_json: dict[str, Any] = {}  # 完整规则配置 JSON
    content_hash: str = ""  # 内容 SHA-256

    # 元数据
    description: str = ""
    authority: str = ""  # 权威来源
    authority_reference: str = ""
    clinical_evidence: str = ""  # 临床依据
    methodology: str = ""  # 方法学说明

    # 组织范围
    organization_id: str = ""
    facility_ids: list[str] = []

    # 状态
    lifecycle_status: RuleLifecycleStatus = RuleLifecycleStatus.DRAFT
    is_active: bool = False  # 是否为当前激活版本

    # 审批
    created_by: str = ""
    created_at: datetime = datetime(2025, 1, 1, tzinfo=UTC)
    submitted_by: str = ""
    submitted_at: datetime | None = None
    reviewed_by: str = ""
    reviewed_at: datetime | None = None
    approved_by: str = ""
    approved_at: datetime | None = None
    retired_by: str = ""
    retired_at: datetime | None = None

    # 审批意见
    review_comment: str = ""
    rejection_reason: str = ""

    # 完整性
    verification_status: str = "verified"  # verified, blocked, provisional
    blocked_reasons: list[str] = []

    @field_validator("rule_id", "rule_name", "rule_type", "score_system")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("lifecycle_status", mode="before")
    @classmethod
    def _coerce_status(cls, v: str | RuleLifecycleStatus) -> RuleLifecycleStatus:
        if isinstance(v, RuleLifecycleStatus):
            return v
        return RuleLifecycleStatus(v)

    def can_transition_to(self, target: RuleLifecycleStatus) -> bool:
        """检查是否可以转换到目标状态。"""
        return target in _RULE_TRANSITIONS.get(self.lifecycle_status, set())

    def transition_to(
        self,
        target: RuleLifecycleStatus,
        *,
        actor: str = "",
        comment: str = "",
    ) -> ScoringRuleVersion:
        """执行状态转换，返回新快照。"""
        if not self.can_transition_to(target):
            raise ValueError(f"不允许从 {self.lifecycle_status.value} 转换到 {target.value}")
        now = datetime.now(UTC)
        updates: dict[str, Any] = {
            "lifecycle_status": target,
        }
        if target == RuleLifecycleStatus.PENDING_REVIEW:
            updates["submitted_by"] = actor
            updates["submitted_at"] = now
        elif target == RuleLifecycleStatus.APPROVED:
            updates["approved_by"] = actor
            updates["approved_at"] = now
            updates["review_comment"] = comment
        elif target == RuleLifecycleStatus.ACTIVE:
            updates["is_active"] = True
        elif target == RuleLifecycleStatus.RETIRED:
            updates["is_active"] = False
            updates["retired_by"] = actor
            updates["retired_at"] = now
        elif target == RuleLifecycleStatus.REJECTED:
            updates["rejection_reason"] = comment
        elif target == RuleLifecycleStatus.VALIDATING:
            updates["verification_status"] = "verified"
        return self.model_copy(update=updates)


class RuleApprovalRecord(BaseModel):
    """规则审批记录——追加式审计。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str
    rule_id: str
    version: int
    action: str  # submit, approve, reject, retire, activate
    actor_id: str
    actor_name: str = ""
    comment: str = ""
    timestamp: datetime

    @field_validator("timestamp", mode="before")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            return v.replace(tzinfo=UTC)
        return v


class GoldStandardCase(BaseModel):
    """金标准病例——用于规则验证和回归测试。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    organization_id: str
    rule_id: str
    rule_version: int = 0

    # 输入
    patient_snapshot: dict[str, Any] = {}  # 患者快照
    clinical_data: list[dict[str, Any]] = []  # 临床数据点
    evaluation_time: datetime = datetime(2025, 1, 1, tzinfo=UTC)

    # 期望输出
    expected_score: float = 0.0
    expected_severity: str = ""
    expected_priority: str = ""
    expected_event_generated: bool = False

    # 元数据
    description: str = ""
    source: str = ""  # 临床来源
    created_by: str = ""
    created_at: datetime = datetime(2025, 1, 1, tzinfo=UTC)
    last_verified_at: datetime | None = None
    last_verified_result: str = ""  # pass, fail, skip

    @field_validator("case_id", "rule_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("evaluation_time", "created_at", "last_verified_at", mode="before")
    @classmethod
    def _tz_aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            return v.replace(tzinfo=UTC)
        return v


def compute_rule_content_hash(config: dict[str, Any]) -> str:
    """计算规则配置的 SHA-256 哈希。"""
    import hashlib
    import json as _json

    filtered = {k: v for k, v in config.items() if k != "content_hash"}
    raw = _json.dumps(filtered, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
