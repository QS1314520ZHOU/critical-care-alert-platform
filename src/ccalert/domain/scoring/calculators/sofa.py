"""SOFA 评分计算器。

Sequential Organ Failure Assessment。
采用 24 小时窗口内最差值。

rulepack_version: sofa-1.0
"""

from __future__ import annotations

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

VERSION = "sofa-1.0"


def _pao2_fio2_score(pao2: float, fio2: float) -> float:
    """PaO2/FiO2 评分。"""
    ratio = pao2 / fio2 if fio2 > 0 else 0
    if ratio >= 400:
        return 0
    elif ratio < 400:
        return 1
    elif ratio < 300:
        return 2
    elif ratio < 200:
        return 3
    else:
        return 4


def _platelets_score(plat: float) -> float:
    """血小板评分（×10^3/μL）。"""
    if plat >= 150:
        return 0
    elif plat < 150:
        return 1
    elif plat < 100:
        return 2
    elif plat < 50:
        return 3
    else:
        return 4


def _bilirubin_score(bili: float) -> float:
    """胆红素评分（μmol/L）。"""
    if bili < 20:
        return 0
    elif bili < 33:
        return 1
    elif bili < 102:
        return 2
    elif bili < 204:
        return 3
    else:
        return 4


def _vasopressor_score(dose: float) -> float:
    """升压药评分（μg/kg/min）。"""
    if dose <= 0:
        return 0
    elif dose < 0.1:
        return 1
    elif dose < 0.2:
        return 2
    elif dose < 0.5:
        return 3
    else:
        return 4


def _gcs_score(gcs: float) -> float:
    """GCS 评分。"""
    if gcs >= 15:
        return 0
    elif gcs >= 13:
        return 1
    elif gcs >= 10:
        return 2
    elif gcs >= 6:
        return 3
    else:
        return 4


def _creatinine_score(crea: float) -> float:
    """肌酐评分（μmol/L）。"""
    if crea < 110:
        return 0
    elif crea < 171:
        return 1
    elif crea < 300:
        return 2
    elif crea < 440:
        return 3
    else:
        return 4


class SOFACalculator:
    """SOFA 评分计算器。"""

    @property
    def score_name(self) -> str:
        return "SOFA"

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
    ) -> ScoreResult:
        components: list[ScoreComponent] = []
        missing_items: list[str] = []
        data_quality_issues: list[str] = []
        specs_by_name = {s.component_name: s for s in window_spec.components}

        # 1. 氧合：PaO2/FiO2
        pao2_spec = specs_by_name.get("pao2_fio2")
        if pao2_spec:
            pao2_obs = self._get_worst_in_window(
                observations, ["param_PaO2", "PaO2"], pao2_spec, evaluation_time, reverse=True
            )
            fio2_obs = self._get_worst_in_window(
                observations, ["param_FiO2", "FiO2"], pao2_spec, evaluation_time, reverse=True
            )
            if pao2_obs and fio2_obs and pao2_obs.value_number and fio2_obs.value_number:
                # 检查配对时间间隔
                time_diff = (
                    abs((pao2_obs.observed_at - fio2_obs.observed_at).total_seconds())
                    if pao2_obs.observed_at and fio2_obs.observed_at
                    else float("inf")
                )
                if time_diff > 1800:  # 30 分钟
                    components.append(make_missing_component("pao2_fio2"))
                    missing_items.append("pao2_fio2")
                    data_quality_issues.append("PaO2与FiO2时间间隔超过30分钟")
                else:
                    score = _pao2_fio2_score(pao2_obs.value_number, fio2_obs.value_number)
                    components.append(make_component("pao2_fio2", pao2_obs, score))
            else:
                components.append(make_missing_component("pao2_fio2"))
                missing_items.append("pao2_fio2")

        # 2. 血小板
        plt_spec = specs_by_name.get("platelets")
        if plt_spec:
            plt_obs = self._get_worst_in_window(
                observations, ["PLT", "platelets"], plt_spec, evaluation_time, reverse=True
            )
            if plt_obs and plt_obs.value_number is not None:
                score = _platelets_score(plt_obs.value_number)
                components.append(make_component("platelets", plt_obs, score))
            else:
                components.append(make_missing_component("platelets"))
                missing_items.append("platelets")

        # 3. 胆红素
        bili_spec = specs_by_name.get("bilirubin")
        if bili_spec:
            bili_obs = self._get_worst_in_window(
                observations, ["TBIL", "bilirubin"], bili_spec, evaluation_time, reverse=False
            )
            if bili_obs and bili_obs.value_number is not None:
                score = _bilirubin_score(bili_obs.value_number)
                components.append(make_component("bilirubin", bili_obs, score))
            else:
                components.append(make_missing_component("bilirubin"))
                missing_items.append("bilirubin")

        # 4. 循环：升压药剂量（需要外部提供，这里从 observations 中查找标记）
        # 实际使用时需要 MedicationAdministration，这里简化处理
        vasopressor_spec = specs_by_name.get("vasopressor")
        if vasopressor_spec:
            # 查找标记为 vasopressor 的 observation
            vp_obs = self._get_latest(
                observations, ["vasopressor_dose", "norepinephrine_dose"], vasopressor_spec, evaluation_time
            )
            if vp_obs and vp_obs.value_number is not None:
                dose_ug_kg_min = vp_obs.value_number
                if patient_weight_kg and patient_weight_kg > 0:
                    # 如果原始单位不是 μg/kg/min，需要换算
                    dose_ug_kg_min = vp_obs.value_number  # 假设已标准化
                score = _vasopressor_score(dose_ug_kg_min)
                components.append(make_component("vasopressor", vp_obs, score))
            else:
                from ...enums import ObservationCategory

                default_obs = Observation(
                    category=ObservationCategory.VITAL_SIGN,
                    code="vasopressor_dose",
                    display_name="vasopressor",
                    value_number=0.0,
                    unit="ug/kg/min",
                    observed_at=evaluation_time,
                )
                components.append(make_component("vasopressor", vp_obs or default_obs, 0.0))

        # 5. GCS
        gcs_spec = specs_by_name.get("gcs")
        if gcs_spec:
            gcs_obs = self._get_worst_in_window(
                observations, ["param_score_gcs_obs", "gcsScore", "GCS"], gcs_spec, evaluation_time, reverse=True
            )
            if gcs_obs and gcs_obs.value_number is not None:
                score = _gcs_score(gcs_obs.value_number)
                components.append(make_component("gcs", gcs_obs, score))
            else:
                components.append(make_missing_component("gcs"))
                missing_items.append("gcs")

        # 6. 肾脏：肌酐
        crea_spec = specs_by_name.get("creatinine")
        if crea_spec:
            crea_obs = self._get_worst_in_window(
                observations, ["CREA", "creatinine"], crea_spec, evaluation_time, reverse=False
            )
            if crea_obs and crea_obs.value_number is not None:
                score = _creatinine_score(crea_obs.value_number)
                components.append(make_component("creatinine", crea_obs, score))
            else:
                components.append(make_missing_component("creatinine"))
                missing_items.append("creatinine")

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

    def _get_latest(
        self, observations: list[Observation], codes: list[str], spec: WindowSpec, evaluation_time: datetime
    ) -> Observation | None:
        filtered = filter_by_code(observations, codes)
        in_window = filter_in_window(filtered, spec, evaluation_time)
        latest = get_latest(in_window)
        if latest and is_stale(latest, spec.max_staleness, evaluation_time):
            return None
        return latest

    def _get_worst_in_window(
        self,
        observations: list[Observation],
        codes: list[str],
        spec: WindowSpec,
        evaluation_time: datetime,
        *,
        reverse: bool = False,
    ) -> Observation | None:
        filtered = filter_by_code(observations, codes)
        in_window = filter_in_window(filtered, spec, evaluation_time)
        valid = [o for o in in_window if o.value_number is not None]
        if not valid:
            return None
        if reverse:
            worst = min(valid, key=lambda o: o.value_number or 0.0)
        else:
            worst = max(valid, key=lambda o: o.value_number or 0.0)
        if is_stale(worst, spec.max_staleness, evaluation_time):
            return None
        return worst
