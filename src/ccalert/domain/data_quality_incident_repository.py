"""数据质量事件 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .data_quality_incident import DataQualityIncident, IncidentStatus


class DataQualityIncidentRepository(Protocol):
    async def save(self, incident: DataQualityIncident) -> None: ...
    async def find_by_id(self, organization_id: str, incident_id: str) -> DataQualityIncident | None: ...
    async def list_by_organization(
        self,
        organization_id: str,
        status: IncidentStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DataQualityIncident], int]: ...
    async def delete(self, organization_id: str, incident_id: str) -> bool: ...
