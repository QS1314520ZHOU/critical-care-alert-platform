"""实时监测大屏 API DTO。

匹配前端 9993dc0 契约。
所有 DTO 都是 frozen 且禁止额外字段。
不返回 PII。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

# ---------------------------------------------------------------------------
# Monitoring Summary DTO (前端契约)
# ---------------------------------------------------------------------------


class MonitoringSummaryDTO(BaseModel):
    """大屏汇总统计 — 匹配前端 9 字段。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_count: int = 0
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    open_event_count: int = 0
    unconfirmed_event_count: int = 0
    due_soon_task_count: int = 0
    overdue_task_count: int = 0
    data_interrupted_count: int = 0


# ---------------------------------------------------------------------------
# Monitoring Event DTO (前端 events[] 数组元素)
# ---------------------------------------------------------------------------


class MonitoringEventDTO(BaseModel):
    """单个事件摘要 — 匹配前端 events[] 字段。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    event_type: str
    severity: str
    status: str


# ---------------------------------------------------------------------------
# Monitoring Patient Card DTO (前端 patients[] 数组元素)
# ---------------------------------------------------------------------------


class MonitoringPatientCardDTO(BaseModel):
    """单个患者监测卡片 — 匹配前端 10 字段 + events 数组。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    dept_code: str = ""
    bed_code: str = ""
    risk_level: str = ""
    active_event_count: int = 0
    has_unconfirmed: bool = False
    data_quality_status: str = "valid"
    freshness: str = "unknown"
    events: list[MonitoringEventDTO] = []


# ---------------------------------------------------------------------------
# Monitoring Dashboard Response DTO (前端顶层结构)
# ---------------------------------------------------------------------------


class MonitoringDashboardResponseDTO(BaseModel):
    """大屏完整响应 — 匹配前端 6 个顶层字段。

    使用 offset 分页（page/page_size），匹配前端分页组件。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    patients: list[MonitoringPatientCardDTO]
    total: int = 0
    page: int = 1
    page_size: int = 20
    total_pages: int = 0
    wards: list[str] = []
