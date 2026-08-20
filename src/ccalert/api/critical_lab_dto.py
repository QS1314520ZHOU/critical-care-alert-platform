"""检验危急值 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator  # noqa: I001

# ------------------------------------------------------------------
# Request DTOs
# ------------------------------------------------------------------


class CreateCriticalLabRequest(BaseModel):
    """创建危急值请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_id: str
    encounter_id: str = ""
    test_item: str
    test_code: str = ""
    result_value: str
    unit: str = ""
    reference_range: str = ""
    flag: str  # HIGH / LOW / CRITICAL_HIGH / CRITICAL_LOW
    severity: str  # CRITICAL / HIGH / MEDIUM
    specimen_type: str = ""
    report_source: str = "lis"
    rule_id: str = ""
    rule_name: str = ""
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""
    notifier_id: str = ""
    notifier_name: str = ""

    @field_validator("patient_id", "test_item", "result_value", "flag", "severity")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class RecheckRequest(BaseModel):
    """复查提交请求。"""

    model_config = ConfigDict(extra="forbid")

    recheck_value: str = ""
    recheck_note: str = ""
    expected_version: int

    @field_validator("expected_version")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("expected_version 必须 >= 1")
        return v


class EscalateRequest(BaseModel):
    """升级请求。"""

    model_config = ConfigDict(extra="forbid")

    escalation_note: str = ""
    expected_version: int

    @field_validator("expected_version")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("expected_version 必须 >= 1")
        return v


class CancelRequest(BaseModel):
    """取消请求。"""

    model_config = ConfigDict(extra="forbid")

    cancel_reason: str = ""
    expected_version: int

    @field_validator("expected_version")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("expected_version 必须 >= 1")
        return v


class TransitionRequest(BaseModel):
    """通用状态转换请求。"""

    model_config = ConfigDict(extra="forbid")

    expected_version: int

    @field_validator("expected_version")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("expected_version 必须 >= 1")
        return v


# ------------------------------------------------------------------
# Response DTOs
# ------------------------------------------------------------------


class CriticalLabValueDTO(BaseModel):
    """危急值响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    value_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    patient_name: str
    patient_age: int
    patient_gender: str
    bed_code: str
    dept_code: str
    dept_name: str
    test_item: str
    test_code: str
    result_value: str
    unit: str
    reference_range: str
    flag: str
    severity: str
    specimen_type: str
    report_source: str
    rule_id: str
    rule_name: str
    status: str
    version: int
    notifier_id: str
    notifier_name: str
    acknowledged_by: str
    handled_by: str
    handling_note: str
    recheck_value: str
    recheck_note: str
    event_id: str
    allowed_actions: list[str]


class CriticalLabTimelineDTO(BaseModel):
    """时间轴 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    entry_id: str
    value_id: str
    action: str
    actor_id: str
    actor_name: str
    timestamp: str
    note: str
    from_status: str | None
    to_status: str | None


class CriticalLabStatsDTO(BaseModel):
    """统计 DTO。"""

    total: int
    pending: int
    handling: int
    closed: int
    escalated: int
    avg_acknowledge_minutes: float
    avg_close_minutes: float


class CriticalLabListResponse(BaseModel):
    """列表响应。"""

    items: list[CriticalLabValueDTO]
    total: int
    limit: int
    offset: int
