"""RiskEventFactory 和 deduplication_key 测试。"""

from __future__ import annotations

import pytest

from ccalert.domain.commands import create_risk_event, make_deduplication_key
from ccalert.domain.enums import AlertDomain, AlertSeverity, Priority, RiskEventStatus
from ccalert.infra.memory_repository import MemoryRiskEventRepository


class TestDeduplicationKey:
    def test_same_fields_same_key(self):
        k1 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-001",
        )
        k2 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-001",
        )
        assert k1 == k2

    def test_different_org_different_key(self):
        k1 = make_deduplication_key(
            organization_id="org-A",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-001",
        )
        k2 = make_deduplication_key(
            organization_id="org-B",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-001",
        )
        assert k1 != k2

    def test_different_facility_different_key(self):
        k1 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-A",
            encounter_id="enc-1",
            rule_id="R-001",
        )
        k2 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-B",
            encounter_id="enc-1",
            rule_id="R-001",
        )
        assert k1 != k2

    def test_different_encounter_different_key(self):
        k1 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-A",
            rule_id="R-001",
        )
        k2 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-B",
            rule_id="R-001",
        )
        assert k1 != k2

    def test_different_rule_different_key(self):
        k1 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-001",
        )
        k2 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-002",
        )
        assert k1 != k2

    def test_different_episode_different_key(self):
        k1 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-001",
            episode_key="ep-1",
        )
        k2 = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-001",
            episode_key="ep-2",
        )
        assert k1 != k2


class TestCreateRiskEvent:
    def test_factory_generates_dedup_key(self):
        e = create_risk_event(
            organization_id="org-1",
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            dept_code="ICU",
            bed_code="B01",
            event_type="vital_sign_high",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            rule_id="R-001",
            rule_version="1.0",
            source_finding_id="find-001",
        )
        expected_key = make_deduplication_key(
            organization_id="org-1",
            facility_id="fac-1",
            encounter_id="enc-1",
            rule_id="R-001",
        )
        assert e.deduplication_key == expected_key
        assert e.version == 1
        assert e.status == RiskEventStatus.OPEN

    def test_factory_validates_all_fields(self):
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            create_risk_event(
                organization_id="",
                facility_id="fac-1",
                patient_id="pat-1",
                encounter_id="enc-1",
                dept_code="ICU",
                bed_code="B01",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.HIGH,
                priority=Priority.P1,
                rule_id="R",
                rule_version="1.0",
                source_finding_id="f",
            )

    def test_factory_rejects_naive_datetime(self):
        from datetime import datetime

        from pydantic import ValidationError

        with pytest.raises(ValidationError, match="timezone-aware"):
            create_risk_event(
                organization_id="org-1",
                facility_id="fac-1",
                patient_id="pat-1",
                encounter_id="enc-1",
                dept_code="ICU",
                bed_code="B01",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.HIGH,
                priority=Priority.P1,
                rule_id="R",
                rule_version="1.0",
                source_finding_id="f",
                now=datetime(2025, 1, 1),
            )


class TestDeduplicationIntegration:
    @pytest.mark.asyncio
    async def test_same_structured_fields_reject_duplicate(self):
        repo = MemoryRiskEventRepository()
        e1 = create_risk_event(
            organization_id="org-1",
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            dept_code="ICU",
            bed_code="B01",
            event_type="vital_sign_high",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            rule_id="R-001",
            rule_version="1.0",
            source_finding_id="find-001",
        )
        e2 = create_risk_event(
            organization_id="org-1",
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            dept_code="ICU",
            bed_code="B01",
            event_type="vital_sign_high",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            rule_id="R-001",
            rule_version="1.0",
            source_finding_id="find-002",
        )
        await repo.save(e1, expected_version=0)
        result = await repo.save(e2, expected_version=0)
        assert result == e1.event_id  # 返回已有

    @pytest.mark.asyncio
    async def test_different_org_same_fields_allowed(self):
        repo = MemoryRiskEventRepository()
        e1 = create_risk_event(
            organization_id="org-A",
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            dept_code="ICU",
            bed_code="B01",
            event_type="t",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            rule_id="R-001",
            rule_version="1.0",
            source_finding_id="f",
        )
        e2 = create_risk_event(
            organization_id="org-B",
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            dept_code="ICU",
            bed_code="B01",
            event_type="t",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            rule_id="R-001",
            rule_version="1.0",
            source_finding_id="f",
        )
        await repo.save(e1, expected_version=0)
        result = await repo.save(e2, expected_version=0)
        assert result == e2.event_id  # 不同 org，允许

    @pytest.mark.asyncio
    async def test_different_encounter_allowed(self):
        repo = MemoryRiskEventRepository()
        e1 = create_risk_event(
            organization_id="org-1",
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-A",
            dept_code="ICU",
            bed_code="B01",
            event_type="t",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            rule_id="R-001",
            rule_version="1.0",
            source_finding_id="f",
        )
        e2 = create_risk_event(
            organization_id="org-1",
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-B",
            dept_code="ICU",
            bed_code="B01",
            event_type="t",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            rule_id="R-001",
            rule_version="1.0",
            source_finding_id="f",
        )
        await repo.save(e1, expected_version=0)
        result = await repo.save(e2, expected_version=0)
        assert result == e2.event_id
