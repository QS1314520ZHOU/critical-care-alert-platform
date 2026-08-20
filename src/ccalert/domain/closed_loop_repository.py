"""闭环控制 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .closed_loop import (
    ClosedLoopSimulation,
    EmergencyStop,
    SimulationControlStatus,
    SimulationPolicy,
)


class ClosedLoopSimulationRepository(Protocol):
    """闭环控制仿真 Repository 接口。"""

    async def save(self, simulation: ClosedLoopSimulation) -> None:
        """保存仿真。"""
        ...

    async def find_by_id(self, organization_id: str, simulation_id: str) -> ClosedLoopSimulation | None:
        """按 ID 查找仿真。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: SimulationControlStatus | None = None,
        patient_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[ClosedLoopSimulation], int]:
        """列出组织下的仿真。返回 (列表, 总数)。"""
        ...

    async def delete(self, organization_id: str, simulation_id: str) -> bool:
        """删除仿真。"""
        ...


class SimulationPolicyRepository(Protocol):
    """仿真策略 Repository 接口。"""

    async def save(self, policy: SimulationPolicy) -> None:
        """保存策略。"""
        ...

    async def find_by_id(self, organization_id: str, policy_id: str) -> SimulationPolicy | None:
        """按 ID 查找策略。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[SimulationPolicy], int]:
        """列出组织下的策略。"""
        ...


class EmergencyStopRepository(Protocol):
    """紧急停止 Repository 接口。"""

    async def save(self, stop: EmergencyStop) -> None:
        """保存紧急停止记录。"""
        ...

    async def find_by_id(self, stop_id: str) -> EmergencyStop | None:
        """按 ID 查找。"""
        ...

    async def list_by_simulation(
        self,
        simulation_id: str,
        limit: int = 50,
    ) -> Sequence[EmergencyStop]:
        """列出仿真的紧急停止记录。"""
        ...
