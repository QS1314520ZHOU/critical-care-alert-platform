"""Tests for event generation policy."""

from datetime import UTC, datetime, timedelta

from tests.conftest import make_event

from ccalert.domain.enums import AlertSeverity, RiskEventStatus
from ccalert.domain.event_generation.event_generation_policy import (
    EventGenerationPolicy,
    EventGenerationPolicyConfig,
    _severity_order,
)


def _now() -> datetime:
    return datetime.now(UTC)


class TestEligibilityCheck:
    def test_complete_status_eligible(self):
        policy = EventGenerationPolicy()
        result = policy.check_eligibility(
            result_status="complete",
            total_score=10.0,
            severity=AlertSeverity.HIGH,
            data_quality_flags=[],
            evaluation_time=_now(),
            current_time=_now(),
        )
        assert result.eligible is True

    def test_partial_status_eligible(self):
        policy = EventGenerationPolicy()
        result = policy.check_eligibility(
            result_status="partial",
            total_score=8.0,
            severity=AlertSeverity.WARNING,
            data_quality_flags=[],
            evaluation_time=_now(),
            current_time=_now(),
        )
        assert result.eligible is True

    def test_insufficient_status_not_eligible(self):
        policy = EventGenerationPolicy()
        result = policy.check_eligibility(
            result_status="insufficient",
            total_score=None,
            severity=AlertSeverity.UNGRADED,
            data_quality_flags=[],
            evaluation_time=_now(),
            current_time=_now(),
        )
        assert result.eligible is False
        assert result.reason_code == "result_status_not_allowed"

    def test_total_score_none_blocked(self):
        policy = EventGenerationPolicy()
        result = policy.check_eligibility(
            result_status="complete",
            total_score=None,
            severity=AlertSeverity.HIGH,
            data_quality_flags=[],
            evaluation_time=_now(),
            current_time=_now(),
        )
        assert result.eligible is False
        assert result.reason_code == "total_score_none"

    def test_total_score_none_allowed_by_config(self):
        config = EventGenerationPolicyConfig(block_on_total_score_none=False)
        policy = EventGenerationPolicy(config)
        result = policy.check_eligibility(
            result_status="complete",
            total_score=None,
            severity=AlertSeverity.HIGH,
            data_quality_flags=[],
            evaluation_time=_now(),
            current_time=_now(),
        )
        assert result.eligible is True

    def test_ungraded_blocked(self):
        policy = EventGenerationPolicy()
        result = policy.check_eligibility(
            result_status="complete",
            total_score=0.0,
            severity=AlertSeverity.UNGRADED,
            data_quality_flags=[],
            evaluation_time=_now(),
            current_time=_now(),
        )
        assert result.eligible is False
        assert result.reason_code == "ungraded_finding"

    def test_blocking_dq_issue_blocked(self):
        policy = EventGenerationPolicy()
        result = policy.check_eligibility(
            result_status="complete",
            total_score=10.0,
            severity=AlertSeverity.HIGH,
            data_quality_flags=["patient_binding_suspected: monitor_01"],
            evaluation_time=_now(),
            current_time=_now(),
        )
        assert result.eligible is False
        assert result.reason_code == "blocked_by_data_quality"

    def test_non_blocking_dq_issue_allowed(self):
        policy = EventGenerationPolicy()
        result = policy.check_eligibility(
            result_status="complete",
            total_score=10.0,
            severity=AlertSeverity.HIGH,
            data_quality_flags=["stale_data: obs_001"],
            evaluation_time=_now(),
            current_time=_now(),
        )
        assert result.eligible is True

    def test_stale_finding_blocked(self):
        policy = EventGenerationPolicy()
        now = _now()
        old_time = now - timedelta(hours=25)
        result = policy.check_eligibility(
            result_status="complete",
            total_score=10.0,
            severity=AlertSeverity.HIGH,
            data_quality_flags=[],
            evaluation_time=old_time,
            current_time=now,
        )
        assert result.eligible is False
        assert result.reason_code == "stale_finding"

    def test_fresh_finding_allowed(self):
        policy = EventGenerationPolicy()
        now = _now()
        recent_time = now - timedelta(hours=1)
        result = policy.check_eligibility(
            result_status="complete",
            total_score=10.0,
            severity=AlertSeverity.HIGH,
            data_quality_flags=[],
            evaluation_time=recent_time,
            current_time=now,
        )
        assert result.eligible is True

    def test_rulepack_not_approved_blocked(self):
        policy = EventGenerationPolicy()
        result = policy.check_eligibility(
            result_status="complete",
            total_score=10.0,
            severity=AlertSeverity.HIGH,
            data_quality_flags=[],
            evaluation_time=_now(),
            current_time=_now(),
            rulepack_lifecycle_status="experimental",
            rulepack_approval_status="not_approved",
        )
        assert result.eligible is False
        assert result.reason_code == "rulepack_not_approved"


class TestCanReopen:
    def test_resolved_within_window_can_reopen(self):
        policy = EventGenerationPolicy()
        now = _now()
        event = make_event(status=RiskEventStatus.RESOLVED, now=now)
        event = event.model_copy(update={"last_evaluated_at": now - timedelta(hours=1)})
        result = policy.can_reopen(event, now)
        assert result.allowed is True

    def test_resolved_outside_window_cannot_reopen(self):
        policy = EventGenerationPolicy()
        now = _now()
        event = make_event(status=RiskEventStatus.RESOLVED, now=now)
        event = event.model_copy(update={"last_evaluated_at": now - timedelta(hours=73)})
        result = policy.can_reopen(event, now)
        assert result.allowed is False
        assert result.reason_code == "reopen_window_expired"

    def test_open_event_cannot_reopen(self):
        policy = EventGenerationPolicy()
        now = _now()
        event = make_event(status=RiskEventStatus.OPEN, now=now)
        result = policy.can_reopen(event, now)
        assert result.allowed is False

    def test_terminal_event_cannot_reopen(self):
        policy = EventGenerationPolicy()
        now = _now()
        event = make_event(status=RiskEventStatus.DISMISSED_FALSE_POSITIVE, now=now)
        result = policy.can_reopen(event, now)
        assert result.allowed is False

    def test_reopen_disabled_by_config(self):
        config = EventGenerationPolicyConfig(allow_reopen=False)
        policy = EventGenerationPolicy(config)
        now = _now()
        event = make_event(status=RiskEventStatus.RESOLVED, now=now)
        event = event.model_copy(update={"last_evaluated_at": now - timedelta(hours=1)})
        result = policy.can_reopen(event, now)
        assert result.allowed is False


class TestCanRefresh:
    def test_same_severity_can_refresh(self):
        policy = EventGenerationPolicy()
        assert policy.can_refresh(AlertSeverity.HIGH, AlertSeverity.HIGH) is True

    def test_higher_severity_can_refresh(self):
        policy = EventGenerationPolicy()
        assert policy.can_refresh(AlertSeverity.WARNING, AlertSeverity.HIGH) is True

    def test_lower_severity_cannot_refresh(self):
        policy = EventGenerationPolicy()
        assert policy.can_refresh(AlertSeverity.HIGH, AlertSeverity.WARNING) is False

    def test_refresh_disabled_by_config(self):
        config = EventGenerationPolicyConfig(allow_refresh=False)
        policy = EventGenerationPolicy(config)
        assert policy.can_refresh(AlertSeverity.HIGH, AlertSeverity.HIGH) is False


class TestCanEscalate:
    def test_higher_severity_can_escalate(self):
        policy = EventGenerationPolicy()
        assert policy.can_escalate(AlertSeverity.WARNING, AlertSeverity.HIGH) is True

    def test_same_severity_cannot_escalate(self):
        policy = EventGenerationPolicy()
        assert policy.can_escalate(AlertSeverity.HIGH, AlertSeverity.HIGH) is False

    def test_lower_severity_cannot_escalate(self):
        policy = EventGenerationPolicy()
        assert policy.can_escalate(AlertSeverity.HIGH, AlertSeverity.WARNING) is False

    def test_escalation_disabled_by_config(self):
        config = EventGenerationPolicyConfig(allow_escalation=False)
        policy = EventGenerationPolicy(config)
        assert policy.can_escalate(AlertSeverity.WARNING, AlertSeverity.HIGH) is False


class TestSeverityOrder:
    def test_ordering(self):
        assert _severity_order(AlertSeverity.UNGRADED) < _severity_order(AlertSeverity.INFO)
        assert _severity_order(AlertSeverity.INFO) < _severity_order(AlertSeverity.WARNING)
        assert _severity_order(AlertSeverity.WARNING) < _severity_order(AlertSeverity.HIGH)
        assert _severity_order(AlertSeverity.HIGH) < _severity_order(AlertSeverity.CRITICAL)
