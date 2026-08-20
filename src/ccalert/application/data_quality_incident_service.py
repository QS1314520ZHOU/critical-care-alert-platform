"""数据质量事件应用服务。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.data_quality_incident import (
    DataQualityIncident,
    IncidentSeverity,
    IncidentStatus,
    IncidentType,
)


class DataQualityIncidentService:
    def __init__(self, repo: Any) -> None:
        self._repo = repo

    async def create(
        self,
        organization_id: str,
        incident_type: str,
        severity: str = "medium",
        title: str = "",
        description: str = "",
        source_id: str = "",
        encounter_id: str = "",
        affected_code: str = "",
        detail: dict[str, Any] | None = None,
    ) -> DataQualityIncident:
        now = datetime.now(UTC)
        incident = DataQualityIncident(
            incident_id=f"dq-{uuid_hex()[:12]}",
            organization_id=organization_id,
            source_id=source_id,
            encounter_id=encounter_id,
            incident_type=IncidentType(incident_type),
            severity=IncidentSeverity(severity),
            title=title,
            description=description,
            affected_code=affected_code,
            detail=detail or {},
            detected_at=now,
            updated_at=now,
        )
        await self._repo.save(incident)
        return incident

    async def get(self, organization_id: str, incident_id: str) -> DataQualityIncident | None:
        return await self._repo.find_by_id(organization_id, incident_id)

    async def list(
        self,
        organization_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DataQualityIncident], int]:
        is_status = IncidentStatus(status) if status else None
        items, total = await self._repo.list_by_organization(organization_id, is_status, limit, offset)
        return list(items), total

    async def transition(
        self,
        organization_id: str,
        incident_id: str,
        new_status: str,
        root_cause: str = "",
        resolution: str = "",
    ) -> DataQualityIncident | None:
        incident = await self._repo.find_by_id(organization_id, incident_id)
        if incident is None:
            return None
        updated = incident.transition(
            IncidentStatus(new_status),
            root_cause=root_cause,
            resolution=resolution,
        )
        await self._repo.save(updated)
        return updated

    async def delete(self, organization_id: str, incident_id: str) -> bool:
        return await self._repo.delete(organization_id, incident_id)
