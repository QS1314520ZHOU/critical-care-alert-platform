"""Tests for RiskEvent factory."""

from datetime import UTC, datetime

from tests.conftest import make_event, utc_now

from ccalert.domain.enums import AlertDomain, AlertSeverity, Priority, RiskEventStatus
from ccalert.domain.event_generation.deduplication_policy import DeduplicationKeys
from ccalert.domain.event_generation.risk_event_factory import RiskEventFactory
from ccalert.domain.risk_finding import RiskFinding


def _finding(
    *,
    finding_id: str = "f1",
    severity: AlertSeverity = AlertSeverity.HIGH,
    priority: Priority = Priority.P1,
    score_value: float | None = 10.0,
) -> RiskFinding:
    return RiskFinding(
        finding_id=finding_id,
        rule_id="RULE-001",
        rule_version="1.0",
        scanner_name="test",
        event_type="sofa_high",
        event_domain=AlertDomain.CLINICAL_RISK,
        severity=severity,
        priority=priority,
        score_value=score_value,
        risk_window_hours=4.0,
        generated_at=datetime.now(UTC),
    )


def _keys() -> DeduplicationKeys:
    return DeduplicationKeys(
        deduplication_key="dedup-abc123",
        episode_key="episode-xyz",
    )


class TestRiskEventFactoryCreate:
    def test_create_new_event(self):
        factory = RiskEventFactory()
        now = utc_now()
        finding = _finding()
        event = factory.create(
            finding=finding,
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            dept_code="ICU",
            bed_code="B01",
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            deduplication_keys=_keys(),
            evaluation_time=now,
            risk_score=10.0,
        )
        assert event.version == 1
        assert event.status == RiskEventStatus.OPEN
        assert event.severity == AlertSeverity.HIGH
        assert event.priority == Priority.P1
        assert event.organization_id == "org1"
        assert event.facility_id == "fac1"
        assert event.patient_id == "pat1"
        assert event.encounter_id == "enc1"
        assert event.source_finding_id == "f1"
        assert event.first_detected_at == now
        assert event.last_evaluated_at == now

    def test_create_preserves_evidence(self):
        factory = RiskEventFactory()
        now = utc_now()
        finding = _finding()
        event = factory.create(
            finding=finding,
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            dept_code="ICU",
            bed_code="B01",
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            deduplication_keys=_keys(),
            evaluation_time=now,
        )
        assert event.evidence == list(finding.evidence)
        assert event.missing_data == list(finding.missing_data)

    def test_create_with_custom_id_factory(self):
        factory = RiskEventFactory()
        now = utc_now()
        finding = _finding()
        event = factory.create(
            finding=finding,
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            dept_code="ICU",
            bed_code="B01",
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            deduplication_keys=_keys(),
            evaluation_time=now,
            id_factory=lambda: "custom-id-001",
        )
        assert event.event_id == "custom-id-001"

    def test_create_fills_dedup_keys(self):
        factory = RiskEventFactory()
        now = utc_now()
        finding = _finding()
        keys = _keys()
        event = factory.create(
            finding=finding,
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            dept_code="ICU",
            bed_code="B01",
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            deduplication_keys=keys,
            evaluation_time=now,
        )
        assert event.deduplication_key == keys.deduplication_key
        assert event.episode_key == keys.episode_key

    def test_create_fills_rulepack_hash(self):
        factory = RiskEventFactory()
        now = utc_now()
        finding = _finding()
        event = factory.create(
            finding=finding,
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            dept_code="ICU",
            bed_code="B01",
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            deduplication_keys=_keys(),
            evaluation_time=now,
            rulepack_hash="hash-abc123",
            input_snapshot_hash="snap-xyz",
        )
        assert event.model_id == "hash-abc123"
        assert event.model_version == "snap-xyz"


class TestRiskEventFactoryRefresh:
    def test_refresh_increments_version(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(version=1, now=now)
        finding = _finding()
        refreshed = factory.refresh(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert refreshed.version == 2

    def test_refresh_preserves_event_id(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(event_id="evt-keep", version=1, now=now)
        finding = _finding()
        refreshed = factory.refresh(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert refreshed.event_id == "evt-keep"

    def test_refresh_preserves_first_detected_at(self):
        factory = RiskEventFactory()
        now = utc_now()
        original_time = datetime(2025, 1, 1, tzinfo=UTC)
        existing = make_event(version=1, now=original_time)
        finding = _finding()
        refreshed = factory.refresh(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert refreshed.first_detected_at == original_time
        assert refreshed.last_evaluated_at == now

    def test_refresh_updates_evidence(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(version=1, now=now)
        finding = _finding()
        refreshed = factory.refresh(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert refreshed.evidence == list(finding.evidence)

    def test_refresh_updates_source_finding_id(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(version=1, source_finding_id="old-finding", now=now)
        finding = _finding(finding_id="new-finding")
        refreshed = factory.refresh(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert refreshed.source_finding_id == "new-finding"


class TestRiskEventFactoryEscalate:
    def test_escalate_increments_version(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(version=1, severity=AlertSeverity.WARNING, now=now)
        finding = _finding(severity=AlertSeverity.HIGH)
        escalated = factory.escalate(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert escalated.version == 2

    def test_escalate_updates_severity(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(version=1, severity=AlertSeverity.WARNING, now=now)
        finding = _finding(severity=AlertSeverity.CRITICAL)
        escalated = factory.escalate(
            existing,
            finding=finding,
            severity=AlertSeverity.CRITICAL,
            priority=Priority.P0,
            evaluation_time=now,
        )
        assert escalated.severity == AlertSeverity.CRITICAL
        assert escalated.priority == Priority.P0

    def test_escalate_preserves_first_detected_at(self):
        factory = RiskEventFactory()
        now = utc_now()
        original_time = datetime(2025, 1, 1, tzinfo=UTC)
        existing = make_event(version=1, severity=AlertSeverity.WARNING, now=original_time)
        finding = _finding(severity=AlertSeverity.HIGH)
        escalated = factory.escalate(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert escalated.first_detected_at == original_time
        assert escalated.last_evaluated_at == now


class TestRiskEventFactoryReopen:
    def test_reopen_sets_status_to_open(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(version=1, status=RiskEventStatus.RESOLVED, now=now)
        finding = _finding()
        reopened = factory.reopen(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert reopened.status == RiskEventStatus.OPEN

    def test_reopen_increments_version(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(version=3, status=RiskEventStatus.RESOLVED, now=now)
        finding = _finding()
        reopened = factory.reopen(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert reopened.version == 4

    def test_reopen_preserves_episode_tracking(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(
            version=1,
            status=RiskEventStatus.RESOLVED,
            deduplication_key="dedup-original",
            now=now,
        )
        finding = _finding()
        reopened = factory.reopen(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert reopened.deduplication_key == "dedup-original"

    def test_reopen_clears_next_review_at(self):
        factory = RiskEventFactory()
        now = utc_now()
        existing = make_event(
            version=1,
            status=RiskEventStatus.RESOLVED,
            now=now,
        )
        # Set next_review_at via model_copy
        existing = existing.model_copy(update={"next_review_at": now})
        finding = _finding()
        reopened = factory.reopen(
            existing,
            finding=finding,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            evaluation_time=now,
        )
        assert reopened.next_review_at is None
