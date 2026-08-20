"""院前急救衔接领域模型。

包含：
  - PrehospitalCase: 院前急救病例（从上车到入院的完整记录）
  - AmbulanceUnit: 救护车信息
  - PrehospitalAlert: 院前预警
  - TransferChecklist: 转运准备清单

状态机（院前病例）：
  DISPATCHED → EN_ROUTE → ARRIVING → HOSPITAL_RECEIVED → COMPLETED
                     ↘ CANCELLED
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

# ------------------------------------------------------------------
# 枚举
# ------------------------------------------------------------------


class PrehospitalCaseStatus(StrEnum):
    """院前急救病例状态。"""

    DISPATCHED = "dispatched"  # 已派出
    EN_ROUTE = "en_route"  # 在途中
    ARRIVING = "arriving"  # 即将到达
    HOSPITAL_RECEIVED = "hospital_received"  # 院内已接收
    COMPLETED = "completed"  # 已完成
    CANCELLED = "cancelled"  # 已取消


class AmbulanceType(StrEnum):
    """救护车类型。"""

    BASIC = "basic"  # 普通型
    MONITORING = "monitoring"  # 监护型
    NEGATIVE_PRESSURE = "negative_pressure"  # 负压型


class AlertSeverity(StrEnum):
    """预警严重程度。"""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class ChecklistItemStatus(StrEnum):
    """清单项状态。"""

    PENDING = "pending"
    DONE = "done"
    SKIPPED = "skipped"


# ------------------------------------------------------------------
# 救护车
# ------------------------------------------------------------------


class AmbulanceCrew(BaseModel):
    """救护车上人员。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_id: str
    name: str
    role: str  # 医生/护士/司机/担架员


class AmbulanceUnit(BaseModel):
    """救护车信息。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    unit_id: str
    plate_number: str = ""  # 车牌号
    ambulance_type: AmbulanceType = AmbulanceType.BASIC
    crew: list[AmbulanceCrew] = []
    equipment: list[str] = []  # 车上设备列表
    organization_id: str = ""


# ------------------------------------------------------------------
# 院前预警
# ------------------------------------------------------------------


class PrehospitalAlert(BaseModel):
    """院前预警信息。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    alert_id: str
    case_id: str
    severity: AlertSeverity = AlertSeverity.WARNING
    title: str = ""
    detail: str = ""
    source: str = ""  # 来源: ecg / vital_sign / paramedic
    created_at: datetime | None = None


# ------------------------------------------------------------------
# 转运清单
# ------------------------------------------------------------------


class ChecklistItem(BaseModel):
    """转运准备清单项。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str
    label: str
    status: ChecklistItemStatus = ChecklistItemStatus.PENDING
    checked_by: str = ""
    checked_at: datetime | None = None


class TransferChecklist(BaseModel):
    """转运准备清单。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    checklist_id: str
    case_id: str
    items: list[ChecklistItem] = []


# ------------------------------------------------------------------
# 院前急救病例
# ------------------------------------------------------------------


class PrehospitalCase(BaseModel):
    """院前急救病例。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    case_id: str
    organization_id: str

    # 患者信息
    patient_id: str = ""
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    chief_complaint: str = ""  # 主诉

    # 救护车
    ambulance_id: str = ""
    ambulance_plate: str = ""
    ambulance_type: AmbulanceType = AmbulanceType.BASIC

    # 位置与 ETA
    distance_km: float = 0.0  # 距医院距离
    eta_minutes: int = 0  # 预计到达时间

    # 院前信息
    diagnosis: str = ""  # 初步诊断
    vital_signs: dict[str, object] = {}  # 生命体征快照
    ecg_findings: str = ""  # 心电图发现
    medications_given: list[str] = []  # 已用药物
    interventions: list[str] = []  # 已执行干预

    # 预警
    alerts: list[PrehospitalAlert] = []

    # 转运清单
    checklist: TransferChecklist | None = None

    # 接收信息
    target_dept: str = ""  # 目标科室
    target_bed: str = ""  # 目标床位
    receiving_team: list[str] = []  # 接收团队

    # 状态
    status: PrehospitalCaseStatus = PrehospitalCaseStatus.DISPATCHED
    version: int = 1

    # 时间轴
    dispatched_at: datetime | None = None
    en_route_at: datetime | None = None
    arriving_at: datetime | None = None
    received_at: datetime | None = None
    completed_at: datetime | None = None

    # 关联
    rrt_call_id: str = ""  # 关联的 RRT 呼叫

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None
