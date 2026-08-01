"""观察值数据只读端口协议。"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from ..domain.enums import ObservationCategory
from ..domain.observation import Observation


@runtime_checkable
class ObservationSource(Protocol):
    """观察值数据只读源。"""

    async def get_observations(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        *,
        category: ObservationCategory | None = None,
        codes: list[str] | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 500,
    ) -> list[Observation]:
        """按时间窗获取 Observation。

        时间窗语义：左开右闭 (since, until]。
        since 和 until 必须为 timezone-aware。

        Args:
            category: 按类别过滤
            codes: 按本地代码过滤
            since: 起始时间（不含）
            until: 结束时间（含）
            limit: 最大返回数量，必须 > 0 且 <= 2000
        """
        ...

    async def get_latest_observation(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        *,
        code: str,
    ) -> Observation | None:
        """获取指定代码的最新一条 Observation。"""
        ...
