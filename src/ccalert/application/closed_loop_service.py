"""闭环控制仿真应用服务。

CRITICAL SAFETY RULES:
- 所有操作必须 simulation_only=True
- 不得连接真实设备
- 不得发送执行命令到治疗设备
- 与生产临床流程隔离
- 默认关闭

职责：
- 闭环控制仿真创建、配置、运行、暂停、恢复、紧急停止
- 模拟输注和呼吸机参数管理
- 紧急停止记录
- 权限和租户范围验证
"""

from __future__ import annotations

from typing import Any

from ..domain.closed_loop import (
    ClosedLoopSimulation,
    EmergencyStop,
    EmergencyStopReason,
    SimulatedInfusion,
    SimulatedVentilator,
    SimulationControlStatus,
    SimulationPolicy,
)
from ..domain.commands import uuid_hex


class ClosedLoopService:
    """闭环控制仿真服务。"""

    def __init__(
        self,
        simulation_repo: Any,
        policy_repo: Any,
        emergency_stop_repo: Any,
    ) -> None:
        self._sim_repo = simulation_repo
        self._policy_repo = policy_repo
        self._stop_repo = emergency_stop_repo

    async def create_simulation(
        self,
        organization_id: str,
        patient_id: str,
        policy_id: str,
    ) -> ClosedLoopSimulation:
        """创建闭环控制仿真。"""
        policy = await self._policy_repo.find_by_id(organization_id, policy_id)
        if policy is None:
            raise ValueError(f"仿真策略 {policy_id} 不存在")
        if not policy.enabled:
            raise ValueError(f"仿真策略 {policy_id} 未启用，默认关闭")

        sim = ClosedLoopSimulation(
            simulation_id=f"cls-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            policy_id=policy_id,
            simulation_only=True,
        )
        await self._sim_repo.save(sim)
        return sim

    async def get_simulation(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> ClosedLoopSimulation | None:
        """获取仿真详情。"""
        return await self._sim_repo.find_by_id(organization_id, simulation_id)

    async def list_simulations(
        self,
        organization_id: str,
        status: str | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ClosedLoopSimulation], int]:
        """列出仿真。"""
        sim_status = SimulationControlStatus(status) if status else None
        items, total = await self._sim_repo.list_by_organization(
            organization_id,
            status=sim_status,
            patient_id=patient_id,
            limit=limit,
            offset=offset,
        )
        return list(items), total

    async def start_simulation(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> ClosedLoopSimulation:
        """开始仿真。"""
        sim = await self._get_existing(organization_id, simulation_id)
        updated = sim.start()
        await self._sim_repo.save(updated)
        return updated

    async def pause_simulation(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> ClosedLoopSimulation:
        """暂停仿真。"""
        sim = await self._get_existing(organization_id, simulation_id)
        updated = sim.pause()
        await self._sim_repo.save(updated)
        return updated

    async def resume_simulation(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> ClosedLoopSimulation:
        """恢复仿真。"""
        sim = await self._get_existing(organization_id, simulation_id)
        updated = sim.resume()
        await self._sim_repo.save(updated)
        return updated

    async def emergency_stop_simulation(
        self,
        organization_id: str,
        simulation_id: str,
        reason: str = "user_initiated",
        description: str = "",
        triggered_by: str = "",
    ) -> ClosedLoopSimulation:
        """紧急停止仿真。"""
        sim = await self._get_existing(organization_id, simulation_id)

        stop = EmergencyStop(
            stop_id=f"estop-{uuid_hex()[:12]}",
            simulation_id=simulation_id,
            reason=EmergencyStopReason(reason),
            description=description,
            triggered_by=triggered_by,
        )
        await self._stop_repo.save(stop)

        updated = sim.emergency_stop(stop)
        await self._sim_repo.save(updated)
        return updated

    async def complete_simulation(
        self,
        organization_id: str,
        simulation_id: str,
        output_data: dict[str, Any] | None = None,
    ) -> ClosedLoopSimulation:
        """完成仿真。"""
        sim = await self._get_existing(organization_id, simulation_id)
        update_fields: dict[str, Any] = {
            "status": SimulationControlStatus.COMPLETED,
        }
        if output_data:
            update_fields["output_data"] = output_data
        updated = sim.complete()
        if output_data:
            updated = updated.model_copy(update={"output_data": output_data})
        await self._sim_repo.save(updated)
        return updated

    async def fail_simulation(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> ClosedLoopSimulation:
        """标记仿真失败。"""
        sim = await self._get_existing(organization_id, simulation_id)
        updated = sim.fail()
        await self._sim_repo.save(updated)
        return updated

    async def add_infusion(
        self,
        organization_id: str,
        simulation_id: str,
        drug_name: str = "",
        concentration: float = 0.0,
        rate: float = 0.0,
        unit: str = "mL/h",
        duration_minutes: int = 0,
    ) -> ClosedLoopSimulation:
        """添加模拟输注。"""
        sim = await self._get_existing(organization_id, simulation_id)
        infusion = SimulatedInfusion(
            infusion_id=f"inf-{uuid_hex()[:12]}",
            simulation_id=simulation_id,
            drug_name=drug_name,
            concentration=concentration,
            rate=rate,
            unit=unit,
            duration_minutes=duration_minutes,
            is_simulation=True,
        )
        updated = sim.model_copy(
            update={
                "infusions": (*sim.infusions, infusion),
                "updated_at": sim.updated_at,
                "version": sim.version + 1,
            }
        )
        await self._sim_repo.save(updated)
        return updated

    async def add_ventilator_params(
        self,
        organization_id: str,
        simulation_id: str,
        mode: str = "",
        tidal_volume: float = 0.0,
        respiratory_rate: float = 0.0,
        peep: float = 0.0,
        fio2: float = 0.0,
        pip: float = 0.0,
    ) -> ClosedLoopSimulation:
        """添加模拟呼吸机参数。"""
        sim = await self._get_existing(organization_id, simulation_id)
        vent = SimulatedVentilator(
            ventilator_id=f"vent-{uuid_hex()[:12]}",
            simulation_id=simulation_id,
            mode=mode,
            tidal_volume=tidal_volume,
            respiratory_rate=respiratory_rate,
            peep=peep,
            fio2=fio2,
            pip=pip,
            is_simulation=True,
        )
        updated = sim.model_copy(
            update={
                "ventilator_params": (*sim.ventilator_params, vent),
                "updated_at": sim.updated_at,
                "version": sim.version + 1,
            }
        )
        await self._sim_repo.save(updated)
        return updated

    async def create_policy(
        self,
        name: str,
        description: str = "",
        enabled: bool = False,
        safety_limits: dict[str, Any] | None = None,
        max_duration_seconds: int = 3600,
        auto_stop_on_anomaly: bool = True,
    ) -> SimulationPolicy:
        """创建仿真策略。"""
        policy = SimulationPolicy(
            policy_id=f"pol-{uuid_hex()[:12]}",
            name=name,
            description=description,
            enabled=enabled,
            safety_limits=safety_limits or {},
            max_duration_seconds=max_duration_seconds,
            auto_stop_on_anomaly=auto_stop_on_anomaly,
        )
        await self._policy_repo.save(policy)
        return policy

    async def list_policies(
        self,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[SimulationPolicy], int]:
        """列出仿真策略。"""
        items, total = await self._policy_repo.list_by_organization(
            "",
            limit=limit,
            offset=offset,
        )
        return list(items), total

    async def get_policy(
        self,
        organization_id: str,
        policy_id: str,
    ) -> SimulationPolicy | None:
        """获取策略详情。"""
        return await self._policy_repo.find_by_id(organization_id, policy_id)

    async def get_emergency_stops(
        self,
        simulation_id: str,
    ) -> list[EmergencyStop]:
        """获取仿真紧急停止记录。"""
        items = await self._stop_repo.list_by_simulation(simulation_id)
        return list(items)

    async def _get_existing(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> ClosedLoopSimulation:
        sim = await self._sim_repo.find_by_id(organization_id, simulation_id)
        if sim is None:
            raise ValueError(f"闭环控制仿真 {simulation_id} 不存在")
        return sim
