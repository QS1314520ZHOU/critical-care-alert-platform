"""多组织/多院区数据隔离测试。"""

import pytest

from ccalert.infra.memory_repository import MemoryRiskEventRepository
from tests.conftest import make_event


@pytest.fixture
def repo() -> MemoryRiskEventRepository:
    return MemoryRiskEventRepository()


class TestMultiFacilityIsolation:
    @pytest.mark.asyncio
    async def test_same_patient_different_org_isolated(self, repo):
        """同 patient_id 不同 organization_id 视为不同患者。"""
        e1 = make_event(event_id="e1", organization_id="org-A", patient_id="pat-shared")
        e2 = make_event(
            event_id="e2",
            organization_id="org-B",
            patient_id="pat-shared",
            deduplication_key="dedup-001",
        )
        await repo.save(e1, expected_version=0)
        await repo.save(e2, expected_version=0)

        result_a = await repo.find_active_by_patient("org-A", "pat-shared")
        assert len(result_a) == 1
        assert result_a[0].organization_id == "org-A"

        result_b = await repo.find_active_by_patient("org-B", "pat-shared")
        assert len(result_b) == 1
        assert result_b[0].organization_id == "org-B"

    @pytest.mark.asyncio
    async def test_same_org_different_facility_filter(self, repo):
        """同 organization_id 不同 facility_id 可按 facility 过滤。"""
        e1 = make_event(event_id="e1", facility_id="fac-main")
        e2 = make_event(event_id="e2", deduplication_key="d2", facility_id="fac-branch")
        await repo.save(e1, expected_version=0)
        await repo.save(e2, expected_version=0)

        main = await repo.list_active("org-1", facility_id="fac-main")
        assert len(main) == 1
        assert main[0].facility_id == "fac-main"

        branch = await repo.list_active("org-1", facility_id="fac-branch")
        assert len(branch) == 1
        assert branch[0].facility_id == "fac-branch"

    @pytest.mark.asyncio
    async def test_dedup_key_isolated_by_org(self, repo):
        """deduplication_key 隔离：不同 org 下相同 key 互不冲突。"""
        e1 = make_event(event_id="e1", organization_id="org-A")
        e2 = make_event(event_id="e2", organization_id="org-B", deduplication_key="dedup-001")
        r1 = await repo.save(e1, expected_version=0)
        r2 = await repo.save(e2, expected_version=0)
        assert r1 == "e1"
        assert r2 == "e2"

    @pytest.mark.asyncio
    async def test_encounter_query_isolated(self, repo):
        """find_by_encounter 按 organization_id 隔离。"""
        e1 = make_event(event_id="e1", organization_id="org-A", encounter_id="enc-shared")
        e2 = make_event(
            event_id="e2",
            organization_id="org-B",
            encounter_id="enc-shared",
            deduplication_key="d2",
        )
        await repo.save(e1, expected_version=0)
        await repo.save(e2, expected_version=0)

        r_a = await repo.find_by_encounter("org-A", "enc-shared")
        assert len(r_a) == 1
        r_b = await repo.find_by_encounter("org-B", "enc-shared")
        assert len(r_b) == 1
