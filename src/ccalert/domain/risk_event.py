"""风险事件：平台持久化的风险事件当前快照（不可变）。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .enums import AlertDomain, AlertSeverity, Priority, RiskEventStatus
from .risk_finding import EvidenceItem, MissingDataItem


class RiskEvent(BaseModel):
    """不可变风险事件快照。所有修改必须通过 model_copy() 创建新实例。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 标识
    event_id: str
    schema_version: str = "1.0"

    # 组织范围
    organization_id: str
    facility_id: str

    # 患者标识
    patient_id: str
    encounter_id: str
    dept_code: str
    bed_code: str

    # 去重键（作用域：organization_id + facility_id + encounter_id + rule_id + episode_key）
    deduplication_key: str
    episode_key: str = ""

    # 来源
    source_finding_id: str

    # 事件分类
    event_type: str
    event_domain: AlertDomain

    # 严重度与优先级
    severity: AlertSeverity
    priority: Priority
    status: RiskEventStatus

    # 评分
    risk_score: float = 0.0
    risk_window_hours: float = 0.0
    confidence: float | None = None

    # 时间线
    first_detected_at: datetime
    last_evaluated_at: datetime
    next_review_at: datetime | None = None

    # 规则/模型
    rule_id: str
    rule_version: str
    model_id: str = ""
    model_version: str = ""

    # 责任角色（标注用，不用于授权）
    assigned_roles: list[str] = []

    # 乐观锁
    version: int = 1

    # 证据快照
    evidence: list[EvidenceItem] = []
    missing_data: list[MissingDataItem] = []

    # 时间戳
    created_at: datetime
    updated_at: datetime

    @field_validator(
        "event_id",
        "organization_id",
        "facility_id",
        "patient_id",
        "encounter_id",
        "deduplication_key",
        "source_finding_id",
        "rule_id",
    )
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("version")
    @classmethod
    def _version_gte_1(cls, v: int) -> int:
        if v < 1:
            raise ValueError("version 必须 >= 1")
        return v

    @field_validator("confidence")
    @classmethod
    def _range_0_1(cls, v: float | None) -> float | None:
        if v is not None and not (0.0 <= v <= 1.0):
            raise ValueError("confidence 必须在 0~1 范围内")
        return v

    @field_validator(
        "first_detected_at",
        "last_evaluated_at",
        "created_at",
        "updated_at",
    )
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v
