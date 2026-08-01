"""设备数据只读端口协议。"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from ..domain.device import DeviceBinding
from ..domain.observation import Observation


@runtime_checkable
class DeviceSource(Protocol):
    """设备数据只读源。"""

    async def get_device_bindings(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        *,
        device_type: str | None = None,
        active_only: bool = True,
        limit: int = 50,
    ) -> list[DeviceBinding]:
        """获取设备绑定记录。

        Args:
            active_only: True 时只返回 unbind_time 为空的记录
        """
        ...

    async def get_device_observations(
        self,
        organization_id: str,
        facility_id: str,
        device_id: str,
        *,
        codes: list[str] | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 2000,
    ) -> list[Observation]:
        """按设备 ID 获取设备参数观测值。"""
        ...
