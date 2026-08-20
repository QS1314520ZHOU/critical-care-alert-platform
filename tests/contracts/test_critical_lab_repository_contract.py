"""Contract tests for CriticalLabValueRepository and CriticalLabTimelineRepository.

Both Memory and PG implementations must satisfy these contracts.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from ccalert.domain.critical_lab import (
    CriticalLabFlag,
    CriticalLabSeverity,
    CriticalLabStatus,
    CriticalLabTimelineEntry,
    CriticalLabValue,
)
from ccalert.infra.memory_critical_lab_repository import (
    MemoryCriticalLabTimelineRepository,
    MemoryCriticalLabValueRepository,
)


def _make_value(
    value_id: str = "clv-001",
    org_id: str = "org-001",
    patient_id: str = "p-001",
    status: CriticalLabStatus = CriticalLabStatus.PENDING,
    severity: CriticalLabSeverity = CriticalLabSeverity.CRITICAL,
    dept_code: str = "ICU",
    version: int = 1,
) -> CriticalLabValue:
    now = datetime.now(UTC)
    return CriticalLabValue(
        value_id=value_id,
        organization_id=org_id,
        patient_id=patient_id,
        encounter_id="enc-001",
        test_item="K⁺ (钾离子)",
        result_value="6.8",
        flag=CriticalLabFlag.CRITICAL_HIGH,
        severity=severity,
        unit="mmol/L",
        reference_range="3.5-5.5",
        status=status,
        version=version,
        dept_code=dept_code,
        created_at=now,
        updated_at=now,
    )


def _make_timeline(
    entry_id: str = "tl-001",
    value_id: str = "clv-001",
    action: str = "created",
) -> CriticalLabTimelineEntry:
    return CriticalLabTimelineEntry(
        entry_id=entry_id,
        value_id=value_id,
        action=action,
        actor_id="system",
        timestamp=datetime.now(UTC),
        note="test",
    )


class TestCriticalLabValueRepositoryContract:
    """Contract tests for CriticalLabValueRepository."""

    @pytest.fixture()
    def repo(self) -> MemoryCriticalLabValueRepository:
        return MemoryCriticalLabValueRepository()

    async def test_save_and_find(self, repo: MemoryCriticalLabValueRepository) -> None:
        value = _make_value()
        await repo.save(value)
        found = await repo.find_by_id("clv-001", "org-001")
        assert found is not None
        assert found.value_id == "clv-001"
        assert found.test_item == "K⁺ (钾离子)"

    async def test_find_nonexistent(self, repo: MemoryCriticalLabValueRepository) -> None:
        found = await repo.find_by_id("nonexistent", "org-001")
        assert found is None

    async def test_find_wrong_org(self, repo: MemoryCriticalLabValueRepository) -> None:
        value = _make_value(org_id="org-001")
        await repo.save(value)
        found = await repo.find_by_id("clv-001", "org-002")
        assert found is None

    async def test_list_values(self, repo: MemoryCriticalLabValueRepository) -> None:
        for i in range(3):
            await repo.save(_make_value(value_id=f"clv-{i:03d}"))
        results = await repo.list_values("org-001")
        assert len(results) == 3

    async def test_list_filter_status(self, repo: MemoryCriticalLabValueRepository) -> None:
        await repo.save(_make_value(value_id="clv-001", status=CriticalLabStatus.PENDING))
        await repo.save(_make_value(value_id="clv-002", status=CriticalLabStatus.CLOSED))
        results = await repo.list_values("org-001", status=CriticalLabStatus.PENDING)
        assert len(results) == 1
        assert results[0].status == CriticalLabStatus.PENDING

    async def test_list_filter_severity(self, repo: MemoryCriticalLabValueRepository) -> None:
        await repo.save(_make_value(value_id="clv-001", severity=CriticalLabSeverity.CRITICAL))
        await repo.save(_make_value(value_id="clv-002", severity=CriticalLabSeverity.HIGH))
        results = await repo.list_values("org-001", severity="critical")
        assert len(results) == 1

    async def test_count(self, repo: MemoryCriticalLabValueRepository) -> None:
        for i in range(3):
            await repo.save(_make_value(value_id=f"clv-{i:03d}"))
        count = await repo.count("org-001")
        assert count == 3

    async def test_count_by_status(self, repo: MemoryCriticalLabValueRepository) -> None:
        await repo.save(_make_value(value_id="clv-001", status=CriticalLabStatus.PENDING))
        await repo.save(_make_value(value_id="clv-002", status=CriticalLabStatus.CLOSED))
        await repo.save(_make_value(value_id="clv-003", status=CriticalLabStatus.PENDING))
        counts = await repo.count_by_status("org-001")
        assert counts["pending"] == 2
        assert counts["closed"] == 1

    async def test_save_updates(self, repo: MemoryCriticalLabValueRepository) -> None:
        value = _make_value(version=1)
        await repo.save(value)
        updated = value.model_copy(update={"status": CriticalLabStatus.ACKNOWLEDGED, "version": 2})
        await repo.save(updated)
        found = await repo.find_by_id("clv-001", "org-001")
        assert found is not None
        assert found.status == CriticalLabStatus.ACKNOWLEDGED
        assert found.version == 2


class TestCriticalLabTimelineRepositoryContract:
    """Contract tests for CriticalLabTimelineRepository."""

    @pytest.fixture()
    def repo(self) -> MemoryCriticalLabTimelineRepository:
        return MemoryCriticalLabTimelineRepository()

    async def test_append_and_list(self, repo: MemoryCriticalLabTimelineRepository) -> None:
        await repo.append(_make_timeline(entry_id="tl-001", value_id="clv-001", action="created"))
        await repo.append(_make_timeline(entry_id="tl-002", value_id="clv-001", action="acknowledged"))
        await repo.append(_make_timeline(entry_id="tl-003", value_id="clv-002", action="created"))
        entries = await repo.list_by_value("clv-001")
        assert len(entries) == 2

    async def test_list_empty(self, repo: MemoryCriticalLabTimelineRepository) -> None:
        entries = await repo.list_by_value("nonexistent")
        assert entries == []
