"""响应策略数据结构。具体配置由医院/科室/事件类型驱动。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

from ..enums import AlertSeverity, Priority


class ResponsePolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_id: str
    organization_id: str
    facility_id: str = ""
    dept_code: str = ""
    event_type: str = ""

    severity: AlertSeverity
    priority: Priority

    acknowledge_within_seconds: int
    assess_within_seconds: int
    act_within_seconds: int
    review_within_seconds: int

    escalate_after_seconds: int
    escalate_to_priority: Priority | None = None
    escalate_to_roles: list[str] = []

    enabled: bool = True

    @field_validator("policy_id", "organization_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator(
        "acknowledge_within_seconds",
        "assess_within_seconds",
        "act_within_seconds",
        "review_within_seconds",
        "escalate_after_seconds",
    )
    @classmethod
    def _positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("时间阈值必须为正整数")
        return v
