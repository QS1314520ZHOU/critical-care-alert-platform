"""Memory Evidence Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.evidence import (
    DataExportRequest,
    DataExportStatus,
    EvidenceRecord,
    EvidenceRecordStatus,
    ResearchDataset,
    ResearchDatasetStatus,
)


class MemoryEvidenceRecordRepository:
    """内存循证记录 Repository。"""

    def __init__(self) -> None:
        self._records: dict[str, EvidenceRecord] = {}

    async def save(self, record: EvidenceRecord) -> None:
        key = f"{record.organization_id}:{record.evidence_id}"
        self._records[key] = record

    async def find_by_id(self, organization_id: str, evidence_id: str) -> EvidenceRecord | None:
        return self._records.get(f"{organization_id}:{evidence_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: EvidenceRecordStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[EvidenceRecord], int]:
        items = [
            r
            for r in self._records.values()
            if r.organization_id == organization_id and (status is None or r.status == status)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, evidence_id: str) -> bool:
        key = f"{organization_id}:{evidence_id}"
        if key in self._records:
            del self._records[key]
            return True
        return False


class MemoryResearchDatasetRepository:
    """内存科研数据集 Repository。"""

    def __init__(self) -> None:
        self._datasets: dict[str, ResearchDataset] = {}

    async def save(self, dataset: ResearchDataset) -> None:
        key = f"{dataset.organization_id}:{dataset.dataset_id}"
        self._datasets[key] = dataset

    async def find_by_id(self, organization_id: str, dataset_id: str) -> ResearchDataset | None:
        return self._datasets.get(f"{organization_id}:{dataset_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: ResearchDatasetStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[ResearchDataset], int]:
        items = [
            d
            for d in self._datasets.values()
            if d.organization_id == organization_id and (status is None or d.status == status)
        ]
        items.sort(key=lambda d: d.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, dataset_id: str) -> bool:
        key = f"{organization_id}:{dataset_id}"
        if key in self._datasets:
            del self._datasets[key]
            return True
        return False


class MemoryDataExportRequestRepository:
    """内存数据导出请求 Repository。"""

    def __init__(self) -> None:
        self._requests: dict[str, DataExportRequest] = {}

    async def save(self, request: DataExportRequest) -> None:
        key = f"{request.organization_id}:{request.export_id}"
        self._requests[key] = request

    async def find_by_id(self, organization_id: str, export_id: str) -> DataExportRequest | None:
        return self._requests.get(f"{organization_id}:{export_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: DataExportStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[DataExportRequest], int]:
        items = [
            r
            for r in self._requests.values()
            if r.organization_id == organization_id and (status is None or r.status == status)
        ]
        items.sort(key=lambda r: r.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total
