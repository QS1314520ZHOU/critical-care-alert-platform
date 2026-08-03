"""临床术语中文化映射测试。"""

from __future__ import annotations

from ccalert.web.clinical_i18n import (
    CLINICAL_CODE_DISPLAY_MAP,
    FUTURE_OBSERVATION_SUMMARY_TEMPLATE,
    ORGAN_NAME_MAP,
    RESULT_STATUS_MAP,
    aggregate_future_warnings,
    get_clinical_display_name,
    get_organ_name,
    get_quality_name,
    get_result_status,
    get_source_name,
)

# ============================================================================
# 器官名称映射测试
# ============================================================================


class TestOrganNameMapping:
    """器官名称映射测试。"""

    def test_all_organs_have_chinese_names(self) -> None:
        """所有器官系统都有中文名称。"""
        expected_organs = ["brain", "respiratory", "hemostasis", "liver", "kidney", "cardiovascular"]
        for organ in expected_organs:
            assert organ in ORGAN_NAME_MAP, f"器官 {organ} 缺少中文映射"

    def test_brain_mapping(self) -> None:
        """brain 映射为神经系统。"""
        assert get_organ_name("brain") == "神经系统"

    def test_respiratory_mapping(self) -> None:
        """respiratory 映射为呼吸系统。"""
        assert get_organ_name("respiratory") == "呼吸系统"

    def test_hemostasis_mapping(self) -> None:
        """hemostasis 映射为凝血系统。"""
        assert get_organ_name("hemostasis") == "凝血系统"

    def test_liver_mapping(self) -> None:
        """liver 映射为肝功能。"""
        assert get_organ_name("liver") == "肝功能"

    def test_kidney_mapping(self) -> None:
        """kidney 映射为肾功能。"""
        assert get_organ_name("kidney") == "肾功能"

    def test_cardiovascular_mapping(self) -> None:
        """cardiovascular 映射为心血管系统。"""
        assert get_organ_name("cardiovascular") == "心血管系统"

    def test_unknown_organ_returns_original(self) -> None:
        """未知器官返回原始代码。"""
        assert get_organ_name("unknown") == "unknown"


# ============================================================================
# 状态映射测试
# ============================================================================


class TestResultStatusMapping:
    """结果状态映射测试。"""

    def test_all_statuses_have_chinese_names(self) -> None:
        """所有状态都有中文名称。"""
        expected_statuses = ["ungraded", "partial", "complete", "valid", "stale", "missing", "excluded"]
        for status in expected_statuses:
            assert status in RESULT_STATUS_MAP, f"状态 {status} 缺少中文映射"

    def test_ungraded_mapping(self) -> None:
        """ungraded 映射为未分级。"""
        assert get_result_status("ungraded") == "未分级"

    def test_partial_mapping(self) -> None:
        """partial 映射为数据不完整。"""
        assert get_result_status("partial") == "数据不完整"

    def test_complete_mapping(self) -> None:
        """complete 映射为完整。"""
        assert get_result_status("complete") == "完整"

    def test_unknown_status_returns_original(self) -> None:
        """未知状态返回原始值。"""
        assert get_result_status("unknown") == "unknown"


# ============================================================================
# 数据来源映射测试
# ============================================================================


class TestSourceCodeMapping:
    """数据来源映射测试。"""

    def test_manual_mapping(self) -> None:
        """manual 映射为手工录入。"""
        assert get_source_name("manual") == "手工录入"

    def test_device_mapping(self) -> None:
        """device 映射为设备采集。"""
        assert get_source_name("device") == "设备采集"

    def test_lab_mapping(self) -> None:
        """lab 映射为检验系统。"""
        assert get_source_name("lab") == "检验系统"

    def test_unknown_source_returns_original(self) -> None:
        """未知来源返回原始值。"""
        assert get_source_name("unknown") == "unknown"


# ============================================================================
# 数据质量映射测试
# ============================================================================


class TestDataQualityMapping:
    """数据质量映射测试。"""

    def test_valid_mapping(self) -> None:
        """valid 映射为有效。"""
        assert get_quality_name("valid") == "有效"

    def test_missing_mapping(self) -> None:
        """missing 映射为缺失。"""
        assert get_quality_name("missing") == "缺失"

    def test_stale_mapping(self) -> None:
        """stale 映射为已过期。"""
        assert get_quality_name("stale") == "已过期"

    def test_unknown_quality_returns_original(self) -> None:
        """未知质量返回原始值。"""
        assert get_quality_name("unknown") == "unknown"


# ============================================================================
# 临床数据代码显示名测试
# ============================================================================


class TestClinicalCodeDisplayName:
    """临床数据代码显示名测试。"""

    def test_all_codes_have_display_names(self) -> None:
        """所有临床数据代码都有中文显示名。"""
        expected_codes = [
            "HEART_RATE",
            "RESPIRATORY_RATE",
            "SPO2",
            "TEMPERATURE",
            "SYSTOLIC_BP",
            "DIASTOLIC_BP",
            "MAP",
            "GCS",
            "PAO2",
            "FIO2",
            "PLATELETS",
            "BILIRUBIN",
            "CREATININE",
            "URINE_OUTPUT",
        ]
        for code in expected_codes:
            assert code in CLINICAL_CODE_DISPLAY_MAP, f"代码 {code} 缺少中文显示名"

    def test_heart_rate_display(self) -> None:
        """HEART_RATE 显示为心率（HEART_RATE）。"""
        assert get_clinical_display_name("HEART_RATE") == "心率（HEART_RATE）"

    def test_spo2_display(self) -> None:
        """SPO2 显示为血氧饱和度（SpO₂）。"""
        assert get_clinical_display_name("SPO2") == "血氧饱和度（SpO₂）"

    def test_pao2_display(self) -> None:
        """PAO2 显示为动脉氧分压（PaO₂）。"""
        assert get_clinical_display_name("PAO2") == "动脉氧分压（PaO₂）"

    def test_fio2_display(self) -> None:
        """FIO2 显示为吸入氧浓度（FiO₂）。"""
        assert get_clinical_display_name("FIO2") == "吸入氧浓度（FiO₂）"

    def test_unknown_code_returns_original(self) -> None:
        """未知代码返回原始值。"""
        assert get_clinical_display_name("UNKNOWN") == "UNKNOWN"


# ============================================================================
# 警告聚合测试
# ============================================================================


class TestWarningAggregation:
    """警告聚合测试。"""

    def test_aggregate_future_warnings(self) -> None:
        """聚合未来观测警告。"""
        warnings = [
            "future observation excluded: HEART_RATE",
            "future observation excluded: SPO2",
            "future observation excluded: MAP",
            "some other warning",
        ]
        summary, remaining = aggregate_future_warnings(warnings)

        assert summary == "有 3 项临床数据晚于评估时间，已从本次评估中排除。"
        assert remaining == ["some other warning"]

    def test_aggregate_no_future_warnings(self) -> None:
        """没有未来观测警告时返回空摘要。"""
        warnings = ["some warning 1", "some warning 2"]
        summary, remaining = aggregate_future_warnings(warnings)

        assert summary == ""
        assert remaining == ["some warning 1", "some warning 2"]

    def test_aggregate_empty_warnings(self) -> None:
        """空警告列表返回空摘要。"""
        summary, remaining = aggregate_future_warnings([])

        assert summary == ""
        assert remaining == []

    def test_aggregate_none_warnings(self) -> None:
        """None 警告列表返回空摘要。"""
        summary, remaining = aggregate_future_warnings(None)

        assert summary == ""
        assert remaining == []

    def test_aggregate_all_future_warnings(self) -> None:
        """所有警告都是未来观测警告时返回空剩余列表。"""
        warnings = [
            "future observation excluded: HEART_RATE",
            "future observation excluded: SPO2",
        ]
        summary, remaining = aggregate_future_warnings(warnings)

        assert "2 项" in summary
        assert remaining == []

    def test_future_warning_case_insensitive(self) -> None:
        """未来观测警告不区分大小写。"""
        warnings = ["FUTURE OBSERVATION EXCLUDED: HEART_RATE"]
        summary, remaining = aggregate_future_warnings(warnings)

        assert "1 项" in summary
        assert remaining == []


# ============================================================================
# 未知警告保留测试
# ============================================================================


class TestUnknownWarningPreservation:
    """未知警告保留测试。"""

    def test_unknown_warnings_preserved(self) -> None:
        """未知警告被保留在剩余列表中。"""
        warnings = [
            "future observation excluded: HEART_RATE",
            "unknown warning type 1",
            "another unknown warning",
        ]
        summary, remaining = aggregate_future_warnings(warnings)

        assert "1 项" in summary
        assert len(remaining) == 2
        assert "unknown warning type 1" in remaining
        assert "another unknown warning" in remaining

    def test_mixed_warnings_preserved(self) -> None:
        """混合警告类型正确分离。"""
        warnings = [
            "future observation excluded: HEART_RATE",
            "data quality issue",
            "future observation excluded: SPO2",
            "critical alert",
        ]
        summary, remaining = aggregate_future_warnings(warnings)

        assert "2 项" in summary
        assert len(remaining) == 2
        assert "data quality issue" in remaining
        assert "critical alert" in remaining


# ============================================================================
# 模板测试
# ============================================================================


class TestTemplates:
    """模板测试。"""

    def test_future_observation_summary_template(self) -> None:
        """未来观测摘要模板格式正确。"""
        assert "{count}" in FUTURE_OBSERVATION_SUMMARY_TEMPLATE
        result = FUTURE_OBSERVATION_SUMMARY_TEMPLATE.format(count=5)
        assert "5 项" in result
        assert "已从本次评估中排除" in result
