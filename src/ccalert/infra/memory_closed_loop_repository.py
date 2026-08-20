"""Memory 闭环控制 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.closed_loop import (
    ClosedLoopSimulation,
    EmergencyStop,
    SimulationControlStatus,
    SimulationPolicy,
)


class MemoryClosedLoopSimulationRepository:
    """内存闭环控制仿真 Repository。"""

    def __init__(self) -> None:
        self._simulations: dict[str, ClosedLoopSimulation] = {}

    async def save(self, simulation: ClosedLoopSimulation) -> None:
        key = f"{simulation.organization_id}:{simulation.simulation_id}"
        self._simulations[key] = simulation

    async def find_by_id(self, organization_id: str, simulation_id: str) -> ClosedLoopSimulation | None:
        return self._simulations.get(f"{organization_id}:{simulation_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: SimulationControlStatus | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[ClosedLoopSimulation], int]:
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


class MemorySimulationPolicyRepository:
    """内存仿真策略 Repository。"""

    def __init__(self) -> None:
        self._policies: dict[str, SimulationPolicy] = {}

    async def save(self, policy: SimulationPolicy) -> None:
        key = f"{policy.policy_id}"
        self._policies[key] = policy

    async def find_by_id(self, organization_id: str, policy_id: str) -> SimulationPolicy | None:
        return self._policies.get(policy_id)

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[SimulationPolicy], int]:
        items = list(self._policies.values())
        items.sort(key=lambda p: p.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total


class MemoryEmergencyStopRepository:
    """内存紧急停止 Repository。"""

    def __init__(self) -> None:
        self._stops: dict[str, EmergencyStop] = {}

    async def save(self, stop: EmergencyStop) -> None:
        self._stops[stop.stop_id] = stop

    async def find_by_id(self, stop_id: str) -> EmergencyStop | None:
        return self._stops.get(stop_id)

    async def list_by_simulation(
        self,
        simulation_id: str,
        limit: int = 50,
    ) -> Sequence[EmergencyStop]:
        items = [s for s in self._stops.values() if s.simulation_id == simulation_id]
        items.sort(key=lambda s: s.triggered_at, reverse=True)
        return items[:limit]
