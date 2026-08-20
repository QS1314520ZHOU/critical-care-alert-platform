"""M13 闭环控制仿真 API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


class CreateClosedLoopSimulationRequest(BaseModel):
    """创建闭环控制仿真请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    policy_id: str

    @field_validator("patient_id", "policy_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class CreateSimulationPolicyRequest(BaseModel):
    """创建仿真策略请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    description: str = ""
    enabled: bool = False
    safety_limits: dict[str, Any] = Field(default_factory=dict)
    max_duration_seconds: int = 3600
    auto_stop_on_anomaly: bool = True

    @field_validator("name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name 不能为空")
        return v


class EmergencyStopRequest(BaseModel):
    """紧急停止请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reason: str = "user_initiated"
    description: str = ""
    triggered_by: str = ""

    @field_validator("reason")
    @classmethod
    def _valid_reason(cls, v: str) -> str:
        valid = {"user_initiated", "safety_limit", "anomaly_detected", "system_error"}
        if v not in valid:
            raise ValueError(f"reason 必须是 {valid} 之一")
        return v


class AddInfusionRequest(BaseModel):
    """添加模拟输注请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    drug_name: str = ""
    concentration: float = 0.0
    rate: float = 0.0
    unit: str = "mL/h"
    duration_minutes: int = 0


class AddVentilatorParamsRequest(BaseModel):
    """添加模拟呼吸机参数请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: str = ""
    tidal_volume: float = 0.0
    respiratory_rate: float = 0.0
    peep: float = 0.0
    fio2: float = 0.0
    pip: float = 0.0


class CompleteClosedLoopRequest(BaseModel):
    """完成仿真请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    output_data: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------


class SimulatedInfusionDTO(BaseModel):
    """模拟输注 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    infusion_id: str
    simulation_id: str
    drug_name: str
    concentration: float
    rate: float
    unit: str
    duration_minutes: int
    is_simulation: bool
    disclaimer: str
    started_at: str | None = None
    stopped_at: str | None = None


class SimulatedVentilatorDTO(BaseModel):
    """模拟呼吸机 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ventilator_id: str
    simulation_id: str
    mode: str
    tidal_volume: float
    respiratory_rate: float
    peep: float
    fio2: float
    pip: float
    is_simulation: bool
    disclaimer: str
    started_at: str | None = None
    stopped_at: str | None = None


class EmergencyStopDTO(BaseModel):
    """紧急停止 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    stop_id: str
    simulation_id: str
    reason: str
    description: str
    triggered_by: str
    triggered_at: str
    actions_taken: tuple[str, ...] = ()


class ClosedLoopSimulationDTO(BaseModel):
    """闭环控制仿真 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    simulation_id: str
    organization_id: str
    patient_id: str
    policy_id: str
    status: str
    simulation_only: bool
    disclaimer: str
    infusions: tuple[SimulatedInfusionDTO, ...] = ()
    ventilator_params: tuple[SimulatedVentilatorDTO, ...] = ()
    emergency_stops: tuple[EmergencyStopDTO, ...] = ()
    output_data: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str
    version: int


class ClosedLoopSimulationListDTO(BaseModel):
    """仿真列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[ClosedLoopSimulationDTO, ...]
    total_count: int
    limit: int
    offset: int


class SimulationPolicyDTO(BaseModel):
    """仿真策略 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_id: str
    name: str
    description: str
    enabled: bool
    safety_limits: dict[str, Any] = Field(default_factory=dict)
    max_duration_seconds: int
    auto_stop_on_anomaly: bool
    created_at: str


class SimulationPolicyListDTO(BaseModel):
    """策略列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[SimulationPolicyDTO, ...]
    total_count: int
    limit: int
    offset: int


class ClosedLoopErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
