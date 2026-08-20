"""M12 医保与费用 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------


class CreateClaimRequest(BaseModel):
    """创建结算请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    insurance_code: str
    insurance_name: str = ""
    claim_amount: float = 0.0

    @field_validator("patient_id", "encounter_id", "insurance_code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class AddClaimItemRequest(BaseModel):
    """添加结算项目请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    category: str
    unit_price: float = 0.0
    quantity: int = 1
    insurance_covered: bool = True

    @field_validator("name")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name 不能为空")
        return v


class ApproveClaimRequest(BaseModel):
    """审批结算请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    approved_amount: float

    @field_validator("approved_amount")
    @classmethod
    def _non_negative(cls, v: float) -> float:
        if v < 0:
            raise ValueError("approved_amount 不能为负数")
        return v


class CreateCostAnalysisRequest(BaseModel):
    """创建费用分析请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    encounter_id: str
    patient_id: str
    total_cost: float = 0.0
    insurance_covered: float = 0.0
    cost_by_category: dict[str, float] = Field(default_factory=dict)

    @field_validator("encounter_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class CreateMappingRequest(BaseModel):
    """创建医保编码映射请求。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    internal_code: str
    insurance_code: str
    insurance_name: str = ""
    category: str = "other"
    coverage_rate: float = 1.0

    @field_validator("internal_code", "insurance_code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("编码不能为空")
        return v

    @field_validator("coverage_rate")
    @classmethod
    def _valid_rate(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("coverage_rate 必须在 0.0 到 1.0 之间")
        return v


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------


class ClaimItemDTO(BaseModel):
    """结算项目 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str
    name: str
    category: str
    unit_price: float
    quantity: int
    total_price: float
    insurance_covered: bool
    notes: str = ""


class ClaimDTO(BaseModel):
    """结算 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    insurance_code: str
    insurance_name: str
    claim_amount: float
    approved_amount: float
    status: str
    items: tuple[ClaimItemDTO, ...] = ()
    submitted_at: str | None = None
    processed_at: str | None = None
    created_at: str
    updated_at: str
    version: int


class ClaimListDTO(BaseModel):
    """结算列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[ClaimDTO, ...]
    total_count: int
    limit: int
    offset: int


class CostAnalysisDTO(BaseModel):
    """费用分析 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    analysis_id: str
    organization_id: str
    encounter_id: str
    patient_id: str
    total_cost: float
    insurance_covered: float
    self_pay: float
    cost_by_category: dict[str, float] = Field(default_factory=dict)
    created_at: str


class CostAnalysisListDTO(BaseModel):
    """费用分析列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[CostAnalysisDTO, ...]
    total_count: int


class InsuranceMappingDTO(BaseModel):
    """医保编码映射 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mapping_id: str
    organization_id: str
    internal_code: str
    insurance_code: str
    insurance_name: str
    category: str
    coverage_rate: float
    created_at: str
    updated_at: str
    version: int


class InsuranceMappingListDTO(BaseModel):
    """映射列表 DTO。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    items: tuple[InsuranceMappingDTO, ...]
    total_count: int
    limit: int
    offset: int


class InsuranceErrorResponse(BaseModel):
    """错误响应。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
