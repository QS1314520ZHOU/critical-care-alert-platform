"""ICU 转入协同应用服务。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.icu_transfer import (
    ICU_TRANSFER_VALID_TRANSITIONS,
    IcuTransferRequest,
    IcuTransferStatus,
    IcuTransferTimelineEntry,
    IcuTransferType,
)


class IcuTransferInvalidTransitionError(Exception):
    def __init__(self, current: IcuTransferStatus, target: IcuTransferStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(f"ICU 转入非法状态转换: {current.value} -> {target.value}")


class IcuTransferOptimisticLockError(Exception):
    def __init__(self, transfer_id: str, expected: int, actual: int) -> None:
        super().__init__(f"ICU 转入乐观锁冲突: {transfer_id}, expected=v{expected}, actual=v{actual}")


@dataclass(frozen=True)
class IcuTransferResult:
    request: IcuTransferRequest
    timeline: list[IcuTransferTimelineEntry]


_STATUS_LABELS: dict[IcuTransferStatus, str] = {
    IcuTransferStatus.REQUESTED: "已申请",
    IcuTransferStatus.APPROVED: "已批准",
    IcuTransferStatus.PREPARING: "准备中",
    IcuTransferStatus.TRANSFERRING: "转运中",
    IcuTransferStatus.ARRIVED: "已到达",
    IcuTransferStatus.ADMITTED: "已入科",
    IcuTransferStatus.REJECTED: "已拒绝",
    IcuTransferStatus.CANCELLED: "已取消",
}

_STATUS_TIMESTAMP_MAP: dict[IcuTransferStatus, str] = {
    IcuTransferStatus.APPROVED: "approved_at",
    IcuTransferStatus.PREPARING: "updated_at",
    IcuTransferStatus.TRANSFERRING: "started_at",
    IcuTransferStatus.ARRIVED: "arrived_at",
    IcuTransferStatus.ADMITTED: "admitted_at",
    IcuTransferStatus.REJECTED: "rejected_at",
    IcuTransferStatus.CANCELLED: "cancelled_at",
}


class IcuTransferService:
    """ICU 转入协同服务。"""

    def __init__(
        self,
        transfer_repo: Any,
        transfer_timeline_repo: Any,
        clock: Any = None,
    ) -> None:
        self._repo = transfer_repo
        self._timeline_repo = transfer_timeline_repo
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
        transfer_type: str = "emergency",
        reason: str = "",
        clinical_summary: str = "",
        priority: str = "high",
        target_icu_code: str = "",
        target_icu_name: str = "",
        target_bed_code: str = "",
        requester_id: str = "",
        requester_name: str = "",
        requester_dept: str = "",
        event_id: str = "",
        consultation_id: str = "",
    ) -> IcuTransferRequest:
        now = self._now()
        req = IcuTransferRequest(
            transfer_id=uuid_hex(),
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
            transfer_type=IcuTransferType(transfer_type),
            reason=reason,
            clinical_summary=clinical_summary,
            priority=priority,
            target_icu_code=target_icu_code,
            target_icu_name=target_icu_name,
            target_bed_code=target_bed_code,
            requester_id=requester_id,
            requester_name=requester_name,
            requester_dept=requester_dept,
            event_id=event_id,
            consultation_id=consultation_id,
            status=IcuTransferStatus.REQUESTED,
            requested_at=now,
            created_at=now,
            updated_at=now,
        )
        await self._repo.save(req)

        await self._timeline_repo.append(
            IcuTransferTimelineEntry(
                entry_id=uuid_hex(),
                transfer_id=req.transfer_id,
                status=IcuTransferStatus.REQUESTED,
                timestamp=now,
                note=f"ICU 转入申请已创建: {reason}",
            )
        )
        return req

    async def transition(
        self,
        transfer_id: str,
        *,
        organization_id: str,
        target_status: str,
        actor_id: str,
        actor_name: str = "",
        note: str = "",
        expected_version: int,
        rejection_reason: str = "",
        cancellation_reason: str = "",
        transfer_team: str = "",
    ) -> IcuTransferRequest:
        target = IcuTransferStatus(target_status)

        req = await self._repo.find_by_id(transfer_id, organization_id)
        if req is None:
            raise ValueError(f"ICU 转入请求不存在: {transfer_id}")

        if req.version != expected_version:
            raise IcuTransferOptimisticLockError(transfer_id, expected_version, req.version)

        allowed = ICU_TRANSFER_VALID_TRANSITIONS.get(req.status, set())
        if target not in allowed:
            raise IcuTransferInvalidTransitionError(req.status, target)

        now = self._now()

        data = req.model_dump(mode="python")
        data["status"] = target
        data["version"] = req.version + 1
        data["updated_at"] = now

        ts_field = _STATUS_TIMESTAMP_MAP.get(target)
        if ts_field:
            data[ts_field] = now

        if target == IcuTransferStatus.APPROVED:
            data["approved_by"] = actor_id
        elif target == IcuTransferStatus.REJECTED:
            data["rejected_by"] = actor_id
            data["rejection_reason"] = rejection_reason
        elif target == IcuTransferStatus.CANCELLED:
            data["cancelled_by"] = actor_id
            data["cancellation_reason"] = cancellation_reason
        elif target == IcuTransferStatus.TRANSFERRING and transfer_team:
            data["transfer_team"] = transfer_team

        if req.requested_at:
            data["elapsed_minutes"] = int((now - req.requested_at).total_seconds() / 60)

        new_req = IcuTransferRequest.model_validate(data)
        await self._repo.save(new_req)

        await self._timeline_repo.append(
            IcuTransferTimelineEntry(
                entry_id=uuid_hex(),
                transfer_id=transfer_id,
                status=target,
                actor_id=actor_id,
                actor_name=actor_name,
                timestamp=now,
                note=note or f"状态变更: {_STATUS_LABELS.get(req.status, '')} -> {_STATUS_LABELS.get(target, '')}",
            )
        )
        return new_req

    async def get_request(self, transfer_id: str, organization_id: str) -> IcuTransferRequest | None:
        return await self._repo.find_by_id(transfer_id, organization_id)

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        target_icu_code: str | None = None,
        transfer_type: str | None = None,
    ) -> list[IcuTransferRequest]:
        return await self._repo.list_active(
            organization_id,
            dept_code=dept_code,
            target_icu_code=target_icu_code,
            transfer_type=transfer_type,
        )

    async def get_timeline(self, transfer_id: str) -> list[IcuTransferTimelineEntry]:
        return await self._timeline_repo.list_by_transfer(transfer_id)

    async def get_stats(self, organization_id: str) -> dict[str, Any]:
        active_count = await self._repo.count_active(organization_id)
        status_counts = await self._repo.count_by_status(organization_id)
        return {
            "active_count": active_count,
            "requested_count": status_counts.get("requested", 0),
            "approved_count": status_counts.get("approved", 0),
            "transferring_count": status_counts.get("transferring", 0),
            "admitted_count": status_counts.get("admitted", 0),
        }
