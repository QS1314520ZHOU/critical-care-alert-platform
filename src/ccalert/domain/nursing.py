"""护理评估与记录领域模型。

包含：
  - NursingAssessment: 护理评估（入院评估、ADL、跌倒风险、Braden压疮、NRS疼痛、营养评估等）
  - NursingObservation: 护理观察记录（生命体征、出入量、引流量、GCS等）
  - NursingMeasure: 护理措施记录

状态机（评估）：
  PENDING → IN_PROGRESS → COMPLETED
                        ↘ CANCELLED
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

# ------------------------------------------------------------------
# 枚举
# ------------------------------------------------------------------


class AssessmentType(StrEnum):
    """护理评估类型。"""

    ADMISSION = "admission"  # 入院评估
    ADL = "adl"  # ADL 日常生活能力
    FALL_RISK = "fall_risk"  # 跌倒风险
    BRADEN = "braden"  # Braden 压疮
    NRS_PAIN = "nrs_pain"  # NRS 疼痛
    NRS_NUTRITION = "nrs_nutrition"  # NRS-2002 营养
    PSYCHOLOGICAL = "psychological"  # 心理评估
    BARTHEL = "barthel"  # Barthel 指数
    GCS = "gcs"  # GCS 格拉斯哥昏迷评分


class AssessmentStatus(StrEnum):
    """评估状态。"""

    PENDING = "pending"  # 待评估
    IN_PROGRESS = "in_progress"  # 进行中
    COMPLETED = "completed"  # 已完成
    CANCELLED = "cancelled"  # 已取消


class RiskLevel(StrEnum):
    """风险等级。"""

    LOW = "low"  # 低风险
    MEDIUM = "medium"  # 中风险
    HIGH = "high"  # 高风险
    VERY_HIGH = "very_high"  # 极高风险


class ObservationType(StrEnum):
    """观察记录类型。"""

    VITAL_SIGN = "vital_sign"  # 生命体征
    INTAKE_OUTPUT = "intake_output"  # 出入量
    DRAINAGE = "drainage"  # 引流量
    GCS = "gcs"  # GCS 评分


class MeasureCategory(StrEnum):
    """护理措施分类。"""

    POSITION_SKIN = "position_skin"  # 体位与皮肤
    ORAL_CARE = "oral_care"  # 口腔护理
    TURNING = "turning"  # 翻身拍背
    NUTRITION = "nutrition"  # 营养护理
    AIRWAY = "airway"  # 呼吸道管理
    SAFETY = "safety"  # 安全护理
    OTHER = "other"  # 其他


# ------------------------------------------------------------------
# 护理评估
# ------------------------------------------------------------------


class NursingAssessment(BaseModel):
    """护理评估记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    assessment_id: str
    organization_id: str

    # 患者信息
    patient_id: str
    encounter_id: str = ""
    patient_name: str = ""
    bed_code: str = ""
    dept_code: str = ""

    # 评估信息
    assessment_type: AssessmentType
    status: AssessmentStatus = AssessmentStatus.PENDING
    score: float | None = None  # 评估分数
    risk_level: RiskLevel | None = None  # 风险等级

    # 评估详情（JSON 格式存储具体评估项）
    details: dict[str, object] = {}

    # 评估人
    assessed_by: str = ""
    assessed_by_name: str = ""
    assessed_at: datetime | None = None

    # 版本
    version: int = 1

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ------------------------------------------------------------------
# 护理观察
# ------------------------------------------------------------------


class NursingObservation(BaseModel):
    """护理观察记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    observation_id: str
    organization_id: str

    # 患者信息
    patient_id: str
    encounter_id: str = ""

    # 观察信息
    observation_type: ObservationType
    observed_at: datetime  # 观察时间

    # 生命体征字段（vital_sign 类型使用）
    heart_rate: int | None = None  # 心率 bpm
    systolic_bp: int | None = None  # 收缩压 mmHg
    diastolic_bp: int | None = None  # 舒张压 mmHg
    spo2: int | None = None  # 血氧饱和度 %
    respiratory_rate: int | None = None  # 呼吸频率
    temperature: float | None = None  # 体温 °C

    # 出入量字段（intake_output 类型使用）
    intake_total_ml: int | None = None  # 入量合计 ml
    output_total_ml: int | None = None  # 出量合计 ml
    intake_details: dict[str, int] = {}  # 入量明细
    output_details: dict[str, int] = {}  # 出量明细

    # 引流量字段（drainage 类型使用）
    drainage_type: str = ""  # 引流类型
    drainage_ml: int | None = None  # 引流量 ml
    drainage_character: str = ""  # 颜色/性状

    # GCS 字段（gcs 类型使用）
    gcs_eye: int | None = None  # 睁眼反应 1-4
    gcs_verbal: int | None = None  # 语言反应 1-5
    gcs_motor: int | None = None  # 运动反应 1-6
    gcs_total: int | None = None  # GCS 总分 3-15

    # 通用
    note: str = ""
    recorded_by: str = ""
    recorded_by_name: str = ""

    # 版本
    version: int = 1

    # 时间戳
    created_at: datetime | None = None


# ------------------------------------------------------------------
# 护理措施
# ------------------------------------------------------------------


class NursingMeasure(BaseModel):
    """护理措施记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    measure_id: str
    organization_id: str

    # 患者信息
    patient_id: str
    encounter_id: str = ""

    # 措施信息
    category: MeasureCategory
    items: list[str] = []  # 具体措施项

    # 时间
    performed_at: datetime | None = None
    performed_by: str = ""
    performed_by_name: str = ""

    # 版本
    version: int = 1

    # 时间戳
    created_at: datetime | None = None
