"""Tele-ICU 远程协同领域模型。

包含：
  - TeleIcuConsult: 远程会诊（ISBAR 结构化记录）
  - CrossFacilityTransfer: 跨院转诊
  - FacilityStatus: 院区状态（ICU 占用率、在院危重、专家值班）

状态机（远程会诊）：
  REQUESTED → ACCEPTED → IN_PROGRESS → COMPLETED
                ↘ REJECTED
                ↘ CANCELLED

状态机（跨院转诊）：
  REQUESTED → EVALUATING → ACCEPTED → TRANSFERRING → RECEIVED
                ↘ REJECTED
                ↘ CANCELLED
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

# ------------------------------------------------------------------
# 枚举
# ------------------------------------------------------------------


class TeleIcuConsultStatus(StrEnum):
    """远程会诊状态。"""

    REQUESTED = "requested"  # 已申请
    ACCEPTED = "accepted"  # 已接受
    IN_PROGRESS = "in_progress"  # 会诊中
    COMPLETED = "completed"  # 已完成
    REJECTED = "rejected"  # 已拒绝
    CANCELLED = "cancelled"  # 已取消


class TransferStatus(StrEnum):
    """跨院转诊状态。"""

    REQUESTED = "requested"  # 已申请
    EVALUATING = "evaluating"  # 评估中
    ACCEPTED = "accepted"  # 已接受
    TRANSFERRING = "transferring"  # 转运中
    RECEIVED = "received"  # 已接收
    REJECTED = "rejected"  # 已拒绝
    CANCELLED = "cancelled"  # 已取消


class TransferRiskLevel(StrEnum):
    """转运风险等级。"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


# ------------------------------------------------------------------
# ISBAR 结构化记录
# ------------------------------------------------------------------


class ISBARRecord(BaseModel):
    """ISBAR 结构化会诊记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    identification: str = ""  # I - 现况
    situation: str = ""  # S - 背景
    background: str = ""  # B - (已合并到 situation)
    assessment: str = ""  # A - 评估
    recommendation: str = ""  # R - 建议


# ------------------------------------------------------------------
# 远程会诊
# ------------------------------------------------------------------


class TeleIcuConsult(BaseModel):
    """远程会诊记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    consult_id: str
    organization_id: str

    # 申请信息
    requesting_facility_id: str  # 申请院区
    requesting_facility_name: str = ""
    requesting_doctor_id: str = ""
    requesting_doctor_name: str = ""
    requesting_dept: str = ""

    # 接收信息
    receiving_facility_id: str  # 接收院区（主院区）
    receiving_facility_name: str = ""
    receiving_doctor_id: str = ""
    receiving_doctor_name: str = ""

    # 患者信息
    patient_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    primary_diagnosis: str = ""  # 主诊断

    # 会诊内容
    isbar: ISBARRecord = ISBARRecord()
    clinical_summary: str = ""  # 临床摘要

    # 实时生命体征快照
    vital_signs: dict[str, object] = {}

    # 状态
    status: TeleIcuConsultStatus = TeleIcuConsultStatus.REQUESTED
    version: int = 1

    # 时间戳
    requested_at: datetime | None = None
    accepted_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ------------------------------------------------------------------
# 跨院转诊
# ------------------------------------------------------------------


class CrossFacilityTransfer(BaseModel):
    """跨院转诊记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    transfer_id: str
    organization_id: str

    # 患者信息
    patient_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""

    # 转诊信息
    from_facility_id: str  # 转出院区
    from_facility_name: str = ""
    to_facility_id: str  # 转入院区
    to_facility_name: str = ""
    risk_level: TransferRiskLevel = TransferRiskLevel.MEDIUM
    diagnosis: str = ""
    transfer_reason: str = ""

    # 状态
    status: TransferStatus = TransferStatus.REQUESTED
    version: int = 1

    # ETA
    eta_minutes: int = 0  # 预计到达时间（分钟）
    actual_arrival: datetime | None = None

    # 时间戳
    requested_at: datetime | None = None
    evaluated_at: datetime | None = None
    accepted_at: datetime | None = None
    transferred_at: datetime | None = None
    received_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# ------------------------------------------------------------------
# 院区状态
# ------------------------------------------------------------------


class FacilityStatus(BaseModel):
    """院区 ICU 状态快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    facility_id: str
    facility_name: str = ""
    icu_total_beds: int = 0
    icu_occupied_beds: int = 0
    icu_occupancy_rate: float = 0.0  # 0-1
    critical_patients: int = 0  # 在院危重
    experts_on_duty: int = 0  # 专家值班
    updated_at: datetime | None = None
