"""平台标准单位表。"""

from __future__ import annotations

from .models import CanonicalUnit, ConversionRule

# 标准单位定义
CANONICAL_UNITS: list[CanonicalUnit] = [
    CanonicalUnit(concept="PaO2", canonical_unit="mmHg", display_name="毫米汞柱", ucum_code="mm[Hg]"),
    CanonicalUnit(concept="PaCO2", canonical_unit="mmHg", display_name="毫米汞柱", ucum_code="mm[Hg]"),
    CanonicalUnit(concept="blood_pressure", canonical_unit="mmHg", display_name="毫米汞柱", ucum_code="mm[Hg]"),
    CanonicalUnit(concept="FiO2", canonical_unit="fraction", display_name="小数分数(0.21-1.0)", ucum_code="1"),
    CanonicalUnit(concept="oxygen_flow", canonical_unit="L/min", display_name="升/分钟", ucum_code="L/min"),
    CanonicalUnit(concept="temperature", canonical_unit="°C", display_name="摄氏度", ucum_code="Cel"),
    CanonicalUnit(concept="creatinine", canonical_unit="μmol/L", display_name="微摩尔/升", ucum_code="umol/L"),
    CanonicalUnit(concept="bilirubin", canonical_unit="μmol/L", display_name="微摩尔/升", ucum_code="umol/L"),
    CanonicalUnit(concept="BUN", canonical_unit="mmol/L", display_name="毫摩尔/升", ucum_code="mmol/L"),
    CanonicalUnit(concept="glucose", canonical_unit="mmol/L", display_name="毫摩尔/升", ucum_code="mmol/L"),
    CanonicalUnit(concept="lactate", canonical_unit="mmol/L", display_name="毫摩尔/升", ucum_code="mmol/L"),
    CanonicalUnit(concept="hemoglobin", canonical_unit="g/L", display_name="克/升", ucum_code="g/L"),
    CanonicalUnit(concept="albumin", canonical_unit="g/L", display_name="克/升", ucum_code="g/L"),
    CanonicalUnit(concept="platelets", canonical_unit="10^9/L", display_name="10^9/升", ucum_code="10*9/L"),
    CanonicalUnit(concept="WBC", canonical_unit="10^9/L", display_name="10^9/升", ucum_code="10*9/L"),
    CanonicalUnit(concept="urine_output", canonical_unit="mL", display_name="毫升", ucum_code="mL"),
    CanonicalUnit(concept="weight", canonical_unit="kg", display_name="千克", ucum_code="kg"),
    CanonicalUnit(concept="height", canonical_unit="cm", display_name="厘米", ucum_code="cm"),
    CanonicalUnit(
        concept="vasopressor_dose",
        canonical_unit="μg/kg/min",
        display_name="微克/千克/分钟",
        ucum_code="ug/kg/min",
    ),
]

# 换算规则
CONVERSION_RULES: list[ConversionRule] = [
    # 压力单位
    ConversionRule(
        rule_id="conv_kPa_mmHg",
        concept="PaO2",
        source_unit="kPa",
        target_unit="mmHg",
        factor=7.50062,
        reference="1 kPa = 7.50062 mmHg",
    ),
    ConversionRule(
        rule_id="conv_mmHg_kPa",
        concept="PaO2",
        source_unit="mmHg",
        target_unit="kPa",
        factor=1 / 7.50062,
        reference="1 mmHg = 0.133322 kPa",
    ),
    # 肌酐
    ConversionRule(
        rule_id="conv_crea_mg_umol",
        concept="creatinine",
        source_unit="mg/dL",
        target_unit="μmol/L",
        factor=88.4,
        reference="1 mg/dL = 88.4 μmol/L",
    ),
    ConversionRule(
        rule_id="conv_crea_umol_mg",
        concept="creatinine",
        source_unit="μmol/L",
        target_unit="mg/dL",
        factor=1 / 88.4,
        reference="1 μmol/L = 0.01131 mg/dL",
    ),
    # 胆红素
    ConversionRule(
        rule_id="conv_bili_mg_umol",
        concept="bilirubin",
        source_unit="mg/dL",
        target_unit="μmol/L",
        factor=17.1,
        reference="1 mg/dL = 17.1 μmol/L",
    ),
    ConversionRule(
        rule_id="conv_bili_umol_mg",
        concept="bilirubin",
        source_unit="μmol/L",
        target_unit="mg/dL",
        factor=1 / 17.1,
        reference="1 μmol/L = 0.05848 mg/dL",
    ),
    # 血糖
    ConversionRule(
        rule_id="conv_glu_mg_mmol",
        concept="glucose",
        source_unit="mg/dL",
        target_unit="mmol/L",
        factor=1 / 18.0,
        reference="1 mmol/L = 18.0 mg/dL",
    ),
    ConversionRule(
        rule_id="conv_glu_mmol_mg",
        concept="glucose",
        source_unit="mmol/L",
        target_unit="mg/dL",
        factor=18.0,
        reference="1 mmol/L = 18.0 mg/dL",
    ),
    # 乳酸
    ConversionRule(
        rule_id="conv_lac_mg_mmol",
        concept="lactate",
        source_unit="mg/dL",
        target_unit="mmol/L",
        factor=1 / 9.01,
        reference="1 mmol/L = 9.01 mg/dL",
    ),
    ConversionRule(
        rule_id="conv_lac_mmol_mg",
        concept="lactate",
        source_unit="mmol/L",
        target_unit="mg/dL",
        factor=9.01,
        reference="1 mmol/L = 9.01 mg/dL",
    ),
    # g/dL ↔ g/L
    ConversionRule(
        rule_id="conv_gdl_gL",
        concept="hemoglobin",
        source_unit="g/dL",
        target_unit="g/L",
        factor=10.0,
        reference="1 g/dL = 10 g/L",
    ),
    ConversionRule(
        rule_id="conv_gL_gdl",
        concept="hemoglobin",
        source_unit="g/L",
        target_unit="g/dL",
        factor=0.1,
        reference="1 g/L = 0.1 g/dL",
    ),
    # 温度
    ConversionRule(
        rule_id="conv_F_C",
        concept="temperature",
        source_unit="°F",
        target_unit="°C",
        factor=5 / 9,
        offset=-160 / 9,
        reference="°C = (°F - 32) × 5/9",
    ),
    ConversionRule(
        rule_id="conv_C_F",
        concept="temperature",
        source_unit="°C",
        target_unit="°F",
        factor=9 / 5,
        offset=32.0,
        reference="°F = °C × 9/5 + 32",
    ),
    # 血细胞计数
    ConversionRule(
        rule_id="conv_103uL_109L",
        concept="platelets",
        source_unit="10^3/μL",
        target_unit="10^9/L",
        factor=1.0,
        reference="10^3/μL = 10^9/L",
    ),
    # 体重
    ConversionRule(
        rule_id="conv_lb_kg",
        concept="weight",
        source_unit="lb",
        target_unit="kg",
        factor=0.453592,
        reference="1 lb = 0.453592 kg",
    ),
    # FiO2: 百分数 → 小数
    ConversionRule(
        rule_id="conv_fio2_pct_frac",
        concept="FiO2",
        source_unit="%",
        target_unit="fraction",
        factor=0.01,
        reference="百分数 / 100 = 小数",
    ),
]


def get_canonical_unit(concept: str) -> CanonicalUnit | None:
    """获取概念的标准单位。"""
    for u in CANONICAL_UNITS:
        if u.concept == concept:
            return u
    return None


def get_conversion_rule(source_unit: str, target_unit: str, concept: str = "") -> ConversionRule | None:
    """获取换算规则。"""
    for r in CONVERSION_RULES:
        if r.source_unit == source_unit and r.target_unit == target_unit and (not concept or r.concept == concept):
            return r
    return None
