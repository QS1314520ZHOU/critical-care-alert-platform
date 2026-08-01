"""单位标准化模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


class CanonicalUnit(BaseModel):
    """标准单位定义。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    concept: str  # 如 PaO2, 肌酐, FiO2
    canonical_unit: str  # 如 mmHg, μmol/L
    display_name: str  # 如 毫米汞柱, 微摩尔/升
    ucum_code: str = ""  # UCUM 代码
    is_standard: bool = True
    notes: str = ""


class ConversionRule(BaseModel):
    """单位换算规则。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    concept: str
    source_unit: str
    target_unit: str
    factor: float  # target = source * factor
    offset: float = 0.0  # target = source * factor + offset
    precision: int = 4  # 小数位数
    reversible: bool = True
    reference: str = ""  # 临床或标准依据
    version: str = "1.0"

    @field_validator("rule_id", "concept", "source_unit", "target_unit")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class ConversionResult(BaseModel):
    """换算结果。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    original_value: float
    original_unit: str
    canonical_value: float
    canonical_unit: str
    rule_id: str
    unit_source: str = "reported"  # reported 或 configured


class FacilityUnitProfile(BaseModel):
    """院区单位档案。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    profile_id: str
    organization_id: str
    facility_id: str
    effective_from: datetime | None = None
    effective_until: datetime | None = None
    concept_units: dict[str, str]  # concept -> source unit
    unit_stability: dict[str, bool]  # concept -> 是否稳定
    exceptions: list[dict[str, Any]] = []  # 特殊设备或科室的例外
    version: str = "1.0"
    approved_by: str = ""
    approved_at: datetime | None = None

    @field_validator("profile_id", "organization_id", "facility_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v
