"""患者数据只读端口协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..domain.patient_context import PatientContext


@runtime_checkable
class PatientSource(Protocol):
    """患者数据只读源。不得出现 pymongo/MongoDB 类型。"""

    async def get_patient(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
    ) -> PatientContext:
        """按患者标识获取患者基本信息。

        Args:
            organization_id: 组织标识
            facility_id: 院区标识
            patient_id: 患者标识

        Raises:
            IdentityResolutionError: 患者不存在或标识无法解析
            SourceUnavailableError: 数据源不可用
        """
        ...

    async def list_active_patients(
        self,
        organization_id: str,
        facility_id: str,
        *,
        dept_code: str | None = None,
        limit: int = 200,
        offset: int = 0,
    ) -> list[PatientContext]:
        """获取当前在院患者列表。

        Args:
            limit: 最大返回数量，必须 > 0 且 <= 500
            offset: 分页偏移

        Returns:
            患者上下文列表，按入住时间倒序
        """
        ...
