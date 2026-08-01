"""NEWS2 评分计算器。

National Early Warning Score 2。
基于 Royal College of Physicians 2017 版本。

rulepack_version: news2-1.0
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from ...observation import Observation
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

VERSION = "news2-1.0"

# 呼吸频率评分表
_RR_SCORES = [(0, 8, 3), (9, 11, 1), (12, 20, 0), (21, 24, 2), (25, 999, 3)]

# SpO2 评分表（Scale 1：非 COPD）
_SPO2_SCALE1_SCORES = [(0, 91, 3), (92, 93, 2), (94, 95, 1), (96, 100, 0)]

# SpO2 评分表（Scale 2：COPD）
_SPO2_SCALE2_SCORES = [(0, 83, 3), (84, 85, 2), (86, 87, 1), (88, 92, 0), (93, 94, 1), (95, 96, 2), (97, 100, 3)]

# 体温评分表
_TEMP_SCORES = [(0, 35.0, 3), (35.1, 36.0, 1), (36.1, 38.0, 0), (38.1, 39.0, 1), (39.1, 999.0, 2)]

# 收缩压评分表
_SBP_SCORES = [(0, 90, 3), (91, 100, 2), (101, 110, 1), (111, 219, 0), (220, 999, 3)]

# 心率评分表
_HR_SCORES = [(0, 40, 3), (41, 50, 1), (51, 90, 0), (91, 110, 1), (111, 130, 2), (131, 999, 3)]

# 意识水平评分
_CONSCIOUS_SCORES = {"alert": 0, "CVPU": 0, "confusion": 3, "voice": 3, "pain": 3, "unresponsive": 3}


def _lookup_score(value: float, table: Sequence[tuple[float, float, int]]) -> int:
    for low, high, score in table:
        if low <= value <= high:
            return score
    return 0


def _get_consciousness_score(value: str | float | None) -> int:
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        if value >= 15:
            return 0
        return 3
    text = str(value).strip().lower()
    if text in ("alert", "清醒", "oriented", "orientedx3", "orientedx4"):
        return 0
    if text in ("confusion", "confused", "意识模糊", "谵妄"):
        return 3
    if text in ("voice", "verbal", "对声音有反应"):
        return 3
    if text in ("pain", "对疼痛有反应"):
        return 3
    if text in ("unresponsive", "无反应"):
        return 3
    return 0


class NEWS2Calculator:
    """NEWS2 评分计算器。"""

    @property
    def score_name(self) -> str:
        return "NEWS2"

    @property
    def rulepack_version(self) -> str:
        return VERSION

    def calculate(
        self,
        observations: list[Observation],
        *,
        evaluation_time: datetime,
        window_spec: ScoreWindowSpec,
        patient_weight_kg: float | None = None,
        copd: bool = False,
        scale2: bool = False,
    ) -> ScoreResult:
        components: list[ScoreComponent] = []
        missing_items: list[str] = []
        data_quality_issues: list[str] = []

        # 按分项处理
        specs_by_name = {s.component_name: s for s in window_spec.components}

        # 呼吸频率
        rr_spec = specs_by_name.get("respiratory_rate")
        if rr_spec:
            rr_obs = self._get_latest_in_window(observations, ["param_resp", "RR"], rr_spec, evaluation_time)
            if rr_obs is not None and rr_obs.value_number is not None:
                score = _lookup_score(rr_obs.value_number, _RR_SCORES)
                components.append(make_component("respiratory_rate", rr_obs, float(score)))
            else:
                components.append(make_missing_component("respiratory_rate"))
                missing_items.append("respiratory_rate")

        # SpO2
        spo2_spec = specs_by_name.get("spo2")
        if spo2_spec:
            spo2_obs = self._get_latest_in_window(observations, ["param_spo2", "SpO2"], spo2_spec, evaluation_time)
            if spo2_obs is not None and spo2_obs.value_number is not None:
                use_scale2 = copd or scale2
                table = _SPO2_SCALE2_SCORES if use_scale2 else _SPO2_SCALE1_SCORES
                score = _lookup_score(spo2_obs.value_number, table)
                components.append(make_component("spo2", spo2_obs, float(score)))
            else:
                components.append(make_missing_component("spo2"))
                missing_items.append("spo2")

        # 是否吸氧
        o2_spec = specs_by_name.get("oxygen")
        if o2_spec:
            o2_obs = self._get_latest_in_window(
                observations, ["param_O2_flow", "oxygen_flow"], o2_spec, evaluation_time
            )
            if o2_obs is not None and o2_obs.value_number is not None and o2_obs.value_number > 0:
                components.append(make_component("oxygen", o2_obs, 2.0))
            elif o2_obs is not None:
                components.append(make_component("oxygen", o2_obs, 0.0))
            else:
                # 无记录按未吸氧处理（需配置）
                components.append(make_missing_component("oxygen"))
                missing_items.append("oxygen")

        # 体温
        temp_spec = specs_by_name.get("temperature")
        if temp_spec:
            temp_obs = self._get_latest_in_window(observations, ["param_T", "T"], temp_spec, evaluation_time)
            if temp_obs is not None and temp_obs.value_number is not None:
                score = _lookup_score(temp_obs.value_number, _TEMP_SCORES)
                components.append(make_component("temperature", temp_obs, float(score)))
            else:
                components.append(make_missing_component("temperature"))
                missing_items.append("temperature")

        # 收缩压
        sbp_spec = specs_by_name.get("systolic_bp")
        if sbp_spec:
            sbp_obs = self._get_latest_in_window(
                observations, ["param_nibp_s", "param_ibp_s", "SBP"], sbp_spec, evaluation_time
            )
            if sbp_obs is not None and sbp_obs.value_number is not None:
                score = _lookup_score(sbp_obs.value_number, _SBP_SCORES)
                components.append(make_component("systolic_bp", sbp_obs, float(score)))
            else:
                components.append(make_missing_component("systolic_bp"))
                missing_items.append("systolic_bp")

        # 心率
        hr_spec = specs_by_name.get("heart_rate")
        if hr_spec:
            hr_obs = self._get_latest_in_window(observations, ["param_HR", "HR"], hr_spec, evaluation_time)
            if hr_obs is not None and hr_obs.value_number is not None:
                score = _lookup_score(hr_obs.value_number, _HR_SCORES)
                components.append(make_component("heart_rate", hr_obs, float(score)))
            else:
                components.append(make_missing_component("heart_rate"))
                missing_items.append("heart_rate")

        # 意识水平
        consciousness_spec = specs_by_name.get("consciousness")
        if consciousness_spec:
            cons_obs = self._get_latest_in_window(
                observations, ["param_score_gcs_obs", "param_consciousness"], consciousness_spec, evaluation_time
            )
            if cons_obs is not None:
                score = _get_consciousness_score(cons_obs.value_number or cons_obs.value_text)
                components.append(make_component("consciousness", cons_obs, float(score)))
            else:
                components.append(make_missing_component("consciousness"))
                missing_items.append("consciousness")

        # 计算总分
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
            rulepack_version=VERSION,
            window_spec_id=window_spec.spec_id,
            evaluation_time=evaluation_time,
            total_score=total,
            result_status=result_status,
            completeness=completeness,
            components=components,
            missing_items=missing_items,
            data_quality_issues=data_quality_issues,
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
