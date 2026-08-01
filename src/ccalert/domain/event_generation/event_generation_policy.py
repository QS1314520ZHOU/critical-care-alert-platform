"""Event generation policy: determines if a RiskFinding qualifies for event generation.

All thresholds and windows come from configuration, not hardcoded values.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from ..enums import AlertSeverity, RiskEventStatus
from ..risk_event import RiskEvent


@dataclass(frozen=True)
class EventGenerationPolicyConfig:
    """Configuration for event generation policy.

    All time windows and thresholds are configurable.
    """

    # Result statuses that allow event generation
    allowed_result_statuses: frozenset[str] = frozenset({"complete", "partial"})

    # Whether total_score=None blocks event generation
    block_on_total_score_none: bool = True

    # Whether UNGRADED findings block event generation
    block_on_ungraded: bool = True

    # Whether blocking DQ issues block event generation
    block_on_blocking_dq: bool = True

    # Patterns that indicate blocking DQ issues
    blocking_dq_patterns: frozenset[str] = frozenset(
        {
            "patient_binding_suspected",
            "source_unavailable",
            "scope_mismatch",
        }
    )

    # Reopen window: how long after resolution can an event be reopened
    reopen_window_hours: float = 72.0

    # Stale finding threshold: how old can a finding be before it's considered stale
    stale_finding_hours: float = 24.0

    # Whether to allow refresh of existing events
    allow_refresh: bool = True

    # Whether to allow severity escalation
    allow_escalation: bool = True

    # Whether to allow reopen of resolved events
    allow_reopen: bool = True

    # Whether rulepack must be approved for production
    require_approved_rulepack: bool = True

    # Allowed rulepack lifecycle statuses
    allowed_lifecycle_statuses: frozenset[str] = frozenset({"production"})

    # Required clinical approval statuses
    allowed_approval_statuses: frozenset[str] = frozenset({"approved"})


class EventGenerationPolicy:
    """Determines if a RiskFinding qualifies for RiskEvent generation.

    All decisions are based on configuration, not hardcoded values.
    """

    def __init__(self, config: EventGenerationPolicyConfig | None = None) -> None:
        self._config = config or EventGenerationPolicyConfig()

    @property
    def config(self) -> EventGenerationPolicyConfig:
        return self._config

    def check_eligibility(
        self,
        *,
        result_status: str,
        total_score: float | None,
        severity: AlertSeverity,
        data_quality_flags: list[str],
        evaluation_time: datetime,
        current_time: datetime,
        finding_type: str = "",
        rulepack_approved: bool = True,
        rulepack_lifecycle_status: str = "production",
        rulepack_approval_status: str = "approved",
    ) -> EligibilityResult:
        """Check if a finding qualifies for event generation.

        Returns EligibilityResult with eligible=True if all checks pass,
        or eligible=False with the first blocking reason.
        """
        cfg = self._config

        # Check result status
        if result_status not in cfg.allowed_result_statuses:
            return EligibilityResult(
                eligible=False,
                reason=f"result_status '{result_status}' not in allowed statuses",
                reason_code="result_status_not_allowed",
            )

        # Check total_score=None
        if cfg.block_on_total_score_none and total_score is None:
            return EligibilityResult(
                eligible=False,
                reason="total_score is None; must not be interpreted as low risk",
                reason_code="total_score_none",
            )

        # Check UNGRADED
        if cfg.block_on_ungraded and severity == AlertSeverity.UNGRADED:
            return EligibilityResult(
                eligible=False,
                reason="UNGRADED findings cannot generate events",
                reason_code="ungraded_finding",
            )

        # Check blocking DQ issues
        if cfg.block_on_blocking_dq:
            for flag in data_quality_flags:
                for pattern in cfg.blocking_dq_patterns:
                    if pattern in flag.lower():
                        return EligibilityResult(
                            eligible=False,
                            reason=f"blocking data quality issue: {flag}",
                            reason_code="blocked_by_data_quality",
                        )

        # Check stale finding
        if cfg.stale_finding_hours > 0:
            age = current_time - evaluation_time
            if age > timedelta(hours=cfg.stale_finding_hours):
                age_hours = age.total_seconds() / 3600
                return EligibilityResult(
                    eligible=False,
                    reason=f"finding is {age_hours:.1f}h old, exceeds {cfg.stale_finding_hours}h threshold",
                    reason_code="stale_finding",
                )

        # Check rulepack approval (if required)
        if cfg.require_approved_rulepack:
            if rulepack_lifecycle_status not in cfg.allowed_lifecycle_statuses:
                return EligibilityResult(
                    eligible=False,
                    reason=f"rulepack lifecycle_status '{rulepack_lifecycle_status}' not in allowed statuses",
                    reason_code="rulepack_not_approved",
                )
            if rulepack_approval_status not in cfg.allowed_approval_statuses:
                return EligibilityResult(
                    eligible=False,
                    reason=f"rulepack approval_status '{rulepack_approval_status}' not approved",
                    reason_code="rulepack_not_approved",
                )

        return EligibilityResult(eligible=True)

    def can_reopen(
        self,
        event: RiskEvent,
        current_time: datetime,
    ) -> ReopenEligibility:
        """Check if a resolved event can be reopened.

        Returns ReopenEligibility with allowed=True if reopen is permitted.
        """
        cfg = self._config

        if not cfg.allow_reopen:
            return ReopenEligibility(allowed=False, reason="reopen is disabled by policy")

        if event.status != RiskEventStatus.RESOLVED:
            return ReopenEligibility(
                allowed=False,
                reason=f"event status '{event.status.value}' is not RESOLVED",
            )

        # Check reopen window
        if cfg.reopen_window_hours > 0:
            time_since_resolution = current_time - event.last_evaluated_at
            if time_since_resolution > timedelta(hours=cfg.reopen_window_hours):
                elapsed_hours = time_since_resolution.total_seconds() / 3600
                return ReopenEligibility(
                    allowed=False,
                    reason=f"reopen window expired: {elapsed_hours:.1f}h > {cfg.reopen_window_hours}h",
                    reason_code="reopen_window_expired",
                )

        return ReopenEligibility(allowed=True)

    def can_refresh(self, current_severity: AlertSeverity, new_severity: AlertSeverity) -> bool:
        """Check if a refresh is allowed (no severity downgrade)."""
        if not self._config.allow_refresh:
            return False
        # Refresh is allowed when new severity is not higher (that's escalation)
        # and not lower (no downgrade)
        return _severity_order(new_severity) >= _severity_order(current_severity)

    def can_escalate(self, current_severity: AlertSeverity, new_severity: AlertSeverity) -> bool:
        """Check if escalation is allowed (severity must increase)."""
        if not self._config.allow_escalation:
            return False
        return _severity_order(new_severity) > _severity_order(current_severity)


@dataclass(frozen=True)
class EligibilityResult:
    """Result of eligibility check."""

    eligible: bool
    reason: str = ""
    reason_code: str = ""


@dataclass(frozen=True)
class ReopenEligibility:
    """Result of reopen eligibility check."""

    allowed: bool
    reason: str = ""
    reason_code: str = ""


def _severity_order(severity: AlertSeverity) -> int:
    """Return numeric order for severity comparison."""
    order = {
        AlertSeverity.UNGRADED: 0,
        AlertSeverity.INFO: 1,
        AlertSeverity.WARNING: 2,
        AlertSeverity.HIGH: 3,
        AlertSeverity.CRITICAL: 4,
    }
    return order.get(severity, 0)
