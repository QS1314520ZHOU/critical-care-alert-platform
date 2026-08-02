"""实时监测大屏 API DTO。

完整契约：匹配前端需求 + 补充后端必要字段。
所有 DTO frozen、extra="forbid"。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

# ---------------------------------------------------------------------------
# Monitoring Summary DTO — 完整 12 字段
# ---------------------------------------------------------------------------


class MonitoringSummaryDTO(BaseModel):
    """大屏汇总统计。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total_monitored_patients: int = 0
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    unknown_risk_count: int = 0
    open_event_count: int = 0
    unacknowledged_event_count: int = 0
    assigned_task_count: int = 0
    near_due_task_count: int = 0
    overdue_task_count: int = 0
    stale_data_count: int = 0
    generated_at: str = ""


# ---------------------------------------------------------------------------
# Monitoring Event DTO
# ---------------------------------------------------------------------------


class MonitoringEventDTO(BaseModel):
    """单个事件摘要。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    event_type: str
    severity: str
    status: str
    risk_score: float = 0.0


# ---------------------------------------------------------------------------
# Monitoring Patient Card DTO — 完整字段
# ---------------------------------------------------------------------------


class MonitoringPatientCardDTO(BaseModel):
    """单个患者监测卡片。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    display_code: str = ""
    encounter_id: str
    facility_id: str = ""
    ward: str = ""
    bed: str = ""
    risk_level: str = ""
    latest_score: float | None = None
    trend: str = "stable"
    latest_clinical_time: str | None = None
    freshness: str = "unknown"
    active_event_count: int = 0
    event_status: str = ""
    has_unacknowledged: bool = False
    pending_task_count: int = 0
    overdue_task_count: int = 0
    allowed_actions: list[str] = []
    data_quality_status: str = "valid"
    events: list[MonitoringEventDTO] = []
    detail_url: str = ""


# ---------------------------------------------------------------------------
# Monitoring Dashboard Response DTO
# ---------------------------------------------------------------------------


class MonitoringDashboardResponseDTO(BaseModel):
    """大屏完整响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    summary: MonitoringSummaryDTO
    patients: list[MonitoringPatientCardDTO]
    total: int = 0
    page: int = 1
    page_size: int = 20
    total_pages: int = 0
    wards: list[str] = []
