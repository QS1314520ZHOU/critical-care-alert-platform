"""Memory 编码映射与单位转换 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.mapping_rule import MappingRule, UnitConversionRule


class MemoryMappingRuleRepository:
    """内存编码映射规则 Repository。"""

    def __init__(self) -> None:
        self._rules: dict[str, MappingRule] = {}  # key: f"{org}:{rule_id}"

    async def save(self, rule: MappingRule) -> None:
        key = f"{rule.organization_id}:{rule.rule_id}"
        self._rules[key] = rule

    async def find_by_id(self, organization_id: str, rule_id: str) -> MappingRule | None:
        return self._rules.get(f"{organization_id}:{rule_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        source_system: str | None = None,
        active_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[Sequence[MappingRule], int]:
        items = [
            r
            for r in self._rules.values()
            if r.organization_id == organization_id
            and (not active_only or r.active)
            and (source_system is None or r.source_system == source_system)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def find_mapping(
        self,
        organization_id: str,
        source_system: str,
        source_code: str,
    ) -> MappingRule | None:
        for rule in self._rules.values():
            if (
                rule.organization_id == organization_id
                and rule.source_system == source_system
                and rule.source_code == source_code
                and rule.active
            ):
                return rule
        return None

    async def delete(self, organization_id: str, rule_id: str) -> bool:
        key = f"{organization_id}:{rule_id}"
        if key in self._rules:
            del self._rules[key]
            return True
        return False


class MemoryUnitConversionRuleRepository:
    """内存单位转换规则 Repository。"""

    def __init__(self) -> None:
        self._rules: dict[str, UnitConversionRule] = {}  # key: f"{org}:{rule_id}"

    async def save(self, rule: UnitConversionRule) -> None:
        key = f"{rule.organization_id}:{rule.rule_id}"
        self._rules[key] = rule

    async def find_by_id(self, organization_id: str, rule_id: str) -> UnitConversionRule | None:
        return self._rules.get(f"{organization_id}:{rule_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        active_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[Sequence[UnitConversionRule], int]:
        items = [
            r for r in self._rules.values() if r.organization_id == organization_id and (not active_only or r.active)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def find_conversion(
        self,
        organization_id: str,
        from_unit: str,
        to_unit: str,
        concept: str = "",
    ) -> UnitConversionRule | None:
        # 优先匹配有 concept 的规则
        for rule in self._rules.values():
            if (
                rule.organization_id == organization_id
                and rule.from_unit == from_unit
                and rule.to_unit == to_unit
                and rule.active
                and (not concept or rule.concept == concept)
            ):
                return rule
        # 回退到无 concept 的通用规则
        if concept:
            return await self.find_conversion(organization_id, from_unit, to_unit, "")
        return None

    async def delete(self, organization_id: str, rule_id: str) -> bool:
        key = f"{organization_id}:{rule_id}"
        if key in self._rules:
            del self._rules[key]
            return True
        return False
