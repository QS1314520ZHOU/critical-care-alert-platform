"""SOFA-2 缺失数据策略定义。

根据官方材料，缺失数据在不同场景（临床床旁 vs 研究分析）必须显式处理。
"""

from __future__ import annotations

import hashlib
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class MissingDataPolicy(StrEnum):
    """SOFA-2 缺失数据策略枚举。"""

    OFFICIAL_DAY1_NORMAL_IMPUTATION = "official_day1_normal_imputation"
    STRICT_PARTIAL = "strict_partial"
    COMPLETE_CASE = "complete_case"
    SEQUENTIAL_LOCF = "sequential_locf"


class MissingDataPolicyConfig(BaseModel):
    """缺失数据策略配置模型。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    policy: MissingDataPolicy
    day_number: int = 1
    icu_stay_start: str | None = None
    icu_stay_end: str | None = None

    @property
    def policy_id(self) -> str:
        return self.policy.value

    @property
    def policy_hash(self) -> str:
        content = f"{self.policy.value}:{self.day_number}:{self.icu_stay_start}:{self.icu_stay_end}"
        return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
