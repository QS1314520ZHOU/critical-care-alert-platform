# 平台标准单位表

## 标准单位定义

| 概念 | 标准单位 | 显示名称 | UCUM 代码 |
|------|---------|---------|-----------|
| PaO2 | mmHg | 毫米汞柱 | mm[Hg] |
| PaCO2 | mmHg | 毫米汞柱 | mm[Hg] |
| blood_pressure | mmHg | 毫米汞柱 | mm[Hg] |
| FiO2 | fraction | 小数分数(0.21-1.0) | 1 |
| oxygen_flow | L/min | 升/分钟 | L/min |
| temperature | °C | 摄氏度 | Cel |
| creatinine | μmol/L | 微摩尔/升 | umol/L |
| bilirubin | μmol/L | 微摩尔/升 | umol/L |
| BUN | mmol/L | 毫摩尔/升 | mmol/L |
| glucose | mmol/L | 毫摩尔/升 | mmol/L |
| lactate | mmol/L | 毫摩尔/升 | mmol/L |
| hemoglobin | g/L | 克/升 | g/L |
| albumin | g/L | 克/升 | g/L |
| platelets | 10^9/L | 10^9/升 | 10*9/L |
| WBC | 10^9/L | 10^9/升 | 10*9/L |
| urine_output | mL | 毫升 | mL |
| weight | kg | 千克 | kg |
| height | cm | 厘米 | cm |
| vasopressor_dose | μg/kg/min | 微克/千克/分钟 | ug/kg/min |

## 换算规则

| 规则 ID | 概念 | 源单位 | 目标单位 | 因子 | 偏移 | 依据 |
|---------|------|--------|---------|------|------|------|
| conv_kPa_mmHg | PaO2 | kPa | mmHg | 7.50062 | 0 | 1 kPa = 7.50062 mmHg |
| conv_mmHg_kPa | PaO2 | mmHg | kPa | 0.133322 | 0 | 1 mmHg = 0.133322 kPa |
| conv_crea_mg_umol | creatinine | mg/dL | μmol/L | 88.4 | 0 | 1 mg/dL = 88.4 μmol/L |
| conv_crea_umol_mg | creatinine | μmol/L | mg/dL | 0.01131 | 0 | 1 μmol/L = 0.01131 mg/dL |
| conv_bili_mg_umol | bilirubin | mg/dL | μmol/L | 17.1 | 0 | 1 mg/dL = 17.1 μmol/L |
| conv_bili_umol_mg | bilirubin | μmol/L | mg/dL | 0.05848 | 0 | 1 μmol/L = 0.05848 mg/dL |
| conv_glu_mg_mmol | glucose | mg/dL | mmol/L | 0.05556 | 0 | 1 mmol/L = 18.0 mg/dL |
| conv_glu_mmol_mg | glucose | mmol/L | mg/dL | 18.0 | 0 | 1 mmol/L = 18.0 mg/dL |
| conv_lac_mg_mmol | lactate | mg/dL | mmol/L | 0.111 | 0 | 1 mmol/L = 9.01 mg/dL |
| conv_lac_mmol_mg | lactate | mmol/L | mg/dL | 9.01 | 0 | 1 mmol/L = 9.01 mg/dL |
| conv_gdl_gL | hemoglobin | g/dL | g/L | 10.0 | 0 | 1 g/dL = 10 g/L |
| conv_gL_gdl | hemoglobin | g/L | g/dL | 0.1 | 0 | 1 g/L = 0.1 g/dL |
| conv_F_C | temperature | °F | °C | 0.5556 | -17.778 | °C = (°F - 32) × 5/9 |
| conv_C_F | temperature | °C | °F | 1.8 | 32.0 | °F = °C × 9/5 + 32 |
| conv_103uL_109L | platelets | 10^3/μL | 10^9/L | 1.0 | 0 | 10^3/μL = 10^9/L |
| conv_lb_kg | weight | lb | kg | 0.453592 | 0 | 1 lb = 0.453592 kg |
| conv_fio2_pct_frac | FiO2 | % | fraction | 0.01 | 0 | 百分数 / 100 = 小数 |

## FiO2 专项处理

1. 平台标准：小数分数，范围 0.21 至 1.0
2. 源系统可能提供：小数、百分数、仅有氧流量、仅有给氧方式描述
3. 严禁通过数值大小推断是小数还是百分数
4. 每个院区必须在配置中显式声明 FiO2 的源表达方式
5. 由氧流量估算 FiO2 时标记为 `estimated`，降低置信度
