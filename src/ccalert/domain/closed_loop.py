"""闭环控制仿真领域模型。

CRITICAL SAFETY RULES:
- 所有操作必须 simulation_only=True，在 domain 层强制执行
- 不得连接真实输注泵或呼吸机
- 不得向治疗设备发送执行命令
- 不得把模拟建议显示为已执行医嘱
- 与生产临床流程隔离
- 默认关闭
- 使用独立权限和独立审计
- 所有界面标记 "SIMULATION/RESEARCH"
- 所有输出标记 "SIMULATION RESULTS"
- EmergencyStop 允许但不得控制真实设备
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

SIMULATION_MARKER: str = "SIMULATION RESULTS"


class SimulationControlStatus(StrEnum):
    """仿真控制状态。"""

    IDLE = "idle"
    CONFIGURING = "configuring"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    EMERGENCY_STOP = "emergency_stop"


class SimulatedDeviceType(StrEnum):
    """模拟设备类型。"""

    INFUSION_PUMP = "infusion_pump"
    VENTILATOR = "ventilator"
    MONITOR = "monitor"
    OTHER = "other"


class EmergencyStopReason(StrEnum):
    """紧急停止原因。"""

    USER_INITIATED = "user_initiated"
    SAFETY_LIMIT = "safety_limit"
    ANOMALY_DETECTED = "anomaly_detected"
    SYSTEM_ERROR = "system_error"


class SimulationPolicy(BaseModel):
    """仿真策略。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_id: str
    name: str
    description: str = ""
    enabled: bool = False
    safety_limits: dict[str, Any] = Field(default_factory=dict)
    max_duration_seconds: int = 3600
    allowed_device_types: tuple[SimulatedDeviceType, ...] = ()
    auto_stop_on_anomaly: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name 不能为空")
        return v


class SimulatedInfusion(BaseModel):
    """模拟输注。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    infusion_id: str
    simulation_id: str
    drug_name: str = ""
    concentration: float = 0.0
    rate: float = 0.0
    unit: str = "mL/h"
    duration_minutes: int = 0
    is_simulation: bool = True
    disclaimer: str = f"{SIMULATION_MARKER} — 本输注为模拟结果，不控制真实设备"
    started_at: datetime | None = None
    stopped_at: datetime | None = None

    @field_validator("is_simulation")
    @classmethod
    def _must_be_simulation(cls, v: bool) -> bool:
        if not v:
            raise ValueError("模拟输注必须标记 is_simulation=True，不得控制真实设备")
        return v


class SimulatedVentilator(BaseModel):
    """模拟呼吸机参数。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ventilator_id: str
    simulation_id: str
    mode: str = ""
    tidal_volume: float = 0.0
    respiratory_rate: float = 0.0
    peep: float = 0.0
    fio2: float = 0.0
    pip: float = 0.0
    is_simulation: bool = True
    disclaimer: str = f"{SIMULATION_MARKER} — 本呼吸机参数为模拟结果，不控制真实设备"
    started_at: datetime | None = None
    stopped_at: datetime | None = None

    @field_validator("is_simulation")
    @classmethod
    def _must_be_simulation(cls, v: bool) -> bool:
        if not v:
            raise ValueError("模拟呼吸机必须标记 is_simulation=True，不得控制真实设备")
        return v


class EmergencyStop(BaseModel):
    """紧急停止记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    stop_id: str
    simulation_id: str
    reason: EmergencyStopReason
    description: str = ""
    triggered_by: str = ""
    triggered_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    actions_taken: tuple[str, ...] = ()

    @field_validator("triggered_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v


class ClosedLoopSimulation(BaseModel):
    """闭环控制仿真聚合根。

    强制规则：
    - simulation_only 必须为 True
    - 不得连接真实设备
    - 所有输出标记 SIMULATION RESULTS
    - 默认关闭
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    simulation_id: str
    organization_id: str
    patient_id: str
    policy_id: str
    status: SimulationControlStatus = SimulationControlStatus.IDLE
    simulation_only: bool = True
    infusions: tuple[SimulatedInfusion, ...] = ()
    ventilator_params: tuple[SimulatedVentilator, ...] = ()
    emergency_stops: tuple[EmergencyStop, ...] = ()
    output_data: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = f"{SIMULATION_MARKER} — 本仿真为研究用途，不连接真实输注泵或呼吸机，不发送执行命令"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("simulation_only")
    @classmethod
    def _must_be_simulation_only(cls, v: bool) -> bool:
        if not v:
            raise ValueError(
                "闭环控制仿真只允许 simulation_only=True，不得连接真实输注泵、呼吸机或向治疗设备发送执行命令"
            )
        return v

    @field_validator("organization_id", "patient_id", "policy_id")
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

    def start(self) -> ClosedLoopSimulation:
        """开始仿真。"""
        if self.status not in (SimulationControlStatus.IDLE, SimulationControlStatus.CONFIGURING):
            raise ValueError(f"当前状态 {self.status} 不允许开始仿真")
        return self.model_copy(
            update={
                "status": SimulationControlStatus.RUNNING,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def pause(self) -> ClosedLoopSimulation:
        """暂停仿真。"""
        if self.status != SimulationControlStatus.RUNNING:
            raise ValueError(f"当前状态 {self.status} 不允许暂停")
        return self.model_copy(
            update={
                "status": SimulationControlStatus.PAUSED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def resume(self) -> ClosedLoopSimulation:
        """恢复仿真。"""
        if self.status != SimulationControlStatus.PAUSED:
            raise ValueError(f"当前状态 {self.status} 不允许恢复")
        return self.model_copy(
            update={
                "status": SimulationControlStatus.RUNNING,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def emergency_stop(self, stop: EmergencyStop) -> ClosedLoopSimulation:
        """紧急停止。"""
        if self.status not in (
            SimulationControlStatus.RUNNING,
            SimulationControlStatus.PAUSED,
        ):
            raise ValueError(f"当前状态 {self.status} 不允许紧急停止")
        return self.model_copy(
            update={
                "status": SimulationControlStatus.EMERGENCY_STOP,
                "emergency_stops": (*self.emergency_stops, stop),
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def complete(self) -> ClosedLoopSimulation:
        """完成仿真。"""
        if self.status != SimulationControlStatus.RUNNING:
            raise ValueError(f"当前状态 {self.status} 不允许完成")
        return self.model_copy(
            update={
                "status": SimulationControlStatus.COMPLETED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )

    def fail(self) -> ClosedLoopSimulation:
        """标记仿真失败。"""
        if self.status not in (
            SimulationControlStatus.RUNNING,
            SimulationControlStatus.CONFIGURING,
        ):
            raise ValueError(f"当前状态 {self.status} 不允许标记失败")
        return self.model_copy(
            update={
                "status": SimulationControlStatus.FAILED,
                "updated_at": datetime.now(UTC),
                "version": self.version + 1,
            }
        )
