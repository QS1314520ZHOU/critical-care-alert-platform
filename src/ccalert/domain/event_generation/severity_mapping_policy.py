"""Severity mapping policy: maps RiskFinding to AlertSeverity and Priority.

This module does NOT contain hardcoded clinical thresholds.
All mappings come from injected configuration or rulepack metadata.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..enums import AlertSeverity, Priority
from ..risk_finding import RiskFinding


@dataclass(frozen=True)
class SeverityMappingResult:
    """Result of severity mapping."""

    severity: AlertSeverity
    priority: Priority
    mapped: bool = True
    reason: str = ""


class SeverityMappingPolicy(ABC):
    """Abstract policy for mapping RiskFinding → AlertSeverity + Priority.

    Implementations must:
    - NOT hardcode clinical score thresholds
    - Return UNGRADED when no approved mapping exists
    - NOT map total_score=None to 0
    - NOT interpret partial/insufficient as low risk
    """

    @abstractmethod
    def map_severity(self, finding: RiskFinding) -> SeverityMappingResult:
        """Map a RiskFinding to severity and priority.

        Returns SeverityMappingResult with mapped=False if no approved mapping exists.
        """
        ...


class PassThroughSeverityMappingPolicy(SeverityMappingPolicy):
    """Uses the severity and priority already set on the RiskFinding.

    This is the default policy for findings that come pre-graded from the
    evaluation service. If the finding is UNGRADED, it returns mapped=False.
    """

    def map_severity(self, finding: RiskFinding) -> SeverityMappingResult:
        if finding.severity == AlertSeverity.UNGRADED:
            return SeverityMappingResult(
                severity=AlertSeverity.UNGRADED,
                priority=finding.priority,
                mapped=False,
                reason="finding is UNGRADED; no approved severity mapping",
            )
        return SeverityMappingResult(
            severity=finding.severity,
            priority=finding.priority,
            mapped=True,
        )


class RulepackMetadataSeverityMappingPolicy(SeverityMappingPolicy):
    """Maps severity based on rulepack metadata thresholds.

    This policy reads thresholds from rulepack configuration rather than
    hardcoding them. If the rulepack doesn't provide thresholds, the finding
    stays UNGRADED.
    """

    def __init__(
        self,
        severity_thresholds: dict[str, list[tuple[float, AlertSeverity]]] | None = None,
        priority_map: dict[AlertSeverity, Priority] | None = None,
    ) -> None:
        """Initialize with threshold configuration.

        Args:
            severity_thresholds: Maps score_name to list of (threshold, severity) pairs.
                Example: {"sofa_2_2025": [(6, AlertSeverity.WARNING), (9, AlertSeverity.HIGH)]}
            priority_map: Maps AlertSeverity to Priority.
        """
        self._severity_thresholds = severity_thresholds or {}
        self._priority_map = priority_map or {
            AlertSeverity.INFO: Priority.P3,
            AlertSeverity.WARNING: Priority.P2,
            AlertSeverity.HIGH: Priority.P1,
            AlertSeverity.CRITICAL: Priority.P0,
        }

    def map_severity(self, finding: RiskFinding) -> SeverityMappingResult:
        # If already graded (not UNGRADED), use existing severity
        if finding.severity != AlertSeverity.UNGRADED:
            priority = self._priority_map.get(finding.severity, finding.priority)
            return SeverityMappingResult(
                severity=finding.severity,
                priority=priority,
                mapped=True,
            )

        # UNGRADED finding: try to map from score value using thresholds
        if finding.score_value is None or finding.score_name is None:
            return SeverityMappingResult(
                severity=AlertSeverity.UNGRADED,
                priority=finding.priority,
                mapped=False,
                reason="UNGRADED finding with no score value or score name",
            )

        thresholds = self._severity_thresholds.get(finding.score_name, [])
        if not thresholds:
            return SeverityMappingResult(
                severity=AlertSeverity.UNGRADED,
                priority=finding.priority,
                mapped=False,
                reason=f"no thresholds configured for score '{finding.score_name}'",
            )

        # Find the highest severity whose threshold is met
        mapped_severity = AlertSeverity.UNGRADED
        for threshold_value, severity in sorted(thresholds, key=lambda t: t[0]):
            if finding.score_value >= threshold_value:
                mapped_severity = severity

        if mapped_severity == AlertSeverity.UNGRADED:
            return SeverityMappingResult(
                severity=AlertSeverity.UNGRADED,
                priority=finding.priority,
                mapped=False,
                reason="score value does not meet any threshold",
            )

        priority = self._priority_map.get(mapped_severity, finding.priority)
        return SeverityMappingResult(
            severity=mapped_severity,
            priority=priority,
            mapped=True,
        )


class FakeSeverityMappingPolicy(SeverityMappingPolicy):
    """Test-only policy that maps based on explicit test configuration.

    WARNING: This policy is for testing only and must NOT be used in production.
    It does not represent real clinical thresholds.
    """

    def __init__(
        self,
        override_severity: AlertSeverity = AlertSeverity.WARNING,
        override_priority: Priority = Priority.P2,
    ) -> None:
        self._override_severity = override_severity
        self._override_priority = override_priority

    def map_severity(self, finding: RiskFinding) -> SeverityMappingResult:
        if finding.severity == AlertSeverity.UNGRADED:
            return SeverityMappingResult(
                severity=self._override_severity,
                priority=self._override_priority,
                mapped=True,
                reason="test-only override",
            )
        return SeverityMappingResult(
            severity=finding.severity,
            priority=finding.priority,
            mapped=True,
        )
