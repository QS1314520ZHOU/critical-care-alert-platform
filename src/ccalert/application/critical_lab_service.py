"""检验危急值 Application Service。

负责危急值的创建、状态流转、复查和统计查询。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from ..application.lifecycle_service import Clock
from ..domain.critical_lab import (
    CRITICAL_LAB_VALID_TRANSITIONS,
    CriticalLabFlag,
    CriticalLabSeverity,
    CriticalLabStatus,
    CriticalLabTimelineEntry,
    CriticalLabValue,
)
from ..domain.critical_lab_repository import CriticalLabTimelineRepository, CriticalLabValueRepository


class CriticalLabNotFoundError(Exception):
    """危急值记录不存在。"""

    def __init__(self, value_id: str) -> None:
        self.value_id = value_id
        super().__init__(f"Critical lab value not found: {value_id}")


class CriticalLabVersionConflictError(Exception):
    """乐观锁版本冲突。"""

    def __init__(self, value_id: str, expected: int, actual: int) -> None:
        self.value_id = value_id
        self.expected = expected
        self.actual = actual
        super().__init__(f"Version conflict for {value_id}: expected {expected}, got {actual}")


class CriticalLabInvalidTransitionError(Exception):
    """非法状态转换。"""

    def __init__(self, value_id: str, from_status: str, to_status: str) -> None:
        self.value_id = value_id
        self.from_status = from_status
        self.to_status = to_status
        super().__init__(f"Invalid transition for {value_id}: {from_status} → {to_status}")


@dataclass
class CriticalLabService:
    """检验危急值应用服务。"""

    value_repo: CriticalLabValueRepository
    timeline_repo: CriticalLabTimelineRepository
    clock: Clock

    # ------------------------------------------------------------------
    # 创建
    # ------------------------------------------------------------------

    async def create_value(
        self,
        *,
        organization_id: str,
        patient_id: str,
        encounter_id: str,
        test_item: str,
        result_value: str,
        flag: CriticalLabFlag,
        severity: CriticalLabSeverity,
        test_code: str = "",
        unit: str = "",
        reference_range: str = "",
        specimen_type: str = "",
        report_source: str = "lis",
        rule_id: str = "",
        rule_name: str = "",
        patient_name: str = "",
        patient_age: int = 0,
        patient_gender: str = "",
        bed_code: str = "",
        dept_code: str = "",
        dept_name: str = "",
        notifier_id: str = "",
        notifier_name: str = "",
    ) -> CriticalLabValue:
        """创建一条危急值记录。"""
        now = self.clock.now()
        value_id = uuid.uuid4().hex
        value = CriticalLabValue(
            value_id=value_id,
            organization_id=organization_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            test_item=test_item,
            test_code=test_code,
            result_value=result_value,
            unit=unit,
            reference_range=reference_range,
            flag=flag,
            severity=severity,
            specimen_type=specimen_type,
            report_source=report_source,
            rule_id=rule_id,
            rule_name=rule_name,
            patient_name=patient_name,
            patient_age=patient_age,
            patient_gender=patient_gender,
            bed_code=bed_code,
            dept_code=dept_code,
            dept_name=dept_name,
            notifier_id=notifier_id,
            notifier_name=notifier_name,
            status=CriticalLabStatus.PENDING,
            version=1,
            created_at=now,
            updated_at=now,
        )
        await self.value_repo.save(value)
        await self._append_timeline(
            value_id=value_id,
            action="created",
            actor_id="system",
            note=f"接收危急值: {test_item} {result_value} {unit}",
            to_status=CriticalLabStatus.PENDING,
        )
        return value

    # ------------------------------------------------------------------
    # 状态流转
    # ------------------------------------------------------------------

    async def acknowledge(
        self,
        value_id: str,
        organization_id: str,
        actor_id: str,
        actor_name: str = "",
        *,
        expected_version: int,
    ) -> CriticalLabValue:
        """签收危急值。"""
        return await self._transition(
            value_id=value_id,
            organization_id=organization_id,
            target_status=CriticalLabStatus.ACKNOWLEDGED,
            actor_id=actor_id,
            actor_name=actor_name,
            expected_version=expected_version,
            action="acknowledged",
            note="签收确认",
            extra_update={
                "acknowledged_by": actor_id,
                "acknowledged_at": self.clock.now(),
            },
        )

    async def start_handling(
        self,
        value_id: str,
        organization_id: str,
        actor_id: str,
        actor_name: str = "",
        *,
        expected_version: int,
    ) -> CriticalLabValue:
        """开始处置。"""
        return await self._transition(
            value_id=value_id,
            organization_id=organization_id,
            target_status=CriticalLabStatus.HANDLING,
            actor_id=actor_id,
            actor_name=actor_name,
            expected_version=expected_version,
            action="handling",
            note="开始临床处置",
        )

    async def submit_recheck(
        self,
        value_id: str,
        organization_id: str,
        actor_id: str,
        *,
        expected_version: int,
        recheck_value: str = "",
        recheck_note: str = "",
    ) -> CriticalLabValue:
        """提交复查。"""
        return await self._transition(
            value_id=value_id,
            organization_id=organization_id,
            target_status=CriticalLabStatus.RECHECK_PENDING,
            actor_id=actor_id,
            expected_version=expected_version,
            action="recheck_submitted",
            note=f"提交复查: {recheck_value}" if recheck_value else "提交复查",
            extra_update={
                "recheck_value": recheck_value,
                "recheck_by": actor_id,
                "recheck_time": self.clock.now(),
                "recheck_note": recheck_note,
            },
        )

    async def close(
        self,
        value_id: str,
        organization_id: str,
        actor_id: str,
        *,
        expected_version: int,
        handling_note: str = "",
    ) -> CriticalLabValue:
        """闭环（复查正常）。"""
        return await self._transition(
            value_id=value_id,
            organization_id=organization_id,
            target_status=CriticalLabStatus.CLOSED,
            actor_id=actor_id,
            expected_version=expected_version,
            action="closed",
            note="复查正常，危急值闭环",
            extra_update={
                "handled_by": actor_id,
                "handled_at": self.clock.now(),
                "handling_note": handling_note,
            },
        )

    async def escalate(
        self,
        value_id: str,
        organization_id: str,
        actor_id: str,
        *,
        expected_version: int,
        escalation_note: str = "",
    ) -> CriticalLabValue:
        """升级（复查异常）。"""
        return await self._transition(
            value_id=value_id,
            organization_id=organization_id,
            target_status=CriticalLabStatus.ESCALATED,
            actor_id=actor_id,
            expected_version=expected_version,
            action="escalated",
            note=escalation_note or "复查异常，升级处理",
        )

    async def cancel(
        self,
        value_id: str,
        organization_id: str,
        actor_id: str,
        *,
        expected_version: int,
        cancel_reason: str = "",
    ) -> CriticalLabValue:
        """取消（数据错误）。"""
        return await self._transition(
            value_id=value_id,
            organization_id=organization_id,
            target_status=CriticalLabStatus.CANCELLED,
            actor_id=actor_id,
            expected_version=expected_version,
            action="cancelled",
            note=cancel_reason or "数据错误取消",
        )

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------

    async def get_value(self, value_id: str, organization_id: str) -> CriticalLabValue:
        """获取危急值详情。"""
        value = await self.value_repo.find_by_id(value_id, organization_id)
        if value is None:
            raise CriticalLabNotFoundError(value_id)
        return value

    async def list_values(
        self,
        organization_id: str,
        *,
        status: CriticalLabStatus | None = None,
        dept_code: str | None = None,
        severity: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[CriticalLabValue]:
        """查询危急值列表。"""
        return await self.value_repo.list_values(
            organization_id,
            status=status,
            dept_code=dept_code,
            severity=severity,
            limit=limit,
            offset=offset,
        )

    async def get_stats(self, organization_id: str) -> dict[str, object]:
        """获取危急值统计。"""
        by_status = await self.value_repo.count_by_status(organization_id)
        total = sum(by_status.values())
        pending = by_status.get("pending", 0)
        handling = by_status.get("handling", 0) + by_status.get("acknowledged", 0)
        closed = by_status.get("closed", 0)
        escalated = by_status.get("escalated", 0)
        avg_ack_secs = await self.value_repo.avg_acknowledge_time(organization_id)
        avg_close_secs = await self.value_repo.avg_close_time(organization_id)
        return {
            "total": total,
            "pending": pending,
            "handling": handling,
            "closed": closed,
            "escalated": escalated,
            "avg_acknowledge_minutes": round(avg_ack_secs / 60, 1),
            "avg_close_minutes": round(avg_close_secs / 60, 1),
        }

    async def get_timeline(self, value_id: str) -> list[CriticalLabTimelineEntry]:
        """获取时间轴。"""
        return await self.timeline_repo.list_by_value(value_id)

    # ------------------------------------------------------------------
    # allowed_actions
    # ------------------------------------------------------------------

    @staticmethod
    def compute_allowed_actions(status: CriticalLabStatus) -> list[str]:
        """根据当前状态返回允许的操作。"""
        transitions = CRITICAL_LAB_VALID_TRANSITIONS.get(status, set())
        action_map = {
            CriticalLabStatus.ACKNOWLEDGED: "acknowledge",
            CriticalLabStatus.HANDLING: "handle",
            CriticalLabStatus.RECHECK_PENDING: "recheck",
            CriticalLabStatus.CLOSED: "close",
            CriticalLabStatus.ESCALATED: "escalate",
            CriticalLabStatus.CANCELLED: "cancel",
        }
        return [action_map[t] for t in transitions if t in action_map]

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    async def _transition(
        self,
        *,
        value_id: str,
        organization_id: str,
        target_status: CriticalLabStatus,
        actor_id: str,
        actor_name: str = "",
        expected_version: int,
        action: str,
        note: str = "",
        extra_update: dict[str, object] | None = None,
    ) -> CriticalLabValue:
        """通用状态转换。"""
        value = await self.value_repo.find_by_id(value_id, organization_id)
        if value is None:
            raise CriticalLabNotFoundError(value_id)

        # 版本检查
        if value.version != expected_version:
            raise CriticalLabVersionConflictError(value_id, expected_version, value.version)

        # 转换合法性检查
        allowed = CRITICAL_LAB_VALID_TRANSITIONS.get(value.status, set())
        if target_status not in allowed:
            raise CriticalLabInvalidTransitionError(value_id, value.status, target_status)

        # 构建更新
        now = self.clock.now()
        update: dict[str, object] = {
            "status": target_status,
            "version": value.version + 1,
            "updated_at": now,
        }
        if extra_update:
            update.update(extra_update)

        # Pydantic frozen model → model_copy
        new_value = value.model_copy(update=update)
        await self.value_repo.save(new_value)

        # 记录时间轴
        await self._append_timeline(
            value_id=value_id,
            action=action,
            actor_id=actor_id,
            actor_name=actor_name,
            note=note,
            from_status=value.status,
            to_status=target_status,
        )
        return new_value

    async def _append_timeline(
        self,
        *,
        value_id: str,
        action: str,
        actor_id: str,
        actor_name: str = "",
        note: str = "",
        from_status: CriticalLabStatus | None = None,
        to_status: CriticalLabStatus | None = None,
    ) -> None:
        """追加时间轴记录。"""
        entry = CriticalLabTimelineEntry(
            entry_id=uuid.uuid4().hex,
            value_id=value_id,
            action=action,
            actor_id=actor_id,
            actor_name=actor_name,
            timestamp=self.clock.now(),
            note=note,
            from_status=from_status,
            to_status=to_status,
        )
        await self.timeline_repo.append(entry)
