"""Contract tests for IcuTransferRepository implementations."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.commands import uuid_hex
from ccalert.domain.icu_transfer import (
    IcuTransferRequest,
    IcuTransferStatus,
    IcuTransferTimelineEntry,
    IcuTransferType,
)
from ccalert.infra.memory_icu_transfer_repository import (
    MemoryIcuTransferRepository,
    MemoryIcuTransferTimelineRepository,
)


def _make_request(
    transfer_id: str | None = None,
    org_id: str = "org-001",
    patient_id: str = "p-001",
    status: IcuTransferStatus = IcuTransferStatus.REQUESTED,
    target_icu_code: str = "MICU",
) -> IcuTransferRequest:
    now = datetime.now(UTC)
    return IcuTransferRequest(
        transfer_id=transfer_id or uuid_hex(),
        organization_id=org_id,
        facility_id="fac-001",
        patient_id=patient_id,
        encounter_id="e-001",
        transfer_type=IcuTransferType.EMERGENCY,
        reason="测试",
        target_icu_code=target_icu_code,
        status=status,
        requested_at=now,
        created_at=now,
        updated_at=now,
    )


class TestMemoryIcuTransferRepository:
    @pytest.fixture
    def repo(self) -> MemoryIcuTransferRepository:
        return MemoryIcuTransferRepository()

    async def test_save_and_find(self, repo: MemoryIcuTransferRepository) -> None:
        req = _make_request(transfer_id="t-001")
        await repo.save(req)
        found = await repo.find_by_id("t-001", "org-001")
        assert found is not None
        assert found.transfer_id == "t-001"

    async def test_find_nonexistent(self, repo: MemoryIcuTransferRepository) -> None:
        assert await repo.find_by_id("nope", "org-001") is None

    async def test_find_wrong_org(self, repo: MemoryIcuTransferRepository) -> None:
        await repo.save(_make_request(transfer_id="t-001", org_id="org-001"))
        assert await repo.find_by_id("t-001", "org-002") is None

    async def test_list_active_excludes_terminal(self, repo: MemoryIcuTransferRepository) -> None:
        await repo.save(_make_request(transfer_id="t-001", status=IcuTransferStatus.REQUESTED))
        await repo.save(_make_request(transfer_id="t-002", status=IcuTransferStatus.ADMITTED))
        await repo.save(_make_request(transfer_id="t-003", status=IcuTransferStatus.REJECTED))
        active = await repo.list_active("org-001")
        assert len(active) == 1
        assert active[0].transfer_id == "t-001"

    async def test_list_active_org_isolation(self, repo: MemoryIcuTransferRepository) -> None:
        await repo.save(_make_request(transfer_id="t-001", org_id="org-001"))
        await repo.save(_make_request(transfer_id="t-002", org_id="org-002"))
        assert len(await repo.list_active("org-001")) == 1

    async def test_count_by_status(self, repo: MemoryIcuTransferRepository) -> None:
        await repo.save(_make_request(transfer_id="t-001", status=IcuTransferStatus.REQUESTED))
        await repo.save(_make_request(transfer_id="t-002", status=IcuTransferStatus.APPROVED))
        counts = await repo.count_by_status("org-001")
        assert counts.get("requested") == 1
        assert counts.get("approved") == 1


class TestMemoryIcuTransferTimelineRepository:
    @pytest.fixture
    def repo(self) -> MemoryIcuTransferTimelineRepository:
        return MemoryIcuTransferTimelineRepository()

    async def test_append_and_list(self, repo: MemoryIcuTransferTimelineRepository) -> None:
        await repo.append(
            IcuTransferTimelineEntry(
                entry_id=uuid_hex(),
                transfer_id="t-001",
                status=IcuTransferStatus.REQUESTED,
                timestamp=datetime.now(UTC),
            )
        )
        await repo.append(
            IcuTransferTimelineEntry(
                entry_id=uuid_hex(),
                transfer_id="t-001",
                status=IcuTransferStatus.APPROVED,
                timestamp=datetime.now(UTC),
            )
        )
        entries = await repo.list_by_transfer("t-001")
        assert len(entries) == 2

    async def test_list_empty(self, repo: MemoryIcuTransferTimelineRepository) -> None:
        assert await repo.list_by_transfer("nope") == []
