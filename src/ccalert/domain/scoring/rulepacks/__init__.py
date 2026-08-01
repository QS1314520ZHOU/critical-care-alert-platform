"""版本化临床规则包。"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class ThresholdDef(BaseModel):
    """阈值定义。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    low: float
    high: float
    score: int


class ComponentDef(BaseModel):
    """分项定义。"""

    model_config = ConfigDict(frozen=True, extra="allow")

    name: str
    display_name: str
    codes: list[str]
    unit_concept: str
    required_unit: str
    lookback_hours: float
    max_staleness_hours: float
    aggregation: str  # latest, worst, min, max, mean, sum
    missing_policy: str  # require, treat_as_missing
    thresholds: list[ThresholdDef] = []
    description: str = ""
    source_table: str = ""
    source_page: str = ""
    verification_status: str = ""


class RulepackConfig(BaseModel):
    """规则包配置。加载后不可变。"""

    model_config = ConfigDict(frozen=True, extra="allow")

    rulepack_id: str = ""
    score_name: str
    score_variant: str = ""
    rulepack_version: str
    schema_version: str = "1.0"
    reference_year: int = 0
    authority: str = ""
    authority_reference: str = ""
    authority_url: str = ""
    authority_doi: str = ""
    methodology_reference: str = ""
    methodology_doi: str = ""
    revision_date: str = ""
    clinical_approval_status: str = "not_approved"  # not_approved, approved, rejected
    lifecycle_status: str = "experimental"  # experimental, production, deprecated
    applicable_care_settings: list[str] = []
    applicable_population: str = ""
    exclusion_conditions: list[str] = []
    canonical_units: dict[str, str] = {}
    components: list[ComponentDef] = []
    window_spec_id: str = ""
    missing_data_policy: str = ""
    created_at: datetime = datetime(2025, 1, 1, tzinfo=UTC)
    content_hash: str = ""
    # Completeness gate fields
    rulepack_completeness: float = 1.0  # 0.0 = empty skeleton, 1.0 = fully verified
    executable: bool = True  # False = blocked, cannot be used for calculation
    verification_status: str = "verified"  # verified, blocked, provisional
    blocked_reasons: list[str] = []
    official_material_status: dict[str, bool] = {}

    @field_validator("score_name", "rulepack_version")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("clinical_approval_status")
    @classmethod
    def _valid_status(cls, v: str) -> str:
        if v not in {"not_approved", "approved", "rejected"}:
            raise ValueError("clinical_approval_status 必须是 not_approved/approved/rejected")
        return v

    @field_validator("lifecycle_status")
    @classmethod
    def _valid_lifecycle(cls, v: str) -> str:
        if v not in {"experimental", "production", "deprecated"}:
            raise ValueError("lifecycle_status 必须是 experimental/production/deprecated")
        return v


def compute_content_hash(config: dict[str, Any]) -> str:
    """计算完整 SHA-256 哈希（排除 content_hash 自身）。返回64字符小写十六进制。"""
    filtered = {k: v for k, v in config.items() if k != "content_hash"}
    raw = json.dumps(filtered, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def validate_thresholds(thresholds: list[ThresholdDef]) -> list[str]:
    """验证阈值连续性和覆盖。返回问题列表。空列表允许（用于非阈值型分项）。"""
    issues: list[str] = []
    if not thresholds:
        return issues  # Empty thresholds allowed for non-threshold-based components

    sorted_t = sorted(thresholds, key=lambda t: t.low)
    for i, t in enumerate(sorted_t):
        if t.low > t.high:
            issues.append(f"阈值 [{t.low}, {t.high}] 低值大于高值")
        if t.score < 0 or t.score > 4:
            issues.append(f"阈值 [{t.low}, {t.high}] 分值 {t.score} 超出 0-4 范围")
        if i > 0:
            prev = sorted_t[i - 1]
            # Allow unit gaps (common for integer-based clinical thresholds)
            if t.low > prev.high + 1.001:
                issues.append(f"阈值空洞: ({prev.high}, {t.low})")
            if t.low < prev.high - 0.001 and t.low > prev.low:
                issues.append(f"阈值重叠: [{prev.low}, {prev.high}] 与 [{t.low}, {t.high}]")

    return issues


def load_rulepack(config_dict: dict[str, Any], *, mode: str = "experimental") -> RulepackConfig:
    """加载规则包。

    Args:
        config_dict: 配置字典
        mode: 运行模式 (experimental, production)

    Raises:
        ValueError: 配置无效或未批准规则在 production 模式运行
    """
    hash_val = compute_content_hash(config_dict)
    config_dict["content_hash"] = hash_val

    rp = RulepackConfig.model_validate(config_dict)

    if mode == "production" and rp.clinical_approval_status != "approved":
        raise ValueError(
            f"规则包 {rp.score_name} 未获临床审批 ({rp.clinical_approval_status})，不得在 production 模式运行"
        )

    # 验证阈值
    for comp in rp.components:
        issues = validate_thresholds(comp.thresholds)
        if issues:
            raise ValueError(f"分项 {comp.name} 阈值问题: {issues}")

    return rp
