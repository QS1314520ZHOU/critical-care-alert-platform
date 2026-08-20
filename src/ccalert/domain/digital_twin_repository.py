"""数字孪生 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .digital_twin import DigitalTwinSimulation, SimulationResult, SimulationScenario, SimulationStatus


class DigitalTwinRepository(Protocol):
    """数字孪生仿真 Repository 接口。"""

    async def save(self, simulation: DigitalTwinSimulation) -> None:
        """保存仿真。"""
        ...

    async def find_by_id(self, organization_id: str, simulation_id: str) -> DigitalTwinSimulation | None:
        """按 ID 查找仿真。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: SimulationStatus | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DigitalTwinSimulation], int]:
        """列出组织下的仿真。返回 (列表, 总数)。"""
        ...

    async def delete(self, organization_id: str, simulation_id: str) -> bool:
        """删除仿真。返回是否成功。"""
        ...


class SimulationResultRepository(Protocol):
    """仿真结果 Repository 接口。"""

    async def save(self, result: SimulationResult) -> None:
        """保存仿真结果。"""
        ...

    async def find_by_id(self, result_id: str) -> SimulationResult | None:
        """按 ID 查找结果。"""
        ...

    async def list_by_simulation(
        self,
        simulation_id: str,
        limit: int = 50,
    ) -> Sequence[SimulationResult]:
        """列出仿真结果。"""
        ...


class SimulationScenarioRepository(Protocol):
    """仿真场景 Repository 接口。"""

    async def save(self, scenario: SimulationScenario) -> None:
        """保存场景。"""
        ...

    async def find_by_id(self, organization_id: str, scenario_id: str) -> SimulationScenario | None:
        """按 ID 查找场景。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[SimulationScenario], int]:
        """列出组织下的场景。"""
        ...
