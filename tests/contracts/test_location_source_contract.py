"""LocationSource 端口契约测试。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ccalert.ports.location_source import LocationStay, LocationTimeline


class FakeLocationSource:
    async def get_location_timeline(self, org: str, fac: str, pid: str, enc: str) -> LocationTimeline:
        now = datetime.now(UTC)
        if pid == "p_partial":
            return LocationTimeline(
                patient_id=pid,
                encounter_id=enc,
                stays=[
                    LocationStay(
                        stay_id="s1",
                        organization_id=org,
                        facility_id=fac,
                        encounter_id=enc,
                        dept_code="ICU",
                        bed_code="B01",
                        start_at=now - timedelta(hours=2),
                        data_completeness="current_only",
                    )
                ],
                data_completeness="partial",
                missing_sources=["his_transfer_records"],
            )
        if pid == "p_full":
            return LocationTimeline(
                patient_id=pid,
                encounter_id=enc,
                stays=[
                    LocationStay(
                        stay_id="s1",
                        organization_id=org,
                        facility_id=fac,
                        encounter_id=enc,
                        dept_code="ED",
                        start_at=now - timedelta(days=2),
                        end_at=now - timedelta(days=1),
                        data_completeness="complete",
                    ),
                    LocationStay(
                        stay_id="s2",
                        organization_id=org,
                        facility_id=fac,
                        encounter_id=enc,
                        dept_code="ICU",
                        bed_code="B01",
                        start_at=now - timedelta(days=1),
                        data_completeness="complete",
                    ),
                ],
                data_completeness="complete",
            )
        return LocationTimeline(patient_id=pid, encounter_id=enc, stays=[], data_completeness="no_data")


class TestLocationSourceContract:
    @pytest.fixture
    def source(self) -> FakeLocationSource:
        return FakeLocationSource()

    @pytest.mark.asyncio
    async def test_current_only(self, source):
        tl = await source.get_location_timeline("org-1", "fac-1", "p_partial", "e1")
        assert len(tl.stays) == 1
        assert tl.data_completeness == "partial"

    @pytest.mark.asyncio
    async def test_full_timeline(self, source):
        tl = await source.get_location_timeline("org-1", "fac-1", "p_full", "e2")
        assert len(tl.stays) == 2
        assert tl.data_completeness == "complete"

    @pytest.mark.asyncio
    async def test_missing_sources_marked(self, source):
        tl = await source.get_location_timeline("org-1", "fac-1", "p_partial", "e1")
        assert "his_transfer_records" in tl.missing_sources

    @pytest.mark.asyncio
    async def test_no_fabricated_history(self, source):
        tl = await source.get_location_timeline("org-1", "fac-1", "p_partial", "e1")
        for stay in tl.stays:
            if stay.data_completeness == "current_only":
                assert stay.end_at is None

    @pytest.mark.asyncio
    async def test_empty_timeline(self, source):
        tl = await source.get_location_timeline("org-1", "fac-1", "p_unknown", "e_unknown")
        assert tl.stays == []

    @pytest.mark.asyncio
    async def test_result_frozen(self, source):
        from pydantic import ValidationError

        tl = await source.get_location_timeline("org-1", "fac-1", "p_full", "e2")
        with pytest.raises(ValidationError):
            tl.patient_id = "changed"  # type: ignore[misc]
