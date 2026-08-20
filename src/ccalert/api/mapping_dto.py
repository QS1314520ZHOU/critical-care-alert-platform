"""M7.2 编码映射与单位转换 API DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# MappingRule
# ---------------------------------------------------------------------------


class CreateMappingRuleRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_system: str
    source_code: str
    target_code: str
    source_display: str = ""
    target_display: str = ""
    mapping_type: str = "direct"
    transform_config: dict[str, Any] = Field(default_factory=dict)

    @field_validator("source_system", "source_code", "target_code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("mapping_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        if v not in {"direct", "transformed", "deprecated"}:
            raise ValueError("mapping_type 必须是 direct/transformed/deprecated")
        return v


class MappingRuleDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    organization_id: str
    source_system: str
    source_code: str
    target_code: str
    source_display: str = ""
    target_display: str = ""
    mapping_type: str
    transform_config: dict[str, Any] = Field(default_factory=dict)
    active: bool
    created_at: str
    updated_at: str


class MappingRuleListDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[MappingRuleDTO]
    total_count: int


class TranslateRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_system: str
    codes: list[str]

    @field_validator("source_system")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("source_system 不能为空")
        return v

    @field_validator("codes")
    @classmethod
    def _non_empty_codes(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("codes 不能为空")
        return v


class MappingResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_code: str
    target_code: str
    mapped: bool
    rule_id: str = ""
    mapping_type: str = ""
    detail: str = ""


class TranslateResponseDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_system: str
    results: list[MappingResultDTO]


# ---------------------------------------------------------------------------
# UnitConversionRule
# ---------------------------------------------------------------------------


class CreateUnitConversionRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    from_unit: str
    to_unit: str
    factor: float = 1.0
    offset: float = 0.0
    concept: str = ""
    formula_type: str = "linear"
    custom_formula: str = ""
    precision: int = 4
    reference: str = ""

    @field_validator("from_unit", "to_unit")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("formula_type")
    @classmethod
    def _valid_type(cls, v: str) -> str:
        if v not in {"linear", "custom"}:
            raise ValueError("formula_type 必须是 linear/custom")
        return v


class UnitConversionRuleDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    organization_id: str
    from_unit: str
    to_unit: str
    concept: str = ""
    formula_type: str
    factor: float
    offset: float
    custom_formula: str = ""
    precision: int
    reference: str = ""
    active: bool
    created_at: str
    updated_at: str


class UnitConversionListDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    items: list[UnitConversionRuleDTO]
    total_count: int


class ConvertUnitRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    value: float
    from_unit: str
    to_unit: str
    concept: str = ""


class ConversionResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    original_value: float
    from_unit: str
    converted_value: float
    to_unit: str
    rule_id: str = ""
    formula_type: str = ""
    precision: int = 4


# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------


class MappingErrorResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    error: str
    detail: str = ""
    code: str = ""
