"""Tests for severity mapping policy."""

from datetime import UTC, datetime

from ccalert.domain.enums import AlertDomain, AlertSeverity, Priority
from ccalert.domain.event_generation.severity_mapping_policy import (
    FakeSeverityMappingPolicy,
    PassThroughSeverityMappingPolicy,
    RulepackMetadataSeverityMappingPolicy,
)
from ccalert.domain.risk_finding import RiskFinding


def _finding(
    *,
    severity: AlertSeverity = AlertSeverity.HIGH,
    priority: Priority = Priority.P1,
    score_value: float | None = None,
    score_name: str | None = None,
) -> RiskFinding:
    return RiskFinding(
        finding_id="f1",
        rule_id="RULE-001",
        rule_version="1.0",
        scanner_name="test",
        event_type="sofa_high",
        event_domain=AlertDomain.CLINICAL_RISK,
        severity=severity,
        priority=priority,
        score_value=score_value,
        score_name=score_name,
        risk_window_hours=4.0,
        generated_at=datetime.now(UTC),
    )


class TestPassThroughSeverityMappingPolicy:
    def test_graded_finding_passes_through(self):
        policy = PassThroughSeverityMappingPolicy()
        finding = _finding(severity=AlertSeverity.HIGH, priority=Priority.P1)
        result = policy.map_severity(finding)
        assert result.mapped is True
        assert result.severity == AlertSeverity.HIGH
        assert result.priority == Priority.P1

    def test_ungraded_finding_not_mapped(self):
        policy = PassThroughSeverityMappingPolicy()
        finding = _finding(severity=AlertSeverity.UNGRADED, priority=Priority.P3)
        result = policy.map_severity(finding)
        assert result.mapped is False
        assert result.severity == AlertSeverity.UNGRADED
        assert "UNGRADED" in result.reason

    def test_critical_finding_passes_through(self):
        policy = PassThroughSeverityMappingPolicy()
        finding = _finding(severity=AlertSeverity.CRITICAL, priority=Priority.P0)
        result = policy.map_severity(finding)
        assert result.mapped is True
        assert result.severity == AlertSeverity.CRITICAL
        assert result.priority == Priority.P0

    def test_info_finding_passes_through(self):
        policy = PassThroughSeverityMappingPolicy()
        finding = _finding(severity=AlertSeverity.INFO, priority=Priority.P3)
        result = policy.map_severity(finding)
        assert result.mapped is True
        assert result.severity == AlertSeverity.INFO


class TestRulepackMetadataSeverityMappingPolicy:
    def test_graded_finding_uses_existing_severity(self):
        policy = RulepackMetadataSeverityMappingPolicy()
        finding = _finding(severity=AlertSeverity.HIGH, priority=Priority.P1)
        result = policy.map_severity(finding)
        assert result.mapped is True
        assert result.severity == AlertSeverity.HIGH

    def test_ungraded_with_no_score_not_mapped(self):
        policy = RulepackMetadataSeverityMappingPolicy()
        finding = _finding(severity=AlertSeverity.UNGRADED, score_value=None)
        result = policy.map_severity(finding)
        assert result.mapped is False

    def test_ungraded_with_score_no_thresholds_not_mapped(self):
        policy = RulepackMetadataSeverityMappingPolicy()
        finding = _finding(
            severity=AlertSeverity.UNGRADED,
            score_value=10.0,
            score_name="sofa",
        )
        result = policy.map_severity(finding)
        assert result.mapped is False

    def test_score_meets_threshold_mapped(self):
        policy = RulepackMetadataSeverityMappingPolicy(
            severity_thresholds={
                "sofa": [
                    (6, AlertSeverity.WARNING),
                    (9, AlertSeverity.HIGH),
                    (12, AlertSeverity.CRITICAL),
                ]
            },
        )
        finding = _finding(
            severity=AlertSeverity.UNGRADED,
            score_value=10.0,
            score_name="sofa",
        )
        result = policy.map_severity(finding)
        assert result.mapped is True
        assert result.severity == AlertSeverity.HIGH
        assert result.priority == Priority.P1

    def test_score_below_threshold_not_mapped(self):
        policy = RulepackMetadataSeverityMappingPolicy(
            severity_thresholds={"sofa": [(6, AlertSeverity.WARNING)]},
        )
        finding = _finding(
            severity=AlertSeverity.UNGRADED,
            score_value=3.0,
            score_name="sofa",
        )
        result = policy.map_severity(finding)
        assert result.mapped is False

    def test_priority_mapped_from_severity(self):
        policy = RulepackMetadataSeverityMappingPolicy(
            severity_thresholds={"sofa": [(6, AlertSeverity.WARNING)]},
            priority_map={AlertSeverity.WARNING: Priority.P2},
        )
        finding = _finding(
            severity=AlertSeverity.UNGRADED,
            score_value=8.0,
            score_name="sofa",
        )
        result = policy.map_severity(finding)
        assert result.mapped is True
        assert result.priority == Priority.P2


class TestFakeSeverityMappingPolicy:
    def test_ungraded_mapped_to_override(self):
        """Test-only: maps UNGRADED to configured override."""
        policy = FakeSeverityMappingPolicy(
            override_severity=AlertSeverity.WARNING,
            override_priority=Priority.P2,
        )
        finding = _finding(severity=AlertSeverity.UNGRADED)
        result = policy.map_severity(finding)
        assert result.mapped is True
        assert result.severity == AlertSeverity.WARNING
        assert result.priority == Priority.P2

    def test_graded_finding_passes_through(self):
        policy = FakeSeverityMappingPolicy()
        finding = _finding(severity=AlertSeverity.HIGH, priority=Priority.P1)
        result = policy.map_severity(finding)
        assert result.mapped is True
        assert result.severity == AlertSeverity.HIGH
        assert result.priority == Priority.P1
