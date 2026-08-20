"""Contract tests for TransferAssessmentRepository implementations."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.commands import uuid_hex
from ccalert.domain.transfer_assessment import (
    AssessmentStatus,
    TransferAssessment,
    TransferAssessmentTimelineEntry,
    TransferRiskLevel,
    TransferType,
)
from ccalert.infra.memory_transfer_assessment_repository import (
    MemoryTransferAssessmentRepository,
    MemoryTransferAssessmentTimelineRepository,
)


def _make_assessment(
    assessment_id: str | None = None,
    org_id: str = "org-001",
    patient_id: str = "p-001",
    status: AssessmentStatus = AssessmentStatus.DRAFT,
    total_score: int = 50,
) -> TransferAssessment:
    now = datetime.now(UTC)
    return TransferAssessment(
        assessment_id=assessment_id or uuid_hex(),
        organization_id=org_id,
        facility_id="fac-001",
        patient_id=patient_id,
        encounter_id="e-001",
        transfer_type=TransferType.INTRA_HOSPITAL,
        total_score=total_score,
        risk_level=TransferRiskLevel.LOW,
        is_transferable=True,
        status=status,
        created_at=now,
        updated_at=now,
    )


class TestMemoryTransferAssessmentRepository:
    @pytest.fixture
    def repo(self) -> MemoryTransferAssessmentRepository:
        return MemoryTransferAssessmentRepository()

    async def test_save_and_find(self, repo: MemoryTransferAssessmentRepository) -> None:
        a = _make_assessment(assessment_id="a-001")
        await repo.save(a)
        found = await repo.find_by_id("a-001", "org-001")
        assert found is not None
        assert found.assessment_id == "a-001"

    async def test_find_nonexistent(self, repo: MemoryTransferAssessmentRepository) -> None:
        assert await repo.find_by_id("nope", "org-001") is None

    async def test_list_by_patient(self, repo: MemoryTransferAssessmentRepository) -> None:
        await repo.save(_make_assessment(assessment_id="a-001", patient_id="p-001"))
        await repo.save(_make_assessment(assessment_id="a-002", patient_id="p-002"))
        await repo.save(_make_assessment(assessment_id="a-003", patient_id="p-001"))
        results = await repo.list_by_patient("org-001", "p-001")
        assert len(results) == 2

    async def test_list_pending_review(self, repo: MemoryTransferAssessmentRepository) -> None:
        await repo.save(_make_assessment(assessment_id="a-001", status=AssessmentStatus.SUBMITTED))
        await repo.save(_make_assessment(assessment_id="a-002", status=AssessmentStatus.DRAFT))
        await repo.save(_make_assessment(assessment_id="a-003", status=AssessmentStatus.SUBMITTED))
        results = await repo.list_pending_review("org-001")
        assert len(results) == 2

    async def test_count_by_status(self, repo: MemoryTransferAssessmentRepository) -> None:
        await repo.save(_make_assessment(assessment_id="a-001", status=AssessmentStatus.DRAFT))
        await repo.save(_make_assessment(assessment_id="a-002", status=AssessmentStatus.SUBMITTED))
        counts = await repo.count_by_status("org-001")
        assert counts.get("draft") == 1
        assert counts.get("submitted") == 1


class TestMemoryTransferAssessmentTimelineRepository:
    @pytest.fixture
    def repo(self) -> MemoryTransferAssessmentTimelineRepository:
        return MemoryTransferAssessmentTimelineRepository()

    async def test_append_and_list(self, repo: MemoryTransferAssessmentTimelineRepository) -> None:
        await repo.append(
            TransferAssessmentTimelineEntry(
                entry_id=uuid_hex(),
                assessment_id="a-001",
                status=AssessmentStatus.DRAFT,
                timestamp=datetime.now(UTC),
            )
        )
        entries = await repo.list_by_assessment("a-001")
        assert len(entries) == 1

    async def test_list_empty(self, repo: MemoryTransferAssessmentTimelineRepository) -> None:
        assert await repo.list_by_assessment("nope") == []
