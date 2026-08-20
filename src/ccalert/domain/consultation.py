"""危急会诊领域模型。

状态机：
  PENDING → ACCEPTED → IN_PROGRESS → COMPLETED
                ↘ REJECTED
                ↘ CANCELLED

会诊类型：
  - CRITICAL: 危急会诊（生命体征异常，需立即响应）
  - URGENT: 急会诊（病情变化，需尽快响应）
  - SPECIALIST: 专科会诊
  - MDT: 多学科会诊
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class ConsultationStatus(StrEnum):
    """会诊状态。"""

    PENDING = "pending"  # 待响应
    ACCEPTED = "accepted"  # 已接受
    IN_PROGRESS = "in_progress"  # 会诊中
    COMPLETED = "completed"  # 已完成
    REJECTED = "rejected"  # 已拒绝
    CANCELLED = "cancelled"  # 已取消


class ConsultationType(StrEnum):
    """会诊类型。"""

    CRITICAL = "critical"  # 危急会诊
    URGENT = "urgent"  # 急会诊
    SPECIALIST = "specialist"  # 专科会诊
    MDT = "mdt"  # 多学科会诊


class ConsultationSeverity(StrEnum):
    """会诊紧急程度。"""

    EMERGENCY = "emergency"  # 立即响应（30分钟内）
    URGENT = "urgent"  # 尽快响应（2小时内）
    ROUTINE = "routine"  # 常规（24小时内）


# 合法状态转换
CONSULTATION_VALID_TRANSITIONS: dict[ConsultationStatus, set[ConsultationStatus]] = {
    ConsultationStatus.PENDING: {
        ConsultationStatus.ACCEPTED,
        ConsultationStatus.REJECTED,
        ConsultationStatus.CANCELLED,
    },
    ConsultationStatus.ACCEPTED: {
        ConsultationStatus.IN_PROGRESS,
        ConsultationStatus.CANCELLED,
    },
    ConsultationStatus.IN_PROGRESS: {
        ConsultationStatus.COMPLETED,
    },
    ConsultationStatus.COMPLETED: set(),
    ConsultationStatus.REJECTED: set(),
    ConsultationStatus.CANCELLED: set(),
}


class ConsultationRequest(BaseModel):
    """危急会诊请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    consultation_id: str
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
    diagnosis: str = ""  # 当前诊断

    # 会诊信息
    consultation_type: ConsultationType = ConsultationType.CRITICAL
    severity: ConsultationSeverity = ConsultationSeverity.EMERGENCY
    reason: str = ""  # 会诊原因
    clinical_summary: str = ""  # 临床摘要
    key_findings: str = ""  # 关键发现

    # 申请信息
    requester_id: str = ""  # 申请医生 ID
    requester_name: str = ""
    requester_dept: str = ""
    requested_at: datetime | None = None

    # 目标科室/医生
    target_dept: str = ""
    target_dept_name: str = ""
    target_doctor_id: str = ""
    target_doctor_name: str = ""

    # 关联
    event_id: str = ""  # 关联的风险事件 ID

    # 状态
    status: ConsultationStatus = ConsultationStatus.PENDING
    version: int = 1

    # 响应信息
    accepted_by: str = ""
    accepted_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    rejected_by: str = ""
    rejected_at: datetime | None = None
    rejection_reason: str = ""
    cancelled_by: str = ""
    cancelled_at: datetime | None = None
    cancellation_reason: str = ""

    # 会诊结论
    conclusion: str = ""
    recommendations: str = ""

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None

    # 计算字段
    elapsed_minutes: int = 0  # 已用时间（分钟）


class ConsultationTimelineEntry(BaseModel):
    """会诊时间轴节点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    consultation_id: str
    status: ConsultationStatus
    actor_id: str = ""
    actor_name: str = ""
    timestamp: datetime
    note: str = ""
