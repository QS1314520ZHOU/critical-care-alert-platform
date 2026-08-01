"""单位换算器契约测试。"""

from __future__ import annotations

import pytest

from ccalert.domain.units.converter import UnitConverter
from ccalert.domain.units.errors import UnsupportedUnitError


class TestUnitConverterContract:
    """单位换算器契约测试。"""

    @pytest.fixture
    def converter(self) -> UnitConverter:
        return UnitConverter()

    # kPa ↔ mmHg
    def test_kPa_to_mmHg(self, converter: UnitConverter):
        result = converter.convert(1.0, "kPa", "mmHg", "PaO2")
        assert abs(result.canonical_value - 7.50062) < 0.01

    def test_mmHg_to_kPa(self, converter: UnitConverter):
        result = converter.convert(100.0, "mmHg", "kPa", "PaO2")
        assert abs(result.canonical_value - 13.3322) < 0.01

    # 肌酐
    def test_creatinine_mg_to_umol(self, converter: UnitConverter):
        result = converter.convert(1.0, "mg/dL", "μmol/L", "creatinine")
        assert abs(result.canonical_value - 88.4) < 0.01

    def test_creatinine_umol_to_mg(self, converter: UnitConverter):
        result = converter.convert(88.4, "μmol/L", "mg/dL", "creatinine")
        assert abs(result.canonical_value - 1.0) < 0.01

    # 血糖
    def test_glucose_mg_to_mmol(self, converter: UnitConverter):
        result = converter.convert(180.0, "mg/dL", "mmol/L", "glucose")
        assert abs(result.canonical_value - 10.0) < 0.01

    # 温度
    def test_fahrenheit_to_celsius(self, converter: UnitConverter):
        result = converter.convert(98.6, "°F", "°C", "temperature")
        assert abs(result.canonical_value - 37.0) < 0.1

    # FiO2
    def test_fio2_percent_to_fraction(self, converter: UnitConverter):
        result = converter.convert(40.0, "%", "fraction", "FiO2")
        assert abs(result.canonical_value - 0.40) < 0.001

    # 相同单位
    def test_same_unit_noop(self, converter: UnitConverter):
        result = converter.convert(100.0, "mmHg", "mmHg")
        assert result.canonical_value == 100.0
        assert result.rule_id == ""

    # 不支持的换算
    def test_unsupported_conversion_raises(self, converter: UnitConverter):
        with pytest.raises(UnsupportedUnitError):
            converter.convert(1.0, "furlong", "mmHg", "PaO2")

    # 往返换算
    def test_roundtrip_kPa_mmHg(self, converter: UnitConverter):
        result = converter.convert_with_trace(1.0, "kPa", "mmHg", "PaO2")
        assert abs(result.canonical_value - 7.50062) < 0.01

    def test_roundtrip_creatinine(self, converter: UnitConverter):
        result = converter.convert_with_trace(1.0, "mg/dL", "μmol/L", "creatinine")
        assert abs(result.canonical_value - 88.4) < 0.01

    # 单位缺失
    def test_empty_unit_raises(self, converter: UnitConverter):
        with pytest.raises(UnsupportedUnitError):
            converter.convert(100.0, "", "mmHg", "PaO2")

    # 未知单位
    def test_unknown_unit_raises(self, converter: UnitConverter):
        with pytest.raises(UnsupportedUnitError):
            converter.convert(100.0, "unknown_unit", "mmHg", "PaO2")

    # 换算结果包含 rule_id
    def test_result_has_rule_id(self, converter: UnitConverter):
        result = converter.convert(1.0, "kPa", "mmHg", "PaO2")
        assert result.rule_id != ""

    # 换算结果保留原始值
    def test_result_preserves_original(self, converter: UnitConverter):
        result = converter.convert(1.0, "kPa", "mmHg", "PaO2")
        assert result.original_value == 1.0
        assert result.original_unit == "kPa"
