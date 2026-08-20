"""ICU 转入协同领域模型。

状态机：
  REQUESTED → APPROVED → PREPARING → TRANSFERRING → ARRIVED → ADMITTED
                ↘ REJECTED
                ↘ CANCELLED

转入类型：
  - EMERGENCY: 紧急转入（生命体征不稳定）
  - URGENT: 急诊转入（病情恶化）
  - SCHEDULED: 计划转入（手术后等）
  - TRANSFER: 院内转科
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class IcuTransferStatus(StrEnum):
    """ICU 转入状态。"""

    REQUESTED = "requested"  # 已申请
    APPROVED = "approved"  # 已批准
    PREPARING = "preparing"  # 准备中
    TRANSFERRING = "transferring"  # 转运中
    ARRIVED = "arrived"  # 已到达
    ADMITTED = "admitted"  # 已入科
    REJECTED = "rejected"  # 已拒绝
    CANCELLED = "cancelled"  # 已取消


class IcuTransferType(StrEnum):
    """ICU 转入类型。"""

    EMERGENCY = "emergency"  # 紧急转入
    URGENT = "urgent"  # 急诊转入
    SCHEDULED = "scheduled"  # 计划转入
    TRANSFER = "transfer"  # 院内转科


# 合法状态转换
ICU_TRANSFER_VALID_TRANSITIONS: dict[IcuTransferStatus, set[IcuTransferStatus]] = {
    IcuTransferStatus.REQUESTED: {
        IcuTransferStatus.APPROVED,
        IcuTransferStatus.REJECTED,
        IcuTransferStatus.CANCELLED,
    },
    IcuTransferStatus.APPROVED: {
        IcuTransferStatus.PREPARING,
        IcuTransferStatus.CANCELLED,
    },
    IcuTransferStatus.PREPARING: {
        IcuTransferStatus.TRANSFERRING,
        IcuTransferStatus.CANCELLED,
    },
    IcuTransferStatus.TRANSFERRING: {
        IcuTransferStatus.ARRIVED,
    },
    IcuTransferStatus.ARRIVED: {
        IcuTransferStatus.ADMITTED,
    },
    IcuTransferStatus.ADMITTED: set(),
    IcuTransferStatus.REJECTED: set(),
    IcuTransferStatus.CANCELLED: set(),
}


class IcuTransferRequest(BaseModel):
    """ICU 转入请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    transfer_id: str
    organization_id: str
    facility_id: str

    # 患者信息
    patient_id: str
    encounter_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""  # 当前床位
    dept_code: str = ""  # 当前科室
    dept_name: str = ""
    diagnosis: str = ""

    # 转入信息
    transfer_type: IcuTransferType = IcuTransferType.EMERGENCY
    reason: str = ""  # 转入原因
    clinical_summary: str = ""  # 临床摘要
    priority: str = "high"  # high / critical

    # 目标 ICU
    target_icu_code: str = ""
    target_icu_name: str = ""
    target_bed_code: str = ""

    # 申请信息
    requester_id: str = ""
    requester_name: str = ""
    requester_dept: str = ""
    requested_at: datetime | None = None

    # 关联
    event_id: str = ""  # 关联的风险事件 ID
    consultation_id: str = ""  # 关联的会诊 ID

    # 状态
    status: IcuTransferStatus = IcuTransferStatus.REQUESTED
    version: int = 1

    # 审批信息
    approved_by: str = ""
    approved_at: datetime | None = None
    rejected_by: str = ""
    rejected_at: datetime | None = None
    rejection_reason: str = ""

    # 转运信息
    transfer_team: str = ""  # 转运团队
    started_at: datetime | None = None
    arrived_at: datetime | None = None
    admitted_at: datetime | None = None
    cancelled_by: str = ""
    cancelled_at: datetime | None = None
    cancellation_reason: str = ""

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None

    # 计算字段
    elapsed_minutes: int = 0


class IcuTransferTimelineEntry(BaseModel):
    """ICU 转入时间轴节点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    transfer_id: str
    status: IcuTransferStatus
    actor_id: str = ""
    actor_name: str = ""
    timestamp: datetime
    note: str = ""
