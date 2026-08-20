"""Evidence & Research Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .evidence import (
    DataExportRequest,
    DataExportStatus,
    EvidenceRecord,
    EvidenceRecordStatus,
    ResearchDataset,
    ResearchDatasetStatus,
)


class EvidenceRecordRepository(Protocol):
    """循证记录 Repository 接口。"""

    async def save(self, record: EvidenceRecord) -> None: ...

    async def find_by_id(self, organization_id: str, evidence_id: str) -> EvidenceRecord | None: ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: EvidenceRecordStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[EvidenceRecord], int]: ...

    async def delete(self, organization_id: str, evidence_id: str) -> bool: ...


class ResearchDatasetRepository(Protocol):
    """科研数据集 Repository 接口。"""

    async def save(self, dataset: ResearchDataset) -> None: ...

    async def find_by_id(self, organization_id: str, dataset_id: str) -> ResearchDataset | None: ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: ResearchDatasetStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[ResearchDataset], int]: ...

    async def delete(self, organization_id: str, dataset_id: str) -> bool: ...


class DataExportRequestRepository(Protocol):
    """数据导出请求 Repository 接口。"""

    async def save(self, request: DataExportRequest) -> None: ...

    async def find_by_id(self, organization_id: str, export_id: str) -> DataExportRequest | None: ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: DataExportStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DataExportRequest], int]: ...
