"""编码映射与单位转换领域模型测试。"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.mapping_rule import (
    MappingRule,
    MappingType,
    UnitConversionRule,
)


def _make_mapping(**kw: object) -> MappingRule:
    now = datetime.now(UTC)
    defaults = {
        "rule_id": "mr-001",
        "organization_id": "org-A",
        "source_system": "HIS",
        "source_code": "HR",
        "target_code": "HEART_RATE",
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(kw)
    return MappingRule(**defaults)  # type: ignore[arg-type]


def _make_conversion(**kw: object) -> UnitConversionRule:
    now = datetime.now(UTC)
    defaults = {
        "rule_id": "uc-001",
        "organization_id": "org-A",
        "from_unit": "kPa",
        "to_unit": "mmHg",
        "factor": 7.50062,
        "created_at": now,
        "updated_at": now,
    }
    defaults.update(kw)
    return UnitConversionRule(**defaults)  # type: ignore[arg-type]


class TestMappingRule:
    def test_create_valid(self) -> None:
        rule = _make_mapping()
        assert rule.rule_id == "mr-001"
        assert rule.mapping_type == MappingType.DIRECT
        assert rule.active is True

    def test_empty_fields_raises(self) -> None:
        with pytest.raises(ValueError, match="字段不能为空"):
            _make_mapping(rule_id="")

    def test_deactivate(self) -> None:
        rule = _make_mapping()
        deactivated = rule.deactivate()
        assert deactivated.active is False

    def test_activate(self) -> None:
        rule = _make_mapping(active=False)
        activated = rule.activate()
        assert activated.active is True


class TestUnitConversionRule:
    def test_create_valid(self) -> None:
        rule = _make_conversion()
        assert rule.from_unit == "kPa"
        assert rule.to_unit == "mmHg"

    def test_linear_conversion(self) -> None:
        rule = _make_conversion(factor=7.50062, offset=0.0)
        result = rule.convert(10.0)
        assert abs(result - 75.0062) < 0.01

    def test_linear_conversion_with_offset(self) -> None:
        rule = _make_conversion(factor=1.8, offset=32.0)
        result = rule.convert(100.0)  # 100°C → °F
        assert abs(result - 212.0) < 0.01

    def test_identity_conversion(self) -> None:
        rule = _make_conversion(factor=1.0, offset=0.0)
        result = rule.convert(42.5)
        assert result == 42.5

    def test_precision(self) -> None:
        rule = _make_conversion(factor=7.50062, precision=2)
        result = rule.convert(10.0)
        assert abs(result - 75.01) < 0.01

    def test_empty_fields_raises(self) -> None:
        with pytest.raises(ValueError, match="字段不能为空"):
            _make_conversion(from_unit="")

    def test_deactivate(self) -> None:
        rule = _make_conversion()
        deactivated = rule.deactivate()
        assert deactivated.active is False
