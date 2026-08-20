"""编码映射与单位转换 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .mapping_rule import MappingRule, UnitConversionRule


class MappingRuleRepository(Protocol):
    """编码映射规则 Repository 接口。"""

    async def save(self, rule: MappingRule) -> None:
        """保存映射规则。"""
        ...

    async def find_by_id(self, organization_id: str, rule_id: str) -> MappingRule | None:
        """按 ID 查找。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        source_system: str | None = None,
        active_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[Sequence[MappingRule], int]:
        """列出映射规则。"""
        ...

    async def find_mapping(
        self,
        organization_id: str,
        source_system: str,
        source_code: str,
    ) -> MappingRule | None:
        """查找特定映射。"""
        ...

    async def delete(self, organization_id: str, rule_id: str) -> bool:
        """删除映射规则。"""
        ...


class UnitConversionRuleRepository(Protocol):
    """单位转换规则 Repository 接口。"""

    async def save(self, rule: UnitConversionRule) -> None:
        """保存转换规则。"""
        ...

    async def find_by_id(self, organization_id: str, rule_id: str) -> UnitConversionRule | None:
        """按 ID 查找。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        active_only: bool = True,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[Sequence[UnitConversionRule], int]:
        """列出转换规则。"""
        ...

    async def find_conversion(
        self,
        organization_id: str,
        from_unit: str,
        to_unit: str,
        concept: str = "",
    ) -> UnitConversionRule | None:
        """查找特定转换规则。"""
        ...

    async def delete(self, organization_id: str, rule_id: str) -> bool:
        """删除转换规则。"""
        ...
