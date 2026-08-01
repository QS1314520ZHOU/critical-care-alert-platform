"""用药数据只读端口协议。"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from ..domain.medication import MedicationAdministration, MedicationOrder


@runtime_checkable
class MedicationSource(Protocol):
    """用药数据只读源。"""

    async def get_orders(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        status: str | None = None,
        limit: int = 200,
    ) -> list[MedicationOrder]:
        """获取用药医嘱。

        时间窗语义：左开右闭 (since, until]。
        """
        ...

    async def get_administrations(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        drug_name: str | None = None,
        limit: int = 500,
    ) -> list[MedicationAdministration]:
        """获取用药执行记录。

        时间窗语义：左开右闭 (since, until]。
        """
        ...
