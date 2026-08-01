"""NEWS2 评分计算器。

National Early Warning Score 2。
基于 Royal College of Physicians 2017 版本。

所有阈值来自 rulepack，calculator 不拥有临床阈值。
rulepack_version: news2-1.0
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from ...observation import Observation
from ..rulepacks.loaded_rulepack import LoadedRulepack
from ..score_result import ScoreComponent, ScoreResult
from ..window_spec import ScoreWindowSpec, WindowSpec
from .common import (
    filter_by_code,
    filter_in_window,
    get_latest,
    is_stale,
    make_component,
    make_missing_component,
)

# 默认阈值表（当未提供 rulepack 时使用）
_RR_DEFAULTS: list[tuple[float, float, int]] = [
    (0, 8, 3),
    (9, 11, 1),
    (12, 20, 0),
    (21, 24, 2),
    (25, 999, 3),
]
_SPO2_SCALE1_DEFAULTS: list[tuple[float, float, int]] = [
    (0, 91, 3),
    (92, 93, 2),
    (94, 95, 1),
    (96, 100, 0),
]
_SPO2_SCALE2_DEFAULTS: list[tuple[float, float, int]] = [
    (0, 83, 3),
    (84, 85, 2),
    (86, 87, 1),
    (88, 92, 0),
    (93, 94, 1),
    (95, 96, 2),
    (97, 100, 3),
]
_TEMP_DEFAULTS: list[tuple[float, float, int]] = [
    (0, 35.0, 3),
    (35.1, 36.0, 1),
    (36.1, 38.0, 0),
    (38.1, 39.0, 1),
    (39.1, 999, 2),
]
_SBP_DEFAULTS: list[tuple[float, float, int]] = [
    (0, 90, 3),
    (91, 100, 2),
    (101, 110, 1),
    (111, 219, 0),
    (220, 999, 3),
]
_HR_DEFAULTS: list[tuple[float, float, int]] = [
    (0, 40, 3),
    (41, 50, 1),
    (51, 90, 0),
    (91, 110, 1),
    (111, 130, 2),
    (131, 999, 3),
]
_CONSCIOUSNESS_DEFAULTS: list[tuple[float, float, int]] = [
    (0, 0, 0),
    (1, 1, 1),
]
_O2_DEFAULTS: list[tuple[float, float, int]] = [
    (0, 0, 0),
    (0.01, 999, 2),
]

_DEFAULT_TABLES: dict[str, list[tuple[float, float, int]]] = {
    "respiratory_rate": _RR_DEFAULTS,
    "spo2_scale1": _SPO2_SCALE1_DEFAULTS,
    "spo2_scale2": _SPO2_SCALE2_DEFAULTS,
    "spo2": _SPO2_SCALE1_DEFAULTS,
    "supplemental_oxygen": _O2_DEFAULTS,
    "temperature": _TEMP_DEFAULTS,
    "systolic_bp": _SBP_DEFAULTS,
    "heart_rate": _HR_DEFAULTS,
    "consciousness": _CONSCIOUSNESS_DEFAULTS,
}


def _lookup_score(value: float, table: Sequence[tuple[float, float, int]]) -> int:
    """从阈值表查找分值。"""
    for low, high, score in table:
        if low <= value <= high:
            return score
    return 0


class NEWS2Calculator:
    """NEWS2 评分计算器。阈值来自 rulepack。"""

    def __init__(self, rulepack: LoadedRulepack | None = None) -> None:
        self._rulepack = rulepack

    @property
    def score_name(self) -> str:
        return self._rulepack.score_name if self._rulepack else "NEWS2"

    @property
    def rulepack_version(self) -> str:
        return self._rulepack.rulepack_version if self._rulepack else "news2-1.0"

    def _get_codes(self, component: str) -> list[str]:
        if self._rulepack:
            codes = self._rulepack.get_component_codes(component)
            if codes:
                return codes
        # 兜底默认代码（非阈值）
        defaults = {
            "respiratory_rate": ["param_resp", "RR"],
            "spo2_scale1": ["param_spo2", "SpO2"],
            "spo2_scale2": ["param_spo2", "SpO2"],
            "supplemental_oxygen": ["supplemental_oxygen", "oxygen_flow", "param_O2_flow"],
            "temperature": ["param_T", "T"],
            "systolic_bp": ["param_nibp_s", "param_ibp_s", "SBP"],
            "heart_rate": ["param_HR", "HR"],
            "consciousness": ["param_consciousness", "param_score_gcs_obs"],
        }
        return defaults.get(component, [])

    def _lookup(self, component: str, value: float) -> int | None:
        """从 rulepack 查找阈值分值，无 rulepack 时使用默认表。"""
        if self._rulepack:
            tl = self._rulepack.get_threshold_lookup(component)
            if tl:
                result = tl.lookup(value)
                if result is not None:
                    return result
        table = _DEFAULT_TABLES.get(component)
        if table:
            return _lookup_score(value, table)
        return None

    def calculate(
        self,
        observations: list[Observation],
        *,
        evaluation_time: datetime,
        window_spec: ScoreWindowSpec,
        patient_weight_kg: float | None = None,
        spo2_scale: int = 1,
    ) -> ScoreResult:
        components: list[ScoreComponent] = []
        missing_items: list[str] = []
        data_quality_issues: list[str] = []
        specs_by_name = {s.component_name: s for s in window_spec.components}

        # 呼吸频率
        rr_spec = specs_by_name.get("respiratory_rate")
        if rr_spec:
            rr_obs = self._get_latest_in_window(
                observations, self._get_codes("respiratory_rate"), rr_spec, evaluation_time
            )
            if rr_obs is not None and rr_obs.value_number is not None:
                score = self._lookup("respiratory_rate", rr_obs.value_number)
                if score is not None:
                    components.append(make_component("respiratory_rate", rr_obs, float(score)))
                else:
                    components.append(make_missing_component("respiratory_rate"))
                    missing_items.append("respiratory_rate")
            else:
                components.append(make_missing_component("respiratory_rate"))
                missing_items.append("respiratory_rate")

        # SpO2 - 根据 spo2_scale 选择
        spo2_component = f"spo2_scale{spo2_scale}"
        spo2_spec = specs_by_name.get("spo2") or specs_by_name.get(spo2_component)
        if spo2_spec:
            spo2_obs = self._get_latest_in_window(
                observations, self._get_codes(spo2_component), spo2_spec, evaluation_time
            )
            if spo2_obs is not None and spo2_obs.value_number is not None:
                score = self._lookup(spo2_component, spo2_obs.value_number)
                if score is not None:
                    components.append(make_component("spo2", spo2_obs, float(score)))
                else:
                    components.append(make_missing_component("spo2"))
                    missing_items.append("spo2")
            else:
                components.append(make_missing_component("spo2"))
                missing_items.append("spo2")

        # 补充氧
        o2_spec = specs_by_name.get("supplemental_oxygen")
        if o2_spec:
            o2_codes = self._get_codes("supplemental_oxygen")
            o2_obs = self._get_latest_in_window(observations, o2_codes, o2_spec, evaluation_time)
            if o2_obs is not None and o2_obs.value_number is not None:
                score = self._lookup("supplemental_oxygen", o2_obs.value_number)
                if score is not None:
                    components.append(make_component("supplemental_oxygen", o2_obs, float(score)))
                else:
                    components.append(make_component("supplemental_oxygen", o2_obs, 0.0))
            else:
                components.append(make_missing_component("supplemental_oxygen"))
                missing_items.append("supplemental_oxygen")

        # 体温
        temp_spec = specs_by_name.get("temperature")
        if temp_spec:
            temp_obs = self._get_latest_in_window(
                observations, self._get_codes("temperature"), temp_spec, evaluation_time
            )
            if temp_obs is not None and temp_obs.value_number is not None:
                score = self._lookup("temperature", temp_obs.value_number)
                if score is not None:
                    components.append(make_component("temperature", temp_obs, float(score)))
                else:
                    components.append(make_missing_component("temperature"))
                    missing_items.append("temperature")
            else:
                components.append(make_missing_component("temperature"))
                missing_items.append("temperature")

        # 收缩压
        sbp_spec = specs_by_name.get("systolic_bp")
        if sbp_spec:
            sbp_obs = self._get_latest_in_window(
                observations, self._get_codes("systolic_bp"), sbp_spec, evaluation_time
            )
            if sbp_obs is not None and sbp_obs.value_number is not None:
                score = self._lookup("systolic_bp", sbp_obs.value_number)
                if score is not None:
                    components.append(make_component("systolic_bp", sbp_obs, float(score)))
                else:
                    components.append(make_missing_component("systolic_bp"))
                    missing_items.append("systolic_bp")
            else:
                components.append(make_missing_component("systolic_bp"))
                missing_items.append("systolic_bp")

        # 心率
        hr_spec = specs_by_name.get("heart_rate")
        if hr_spec:
            hr_obs = self._get_latest_in_window(observations, self._get_codes("heart_rate"), hr_spec, evaluation_time)
            if hr_obs is not None and hr_obs.value_number is not None:
                score = self._lookup("heart_rate", hr_obs.value_number)
                if score is not None:
                    components.append(make_component("heart_rate", hr_obs, float(score)))
                else:
                    components.append(make_missing_component("heart_rate"))
                    missing_items.append("heart_rate")
            else:
                components.append(make_missing_component("heart_rate"))
                missing_items.append("heart_rate")

        # 意识水平
        consciousness_spec = specs_by_name.get("consciousness")
        if consciousness_spec:
            cons_obs = self._get_latest_in_window(
                observations, self._get_codes("consciousness"), consciousness_spec, evaluation_time
            )
            if cons_obs is not None:
                score = self._lookup(
                    "consciousness", 1.0 if cons_obs.value_number is not None and cons_obs.value_number < 15 else 0.0
                )
                if score is not None:
                    components.append(make_component("consciousness", cons_obs, float(score)))
                else:
                    components.append(make_missing_component("consciousness"))
                    missing_items.append("consciousness")
            else:
                components.append(make_missing_component("consciousness"))
                missing_items.append("consciousness")

        total = sum(c.score_points for c in components if not c.is_missing)
        present = [c for c in components if not c.is_missing]
        completeness = len(present) / len(components) if components else 0.0

        if completeness < 0.5:
            result_status = "insufficient"
        elif missing_items:
            result_status = "partial"
        else:
            result_status = "complete"

        return ScoreResult(
            score_name=self.score_name,
            score_variant=self._rulepack.config.score_variant if self._rulepack else "news2_2017",
            rulepack_id=self._rulepack.config.rulepack_id if self._rulepack else "news2-1.0",
            rulepack_version=self.rulepack_version,
            rulepack_content_hash=self._rulepack.content_hash if self._rulepack else "",
            reference_year=self._rulepack.config.reference_year if self._rulepack else 2017,
            clinical_approval_status=self._rulepack.config.clinical_approval_status
            if self._rulepack
            else "not_approved",
            lifecycle_status=self._rulepack.config.lifecycle_status if self._rulepack else "experimental",
            window_spec_id=window_spec.spec_id,
            evaluation_time=evaluation_time,
            total_score=total,
            result_status=result_status,
            completeness=completeness,
            components=components,
            missing_items=missing_items,
            data_quality_issues=data_quality_issues,
            content_hash=self._rulepack.content_hash if self._rulepack else "",
        )

    def _get_latest_in_window(
        self,
        observations: list[Observation],
        codes: list[str],
        spec: WindowSpec,
        evaluation_time: datetime,
    ) -> Observation | None:
        filtered = filter_by_code(observations, codes)
        in_window = filter_in_window(filtered, spec, evaluation_time)
        latest = get_latest(in_window)
        if latest and is_stale(latest, spec.max_staleness, evaluation_time):
            return None
        return latest
