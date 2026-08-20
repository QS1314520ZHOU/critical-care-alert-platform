"""RRT/MET 快速反应团队应用服务。

职责：
1. 创建 RRT 呼叫（手动或从风险事件触发）
2. 状态转换（接受 → 前往 → 到达 → 处理 → 完成）
3. 团队分配
4. 统计查询
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.rrt import (
    RRT_VALID_TRANSITIONS,
    RrtCall,
    RrtCallStatus,
    RrtTeamMember,
    RrtTimelineEntry,
    RrtTriggerType,
)


class RrtInvalidTransitionError(Exception):
    def __init__(self, current: RrtCallStatus, target: RrtCallStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(f"RRT 非法状态转换: {current.value} -> {target.value}")


class RrtOptimisticLockError(Exception):
    def __init__(self, call_id: str, expected: int, actual: int) -> None:
        super().__init__(f"RRT 乐观锁冲突: {call_id}, expected=v{expected}, actual=v{actual}")


@dataclass(frozen=True)
class RrtCallResult:
    call: RrtCall
    timeline: list[RrtTimelineEntry]


# 状态名映射（中文）
_STATUS_LABELS: dict[RrtCallStatus, str] = {
    RrtCallStatus.PENDING: "待接受",
    RrtCallStatus.ACCEPTED: "已接受",
    RrtCallStatus.EN_ROUTE: "前往中",
    RrtCallStatus.ON_SCENE: "已到达",
    RrtCallStatus.INTERVENTION: "处理中",
    RrtCallStatus.COMPLETED: "已完成",
    RrtCallStatus.CANCELLED: "已取消",
    RrtCallStatus.TIMEOUT_ESCALATED: "超时升级",
}

# 目标状态 -> 时间戳字段名
_STATUS_TIMESTAMP_MAP: dict[RrtCallStatus, str] = {
    RrtCallStatus.ACCEPTED: "accepted_at",
    RrtCallStatus.EN_ROUTE: "en_route_at",
    RrtCallStatus.ON_SCENE: "on_scene_at",
    RrtCallStatus.INTERVENTION: "intervention_at",
    RrtCallStatus.COMPLETED: "completed_at",
}


class RrtService:
    """RRT/MET 快速反应团队服务。"""

    def __init__(
        self,
        rrt_call_repo: Any,
        rrt_timeline_repo: Any,
        clock: Any = None,
    ) -> None:
        self._call_repo = rrt_call_repo
        self._timeline_repo = rrt_timeline_repo
        self._clock = clock

    def _now(self) -> datetime:
        if self._clock and hasattr(self._clock, "now"):
            return self._clock.now()
        return datetime.now(UTC)

    async def create_call(
        self,
        *,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
        event_id: str = "",
        patient_name: str = "",
        patient_age: int = 0,
        patient_gender: str = "",
        bed_code: str = "",
        dept_code: str = "",
        dept_name: str = "",
        trigger_type: str = "manual_call",
        trigger_reason: str = "",
        severity: str = "high",
        event_type: str = "",
    ) -> RrtCall:
        """创建 RRT 呼叫。"""
        now = self._now()
        call = RrtCall(
            call_id=uuid_hex(),
            organization_id=organization_id,
            facility_id=facility_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            event_id=event_id,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            bed_code=bed_code,
            dept_code=dept_code,
            dept_name=dept_name,
            trigger_type=RrtTriggerType(trigger_type),
            trigger_reason=trigger_reason,
            severity=severity,
            event_type=event_type,
            status=RrtCallStatus.PENDING,
            called_at=now,
            created_at=now,
            updated_at=now,
        )
        await self._call_repo.save(call)

        # 记录时间轴
        await self._timeline_repo.append(
            RrtTimelineEntry(
                entry_id=uuid_hex(),
                call_id=call.call_id,
                status=RrtCallStatus.PENDING,
                timestamp=now,
                note=f"RRT 呼叫已创建: {trigger_reason}",
            )
        )
        return call

    async def transition(
        self,
        call_id: str,
        *,
        organization_id: str,
        target_status: str,
        actor_id: str,
        actor_name: str = "",
        note: str = "",
        expected_version: int,
        team_leader_id: str = "",
        team_members: list[dict[str, str]] | None = None,
    ) -> RrtCall:
        """执行 RRT 状态转换。"""
        target = RrtCallStatus(target_status)

        call = await self._call_repo.find_by_id(call_id, organization_id)
        if call is None:
            raise ValueError(f"RRT 呼叫不存在: {call_id}")

        # 乐观锁
        if call.version != expected_version:
            raise RrtOptimisticLockError(call_id, expected_version, call.version)

        # 状态转换校验
        allowed = RRT_VALID_TRANSITIONS.get(call.status, set())
        if target not in allowed:
            raise RrtInvalidTransitionError(call.status, target)

        now = self._now()

        # 更新状态
        data = call.model_dump(mode="python")
        data["status"] = target
        data["version"] = call.version + 1
        data["updated_at"] = now

        # 设置时间戳
        ts_field = _STATUS_TIMESTAMP_MAP.get(target)
        if ts_field:
            data[ts_field] = now

        # 计算已用时间
        if call.called_at:
            data["elapsed_seconds"] = int((now - call.called_at).total_seconds())

        # 更新团队信息
        if team_leader_id:
            data["team_leader_id"] = team_leader_id
        if team_members:
            data["team_members"] = [RrtTeamMember(**m) for m in team_members]

        new_call = RrtCall.model_validate(data)
        await self._call_repo.save(new_call)

        # 记录时间轴
        await self._timeline_repo.append(
            RrtTimelineEntry(
                entry_id=uuid_hex(),
                call_id=call_id,
                status=target,
                actor_id=actor_id,
                actor_name=actor_name,
                timestamp=now,
                note=note or f"状态变更: {_STATUS_LABELS.get(call.status, '')} -> {_STATUS_LABELS.get(target, '')}",
            )
        )

        return new_call

    async def get_call(self, call_id: str, organization_id: str) -> RrtCall | None:
        return await self._call_repo.find_by_id(call_id, organization_id)

    async def list_active(
        self,
        organization_id: str,
        *,
        dept_code: str | None = None,
        severity: str | None = None,
    ) -> list[RrtCall]:
        return await self._call_repo.list_active(organization_id, dept_code=dept_code, severity=severity)

    async def get_timeline(self, call_id: str) -> list[RrtTimelineEntry]:
        return await self._timeline_repo.list_by_call(call_id)

    async def get_stats(self, organization_id: str) -> dict[str, Any]:
        """获取 RRT 统计数据。"""
        active_count = await self._call_repo.count_active(organization_id)
        avg_time = await self._call_repo.avg_response_time(organization_id)
        rate = await self._call_repo.success_rate(organization_id)
        return {
            "active_count": active_count,
            "avg_response_time_seconds": round(avg_time, 1),
            "success_rate": round(rate * 100, 1),
        }
