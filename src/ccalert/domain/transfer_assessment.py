"""转运评估领域模型。

评估患者是否适合转运，以及转运风险等级。

状态机：
  DRAFT → SUBMITTED → REVIEWED → APPROVED
                ↘ REJECTED
                ↘ CANCELLED

评估维度：
  - 生命体征稳定性
  - 呼吸支持需求
  - 循环支持需求
  - 神经系统状态
  - 药物依赖
  - 转运设备需求
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class AssessmentStatus(StrEnum):
    """评估状态。"""

    DRAFT = "draft"  # 草稿
    SUBMITTED = "submitted"  # 已提交
    REVIEWED = "reviewed"  # 已审核
    APPROVED = "approved"  # 已批准
    REJECTED = "rejected"  # 已拒绝
    CANCELLED = "cancelled"  # 已取消


class TransferRiskLevel(StrEnum):
    """转运风险等级。"""

    LOW = "low"  # 低风险
    MODERATE = "moderate"  # 中风险
    HIGH = "high"  # 高风险
    CRITICAL = "critical"  # 极高风险（不建议转运）


class TransferType(StrEnum):
    """转运类型。"""

    INTRA_HOSPITAL = "intra_hospital"  # 院内转运
    INTER_HOSPITAL = "inter_hospital"  # 院间转运
    ICU_TO_ICU = "icu_to_icu"  # ICU 间转运
    OR_TO_ICU = "or_to_icu"  # 手术室到 ICU


# 合法状态转换
ASSESSMENT_VALID_TRANSITIONS: dict[AssessmentStatus, set[AssessmentStatus]] = {
    AssessmentStatus.DRAFT: {AssessmentStatus.SUBMITTED, AssessmentStatus.CANCELLED},
    AssessmentStatus.SUBMITTED: {
        AssessmentStatus.REVIEWED,
        AssessmentStatus.APPROVED,
        AssessmentStatus.REJECTED,
        AssessmentStatus.CANCELLED,
    },
    AssessmentStatus.REVIEWED: {AssessmentStatus.APPROVED, AssessmentStatus.REJECTED},
    AssessmentStatus.APPROVED: set(),
    AssessmentStatus.REJECTED: set(),
    AssessmentStatus.CANCELLED: set(),
}


class TransferAssessment(BaseModel):
    """转运评估。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    assessment_id: str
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

    # 转运信息
    transfer_type: TransferType = TransferType.INTRA_HOSPITAL
    source_location: str = ""  # 转出地点
    destination_location: str = ""  # 目的地
    transfer_reason: str = ""

    # 评估维度（0-10 分，10 分最稳定）
    vital_signs_score: int = 10  # 生命体征稳定性
    respiratory_score: int = 10  # 呼吸支持需求
    circulatory_score: int = 10  # 循环支持需求
    neurological_score: int = 10  # 神经系统状态
    medication_score: int = 10  # 药物依赖
    equipment_score: int = 10  # 转运设备需求

    # 综合评估
    total_score: int = 60  # 总分（各维度之和）
    risk_level: TransferRiskLevel = TransferRiskLevel.LOW
    is_transferable: bool = True  # 是否适合转运
    required_equipment: list[str] = []  # 所需设备
    required_personnel: list[str] = []  # 所需人员
    notes: str = ""  # 备注

    # 关联
    event_id: str = ""
    consultation_id: str = ""

    # 评估人
    assessor_id: str = ""
    assessor_name: str = ""
    assessed_at: datetime | None = None

    # 审批
    reviewer_id: str = ""
    reviewer_name: str = ""
    reviewed_at: datetime | None = None
    review_notes: str = ""

    # 状态
    status: AssessmentStatus = AssessmentStatus.DRAFT
    version: int = 1

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TransferAssessmentTimelineEntry(BaseModel):
    """转运评估时间轴节点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    assessment_id: str
    status: AssessmentStatus
    actor_id: str = ""
    actor_name: str = ""
    timestamp: datetime
    note: str = ""


def calculate_risk_level(total_score: int) -> TransferRiskLevel:
    """根据总分计算风险等级。"""
    if total_score >= 50:
        return TransferRiskLevel.LOW
    elif total_score >= 40:
        return TransferRiskLevel.MODERATE
    elif total_score >= 30:
        return TransferRiskLevel.HIGH
    else:
        return TransferRiskLevel.CRITICAL


def calculate_total_score(
    vital_signs: int,
    respiratory: int,
    circulatory: int,
    neurological: int,
    medication: int,
    equipment: int,
) -> int:
    """计算总分。"""
    return vital_signs + respiratory + circulatory + neurological + medication + equipment
