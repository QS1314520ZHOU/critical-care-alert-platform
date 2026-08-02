"""领域枚举定义。"""

from __future__ import annotations

from enum import StrEnum


class AlertSeverity(StrEnum):
    """告警严重度。"""

    UNGRADED = "ungraded"
    INFO = "info"
    WARNING = "warning"
    HIGH = "high"
    CRITICAL = "critical"


class Priority(StrEnum):
    """响应优先级。响应时间由 ResponsePolicy 配置，枚举本身不绑定分钟数。"""

    P0 = "p0"
    P1 = "p1"
    P2 = "p2"
    P3 = "p3"


class RiskEventStatus(StrEnum):
    """风险事件临床主状态。

    终态: RESOLVED, DISMISSED_FALSE_POSITIVE, CANCELLED_DATA_ERROR。
    RESOLVED 允许通过 reopen 命令重新开启。
    """

    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    ASSESSING = "assessing"
    ACTION_IN_PROGRESS = "action_in_progress"
    PENDING_REVIEW = "pending_review"
    RESOLVED = "resolved"
    DISMISSED_FALSE_POSITIVE = "dismissed_false_positive"
    CANCELLED_DATA_ERROR = "cancelled_data_error"


class DeliveryStatus(StrEnum):
    """通知投递状态。独立于临床主状态。"""

    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AlertDomain(StrEnum):
    """告警领域。"""

    PHYSIOLOGIC_ALARM = "physiologic_alarm"
    CLINICAL_RISK = "clinical_risk"
    WORKFLOW_REMINDER = "workflow_reminder"
    QUALITY_GAP = "quality_gap"
    DATA_QUALITY = "data_quality"
    AI_ADVISORY = "ai_advisory"


class ObservationCategory(StrEnum):
    """观察值分类。"""

    VITAL_SIGN = "vital_sign"
    LABORATORY = "laboratory"
    DEVICE_PARAMETER = "device_parameter"
    CLINICAL_SCORE = "clinical_score"
    NURSING_ASSESSMENT = "nursing_assessment"


class SourceType(StrEnum):
    """告警来源类型。"""

    RULE = "rule"
    TRAINED_MODEL = "trained_model"
    HEURISTIC = "heuristic"
    LLM = "llm"
    MANUAL = "manual"
    DEVICE_NATIVE = "device_native"
    HYBRID = "hybrid"


class DataQuality(StrEnum):
    """数据质量状态。"""

    VALID = "valid"
    MISSING = "missing"
    STALE = "stale"
    DUPLICATED = "duplicated"
    IMPLAUSIBLE = "implausible"
    UNIT_UNKNOWN = "unit_unknown"
    PATIENT_BINDING_SUSPECTED = "patient_binding_suspected"
    SOURCE_UNAVAILABLE = "source_unavailable"


class OwnerRole(StrEnum):
    """责任人角色。用于领域事件标注，不用于授权判断。

    最终授权由 RBAC 配置管理，领域模型通过 str 类型接收角色标识。
    """

    NURSE = "nurse"
    CHARGE_NURSE = "charge_nurse"
    HEAD_NURSE = "head_nurse"
    DOCTOR = "doctor"
    DIRECTOR = "director"
    PHARMACIST = "pharmacist"
    RESPIRATORY_THERAPIST = "respiratory_therapist"
    RRT = "rrt"
    DEVICE_ENGINEER = "device_engineer"
    IT_STAFF = "it_staff"


class ScoreVariant(StrEnum):
    """评分变体标识。每种变体对应唯一规则包。"""

    CLASSIC_SOFA_1996 = "classic_sofa_1996"
    SOFA_2_2025 = "sofa_2_2025"
    NEWS2_2017 = "news2_2017"
    QSOFA_SEPSIS3_2016 = "qsofa_sepsis3_2016"
    KDIGO_AKI_2012 = "kdigo_aki_2012"
    EXTERNAL_GCS_TOTAL = "external_gcs_total"
    LEGACY_MEWS_CANDIDATE = "legacy_mews_candidate"


class TaskType(StrEnum):
    """临床任务类型。对应 RiskEvent 生命周期中的下一步操作。"""

    ACKNOWLEDGE_EVENT = "acknowledge_event"
    START_ASSESSMENT = "start_assessment"
    RECORD_INTERVENTION = "record_intervention"
    SCHEDULE_REVIEW = "schedule_review"
    COMPLETE_REVIEW = "complete_review"
    HANDOFF_REVIEW = "handoff_review"


class TaskStatus(StrEnum):
    """临床任务状态。"""

    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    OVERDUE = "overdue"
    ESCALATED = "escalated"
    CANCELLED = "cancelled"


class TaskPriority(StrEnum):
    """临床任务优先级。"""

    URGENT = "urgent"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class NotificationType(StrEnum):
    """站内通知类型。"""

    TASK_ASSIGNED = "task_assigned"
    TASK_DUE_SOON = "task_due_soon"
    TASK_OVERDUE = "task_overdue"
    TASK_ESCALATED = "task_escalated"
    TASK_REASSIGNED = "task_reassigned"
    HANDOFF_REQUIRED = "handoff_required"
    EVENT_ESCALATED = "event_escalated"
    REVIEW_DUE = "review_due"


class NotificationStatus(StrEnum):
    """站内通知状态。"""

    UNREAD = "unread"
    READ = "read"
    ACKNOWLEDGED = "acknowledged"
    EXPIRED = "expired"
