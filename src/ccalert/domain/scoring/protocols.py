"""评分引擎协议。"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from ..observation import Observation
from .score_result import ScoreResult
from .window_spec import ScoreWindowSpec


@runtime_checkable
class ScoreCalculator(Protocol):
    """评分计算器。

    必须是纯函数：相同输入必定得到相同输出。
    不得访问数据库，不得调用 now()。
    """

    @property
    def score_name(self) -> str: ...

    @property
    def rulepack_version(self) -> str: ...

    def calculate(
        self,
        observations: list[Observation],
        *,
        evaluation_time: datetime,
        window_spec: ScoreWindowSpec,
        patient_weight_kg: float | None = None,
    ) -> ScoreResult:
        """计算评分。

        Args:
            observations: 已构建好的 Observation 列表
            evaluation_time: 评估时刻（必须 timezone-aware）
            window_spec: 时间窗规格
            patient_weight_kg: 患者体重（用于剂量换算）

        Returns:
            ScoreResult 包含总分、分项、完整度、缺失项等

        注意：
        - 严禁使用 observed_at 晚于 evaluation_time 的数据
        - 超过 max_staleness 的值必须判定为缺失
        - 缺失策略由 window_spec 决定
        """
        ...
