"""FiO2 表达形式标准化器。

FiO2 的百分数与小数之间是表达形式差异，不是物理单位换算。
由 FacilityUnitProfile 配置驱动，不得放入通用 UnitConverter。
"""

from __future__ import annotations

from ..units.errors import UnsupportedUnitError
from ..units.models import ConversionResult


class FiO2SourceFormat:
    """FiO2 源表达形式。"""

    FRACTION = "fraction"  # 0.21-1.0
    PERCENT = "percent"  # 21-100
    OXYGEN_FLOW = "oxygen_flow"  # 仅有氧流量
    UNKNOWN = "unknown"


class FiO2Normalizer:
    """FiO2 表达形式标准化器。"""

    def normalize(
        self,
        value: float,
        source_format: str,
        *,
        canonical_format: str = FiO2SourceFormat.FRACTION,
    ) -> ConversionResult:
        """标准化 FiO2 值。

        Args:
            value: 原始值
            source_format: 源表达形式（必须由配置提供，不得推断）
            canonical_format: 目标表达形式（默认为小数分数）

        Returns:
            ConversionResult

        Raises:
            UnsupportedUnitError: 源格式未知或不支持
        """
        if source_format == FiO2SourceFormat.UNKNOWN:
            raise UnsupportedUnitError(
                "FiO2 源表达形式未知，必须在 FacilityUnitProfile 中配置",
                unit="FiO2",
                concept="FiO2",
            )

        if source_format == canonical_format:
            return ConversionResult(
                original_value=value,
                original_unit=source_format,
                canonical_value=value,
                canonical_unit=canonical_format,
                rule_id="fio2_identity",
            )

        if source_format == FiO2SourceFormat.PERCENT and canonical_format == FiO2SourceFormat.FRACTION:
            canonical_value = round(value / 100.0, 4)
            return ConversionResult(
                original_value=value,
                original_unit="%",
                canonical_value=canonical_value,
                canonical_unit="fraction",
                rule_id="fio2_pct_to_frac",
            )

        if source_format == FiO2SourceFormat.FRACTION and canonical_format == FiO2SourceFormat.PERCENT:
            canonical_value = round(value * 100.0, 2)
            return ConversionResult(
                original_value=value,
                original_unit="fraction",
                canonical_value=canonical_value,
                canonical_unit="%",
                rule_id="fio2_frac_to_pct",
            )

        raise UnsupportedUnitError(
            f"不支持的 FiO2 转换: {source_format} → {canonical_format}",
            unit=f"FiO2:{source_format}",
            concept="FiO2",
        )

    def validate_range(self, value: float, source_format: str) -> bool:
        """校验 FiO2 值是否在合理范围内。"""
        if source_format == FiO2SourceFormat.FRACTION:
            return 0.21 <= value <= 1.0
        if source_format == FiO2SourceFormat.PERCENT:
            return 21.0 <= value <= 100.0
        return False

    def estimate_from_flow(self, flow_lpm: float) -> tuple[float, str]:
        """从氧流量估算 FiO2。

        公式：FiO2 ≈ 0.21 + 0.04 × flow_lpm（鼻导管）
        标记为 estimated，降低置信度。
        """
        estimated = round(0.21 + 0.04 * flow_lpm, 4)
        return min(estimated, 1.0), "estimated"
