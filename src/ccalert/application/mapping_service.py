"""编码映射与单位转换应用服务。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.mapping_rule import (
    ConversionResult,
    FormulaType,
    MappingResult,
    MappingRule,
    MappingType,
    UnitConversionRule,
)


class MappingService:
    """编码映射与单位转换服务。"""

    def __init__(
        self,
        mapping_repo: Any,
        unit_repo: Any,
    ) -> None:
        self._mapping_repo = mapping_repo
        self._unit_repo = unit_repo

    # ------------------------------------------------------------------
    # MappingRule CRUD
    # ------------------------------------------------------------------

    async def create_mapping_rule(
        self,
        organization_id: str,
        source_system: str,
        source_code: str,
        target_code: str,
        source_display: str = "",
        target_display: str = "",
        mapping_type: str = "direct",
        transform_config: dict[str, Any] | None = None,
    ) -> MappingRule:
        now = datetime.now(UTC)
        rule = MappingRule(
            rule_id=f"mr-{uuid_hex()[:12]}",
            organization_id=organization_id,
            source_system=source_system,
            source_code=source_code,
            target_code=target_code,
            source_display=source_display,
            target_display=target_display,
            mapping_type=MappingType(mapping_type),
            transform_config=transform_config or {},
            created_at=now,
            updated_at=now,
        )
        await self._mapping_repo.save(rule)
        return rule

    async def get_mapping_rule(self, organization_id: str, rule_id: str) -> MappingRule | None:
        return await self._mapping_repo.find_by_id(organization_id, rule_id)

    async def list_mapping_rules(
        self,
        organization_id: str,
        source_system: str | None = None,
        active_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[MappingRule], int]:
        rules, total = await self._mapping_repo.list_by_organization(
            organization_id=organization_id,
            source_system=source_system,
            active_only=active_only,
            limit=limit,
            offset=offset,
        )
        return list(rules), total

    async def delete_mapping_rule(self, organization_id: str, rule_id: str) -> bool:
        return await self._mapping_repo.delete(organization_id, rule_id)

    # ------------------------------------------------------------------
    # Batch Translation
    # ------------------------------------------------------------------

    async def translate(
        self,
        organization_id: str,
        source_system: str,
        codes: list[str],
    ) -> list[MappingResult]:
        """批量编码转换。"""
        results: list[MappingResult] = []
        for code in codes:
            rule = await self._mapping_repo.find_mapping(organization_id, source_system, code)
            if rule:
                results.append(
                    MappingResult(
                        source_code=code,
                        target_code=rule.target_code,
                        mapped=True,
                        rule_id=rule.rule_id,
                        mapping_type=rule.mapping_type.value,
                    )
                )
            else:
                results.append(
                    MappingResult(
                        source_code=code,
                        target_code=code,  # 回退到原始编码
                        mapped=False,
                        detail=f"未找到 {source_system}:{code} 的映射规则",
                    )
                )
        return results

    # ------------------------------------------------------------------
    # UnitConversionRule CRUD
    # ------------------------------------------------------------------

    async def create_unit_conversion(
        self,
        organization_id: str,
        from_unit: str,
        to_unit: str,
        factor: float = 1.0,
        offset: float = 0.0,
        concept: str = "",
        formula_type: str = "linear",
        custom_formula: str = "",
        precision: int = 4,
        reference: str = "",
    ) -> UnitConversionRule:
        now = datetime.now(UTC)
        rule = UnitConversionRule(
            rule_id=f"uc-{uuid_hex()[:12]}",
            organization_id=organization_id,
            from_unit=from_unit,
            to_unit=to_unit,
            concept=concept,
            formula_type=FormulaType(formula_type),
            factor=factor,
            offset=offset,
            custom_formula=custom_formula,
            precision=precision,
            reference=reference,
            created_at=now,
            updated_at=now,
        )
        await self._unit_repo.save(rule)
        return rule

    async def get_unit_conversion(self, organization_id: str, rule_id: str) -> UnitConversionRule | None:
        return await self._unit_repo.find_by_id(organization_id, rule_id)

    async def list_unit_conversions(
        self,
        organization_id: str,
        active_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[UnitConversionRule], int]:
        rules, total = await self._unit_repo.list_by_organization(
            organization_id=organization_id,
            active_only=active_only,
            limit=limit,
            offset=offset,
        )
        return list(rules), total

    async def delete_unit_conversion(self, organization_id: str, rule_id: str) -> bool:
        return await self._unit_repo.delete(organization_id, rule_id)

    # ------------------------------------------------------------------
    # Unit Conversion
    # ------------------------------------------------------------------

    async def convert_unit(
        self,
        organization_id: str,
        value: float,
        from_unit: str,
        to_unit: str,
        concept: str = "",
    ) -> ConversionResult:
        """执行单位换算。"""
        if from_unit == to_unit:
            return ConversionResult(
                original_value=value,
                from_unit=from_unit,
                converted_value=value,
                to_unit=to_unit,
                rule_id="",
                formula_type="identity",
            )

        rule = await self._unit_repo.find_conversion(organization_id, from_unit, to_unit, concept)
        if rule is None:
            raise UnitConversionError(
                f"不支持的单位换算: {from_unit} → {to_unit}" + (f" (concept={concept})" if concept else "")
            )

        converted = rule.convert(value)
        return ConversionResult(
            original_value=value,
            from_unit=from_unit,
            converted_value=converted,
            to_unit=to_unit,
            rule_id=rule.rule_id,
            formula_type=rule.formula_type.value,
            precision=rule.precision,
        )


class UnitConversionError(Exception):
    """单位换算错误。"""

    pass
