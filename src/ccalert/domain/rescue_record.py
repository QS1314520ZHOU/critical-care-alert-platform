"""抢救记录与时间轴领域模型。

记录抢救事件全过程：
- 抢救事件创建与状态管理
- 时间轴节点（事件、操作、评估、用药、决策）
- 团队成员参与记录
- 生命体征快照
- ACLS 协议追踪
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class RescueStatus(StrEnum):
    """抢救状态。"""

    IN_PROGRESS = "in_progress"  # 抢救中
    RETURN_OF_SPONTANEUS_CIRCULATION = "rosc"  # 自主循环恢复
    TERMINATED = "terminated"  # 终止抢救
    TRANSFERRED = "transferred"  # 转入 ICU/手术室


class RescueEventType(StrEnum):
    """时间轴事件类型。"""

    EVENT = "event"  # 事件（心跳骤停、室颤等）
    ACTION = "action"  # 操作（插管、除颤、按压等）
    ASSESSMENT = "assessment"  # 评估（GCS、瞳孔等）
    DRUG = "drug"  # 用药
    DECISION = "decision"  # 决策
    VITAL_SIGN = "vital_sign"  # 生命体征记录
    TEAM = "team"  # 团队成员变动


class RescueRecord(BaseModel):
    """抢救记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rescue_id: str
    organization_id: str
    facility_id: str

    # 患者信息
    patient_id: str
    encounter_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""
    diagnosis: str = ""

    # 抢救信息
    rescue_type: str = "cardiac_arrest"  # cardiac_arrest / respiratory_failure / shock
    trigger_reason: str = ""  # 触发原因
    status: RescueStatus = RescueStatus.IN_PROGRESS

    # 关联
    event_id: str = ""  # 关联的风险事件 ID
    rrt_call_id: str = ""  # 关联的 RRT 呼叫 ID

    # 时间线
    started_at: datetime | None = None  # 抢救开始时间
    ended_at: datetime | None = None  # 抢救结束时间
    duration_seconds: int = 0  # 抢救时长（秒）

    # ACLS 追踪
    cpr_start_at: datetime | None = None  # CPR 开始时间
    cpr_end_at: datetime | None = None  # CPR 结束时间
    cpr_duration_seconds: int = 0  # CPR 时长
    defibrillation_count: int = 0  # 除颤次数
    intubation_at: datetime | None = None  # 插管时间

    # 团队
    team_leader_id: str = ""
    team_leader_name: str = ""

    # 结果
    outcome: str = ""  # rosc / terminated / transferred
    outcome_notes: str = ""

    # 版本
    version: int = 1
    created_at: datetime | None = None
    updated_at: datetime | None = None


class RescueTimelineEntry(BaseModel):
    """抢救时间轴节点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    rescue_id: str
    event_type: RescueEventType
    timestamp: datetime

    # 内容
    title: str = ""
    description: str = ""
    actor_id: str = ""
    actor_name: str = ""

    # 生命体征快照（可选）
    heart_rate: int | None = None
    blood_pressure_systolic: int | None = None
    blood_pressure_diastolic: int | None = None
    spo2: int | None = None
    respiratory_rate: int | None = None
    temperature: float | None = None

    # 用药信息（可选）
    drug_name: str = ""
    drug_dose: str = ""
    drug_route: str = ""

    # ACLS 相关
    is_acls_action: bool = False


class RescueTeamMember(BaseModel):
    """抢救团队成员。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    member_id: str
    rescue_id: str
    actor_id: str
    actor_name: str
    role: str = ""  # 抢救组长、麻醉科、ICU医生、ICU护士等
    joined_at: datetime | None = None
    left_at: datetime | None = None
