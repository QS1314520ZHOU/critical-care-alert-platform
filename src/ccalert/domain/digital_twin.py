"""数字孪生仿真领域模型。

覆盖：
- DigitalTwinSimulation: 数字孪生仿真聚合根
- SimulationConfig: 仿真配置
- SimulationResult: 仿真结果
- SimulationScenario: 仿真场景
- SimulationStatus: 仿真状态枚举

CRITICAL SAFETY RULES:
- 所有操作必须 simulation_only=True，在 domain 层强制执行
- 不得连接真实设备
- 所有输出必须标记为 "SIMULATION"
- 默认状态为 "simulation_only"
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

SIMULATION_ONLY_MARKER: str = "SIMULATION"


class SimulationStatus(StrEnum):
    """仿真状态。"""

    CREATED = "created"
    CONFIGURING = "configuring"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SimulationType(StrEnum):
    """仿真类型。"""

    PHYSIOLOGICAL = "physiological"
    PHARMACOKINETIC = "pharmacokinetic"
    HEMODYNAMIC = "hemodynamic"
    RESPIRATORY = "respiratory"
    MULTI_ORGAN = "multi_organ"


class SimulationConfig(BaseModel):
    """仿真配置。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    config_id: str
    simulation_type: SimulationType
    parameters: dict[str, Any] = Field(default_factory=dict)
    initial_conditions: dict[str, Any] = Field(default_factory=dict)
    duration_seconds: int = 0
    time_step_seconds: float = 1.0
    random_seed: int | None = None
    safety_limits: dict[str, Any] = Field(default_factory=dict)

    @field_validator("duration_seconds")
    @classmethod
    def _positive_duration(cls, v: int) -> int:
        if v < 0:
            raise ValueError("duration_seconds 不能为负数")
        return v


class SimulationScenario(BaseModel):
    """仿真场景。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario_id: str
    name: str
    description: str
    simulation_type: SimulationType
    config: SimulationConfig
    tags: tuple[str, ...] = ()
    organization_id: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name 不能为空")
        return v


class SimulationResult(BaseModel):
    """仿真结果。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    result_id: str
    simulation_id: str
    status: SimulationStatus
    output_data: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0
    safety_warnings: tuple[str, ...] = ()
    disclaimer: str = f"{SIMULATION_ONLY_MARKER} — 本结果仅供研究参考，不可用于临床决策"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None


class DigitalTwinSimulation(BaseModel):
    """数字孪生仿真聚合根。

    强制规则：
    - simulation_only 必须为 True
    - 不得连接真实设备
    - 所有输出必须标记为 SIMULATION
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    simulation_id: str
    organization_id: str
    patient_id: str
    scenario: SimulationScenario
    config: SimulationConfig
    status: SimulationStatus = SimulationStatus.CREATED
    simulation_only: bool = True
    results: tuple[SimulationResult, ...] = ()
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("simulation_only")
    @classmethod
    def _must_be_simulation_only(cls, v: bool) -> bool:
        if not v:
            raise ValueError("数字孪生仿真只允许 simulation_only=True，不得连接真实设备或控制真实治疗设备")
        return v

    @field_validator("organization_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def start(self) -> DigitalTwinSimulation:
        """开始仿真。"""
        if self.status not in (SimulationStatus.CREATED, SimulationStatus.CONFIGURING):
            raise ValueError(f"当前状态 {self.status} 不允许开始仿真")
        return self.model_copy(
            update={
                "status": SimulationStatus.RUNNING,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def complete(self, result: SimulationResult) -> DigitalTwinSimulation:
        """完成仿真。"""
        if self.status != SimulationStatus.RUNNING:
            raise ValueError(f"当前状态 {self.status} 不允许完成仿真")
        return self.model_copy(
            update={
                "status": SimulationStatus.COMPLETED,
                "results": (*self.results, result),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def fail(self, error_message: str = "") -> DigitalTwinSimulation:
        """标记仿真失败。"""
        if self.status not in (SimulationStatus.RUNNING, SimulationStatus.CONFIGURING):
            raise ValueError(f"当前状态 {self.status} 不允许标记失败")
        return self.model_copy(
            update={
                "status": SimulationStatus.FAILED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def cancel(self) -> DigitalTwinSimulation:
        """取消仿真。"""
        if self.status in (SimulationStatus.COMPLETED, SimulationStatus.FAILED):
            raise ValueError(f"当前状态 {self.status} 不允许取消")
        return self.model_copy(
            update={
                "status": SimulationStatus.CANCELLED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )
