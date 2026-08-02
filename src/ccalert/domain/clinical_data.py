"""临床数据录入记录：支持修订和逻辑签名。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from .enums import DataQuality


class ClinicalDataItem(BaseModel):
    """单条临床数据记录。

    支持修订语义：revision > 1 时 supersedes_item_id 指向上一版本。
    logical_signature 用于标识同一逻辑记录的不同修订。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 标识
    item_id: str
    organization_id: str
    facility_id: str
    patient_id: str
    encounter_id: str

    # 数据类型
    item_type: str  # observation | lab | device | medication | organ_support
    code: str  # HEART_RATE, SPO2, etc.
    value: float | str
    unit: str = ""

    # 时间
    clinical_time: datetime  # 临床采集时间
    available_at: datetime  # 数据可用时间

    # 修订
    revision: int = 1
    supersedes_item_id: str | None = None
    logical_signature: str = ""  # 同一逻辑记录的标识

    # 来源
    source_code: str = "manual"  # manual | device | lab | import

    # 数据质量
    data_quality: DataQuality = DataQuality.VALID

    @field_validator("item_id", "organization_id", "facility_id", "patient_id", "encounter_id", "code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("ID 字段不能为空")
        return v

    @field_validator("clinical_time", "available_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    @field_validator("revision")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("revision 必须 >= 1")
        return v


# 临床数据代码到类型的映射
CLINICAL_CODE_TYPE_MAP: dict[str, str] = {
    # 生命体征
    "HEART_RATE": "observation",
    "RESPIRATORY_RATE": "observation",
    "SPO2": "observation",
    "TEMPERATURE": "observation",
    "SYSTOLIC_BP": "observation",
    "DIASTOLIC_BP": "observation",
    "MAP": "observation",
    "GCS": "observation",
    # 检验
    "PAO2": "lab",
    "FIO2": "lab",
    "PLATELETS": "lab",
    "BILIRUBIN": "lab",
    "CREATININE": "lab",
    "URINE_OUTPUT": "lab",
    # 器官支持
    "RESPIRATORY_SUPPORT": "organ_support",
    "CIRCULATORY_SUPPORT": "organ_support",
    "RENAL_REPLACEMENT_THERAPY": "organ_support",
}

# 临床数据代码到单位的映射
CLINICAL_CODE_UNIT_MAP: dict[str, str] = {
    "HEART_RATE": "bpm",
    "RESPIRATORY_RATE": "breaths/min",
    "SPO2": "%",
    "TEMPERATURE": "°C",
    "SYSTOLIC_BP": "mmHg",
    "DIASTOLIC_BP": "mmHg",
    "MAP": "mmHg",
    "GCS": "score",
    "PAO2": "mmHg",
    "FIO2": "%",
    "PLATELETS": "×10⁹/L",
    "BILIRUBIN": "mg/dL",
    "CREATININE": "mg/dL",
    "URINE_OUTPUT": "mL/h",
    "RESPIRATORY_SUPPORT": "level",
    "CIRCULATORY_SUPPORT": "level",
    "RENAL_REPLACEMENT_THERAPY": "level",
}

# 临床数据代码显示名（中文）
CLINICAL_CODE_DISPLAY_NAME: dict[str, str] = {
    "HEART_RATE": "心率",
    "RESPIRATORY_RATE": "呼吸频率",
    "SPO2": "血氧饱和度",
    "TEMPERATURE": "体温",
    "SYSTOLIC_BP": "收缩压",
    "DIASTOLIC_BP": "舒张压",
    "MAP": "平均动脉压",
    "GCS": "格拉斯哥昏迷评分",
    "PAO2": "动脉氧分压",
    "FIO2": "吸入氧浓度",
    "PLATELETS": "血小板计数",
    "BILIRUBIN": "胆红素",
    "CREATININE": "肌酐",
    "URINE_OUTPUT": "尿量",
    "RESPIRATORY_SUPPORT": "呼吸支持",
    "CIRCULATORY_SUPPORT": "循环支持",
    "RENAL_REPLACEMENT_THERAPY": "肾脏替代治疗",
}

# 所有合法的临床数据代码
VALID_CLINICAL_CODES = frozenset(CLINICAL_CODE_TYPE_MAP.keys())
