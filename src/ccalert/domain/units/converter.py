"""单位换算器。纯函数，无副作用。使用 Decimal 保证精度。"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from ..units.canonical_units import get_conversion_rule
from ..units.errors import UnsupportedUnitError
from ..units.models import ConversionResult


class UnitConverter:
    """单位换算器。"""

    def convert(
        self,
        value: float,
        source_unit: str,
        target_unit: str,
        concept: str = "",
    ) -> ConversionResult:
        """执行单位换算。

        Args:
            value: 原始值
            source_unit: 原始单位
            target_unit: 目标单位
            concept: 概念名称（用于查找特定换算规则）

        Returns:
            ConversionResult 包含原始值和换算后值

        Raises:
            UnsupportedUnitError: 不支持的单位组合或单位为空
        """
        if not source_unit.strip():
            raise UnsupportedUnitError("源单位不能为空", unit=source_unit, concept=concept)
        if not target_unit.strip():
            raise UnsupportedUnitError("目标单位不能为空", unit=target_unit, concept=concept)

        if source_unit == target_unit:
            return ConversionResult(
                original_value=value,
                original_unit=source_unit,
                canonical_value=value,
                canonical_unit=target_unit,
                rule_id="",
            )

        rule = get_conversion_rule(source_unit, target_unit, concept)
        if rule is None:
            raise UnsupportedUnitError(
                f"不支持的换算: {source_unit} → {target_unit} (concept={concept})",
                unit=f"{source_unit}→{target_unit}",
                concept=concept,
            )

        # 使用 Decimal 保证精度
        d_value = Decimal(str(value))
        d_factor = Decimal(str(rule.factor))
        d_offset = Decimal(str(rule.offset))
        d_result = d_value * d_factor + d_offset

        # 精度处理
        if rule.precision > 0:
            quantize_str = "0." + "0" * rule.precision
            d_result = d_result.quantize(Decimal(quantize_str), rounding=ROUND_HALF_UP)
        else:
            d_result = d_result.quantize(Decimal("1"), rounding=ROUND_HALF_UP)

        canonical_value = float(d_result)

        return ConversionResult(
            original_value=value,
            original_unit=source_unit,
            canonical_value=canonical_value,
            canonical_unit=target_unit,
            rule_id=rule.rule_id,
        )

    def convert_with_trace(
        self,
        value: float,
        source_unit: str,
        target_unit: str,
        concept: str = "",
    ) -> ConversionResult:
        """换算并验证可逆性。"""
        result = self.convert(value, source_unit, target_unit, concept)
        if result.rule_id:
            rule = get_conversion_rule(source_unit, target_unit, concept)
            if rule and rule.reversible:
                back_result = self.convert(result.canonical_value, target_unit, source_unit, concept)
                diff = abs(back_result.canonical_value - value)
                tolerance = max(abs(value) * 0.001, 0.001)
                if diff > tolerance:
                    msg = (
                        f"往返换算误差超出容差: {value} → {result.canonical_value}"
                        f" → {back_result.canonical_value} (diff={diff})"
                    )
                    raise UnsupportedUnitError(
                        msg,
                        unit=f"{source_unit}→{target_unit}",
                        concept=concept,
                    )
        return result
