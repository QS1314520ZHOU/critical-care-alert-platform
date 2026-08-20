"""检验危急值领域模型。

状态机：
  PENDING → ACKNOWLEDGED → HANDLING → RECHECK_PENDING → CLOSED
                                       ↘ ESCALATED
         ↘ CANCELLED

业务规则：
  - 危急值由 LIS 系统推送或手工录入
  - 签收后进入处置流程
  - 处置完成后提交复查
  - 复查正常则闭环，复查异常则升级
  - 数据错误可取消
  - 所有状态变更记录时间轴
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class CriticalLabStatus(StrEnum):
    """危急值状态。"""

    PENDING = "pending"  # 待签收
    ACKNOWLEDGED = "acknowledged"  # 已签收
    HANDLING = "handling"  # 处置中
    RECHECK_PENDING = "recheck_pending"  # 等待复查
    CLOSED = "closed"  # 已闭环
    ESCALATED = "escalated"  # 复查异常升级
    CANCELLED = "cancelled"  # 数据错误取消


class CriticalLabSeverity(StrEnum):
    """危急值严重程度。"""

    CRITICAL = "critical"  # 紧急（危及生命）
    HIGH = "high"  # 高危
    MEDIUM = "medium"  # 中危


class CriticalLabFlag(StrEnum):
    """检验结果方向标记。"""

    HIGH = "high"  # 高于正常
    LOW = "low"  # 低于正常
    CRITICAL_HIGH = "critical_high"  # 危急偏高
    CRITICAL_LOW = "critical_low"  # 危急偏低


# 合法状态转换
CRITICAL_LAB_VALID_TRANSITIONS: dict[CriticalLabStatus, set[CriticalLabStatus]] = {
    CriticalLabStatus.PENDING: {
        CriticalLabStatus.ACKNOWLEDGED,
        CriticalLabStatus.CANCELLED,
    },
    CriticalLabStatus.ACKNOWLEDGED: {
        CriticalLabStatus.HANDLING,
        CriticalLabStatus.CANCELLED,
    },
    CriticalLabStatus.HANDLING: {
        CriticalLabStatus.RECHECK_PENDING,
        CriticalLabStatus.CANCELLED,
    },
    CriticalLabStatus.RECHECK_PENDING: {
        CriticalLabStatus.CLOSED,
        CriticalLabStatus.ESCALATED,
    },
    CriticalLabStatus.CLOSED: set(),
    CriticalLabStatus.ESCALATED: set(),
    CriticalLabStatus.CANCELLED: set(),
}


class CriticalLabValue(BaseModel):
    """检验危急值记录。不可变快照。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # 主键
    value_id: str
    organization_id: str

    # 患者信息
    patient_id: str
    encounter_id: str = ""
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    dept_code: str = ""
    dept_name: str = ""

    # 检验信息
    test_item: str  # 项目名，如 "K⁺ (钾离子)"
    test_code: str = ""  # 项目编码
    result_value: str  # 结果值，如 "6.8"
    unit: str = ""  # 单位，如 "mmol/L"
    reference_range: str = ""  # 参考范围，如 "3.5-5.5"
    flag: CriticalLabFlag  # 方向标记
    severity: CriticalLabSeverity  # 严重程度
    specimen_type: str = ""  # 标本类型
    report_source: str = "lis"  # 来源: lis / manual

    # 触发规则
    rule_id: str = ""
    rule_name: str = ""

    # 状态
    status: CriticalLabStatus = CriticalLabStatus.PENDING
    version: int = 1

    # 通知与签收
    notifier_id: str = ""  # 被通知的医生
    notifier_name: str = ""
    acknowledged_by: str = ""  # 签收人
    acknowledged_at: datetime | None = None

    # 处置
    handled_by: str = ""
    handled_at: datetime | None = None
    handling_note: str = ""  # 处置说明

    # 复查
    recheck_value: str = ""  # 复查结果
    recheck_time: datetime | None = None
    recheck_by: str = ""
    recheck_note: str = ""

    # 关联
    event_id: str = ""  # 关联的风险事件 ID

    # 时间戳
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CriticalLabTimelineEntry(BaseModel):
    """危急值时间轴节点。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    entry_id: str
    value_id: str
    action: str  # e.g. "created", "acknowledged", "handled", "recheck", "closed", "escalated", "cancelled"
    actor_id: str = ""
    actor_name: str = ""
    timestamp: datetime
    note: str = ""
    from_status: CriticalLabStatus | None = None
    to_status: CriticalLabStatus | None = None
