"""RiskEvent 测试。"""

from datetime import datetime

import pytest
from pydantic import ValidationError

from ccalert.domain.enums import AlertDomain, AlertSeverity, Priority, RiskEventStatus
from ccalert.domain.risk_event import RiskEvent
from tests.conftest import utc_now


class TestRiskEventConstruction:
    def test_minimal(self):
        ts = utc_now()
        e = RiskEvent(
            event_id="evt-001",
            organization_id="org-1",
            facility_id="fac-1",
            patient_id="pat-1",
            encounter_id="enc-1",
            dept_code="ICU",
            bed_code="B01",
            deduplication_key="dedup-001",
            source_finding_id="find-001",
            event_type="vital_sign_high",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            status=RiskEventStatus.OPEN,
            rule_id="R-001",
            rule_version="1.0",
            first_detected_at=ts,
            last_evaluated_at=ts,
            created_at=ts,
            updated_at=ts,
        )
        assert e.event_id == "evt-001"
        assert e.version == 1
        assert e.status == RiskEventStatus.OPEN


class TestRiskEventValidation:
    def test_empty_event_id_rejected(self):
        ts = utc_now()
        with pytest.raises(ValidationError, match="不能为空"):
            RiskEvent(
                event_id="",
                organization_id="org-1",
                facility_id="fac-1",
                patient_id="pat-1",
                encounter_id="enc-1",
                dept_code="ICU",
                bed_code="B01",
                deduplication_key="d",
                source_finding_id="f",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.HIGH,
                priority=Priority.P1,
                status=RiskEventStatus.OPEN,
                rule_id="R",
                rule_version="1.0",
                first_detected_at=ts,
                last_evaluated_at=ts,
                created_at=ts,
                updated_at=ts,
            )

    def test_version_zero_rejected(self):
        ts = utc_now()
        with pytest.raises(ValidationError, match="version 必须 >= 1"):
            RiskEvent(
                event_id="evt-001",
                organization_id="org-1",
                facility_id="fac-1",
                patient_id="pat-1",
                encounter_id="enc-1",
                dept_code="ICU",
                bed_code="B01",
                deduplication_key="d",
                source_finding_id="f",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.HIGH,
                priority=Priority.P1,
                status=RiskEventStatus.OPEN,
                rule_id="R",
                rule_version="1.0",
                version=0,
                first_detected_at=ts,
                last_evaluated_at=ts,
                created_at=ts,
                updated_at=ts,
            )

    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            RiskEvent(
                event_id="evt-001",
                organization_id="org-1",
                facility_id="fac-1",
                patient_id="pat-1",
                encounter_id="enc-1",
                dept_code="ICU",
                bed_code="B01",
                deduplication_key="d",
                source_finding_id="f",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.HIGH,
                priority=Priority.P1,
                status=RiskEventStatus.OPEN,
                rule_id="R",
                rule_version="1.0",
                first_detected_at=datetime(2025, 1, 1),
                last_evaluated_at=datetime(2025, 1, 1),
                created_at=datetime(2025, 1, 1),
                updated_at=datetime(2025, 1, 1),
            )

    def test_extra_field_rejected(self):
        ts = utc_now()
        with pytest.raises(ValidationError):
            RiskEvent(
                event_id="evt-001",
                organization_id="org-1",
                facility_id="fac-1",
                patient_id="pat-1",
                encounter_id="enc-1",
                dept_code="ICU",
                bed_code="B01",
                deduplication_key="d",
                source_finding_id="f",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.HIGH,
                priority=Priority.P1,
                status=RiskEventStatus.OPEN,
                rule_id="R",
                rule_version="1.0",
                first_detected_at=ts,
                last_evaluated_at=ts,
                created_at=ts,
                updated_at=ts,
                bad_field="nope",  # type: ignore[arg-type]
            )

    def test_confidence_out_of_range_rejected(self):
        ts = utc_now()
        with pytest.raises(ValidationError, match="0~1"):
            RiskEvent(
                event_id="evt-001",
                organization_id="org-1",
                facility_id="fac-1",
                patient_id="pat-1",
                encounter_id="enc-1",
                dept_code="ICU",
                bed_code="B01",
                deduplication_key="d",
                source_finding_id="f",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.HIGH,
                priority=Priority.P1,
                status=RiskEventStatus.OPEN,
                rule_id="R",
                rule_version="1.0",
                confidence=1.5,
                first_detected_at=ts,
                last_evaluated_at=ts,
                created_at=ts,
                updated_at=ts,
            )


class TestRiskEventImmutability:
    def test_frozen_rejects_mutation(self):
        from tests.conftest import make_event

        e = make_event()
        with pytest.raises(ValidationError):
            e.status = RiskEventStatus.ACKNOWLEDGED  # type: ignore[misc]

    def test_model_copy_creates_new_instance(self):
        from tests.conftest import make_event

        e = make_event()
        e2 = e.model_copy(update={"status": RiskEventStatus.ACKNOWLEDGED, "version": 2})
        assert e.status == RiskEventStatus.OPEN
        assert e2.status == RiskEventStatus.ACKNOWLEDGED
        assert e2.version == 2
        assert e is not e2


class TestRiskEventJsonRoundTrip:
    def test_roundtrip(self):
        from tests.conftest import make_event

        e = make_event()
        data = e.model_dump_json()
        restored = RiskEvent.model_validate_json(data)
        assert restored.event_id == e.event_id
        assert restored.status == e.status
        assert restored.version == e.version
