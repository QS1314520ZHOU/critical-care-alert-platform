"""生命周期命令载荷和风险事件工厂。"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator

from .enums import (
    AlertDomain,
    AlertSeverity,
    Priority,
    RiskEventStatus,
)
from .risk_event import RiskEvent

# ---------------------------------------------------------------------------
# 命令载荷（用于规范化指纹）
# ---------------------------------------------------------------------------


class LifecycleCommand(BaseModel):
    """生命周期命令的结构化载荷。

    所有生命周期操作必须通过此模型序列化后生成指纹。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    command_type: str
    organization_id: str
    event_id: str
    actor_id: str
    reason: str = ""
    # 业务参数（可选）
    to_priority: str | None = None
    action_type: str | None = None
    description: str | None = None
    note: str | None = None

    @field_validator("command_type", "organization_id", "event_id", "actor_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


def compute_fingerprint(cmd: LifecycleCommand) -> str:
    """基于结构化命令载荷生成稳定指纹。

    流程：
    1. model_dump(mode="json")
    2. 排除服务器生成字段（此处已排除 created_at 等）
    3. json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    4. SHA-256
    """
    data = cmd.model_dump(mode="json")
    raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# 风险事件工厂
# ---------------------------------------------------------------------------


def make_deduplication_key(
    *,
    organization_id: str,
    facility_id: str,
    encounter_id: str,
    rule_id: str,
    episode_key: str = "",
) -> str:
    """生成规范化去重键。

    去重范围：organization_id + facility_id + encounter_id + rule_id + episode_key。
    调用方不得自行构造 deduplication_key。
    """
    parts = [
        f"org:{organization_id.strip()}",
        f"fac:{facility_id.strip()}",
        f"enc:{encounter_id.strip()}",
        f"rule:{rule_id.strip()}",
        f"ep:{episode_key.strip()}",
    ]
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def create_risk_event(
    *,
    organization_id: str,
    facility_id: str,
    patient_id: str,
    encounter_id: str,
    dept_code: str,
    bed_code: str,
    event_type: str,
    event_domain: AlertDomain,
    severity: AlertSeverity,
    priority: Priority,
    rule_id: str,
    rule_version: str,
    source_finding_id: str,
    risk_score: float = 0.0,
    risk_window_hours: float = 0.0,
    confidence: float | None = None,
    evidence: list[Any] | None = None,
    missing_data: list[Any] | None = None,
    assigned_roles: list[str] | None = None,
    episode_key: str = "",
    model_id: str = "",
    model_version: str = "",
    now: datetime | None = None,
) -> RiskEvent:
    """工厂函数：创建新的 RiskEvent。

    deduplication_key 由结构化字段自动计算，调用方不得自行传入。
    使用 RiskEvent.model_validate() 确保完整验证。
    """
    ts = now or datetime.now(UTC)
    dedup_key = make_deduplication_key(
        organization_id=organization_id,
        facility_id=facility_id,
        encounter_id=encounter_id,
        rule_id=rule_id,
        episode_key=episode_key,
    )

    payload = {
        "event_id": uuid_hex(),
        "schema_version": "1.0",
        "organization_id": organization_id,
        "facility_id": facility_id,
        "patient_id": patient_id,
        "encounter_id": encounter_id,
        "dept_code": dept_code,
        "bed_code": bed_code,
        "deduplication_key": dedup_key,
        "episode_key": episode_key,
        "source_finding_id": source_finding_id,
        "event_type": event_type,
        "event_domain": event_domain,
        "severity": severity,
        "priority": priority,
        "status": RiskEventStatus.OPEN,
        "risk_score": risk_score,
        "risk_window_hours": risk_window_hours,
        "confidence": confidence,
        "first_detected_at": ts,
        "last_evaluated_at": ts,
        "rule_id": rule_id,
        "rule_version": rule_version,
        "model_id": model_id,
        "model_version": model_version,
        "assigned_roles": assigned_roles or [],
        "version": 1,
        "evidence": evidence or [],
        "missing_data": missing_data or [],
        "created_at": ts,
        "updated_at": ts,
    }
    return RiskEvent.model_validate(payload)


def uuid_hex() -> str:
    """生成 UUID hex 字符串。"""
    import uuid

    return uuid.uuid4().hex
