"""M12 数字孪生仿真 API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


class CreateSimulationRequest(BaseModel):
    """创建仿真请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    scenario_id: str = ""
    simulation_type: str = "physiological"
    parameters: dict[str, Any] = Field(default_factory=dict)
    duration_seconds: int = 60

    @field_validator("patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("patient_id 不能为空")
        return v


class CreateScenarioRequest(BaseModel):
    """创建仿真场景请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    description: str = ""
    simulation_type: str = "physiological"
    parameters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name 不能为空")
        return v


class CompleteSimulationRequest(BaseModel):
    """完成仿真请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    output_data: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------


class SimulationConfigDTO(BaseModel):
    """仿真配置 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    config_id: str
    simulation_type: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    duration_seconds: int = 0
    time_step_seconds: float = 1.0


class SimulationScenarioDTO(BaseModel):
    """仿真场景 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scenario_id: str
    name: str
    description: str
    simulation_type: str
    config: SimulationConfigDTO
    organization_id: str = ""
    created_at: str


class SimulationResultDTO(BaseModel):
    """仿真结果 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    result_id: str
    simulation_id: str
    status: str
    output_data: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0
    safety_warnings: tuple[str, ...] = ()
    disclaimer: str
    created_at: str
    completed_at: str | None = None


class SimulationDTO(BaseModel):
    """仿真 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    simulation_id: str
    organization_id: str
    patient_id: str
    scenario: SimulationScenarioDTO
    config: SimulationConfigDTO
    status: str
    simulation_only: bool
    disclaimer: str = ""
    results: tuple[SimulationResultDTO, ...] = ()
    created_at: str
    updated_at: str
    version: int


class SimulationListDTO(BaseModel):
    """仿真列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[SimulationDTO, ...]
    total_count: int
    limit: int
    offset: int


class ScenarioListDTO(BaseModel):
    """场景列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[SimulationScenarioDTO, ...]
    total_count: int
    limit: int
    offset: int


class ResultListDTO(BaseModel):
    """结果列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[SimulationResultDTO, ...]
    total_count: int


class DigitalTwinErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
