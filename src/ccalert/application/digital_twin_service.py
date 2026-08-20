"""数字孪生仿真应用服务。

职责：
- 仿真创建、配置、运行、完成、取消
- 结果管理
- 场景管理
- 权限和租户范围验证
- 安全强制：所有操作必须是仿真
"""

from __future__ import annotations

from typing import Any

from ..domain.commands import uuid_hex
from ..domain.digital_twin import (
    DigitalTwinSimulation,
    SimulationConfig,
    SimulationResult,
    SimulationScenario,
    SimulationStatus,
    SimulationType,
)


class DigitalTwinService:
    """数字孪生仿真服务。"""

    def __init__(
        self,
        simulation_repo: Any,
        result_repo: Any,
        scenario_repo: Any,
    ) -> None:
        self._sim_repo = simulation_repo
        self._result_repo = result_repo
        self._scenario_repo = scenario_repo

    async def create_simulation(
        self,
        organization_id: str,
        patient_id: str,
        scenario_id: str,
        config_type: str = "physiological",
        parameters: dict[str, Any] | None = None,
        duration_seconds: int = 60,
    ) -> DigitalTwinSimulation:
        """创建仿真。"""
        scenario = await self._scenario_repo.find_by_id(organization_id, scenario_id)
        if scenario is None:
            raise ValueError(f"场景 {scenario_id} 不存在")

        config = SimulationConfig(
            config_id=f"cfg-{uuid_hex()[:12]}",
            simulation_type=SimulationType(config_type),
            parameters=parameters or {},
            duration_seconds=duration_seconds,
        )

        sim = DigitalTwinSimulation(
            simulation_id=f"sim-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            scenario=scenario,
            config=config,
            status=SimulationStatus.CREATED,
            simulation_only=True,
        )
        await self._sim_repo.save(sim)
        return sim

    async def create_simulation_standalone(
        self,
        organization_id: str,
        patient_id: str,
        simulation_type: str = "physiological",
        parameters: dict[str, Any] | None = None,
        duration_seconds: int = 60,
    ) -> DigitalTwinSimulation:
        """创建独立仿真（无需预定义场景）。"""
        scenario = SimulationScenario(
            scenario_id=f"scn-{uuid_hex()[:12]}",
            name="Ad-hoc Scenario",
            description="动态创建的仿真场景",
            simulation_type=SimulationType(simulation_type),
            config=SimulationConfig(
                config_id=f"cfg-{uuid_hex()[:12]}",
                simulation_type=SimulationType(simulation_type),
                parameters=parameters or {},
                duration_seconds=duration_seconds,
            ),
            organization_id=organization_id,
        )
        await self._scenario_repo.save(scenario)

        config = SimulationConfig(
            config_id=f"cfg-{uuid_hex()[:12]}",
            simulation_type=SimulationType(simulation_type),
            parameters=parameters or {},
            duration_seconds=duration_seconds,
        )

        sim = DigitalTwinSimulation(
            simulation_id=f"sim-{uuid_hex()[:12]}",
            organization_id=organization_id,
            patient_id=patient_id,
            scenario=scenario,
            config=config,
            status=SimulationStatus.CREATED,
            simulation_only=True,
        )
        await self._sim_repo.save(sim)
        return sim

    async def get_simulation(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> DigitalTwinSimulation | None:
        """获取仿真详情。"""
        return await self._sim_repo.find_by_id(organization_id, simulation_id)

    async def list_simulations(
        self,
        organization_id: str,
        status: str | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DigitalTwinSimulation], int]:
        """列出仿真。"""
        sim_status = SimulationStatus(status) if status else None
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
    ) -> DigitalTwinSimulation:
        """开始仿真。"""
        sim = await self._get_existing(organization_id, simulation_id)
        updated = sim.start()
        await self._sim_repo.save(updated)
        return updated

    async def complete_simulation(
        self,
        organization_id: str,
        simulation_id: str,
        output_data: dict[str, Any] | None = None,
        metrics: dict[str, Any] | None = None,
    ) -> DigitalTwinSimulation:
        """完成仿真并记录结果。"""
        sim = await self._get_existing(organization_id, simulation_id)

        result = SimulationResult(
            result_id=f"res-{uuid_hex()[:12]}",
            simulation_id=simulation_id,
            status=SimulationStatus.COMPLETED,
            output_data=output_data or {},
            metrics=metrics or {},
        )
        await self._result_repo.save(result)

        updated = sim.complete(result)
        await self._sim_repo.save(updated)
        return updated

    async def cancel_simulation(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> DigitalTwinSimulation:
        """取消仿真。"""
        sim = await self._get_existing(organization_id, simulation_id)
        updated = sim.cancel()
        await self._sim_repo.save(updated)
        return updated

    async def fail_simulation(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> DigitalTwinSimulation:
        """标记仿真失败。"""
        sim = await self._get_existing(organization_id, simulation_id)
        updated = sim.fail()
        await self._sim_repo.save(updated)
        return updated

    async def get_simulation_results(
        self,
        simulation_id: str,
        limit: int = 50,
    ) -> list[SimulationResult]:
        """获取仿真结果。"""
        items = await self._result_repo.list_by_simulation(simulation_id, limit=limit)
        return list(items)

    async def create_scenario(
        self,
        organization_id: str,
        name: str,
        description: str,
        simulation_type: str,
        parameters: dict[str, Any] | None = None,
    ) -> SimulationScenario:
        """创建仿真场景。"""
        config = SimulationConfig(
            config_id=f"cfg-{uuid_hex()[:12]}",
            simulation_type=SimulationType(simulation_type),
            parameters=parameters or {},
        )
        scenario = SimulationScenario(
            scenario_id=f"scn-{uuid_hex()[:12]}",
            name=name,
            description=description,
            simulation_type=SimulationType(simulation_type),
            config=config,
            organization_id=organization_id,
        )
        await self._scenario_repo.save(scenario)
        return scenario

    async def list_scenarios(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[SimulationScenario], int]:
        """列出仿真场景。"""
        items, total = await self._scenario_repo.list_by_organization(
            organization_id,
            limit=limit,
            offset=offset,
        )
        return list(items), total

    async def _get_existing(
        self,
        organization_id: str,
        simulation_id: str,
    ) -> DigitalTwinSimulation:
        sim = await self._sim_repo.find_by_id(organization_id, simulation_id)
        if sim is None:
            raise ValueError(f"仿真 {simulation_id} 不存在")
        return sim
