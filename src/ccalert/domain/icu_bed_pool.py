"""ICU 床位池领域模型。

管理 ICU 床位资源：
- 床位状态追踪
- 床位分配与释放
- 床位容量统计
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class BedStatus(StrEnum):
    """床位状态。"""

    AVAILABLE = "available"  # 空闲可用
    OCCUPIED = "occupied"  # 已占用
    RESERVED = "reserved"  # 已预留
    MAINTENANCE = "maintenance"  # 维护中
    CLEANING = "cleaning"  # 清洁消毒中


class BedType(StrEnum):
    """床位类型。"""

    STANDARD = "standard"  # 标准 ICU 床位
    ISOLATION = "isolation"  # 隔离床位
    NEGATIVE_PRESSURE = "negative_pressure"  # 负压床位
    CARDIAC = "cardiac"  # 心脏 ICU 床位
    NEURO = "neuro"  # 神经 ICU 床位


class IcuBed(BaseModel):
    """ICU 床位。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bed_id: str
    organization_id: str
    facility_id: str

    # 床位信息
    bed_code: str = ""  # 床位编号 e.g. "MICU-01"
    bed_name: str = ""
    icu_code: str = ""  # ICU 单元代码 e.g. "MICU"
    icu_name: str = ""
    bed_type: BedType = BedType.STANDARD
    status: BedStatus = BedStatus.AVAILABLE

    # 当前占用信息
    patient_id: str = ""
    encounter_id: str = ""
    patient_name: str = ""
    admitted_at: datetime | None = None
    expected_discharge_at: datetime | None = None

    # 床位属性
    has_ventilator: bool = False
    has_monitor: bool = True
    has_infusion_pump: bool = False
    notes: str = ""

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None
    version: int = 1


# 床位状态转换规则
BED_VALID_TRANSITIONS: dict[BedStatus, set[BedStatus]] = {
    BedStatus.AVAILABLE: {BedStatus.OCCUPIED, BedStatus.RESERVED, BedStatus.MAINTENANCE},
    BedStatus.OCCUPIED: {BedStatus.CLEANING, BedStatus.AVAILABLE},
    BedStatus.RESERVED: {BedStatus.OCCUPIED, BedStatus.AVAILABLE},
    BedStatus.MAINTENANCE: {BedStatus.AVAILABLE},
    BedStatus.CLEANING: {BedStatus.AVAILABLE},
}


class IcuBedPool(BaseModel):
    """ICU 床位池统计。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    icu_code: str
    icu_name: str
    total_beds: int = 0
    available_beds: int = 0
    occupied_beds: int = 0
    reserved_beds: int = 0
    maintenance_beds: int = 0
    cleaning_beds: int = 0
    occupancy_rate: float = 0.0  # 占用率
