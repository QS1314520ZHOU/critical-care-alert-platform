"""围术期与手麻协同领域模型。

包含：
  - Surgery: 手术记录（排程、状态、团队）
  - PreOpAssessment: 术前评估（ASA、Lee指数、气道、出血风险）
  - IntraOpRecord: 术中记录（生命体征、麻醉记录）
  - PostOpRecovery: 术后转归（PACU评估、Aldrete评分）

状态机（手术）：
  SCHEDULED → PREPARATION → IN_PROGRESS → RECOVERY → COMPLETED
                                    ↘ CANCELLED
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

# ------------------------------------------------------------------
# 枚举
# ------------------------------------------------------------------


class SurgeryStatus(StrEnum):
    """手术状态。"""

    SCHEDULED = "scheduled"  # 已排程
    PREPARATION = "preparation"  # 准备中
    IN_PROGRESS = "in_progress"  # 手术中
    RECOVERY = "recovery"  # 复苏中
    COMPLETED = "completed"  # 已完成
    CANCELLED = "cancelled"  # 已取消


class AnesthesiaType(StrEnum):
    """麻醉方式。"""

    GENERAL = "general"  # 全麻
    REGIONAL = "regional"  # 区域麻醉
    LOCAL = "local"  # 局麻
    COMBINED = "combined"  # 联合麻醉


class ASAGrade(StrEnum):
    """ASA 分级。"""

    ASA_I = "I"  # 健康患者
    ASA_II = "II"  # 轻度系统性疾病
    ASA_III = "III"  # 严重系统性疾病
    ASA_IV = "IV"  # 持续危及生命的严重疾病
    ASA_V = "V"  # 不论是否手术，预期24小时内死亡
    ASA_VI = "VI"  # 脑死亡，器官捐献


class RiskLevel(StrEnum):
    """风险等级。"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RecoveryPhase(StrEnum):
    """术后转归阶段。"""

    PRE_OP = "pre_op"  # 术前准备
    ANESTHESIA_INDUCTION = "anesthesia_induction"  # 麻醉诱导
    SURGERY = "surgery"  # 手术进行
    SURGERY_END = "surgery_end"  # 手术结束
    PACU = "pacu"  # PACU复苏
    WARD_ICU = "ward_icu"  # 病房/ICU


# ------------------------------------------------------------------
# 手术记录
# ------------------------------------------------------------------


class SurgeryTeamMember(BaseModel):
    """手术团队成员。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_id: str
    name: str
    role: str  # 主刀/一助/麻醉/器械/巡回


class Surgery(BaseModel):
    """手术记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    surgery_id: str
    organization_id: str

    # 患者信息
    patient_id: str
    encounter_id: str = ""
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""

    # 手术信息
    surgery_name: str  # 手术名称
    surgery_type: str = ""  # 手术类型
    or_room: str = ""  # 手术间编号
    scheduled_start: datetime | None = None  # 计划开始时间
    scheduled_end: datetime | None = None  # 计划结束时间
    actual_start: datetime | None = None  # 实际开始时间
    actual_end: datetime | None = None  # 实际结束时间
    anesthesia_type: AnesthesiaType = AnesthesiaType.GENERAL

    # 状态
    status: SurgeryStatus = SurgeryStatus.SCHEDULED
    version: int = 1

    # 团队
    surgeon_id: str = ""  # 主刀医生
    surgeon_name: str = ""
    anesthesiologist_id: str = ""  # 麻醉医生
    anesthesiologist_name: str = ""
    team_members: list[SurgeryTeamMember] = []

    # 风险
    bleeding_risk: RiskLevel = RiskLevel.LOW  # 出血风险
    risk_notes: str = ""

    # 关联
    event_id: str = ""  # 关联的风险事件

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ------------------------------------------------------------------
# 术前评估
# ------------------------------------------------------------------


class PreOpAssessment(BaseModel):
    """术前评估记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    assessment_id: str
    organization_id: str
    surgery_id: str

    # ASA 分级
    asa_grade: ASAGrade = ASAGrade.ASA_II
    cardiac_function: str = ""  # 心功能分级

    # Lee 指数
    lee_score: int = 0  # Lee 指数总分
    lee_risk: RiskLevel = RiskLevel.LOW

    # 气道评估
    mallampati: str = ""  # Mallampati 分级
    mouth_opening: str = ""  # 张口度
    neck_mobility: str = ""  # 颈部活动
    difficult_airway_risk: RiskLevel = RiskLevel.LOW

    # 出血风险
    platelet_count: int | None = None  # 血小板计数
    pt: float | None = None  # PT 凝血酶原时间
    aptt: float | None = None  # APTT 活化部分凝血活酶时间
    bleeding_risk: RiskLevel = RiskLevel.LOW

    # 术前准备清单
    checklist: dict[str, bool] = {}  # 项目名 → 是否完成

    # 评估人
    assessed_by: str = ""
    assessed_at: datetime | None = None

    # 时间戳
    created_at: datetime | None = None


# ------------------------------------------------------------------
# 术中记录
# ------------------------------------------------------------------


class IntraOpVitalSign(BaseModel):
    """术中生命体征快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    recorded_at: datetime
    heart_rate: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    spo2: int | None = None
    temperature: float | None = None
    etco2: int | None = None  # 呼气末CO2


class IntraOpRecord(BaseModel):
    """术中记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    record_id: str
    organization_id: str
    surgery_id: str

    # 麻醉记录
    anesthesia_start: datetime | None = None
    anesthesia_end: datetime | None = None
    anesthesia_notes: str = ""

    # 手术记录
    surgery_start: datetime | None = None
    surgery_end: datetime | None = None
    surgery_notes: str = ""

    # 生命体征时间序列
    vital_signs: list[IntraOpVitalSign] = []

    # 出血量
    blood_loss_ml: int = 0
    urine_output_ml: int = 0

    # 用药记录
    medications: list[str] = []

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ------------------------------------------------------------------
# 术后转归
# ------------------------------------------------------------------


class PostOpRecovery(BaseModel):
    """术后转归记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    recovery_id: str
    organization_id: str
    surgery_id: str

    # 转归路径
    current_phase: RecoveryPhase = RecoveryPhase.PRE_OP
    phases: list[RecoveryPhase] = []  # 已完成的阶段

    # PACU 评估
    aldrete_score: int | None = None  # Aldrete 评分 0-10
    consciousness: str = ""  # 意识状态
    respiratory_rate: int | None = None
    pain_score: int | None = None  # 疼痛评分 0-10
    oxygen_therapy: str = ""  # 氧疗方式
    extubation_status: str = ""  # 拔管状态

    # 转归决策
    target_unit: str = ""  # 目标科室: ICU / 病房 / PACU
    transfer_reason: str = ""

    # 评估人
    assessed_by: str = ""
    assessed_at: datetime | None = None

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None
