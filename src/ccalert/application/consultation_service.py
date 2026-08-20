"""危急会诊应用服务。

职责：
1. 创建会诊请求
2. 状态转换（接受/拒绝/开始/完成/取消）
3. 查询与统计
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.consultation import (
    CONSULTATION_VALID_TRANSITIONS,
    ConsultationRequest,
    ConsultationSeverity,
    ConsultationStatus,
    ConsultationTimelineEntry,
    ConsultationType,
)


class ConsultationInvalidTransitionError(Exception):
    def __init__(self, current: ConsultationStatus, target: ConsultationStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(f"会诊非法状态转换: {current.value} -> {target.value}")


class ConsultationOptimisticLockError(Exception):
    def __init__(self, consultation_id: str, expected: int, actual: int) -> None:
        super().__init__(f"会诊乐观锁冲突: {consultation_id}, expected=v{expected}, actual=v{actual}")


@dataclass(frozen=True)
class ConsultationResult:
    request: ConsultationRequest
    timeline: list[ConsultationTimelineEntry]


# 状态名映射（中文）
_STATUS_LABELS: dict[ConsultationStatus, str] = {
    ConsultationStatus.PENDING: "待响应",
    ConsultationStatus.ACCEPTED: "已接受",
    ConsultationStatus.IN_PROGRESS: "会诊中",
    ConsultationStatus.COMPLETED: "已完成",
    ConsultationStatus.REJECTED: "已拒绝",
    ConsultationStatus.CANCELLED: "已取消",
}

# 目标状态 -> 时间戳字段名
_STATUS_TIMESTAMP_MAP: dict[ConsultationStatus, str] = {
    ConsultationStatus.ACCEPTED: "accepted_at",
    ConsultationStatus.IN_PROGRESS: "started_at",
    ConsultationStatus.COMPLETED: "completed_at",
    ConsultationStatus.REJECTED: "rejected_at",
    ConsultationStatus.CANCELLED: "cancelled_at",
}


class ConsultationService:
    """危急会诊服务。"""

    def __init__(
        self,
        consultation_repo: Any,
        consultation_timeline_repo: Any,
        clock: Any = None,
    ) -> None:
        self._repo = consultation_repo
        self._timeline_repo = consultation_timeline_repo
        self._clock = clock

    def _now(self) -> datetime:
        if self._clock and hasattr(self._clock, "now"):
            return self._clock.now()
        return datetime.now(UTC)

    async def create_request(
        self,
        *,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
        patient_name: str = "",
        patient_age: int = 0,
        patient_gender: str = "",
        bed_code: str = "",
        dept_code: str = "",
        dept_name: str = "",
        diagnosis: str = "",
        consultation_type: str = "critical",
        severity: str = "emergency",
        reason: str = "",
        clinical_summary: str = "",
        key_findings: str = "",
        requester_id: str = "",
        requester_name: str = "",
        requester_dept: str = "",
        target_dept: str = "",
        target_dept_name: str = "",
        target_doctor_id: str = "",
        target_doctor_name: str = "",
        event_id: str = "",
    ) -> ConsultationRequest:
        """创建会诊请求。"""
        now = self._now()
        req = ConsultationRequest(
            consultation_id=uuid_hex(),
            organization_id=organization_id,
            facility_id=facility_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            bed_code=bed_code,
            dept_code=dept_code,
            dept_name=dept_name,
            diagnosis=diagnosis,
            consultation_type=ConsultationType(consultation_type),
            severity=ConsultationSeverity(severity),
            reason=reason,
            clinical_summary=clinical_summary,
            key_findings=key_findings,
            requester_id=requester_id,
            requester_name=requester_name,
            requester_dept=requester_dept,
            target_dept=target_dept,
            target_dept_name=target_dept_name,
            target_doctor_id=target_doctor_id,
            target_doctor_name=target_doctor_name,
            event_id=event_id,
            status=ConsultationStatus.PENDING,
            requested_at=now,
            created_at=now,
            updated_at=now,
        )
        await self._repo.save(req)

        await self._timeline_repo.append(
            ConsultationTimelineEntry(
                entry_id=uuid_hex(),
                consultation_id=req.consultation_id,
                status=ConsultationStatus.PENDING,
                timestamp=now,
                note=f"会诊请求已创建: {reason}",
            )
        )
        return req

    async def transition(
        self,
        consultation_id: str,
        *,
        organization_id: str,
        target_status: str,
        actor_id: str,
        actor_name: str = "",
        note: str = "",
        expected_version: int,
        conclusion: str = "",
        recommendations: str = "",
        rejection_reason: str = "",
        cancellation_reason: str = "",
    ) -> ConsultationRequest:
        """执行会诊状态转换。"""
        target = ConsultationStatus(target_status)

        req = await self._repo.find_by_id(consultation_id, organization_id)
        if req is None:
            raise ValueError(f"会诊请求不存在: {consultation_id}")

        # 乐观锁
        if req.version != expected_version:
            raise ConsultationOptimisticLockError(consultation_id, expected_version, req.version)

        # 状态转换校验
        allowed = CONSULTATION_VALID_TRANSITIONS.get(req.status, set())
        if target not in allowed:
            raise ConsultationInvalidTransitionError(req.status, target)

        now = self._now()

        # 更新状态
        data = req.model_dump(mode="python")
        data["status"] = target
        data["version"] = req.version + 1
        data["updated_at"] = now

        # 设置时间戳
        ts_field = _STATUS_TIMESTAMP_MAP.get(target)
        if ts_field:
            data[ts_field] = now

        # 设置操作者
        if target == ConsultationStatus.ACCEPTED:
            data["accepted_by"] = actor_id
        elif target == ConsultationStatus.REJECTED:
            data["rejected_by"] = actor_id
            data["rejection_reason"] = rejection_reason
        elif target == ConsultationStatus.CANCELLED:
            data["cancelled_by"] = actor_id
            data["cancellation_reason"] = cancellation_reason
        elif target == ConsultationStatus.COMPLETED:
            data["conclusion"] = conclusion
            data["recommendations"] = recommendations

        # 计算已用时间
        if req.requested_at:
            data["elapsed_minutes"] = int((now - req.requested_at).total_seconds() / 60)

        new_req = ConsultationRequest.model_validate(data)
        await self._repo.save(new_req)

        await self._timeline_repo.append(
            ConsultationTimelineEntry(
                entry_id=uuid_hex(),
                consultation_id=consultation_id,
                status=target,
                actor_id=actor_id,
                actor_name=actor_name,
                timestamp=now,
                note=note or f"状态变更: {_STATUS_LABELS.get(req.status, '')} -> {_STATUS_LABELS.get(target, '')}",
            )
        )

        return new_req

    async def get_request(self, consultation_id: str, organization_id: str) -> ConsultationRequest | None:
        return await self._repo.find_by_id(consultation_id, organization_id)

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        target_dept: str | None = None,
        severity: str | None = None,
    ) -> list[ConsultationRequest]:
        return await self._repo.list_active(
            organization_id,
            dept_code=dept_code,
            target_dept=target_dept,
            severity=severity,
        )

    async def get_timeline(self, consultation_id: str) -> list[ConsultationTimelineEntry]:
        return await self._timeline_repo.list_by_consultation(consultation_id)

    async def get_stats(self, organization_id: str) -> dict[str, Any]:
        """获取会诊统计数据。"""
        active_count = await self._repo.count_active(organization_id)
        status_counts = await self._repo.count_by_status(organization_id)
        return {
            "active_count": active_count,
            "pending_count": status_counts.get("pending", 0),
            "accepted_count": status_counts.get("accepted", 0),
            "in_progress_count": status_counts.get("in_progress", 0),
            "completed_count": status_counts.get("completed", 0),
            "rejected_count": status_counts.get("rejected", 0),
            "cancelled_count": status_counts.get("cancelled", 0),
        }
