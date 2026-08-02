"""实时监测大屏 API DTO。

所有 DTO 都是 frozen 且禁止额外字段。
不返回 PII（姓名、身份证、电话等）。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Monitoring Summary DTO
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
# Monitoring Patient Card DTO
# ---------------------------------------------------------------------------


class MonitoringPatientCardDTO(BaseModel):
    """单个患者监测卡片。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    display_code: str = ""
    encounter_id: str
    facility_id: str
    ward: str = ""
    bed_display: str = ""
    risk_level: str = ""
    latest_score: float | None = None
    risk_trend: str = "stable"
    latest_clinical_time: str | None = None
    data_freshness: str = "unknown"
    open_event_id: str = ""
    event_status: str = ""
    open_task_count: int = 0
    overdue_task_count: int = 0
    allowed_actions: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Monitoring Dashboard Response DTO
# ---------------------------------------------------------------------------


class MonitoringDashboardResponseDTO(BaseModel):
    """大屏完整响应，包含汇总和患者卡片列表。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    summary: MonitoringSummaryDTO
    patients: list[MonitoringPatientCardDTO]
    next_cursor: str | None = None
    total_count: int = 0
