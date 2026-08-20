"""RRT/MET 快速反应团队领域模型。

状态机：
  PENDING → ACCEPTED → EN_ROUTE → ON_SCENE → INTERVENTION → COMPLETED
                    ↘ CANCELLED
                    ↘ TIMEOUT_ESCALATED

触发方式：
  - 从风险事件自动触发（severity >= high）
  - 手动 RRT 呼叫
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, field_validator


class RrtCallStatus(StrEnum):
    """RRT 呼叫状态。"""

    PENDING = "pending"  # 待接受
    ACCEPTED = "accepted"  # 已接受
    EN_ROUTE = "en_route"  # 前往中
    ON_SCENE = "on_scene"  # 已到达
    INTERVENTION = "intervention"  # 处理中
    COMPLETED = "completed"  # 已完成
    CANCELLED = "cancelled"  # 已取消
    TIMEOUT_ESCALATED = "timeout_escalted"  # 超时升级


class RrtTriggerType(StrEnum):
    """RRT 触发方式。"""

    AUTO_RISK_EVENT = "auto_risk_event"  # 从风险事件自动触发
    MANUAL_CALL = "manual_call"  # 手动呼叫
    NURSE_REQUEST = "nurse_request"  # 护士请求
    PHYSICIAN_ORDER = "physician_order"  # 医嘱触发


# 合法状态转换
RRT_VALID_TRANSITIONS: dict[RrtCallStatus, set[RrtCallStatus]] = {
    RrtCallStatus.PENDING: {RrtCallStatus.ACCEPTED, RrtCallStatus.CANCELLED, RrtCallStatus.TIMEOUT_ESCALATED},
    RrtCallStatus.ACCEPTED: {RrtCallStatus.EN_ROUTE, RrtCallStatus.CANCELLED, RrtCallStatus.TIMEOUT_ESCALATED},
    RrtCallStatus.EN_ROUTE: {RrtCallStatus.ON_SCENE, RrtCallStatus.CANCELLED},
    RrtCallStatus.ON_SCENE: {RrtCallStatus.INTERVENTION, RrtCallStatus.COMPLETED},
    RrtCallStatus.INTERVENTION: {RrtCallStatus.COMPLETED},
    RrtCallStatus.COMPLETED: set(),
    RrtCallStatus.CANCELLED: set(),
    RrtCallStatus.TIMEOUT_ESCALATED: set(),
}


class RrtTeamMember(BaseModel):
    """RRT 团队成员。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_id: str
    name: str
    role: str  # e.g. "RRT组长", "重症医学科", "急诊科", "ICU护士"
    department: str = ""
    avatar_url: str = ""

    @field_validator("actor_id", "name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class RrtCall(BaseModel):
    """RRT/MET 呼叫记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    call_id: str
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str
    event_id: str = ""  # 关联的风险事件 ID（可选）

    # 患者信息（冗余，便于列表展示）
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""

    # 呼叫信息
    trigger_type: RrtTriggerType
    trigger_reason: str = ""
    severity: str = "high"  # high / critical
    event_type: str = ""  # e.g. "呼吸心跳骤停", "血压持续下降"

    # 状态
    status: RrtCallStatus = RrtCallStatus.PENDING
    version: int = 1

    # 团队
    team_leader_id: str = ""
    team_members: list[RrtTeamMember] = []

    # 时间戳
    called_at: datetime | None = None
    accepted_at: datetime | None = None
    en_route_at: datetime | None = None
    on_scene_at: datetime | None = None
    intervention_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    # 计算字段
    elapsed_seconds: int = 0  # 已用时间（秒）
    estimated_arrival_seconds: int = 0  # 预计到达（秒）


class RrtTimelineEntry(BaseModel):
    """RRT 响应时间轴节点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    call_id: str
    status: RrtCallStatus
    actor_id: str = ""
    actor_name: str = ""
    timestamp: datetime
    note: str = ""
