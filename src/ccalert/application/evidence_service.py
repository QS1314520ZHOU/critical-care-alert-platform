"""Evidence & Research 应用服务。

职责：
- 循证记录 CRUD
- 科研数据集管理
- 数据导出请求管理
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from ..domain.commands import uuid_hex
from ..domain.evidence import (
    DataExportFormat,
    DataExportRequest,
    DataExportStatus,
    EvidenceRecord,
    EvidenceRecordStatus,
    EvidenceSource,
    ResearchDataset,
    ResearchDatasetStatus,
)


class EvidenceService:
    """循证与科研服务。"""

    def __init__(
        self,
        evidence_repo: Any,
        dataset_repo: Any,
        export_repo: Any,
    ) -> None:
        self._evidence_repo = evidence_repo
        self._dataset_repo = dataset_repo
        self._export_repo = export_repo

    # ------------------------------------------------------------------
    # Evidence Record CRUD
    # ------------------------------------------------------------------

    async def create_evidence_record(
        self,
        organization_id: str,
        title: str,
        source_type: str,
        source_ref: str = "",
        clinical_question: str = "",
        recommendation: str = "",
        strength_of_evidence: str = "",
        created_by: str = "",
    ) -> EvidenceRecord:
        now = datetime.now(UTC)
        record = EvidenceRecord(
            evidence_id=f"evd-{uuid_hex()[:12]}",
            organization_id=organization_id,
            title=title,
            source_type=EvidenceSource(source_type),
            source_ref=source_ref,
            clinical_question=clinical_question,
            recommendation=recommendation,
            strength_of_evidence=strength_of_evidence,
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        await self._evidence_repo.save(record)
        return record

    async def get_evidence_record(self, organization_id: str, evidence_id: str) -> EvidenceRecord | None:
        return await self._evidence_repo.find_by_id(organization_id, evidence_id)

    async def list_evidence_records(
        self,
        organization_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[EvidenceRecord], int]:
        record_status = EvidenceRecordStatus(status) if status else None
        return await self._evidence_repo.list_by_organization(
            organization_id=organization_id,
            status=record_status,
            limit=limit,
            offset=offset,
        )

    async def update_evidence_record(
        self,
        organization_id: str,
        evidence_id: str,
        title: str | None = None,
        clinical_question: str | None = None,
        recommendation: str | None = None,
        strength_of_evidence: str | None = None,
        expected_version: int | None = None,
    ) -> EvidenceRecord | None:
        record = await self._evidence_repo.find_by_id(organization_id, evidence_id)
        if record is None:
            return None
        if expected_version is not None and record.version_num != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {record.version_num}")
        record = record.update_content(
            title=title,
            clinical_question=clinical_question,
            recommendation=recommendation,
            strength_of_evidence=strength_of_evidence,
        )
        await self._evidence_repo.save(record)
        return record

    async def publish_evidence(
        self,
        organization_id: str,
        evidence_id: str,
        expected_version: int | None = None,
    ) -> EvidenceRecord | None:
        record = await self._evidence_repo.find_by_id(organization_id, evidence_id)
        if record is None:
            return None
        if expected_version is not None and record.version_num != expected_version:
            raise VersionConflictError(f"版本冲突: 期望 {expected_version}，实际 {record.version_num}")
        record = record.publish()
        await self._evidence_repo.save(record)
        return record

    async def archive_evidence(
        self,
        organization_id: str,
        evidence_id: str,
    ) -> EvidenceRecord | None:
        record = await self._evidence_repo.find_by_id(organization_id, evidence_id)
        if record is None:
            return None
        record = record.archive()
        await self._evidence_repo.save(record)
        return record

    async def delete_evidence_record(self, organization_id: str, evidence_id: str) -> bool:
        return await self._evidence_repo.delete(organization_id, evidence_id)

    # ------------------------------------------------------------------
    # Research Dataset CRUD
    # ------------------------------------------------------------------

    async def create_dataset(
        self,
        organization_id: str,
        name: str,
        description: str = "",
        criteria: dict[str, Any] | None = None,
        created_by: str = "",
    ) -> ResearchDataset:
        now = datetime.now(UTC)
        dataset = ResearchDataset(
            dataset_id=f"rds-{uuid_hex()[:12]}",
            organization_id=organization_id,
            name=name,
            description=description,
            criteria=criteria or {},
            created_by=created_by,
            created_at=now,
            updated_at=now,
        )
        await self._dataset_repo.save(dataset)
        return dataset

    async def get_dataset(self, organization_id: str, dataset_id: str) -> ResearchDataset | None:
        return await self._dataset_repo.find_by_id(organization_id, dataset_id)

    async def list_datasets(
        self,
        organization_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ResearchDataset], int]:
        ds_status = ResearchDatasetStatus(status) if status else None
        return await self._dataset_repo.list_by_organization(
            organization_id=organization_id,
            status=ds_status,
            limit=limit,
            offset=offset,
        )

    async def prepare_dataset(
        self,
        organization_id: str,
        dataset_id: str,
        patient_count: int = 0,
    ) -> ResearchDataset | None:
        dataset = await self._dataset_repo.find_by_id(organization_id, dataset_id)
        if dataset is None:
            return None
        dataset = dataset.mark_ready(patient_count)
        await self._dataset_repo.save(dataset)
        return dataset

    async def delete_dataset(self, organization_id: str, dataset_id: str) -> bool:
        return await self._dataset_repo.delete(organization_id, dataset_id)

    # ------------------------------------------------------------------
    # Data Export Request
    # ------------------------------------------------------------------

    async def create_export_request(
        self,
        organization_id: str,
        dataset_id: str,
        format: str,
        include_fields: list[str] | None = None,
        filters: dict[str, Any] | None = None,
        requested_by: str = "",
    ) -> DataExportRequest:
        now = datetime.now(UTC)
        req = DataExportRequest(
            export_id=f"exp-{uuid_hex()[:12]}",
            organization_id=organization_id,
            dataset_id=dataset_id,
            format=DataExportFormat(format),
            include_fields=include_fields or [],
            filters=filters or {},
            requested_by=requested_by,
            created_at=now,
        )
        await self._export_repo.save(req)
        return req

    async def get_export_request(self, organization_id: str, export_id: str) -> DataExportRequest | None:
        return await self._export_repo.find_by_id(organization_id, export_id)

    async def list_export_requests(
        self,
        organization_id: str,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DataExportRequest], int]:
        exp_status = DataExportStatus(status) if status else None
        return await self._export_repo.list_by_organization(
            organization_id=organization_id,
            status=exp_status,
            limit=limit,
            offset=offset,
        )

    async def process_export(
        self,
        organization_id: str,
        export_id: str,
    ) -> DataExportRequest | None:
        req = await self._export_repo.find_by_id(organization_id, export_id)
        if req is None:
            return None
        req = req.start_processing()
        await self._export_repo.save(req)
        return req

    async def complete_export(
        self,
        organization_id: str,
        export_id: str,
        file_path: str = "",
        file_size: int = 0,
    ) -> DataExportRequest | None:
        req = await self._export_repo.find_by_id(organization_id, export_id)
        if req is None:
            return None
        req = req.complete(file_path, file_size)
        await self._export_repo.save(req)
        return req

    async def fail_export(
        self,
        organization_id: str,
        export_id: str,
        error_message: str,
    ) -> DataExportRequest | None:
        req = await self._export_repo.find_by_id(organization_id, export_id)
        if req is None:
            return None
        req = req.fail(error_message)
        await self._export_repo.save(req)
        return req


class VersionConflictError(Exception):
    """版本冲突错误。"""
