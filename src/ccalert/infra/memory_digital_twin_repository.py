"""Memory 数字孪生 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.digital_twin import (
    DigitalTwinSimulation,
    SimulationResult,
    SimulationScenario,
    SimulationStatus,
)


class MemoryDigitalTwinRepository:
    """内存数字孪生 Repository。"""

    def __init__(self) -> None:
        self._simulations: dict[str, DigitalTwinSimulation] = {}

    async def save(self, simulation: DigitalTwinSimulation) -> None:
        key = f"{simulation.organization_id}:{simulation.simulation_id}"
        self._simulations[key] = simulation

    async def find_by_id(self, organization_id: str, simulation_id: str) -> DigitalTwinSimulation | None:
        return self._simulations.get(f"{organization_id}:{simulation_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: SimulationStatus | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DigitalTwinSimulation], int]:
        items = [
            s
            for s in self._simulations.values()
            if s.organization_id == organization_id
            and (status is None or s.status == status)
            and (patient_id is None or s.patient_id == patient_id)
        ]
        items.sort(key=lambda s: s.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, simulation_id: str) -> bool:
        key = f"{organization_id}:{simulation_id}"
        if key in self._simulations:
            del self._simulations[key]
            return True
        return False


class MemorySimulationResultRepository:
    """内存仿真结果 Repository。"""

    def __init__(self) -> None:
        self._results: dict[str, SimulationResult] = {}

    async def save(self, result: SimulationResult) -> None:
        self._results[result.result_id] = result

    async def find_by_id(self, result_id: str) -> SimulationResult | None:
        return self._results.get(result_id)

    async def list_by_simulation(
        self,
        simulation_id: str,
        limit: int = 50,
    ) -> Sequence[SimulationResult]:
        items = [r for r in self._results.values() if r.simulation_id == simulation_id]
        items.sort(key=lambda r: r.created_at, reverse=True)
        return items[:limit]


class MemorySimulationScenarioRepository:
    """内存仿真场景 Repository。"""

    def __init__(self) -> None:
        self._scenarios: dict[str, SimulationScenario] = {}

    async def save(self, scenario: SimulationScenario) -> None:
        key = f"{scenario.organization_id}:{scenario.scenario_id}"
        self._scenarios[key] = scenario

    async def find_by_id(self, organization_id: str, scenario_id: str) -> SimulationScenario | None:
        return self._scenarios.get(f"{organization_id}:{scenario_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[SimulationScenario], int]:
        items = [s for s in self._scenarios.values() if s.organization_id == organization_id]
        items.sort(key=lambda s: s.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total
