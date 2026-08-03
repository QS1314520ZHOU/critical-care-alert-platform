"""临床术语中文化映射。

集中管理页面展示映射，不修改领域枚举值和数据库值。
"""

from __future__ import annotations

# ============================================================================
# 器官名称映射
# ============================================================================

# SOFA 评分器官系统名称映射（英文代码 → 中文显示名）
ORGAN_NAME_MAP: dict[str, str] = {
    "brain": "神经系统",
    "respiratory": "呼吸系统",
    "hemostasis": "凝血系统",
    "liver": "肝功能",
    "kidney": "肾功能",
    "cardiovascular": "心血管系统",
}

# ============================================================================
# 状态映射
# ============================================================================

# 评估结果状态映射
RESULT_STATUS_MAP: dict[str, str] = {
    "ungraded": "未分级",
    "partial": "数据不完整",
    "complete": "完整",
    "valid": "有效",
    "stale": "已过期",
    "missing": "缺失",
    "excluded": "已排除",
}

# 数据来源映射
SOURCE_CODE_MAP: dict[str, str] = {
    "manual": "手工录入",
    "device": "设备采集",
    "lab": "检验系统",
    "import": "批量导入",
}

# 数据质量映射
DATA_QUALITY_MAP: dict[str, str] = {
    "valid": "有效",
    "missing": "缺失",
    "stale": "已过期",
    "duplicated": "重复",
    "implausible": "异常",
    "unit_unknown": "单位未知",
    "patient_binding_suspected": "患者绑定疑似",
    "source_unavailable": "来源不可用",
}

# ============================================================================
# 临床数据代码显示名映射
# ============================================================================

# 格式：技术代码 → 中文显示名（代码）
CLINICAL_CODE_DISPLAY_MAP: dict[str, str] = {
    "HEART_RATE": "心率（HEART_RATE）",
    "RESPIRATORY_RATE": "呼吸频率（RESPIRATORY_RATE）",
    "SPO2": "血氧饱和度（SpO₂）",
    "TEMPERATURE": "体温（TEMPERATURE）",
    "SYSTOLIC_BP": "收缩压（SYSTOLIC_BP）",
    "DIASTOLIC_BP": "舒张压（DIASTOLIC_BP）",
    "MAP": "平均动脉压（MAP）",
    "GCS": "格拉斯哥昏迷评分（GCS）",
    "PAO2": "动脉氧分压（PaO₂）",
    "FIO2": "吸入氧浓度（FiO₂）",
    "PLATELETS": "血小板计数（PLATELETS）",
    "BILIRUBIN": "胆红素（BILIRUBIN）",
    "CREATININE": "肌酐（CREATININE）",
    "URINE_OUTPUT": "尿量（URINE_OUTPUT）",
}

# ============================================================================
# 评分变体映射
# ============================================================================

SCORE_VARIANT_MAP: dict[str, str] = {
    "sofa_2_2025": "SOFA-2 (2025)",
    "classic_sofa_1996": "经典 SOFA (1996)",
}

# ============================================================================
# 警告映射
# ============================================================================

# 未来观测警告的中文摘要模板
FUTURE_OBSERVATION_SUMMARY_TEMPLATE = "有 {count} 项临床数据晚于评估时间，已从本次评估中排除。"

# 无总分警告
NO_TOTAL_SCORE_WARNING = "数据不足，无法计算总分。本结果不能解释为低风险。"

# 无法计算警告
INSUFFICIENT_DATA_WARNING = "数据不足，无法计算 SOFA 总分"

# 缺失器官建议
MISSING_ORGAN_SUGGESTION = "建议补充 {count} 个器官系统的数据后重新评估"


def get_organ_name(code: str) -> str:
    """获取器官系统中文名称。"""
    return ORGAN_NAME_MAP.get(code, code)


def get_result_status(status: str) -> str:
    """获取结果状态中文名称。"""
    return RESULT_STATUS_MAP.get(status, status)


def get_source_name(code: str) -> str:
    """获取数据来源中文名称。"""
    return SOURCE_CODE_MAP.get(code, code)


def get_quality_name(quality: str) -> str:
    """获取数据质量中文名称。"""
    return DATA_QUALITY_MAP.get(quality, quality)


def get_clinical_display_name(code: str) -> str:
    """获取临床数据中文显示名（含代码）。"""
    return CLINICAL_CODE_DISPLAY_MAP.get(code, code)


def aggregate_future_warnings(warnings: list[str] | None) -> tuple[str, list[str]]:
    """聚合未来观测警告。

    Returns:
        (summary, remaining_warnings)
        - summary: 聚合后的中文摘要
        - remaining_warnings: 未聚合的其他警告
    """
    if not warnings:
        return "", []

    future_count = 0
    remaining: list[str] = []

    for w in warnings:
        if "future observation excluded" in w.lower():
            future_count += 1
        else:
            remaining.append(w)

    if future_count > 0:
        summary = FUTURE_OBSERVATION_SUMMARY_TEMPLATE.format(count=future_count)
        return summary, remaining

    return "", warnings
