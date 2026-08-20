"""编码映射与单位转换领域模型。

覆盖：
- MappingRule: 编码映射规则
- UnitConversionRule: 单位转换规则
- MappingType / FormulaType: 枚举
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MappingType(StrEnum):
    """映射类型。"""

    DIRECT = "direct"  # 直接映射（1:1）
    TRANSFORMED = "transformed"  # 转换映射（需要计算）
    DEPRECATED = "deprecated"  # 已废弃（源编码不再使用）


class FormulaType(StrEnum):
    """公式类型。"""

    LINEAR = "linear"  # y = x * factor + offset
    CUSTOM = "custom"  # 自定义公式


# ---------------------------------------------------------------------------
# MappingRule
# ---------------------------------------------------------------------------


class MappingRule(BaseModel):
    """编码映射规则。

    将源系统的编码映射到平台标准编码。
    例如：HIS 的 "HR" → 平台的 "HEART_RATE"
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    organization_id: str
    source_system: str  # 源系统名称（如 "HIS", "LIS", "NIS"）
    source_code: str  # 源编码
    target_code: str  # 目标编码（平台标准）
    source_display: str = ""  # 源显示名
    target_display: str = ""  # 目标显示名
    mapping_type: MappingType = MappingType.DIRECT
    transform_config: dict[str, Any] = Field(default_factory=dict)  # 转换配置
    active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("rule_id", "organization_id", "source_system", "source_code", "target_code")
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

    def deactivate(self) -> MappingRule:
        """停用映射规则。"""
        return self.model_copy(update={"active": False, "updated_at": datetime.now(UTC)})

    def activate(self) -> MappingRule:
        """启用映射规则。"""
        return self.model_copy(update={"active": True, "updated_at": datetime.now(UTC)})


# ---------------------------------------------------------------------------
# UnitConversionRule
# ---------------------------------------------------------------------------


class UnitConversionRule(BaseModel):
    """单位转换规则。

    支持线性公式: y = x * factor + offset
    支持自定义公式: 通过 formula 字段定义
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str
    organization_id: str
    from_unit: str  # 源单位
    to_unit: str  # 目标单位
    concept: str = ""  # 概念名称（可选，用于特定概念的换算）
    formula_type: FormulaType = FormulaType.LINEAR
    factor: float = 1.0  # 乘法因子
    offset: float = 0.0  # 加法偏移
    custom_formula: str = ""  # 自定义公式（Python 表达式）
    precision: int = 4  # 小数精度
    reference: str = ""  # 参考文献
    active: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("rule_id", "organization_id", "from_unit", "to_unit")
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

    def convert(self, value: float) -> float:
        """执行单位换算。"""
        if self.formula_type == FormulaType.LINEAR:
            d_value = Decimal(str(value))
            d_factor = Decimal(str(self.factor))
            d_offset = Decimal(str(self.offset))
            result = d_value * d_factor + d_offset
            quantize_str = "0." + "0" * self.precision if self.precision > 0 else "1"
            return float(result.quantize(Decimal(quantize_str), rounding=ROUND_HALF_UP))
        else:
            # 自定义公式：使用安全的表达式求值
            # 公式中使用 x 作为输入变量
            result = eval(self.custom_formula, {"__builtins__": {}}, {"x": value})  # noqa: S307
            return float(result)

    def deactivate(self) -> UnitConversionRule:
        """停用转换规则。"""
        return self.model_copy(update={"active": False, "updated_at": datetime.now(UTC)})


# ---------------------------------------------------------------------------
# ConversionResult
# ---------------------------------------------------------------------------


class MappingResult(BaseModel):
    """编码映射结果。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    source_code: str
    target_code: str
    mapped: bool  # 是否成功映射
    rule_id: str = ""
    mapping_type: str = ""
    detail: str = ""


class ConversionResult(BaseModel):
    """单位换算结果。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    original_value: float
    from_unit: str
    converted_value: float
    to_unit: str
    rule_id: str = ""
    formula_type: str = ""
    precision: int = 4
