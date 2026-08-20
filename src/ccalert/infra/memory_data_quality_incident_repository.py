"""Memory 数据质量事件 Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.data_quality_incident import DataQualityIncident, IncidentStatus


class MemoryDataQualityIncidentRepository:
    def __init__(self) -> None:
        self._incidents: dict[str, DataQualityIncident] = {}

    async def save(self, incident: DataQualityIncident) -> None:
        self._incidents[f"{incident.organization_id}:{incident.incident_id}"] = incident

    async def find_by_id(self, organization_id: str, incident_id: str) -> DataQualityIncident | None:
        return self._incidents.get(f"{organization_id}:{incident_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: IncidentStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DataQualityIncident], int]:
        items = [
            i
            for i in self._incidents.values()
            if i.organization_id == organization_id and (status is None or i.status == status)
        ]
        items.sort(key=lambda i: i.detected_at, reverse=True)
        return items[offset : offset + limit], len(items)

    async def delete(self, organization_id: str, incident_id: str) -> bool:
        key = f"{organization_id}:{incident_id}"
        if key in self._incidents:
            del self._incidents[key]
            return True
        return False
