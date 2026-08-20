"""Contract tests for ConsultationRepository implementations."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.commands import uuid_hex
from ccalert.domain.consultation import (
    ConsultationRequest,
    ConsultationSeverity,
    ConsultationStatus,
    ConsultationTimelineEntry,
    ConsultationType,
)
from ccalert.infra.memory_consultation_repository import (
    MemoryConsultationRepository,
    MemoryConsultationTimelineRepository,
)


def _make_request(
    consultation_id: str | None = None,
    org_id: str = "org-001",
    patient_id: str = "p-001",
    encounter_id: str = "e-001",
    status: ConsultationStatus = ConsultationStatus.PENDING,
    dept_code: str = "ER",
    target_dept: str = "ICU",
    severity: ConsultationSeverity = ConsultationSeverity.EMERGENCY,
) -> ConsultationRequest:
    now = datetime.now(UTC)
    return ConsultationRequest(
        consultation_id=consultation_id or uuid_hex(),
        organization_id=org_id,
        facility_id="fac-001",
        patient_id=patient_id,
        encounter_id=encounter_id,
        patient_name="测试患者",
        patient_age=65,
        patient_gender="男",
        bed_code="ICU-01",
        dept_code=dept_code,
        dept_name="急诊科",
        diagnosis="脓毒症",
        consultation_type=ConsultationType.CRITICAL,
        severity=severity,
        reason="测试会诊",
        requester_id="dr-001",
        requester_name="张医生",
        target_dept=target_dept,
        target_dept_name="重症医学科",
        status=status,
        requested_at=now,
        created_at=now,
        updated_at=now,
    )


def _make_timeline_entry(
    entry_id: str | None = None,
    consultation_id: str = "c-001",
    status: ConsultationStatus = ConsultationStatus.PENDING,
) -> ConsultationTimelineEntry:
    return ConsultationTimelineEntry(
        entry_id=entry_id or uuid_hex(),
        consultation_id=consultation_id,
        status=status,
        timestamp=datetime.now(UTC),
        note=f"状态: {status.value}",
    )


class TestMemoryConsultationRepository:
    """Contract tests for MemoryConsultationRepository."""

    @pytest.fixture
    def repo(self) -> MemoryConsultationRepository:
        return MemoryConsultationRepository()

    async def test_save_and_find_by_id(self, repo: MemoryConsultationRepository) -> None:
        req = _make_request(consultation_id="c-001")
        await repo.save(req)
        found = await repo.find_by_id("c-001", "org-001")
        assert found is not None
        assert found.consultation_id == "c-001"
        assert found.status == ConsultationStatus.PENDING

    async def test_find_nonexistent_returns_none(self, repo: MemoryConsultationRepository) -> None:
        found = await repo.find_by_id("nonexistent", "org-001")
        assert found is None

    async def test_find_by_id_wrong_org_returns_none(self, repo: MemoryConsultationRepository) -> None:
        req = _make_request(consultation_id="c-001", org_id="org-001")
        await repo.save(req)
        found = await repo.find_by_id("c-001", "org-002")
        assert found is None

    async def test_save_updates_existing(self, repo: MemoryConsultationRepository) -> None:
        req = _make_request(consultation_id="c-001", status=ConsultationStatus.PENDING)
        await repo.save(req)
        updated = _make_request(consultation_id="c-001", status=ConsultationStatus.ACCEPTED)
        await repo.save(updated)
        found = await repo.find_by_id("c-001", "org-001")
        assert found is not None
        assert found.status == ConsultationStatus.ACCEPTED

    async def test_list_active_excludes_terminal(self, repo: MemoryConsultationRepository) -> None:
        await repo.save(_make_request(consultation_id="c-001", status=ConsultationStatus.PENDING))
        await repo.save(_make_request(consultation_id="c-002", status=ConsultationStatus.ACCEPTED))
        await repo.save(_make_request(consultation_id="c-003", status=ConsultationStatus.COMPLETED))
        await repo.save(_make_request(consultation_id="c-004", status=ConsultationStatus.REJECTED))
        await repo.save(_make_request(consultation_id="c-005", status=ConsultationStatus.CANCELLED))

        active = await repo.list_active("org-001")
        active_ids = {r.consultation_id for r in active}
        assert "c-001" in active_ids
        assert "c-002" in active_ids
        assert "c-003" not in active_ids
        assert "c-004" not in active_ids
        assert "c-005" not in active_ids

    async def test_list_active_filter_by_target_dept(self, repo: MemoryConsultationRepository) -> None:
        await repo.save(_make_request(consultation_id="c-001", target_dept="ICU"))
        await repo.save(_make_request(consultation_id="c-002", target_dept="ER"))

        filtered = await repo.list_active("org-001", target_dept="ICU")
        assert len(filtered) == 1
        assert filtered[0].consultation_id == "c-001"

    async def test_list_active_filter_by_severity(self, repo: MemoryConsultationRepository) -> None:
        await repo.save(_make_request(consultation_id="c-001", severity=ConsultationSeverity.EMERGENCY))
        await repo.save(_make_request(consultation_id="c-002", severity=ConsultationSeverity.ROUTINE))

        filtered = await repo.list_active("org-001", severity="emergency")
        assert len(filtered) == 1
        assert filtered[0].consultation_id == "c-001"

    async def test_list_active_org_isolation(self, repo: MemoryConsultationRepository) -> None:
        await repo.save(_make_request(consultation_id="c-001", org_id="org-001"))
        await repo.save(_make_request(consultation_id="c-002", org_id="org-002"))

        org1 = await repo.list_active("org-001")
        assert len(org1) == 1
        assert org1[0].consultation_id == "c-001"

    async def test_list_by_patient(self, repo: MemoryConsultationRepository) -> None:
        await repo.save(_make_request(consultation_id="c-001", patient_id="p-001"))
        await repo.save(_make_request(consultation_id="c-002", patient_id="p-002"))
        await repo.save(_make_request(consultation_id="c-003", patient_id="p-001"))

        reqs = await repo.list_by_patient("org-001", "p-001")
        assert len(reqs) == 2

    async def test_list_by_event(self, repo: MemoryConsultationRepository) -> None:
        req = _make_request(consultation_id="c-001")
        req_data = req.model_dump(mode="python")
        req_data["event_id"] = "evt-001"
        await repo.save(ConsultationRequest.model_validate(req_data))

        req2 = _make_request(consultation_id="c-002")
        req2_data = req2.model_dump(mode="python")
        req2_data["event_id"] = "evt-002"
        await repo.save(ConsultationRequest.model_validate(req2_data))

        reqs = await repo.list_by_event("evt-001")
        assert len(reqs) == 1

    async def test_count_active(self, repo: MemoryConsultationRepository) -> None:
        await repo.save(_make_request(consultation_id="c-001", status=ConsultationStatus.PENDING))
        await repo.save(_make_request(consultation_id="c-002", status=ConsultationStatus.COMPLETED))
        count = await repo.count_active("org-001")
        assert count == 1

    async def test_count_by_status(self, repo: MemoryConsultationRepository) -> None:
        await repo.save(_make_request(consultation_id="c-001", status=ConsultationStatus.PENDING))
        await repo.save(_make_request(consultation_id="c-002", status=ConsultationStatus.PENDING))
        await repo.save(_make_request(consultation_id="c-003", status=ConsultationStatus.ACCEPTED))
        await repo.save(_make_request(consultation_id="c-004", status=ConsultationStatus.COMPLETED))

        counts = await repo.count_by_status("org-001")
        assert counts.get("pending") == 2
        assert counts.get("accepted") == 1
        assert counts.get("completed") == 1


class TestMemoryConsultationTimelineRepository:
    """Contract tests for MemoryConsultationTimelineRepository."""

    @pytest.fixture
    def repo(self) -> MemoryConsultationTimelineRepository:
        return MemoryConsultationTimelineRepository()

    async def test_append_and_list(self, repo: MemoryConsultationTimelineRepository) -> None:
        await repo.append(_make_timeline_entry(consultation_id="c-001", status=ConsultationStatus.PENDING))
        await repo.append(_make_timeline_entry(consultation_id="c-001", status=ConsultationStatus.ACCEPTED))
        await repo.append(_make_timeline_entry(consultation_id="c-002", status=ConsultationStatus.PENDING))

        entries = await repo.list_by_consultation("c-001")
        assert len(entries) == 2
        assert entries[0].status == ConsultationStatus.PENDING
        assert entries[1].status == ConsultationStatus.ACCEPTED

    async def test_list_empty_consultation(self, repo: MemoryConsultationTimelineRepository) -> None:
        entries = await repo.list_by_consultation("nonexistent")
        assert entries == []
