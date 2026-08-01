"""RiskEvent factory: creates RiskEvent instances from qualified RiskFindings.

This factory:
- Does NOT access Repository
- Does NOT call datetime.now()
- All times come from command/evaluation_time or injected Clock
- Fills source_finding_id, rule_id/rule_version, evidence/missing_data
- Fills organization/facility/patient/encounter/location scope
- Fills deduplication_key/episode_key
- Creates version=1 for new events
- Keeps Pydantic frozen/extra=forbid
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from ..commands import uuid_hex
from ..enums import AlertSeverity, Priority, RiskEventStatus
from ..risk_event import RiskEvent
from ..risk_finding import RiskFinding
from .deduplication_policy import DeduplicationKeys


class RiskEventFactory:
    """Creates RiskEvent instances from qualified RiskFindings.

    All time values come from the command context, never from datetime.now().
    """

    def create(
        self,
        *,
        finding: RiskFinding,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
        dept_code: str,
        bed_code: str,
        severity: AlertSeverity,
        priority: Priority,
        deduplication_keys: DeduplicationKeys,
        evaluation_time: datetime,
        risk_score: float = 0.0,
        rulepack_hash: str = "",
        input_snapshot_hash: str = "",
        id_factory: Callable[[], str] | None = None,
    ) -> RiskEvent:
        """Create a new RiskEvent (version=1) from a qualified RiskFinding.

        Args:
            finding: The qualified RiskFinding
            organization_id: Organization scope
            facility_id: Facility scope
            patient_id: Patient scope
            encounter_id: Encounter scope
            dept_code: Department code
            bed_code: Bed code
            severity: Mapped severity (from SeverityMappingPolicy)
            priority: Mapped priority (from SeverityMappingPolicy)
            deduplication_keys: Computed dedup/episode keys
            evaluation_time: The evaluation timestamp (timezone-aware)
            risk_score: Numeric risk score (0.0 if not applicable)
            rulepack_hash: Hash of the rulepack content for traceability
            input_snapshot_hash: Hash of the input snapshot for traceability
            id_factory: Optional factory for generating event IDs (for testing)

        Returns:
            A new frozen RiskEvent with version=1
        """
        event_id = (id_factory or uuid_hex)()

        return RiskEvent(
            event_id=event_id,
            organization_id=organization_id,
            facility_id=facility_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            dept_code=dept_code,
            bed_code=bed_code,
            deduplication_key=deduplication_keys.deduplication_key,
            episode_key=deduplication_keys.episode_key,
            source_finding_id=finding.finding_id,
            event_type=finding.event_type,
            event_domain=finding.event_domain,
            severity=severity,
            priority=priority,
            status=RiskEventStatus.OPEN,
            risk_score=risk_score,
            risk_window_hours=finding.risk_window_hours,
            confidence=finding.confidence,
            first_detected_at=evaluation_time,
            last_evaluated_at=evaluation_time,
            rule_id=finding.rule_id,
            rule_version=finding.rule_version,
            model_id=rulepack_hash,
            model_version=input_snapshot_hash,
            version=1,
            evidence=list(finding.evidence),
            missing_data=list(finding.missing_data),
            created_at=evaluation_time,
            updated_at=evaluation_time,
        )

    def refresh(
        self,
        existing: RiskEvent,
        *,
        finding: RiskFinding,
        severity: AlertSeverity,
        priority: Priority,
        evaluation_time: datetime,
        risk_score: float = 0.0,
        input_snapshot_hash: str = "",
    ) -> RiskEvent:
        """Create a refreshed version of an existing RiskEvent.

        Updates last_evaluated_at, evidence, missing_data, and version.
        Does NOT downgrade severity or priority.

        Args:
            existing: The current RiskEvent
            finding: The new RiskFinding
            severity: Mapped severity (must not be lower than existing)
            priority: Mapped priority (must not be lower than existing)
            evaluation_time: The new evaluation timestamp
            risk_score: Updated numeric risk score
            input_snapshot_hash: Updated input snapshot hash

        Returns:
            A new frozen RiskEvent with incremented version
        """
        return RiskEvent(
            event_id=existing.event_id,
            organization_id=existing.organization_id,
            facility_id=existing.facility_id,
            patient_id=existing.patient_id,
            encounter_id=existing.encounter_id,
            dept_code=existing.dept_code,
            bed_code=existing.bed_code,
            deduplication_key=existing.deduplication_key,
            episode_key=existing.episode_key,
            source_finding_id=finding.finding_id,
            event_type=existing.event_type,
            event_domain=existing.event_domain,
            severity=severity,
            priority=priority,
            status=existing.status,
            risk_score=risk_score,
            risk_window_hours=finding.risk_window_hours,
            confidence=finding.confidence,
            first_detected_at=existing.first_detected_at,
            last_evaluated_at=evaluation_time,
            next_review_at=existing.next_review_at,
            rule_id=existing.rule_id,
            rule_version=existing.rule_version,
            model_id=existing.model_id,
            model_version=input_snapshot_hash or existing.model_version,
            assigned_roles=existing.assigned_roles,
            version=existing.version + 1,
            evidence=list(finding.evidence),
            missing_data=list(finding.missing_data),
            created_at=existing.created_at,
            updated_at=evaluation_time,
        )

    def escalate(
        self,
        existing: RiskEvent,
        *,
        finding: RiskFinding,
        severity: AlertSeverity,
        priority: Priority,
        evaluation_time: datetime,
        risk_score: float = 0.0,
        input_snapshot_hash: str = "",
    ) -> RiskEvent:
        """Create an escalated version of an existing RiskEvent.

        Severity and priority must be higher than existing.

        Args:
            existing: The current RiskEvent
            finding: The new RiskFinding with higher severity
            severity: New higher severity
            priority: New higher priority
            evaluation_time: The evaluation timestamp
            risk_score: Updated numeric risk score
            input_snapshot_hash: Updated input snapshot hash

        Returns:
            A new frozen RiskEvent with incremented version and escalated severity
        """
        return RiskEvent(
            event_id=existing.event_id,
            organization_id=existing.organization_id,
            facility_id=existing.facility_id,
            patient_id=existing.patient_id,
            encounter_id=existing.encounter_id,
            dept_code=existing.dept_code,
            bed_code=existing.bed_code,
            deduplication_key=existing.deduplication_key,
            episode_key=existing.episode_key,
            source_finding_id=finding.finding_id,
            event_type=existing.event_type,
            event_domain=existing.event_domain,
            severity=severity,
            priority=priority,
            status=existing.status,
            risk_score=risk_score,
            risk_window_hours=finding.risk_window_hours,
            confidence=finding.confidence,
            first_detected_at=existing.first_detected_at,
            last_evaluated_at=evaluation_time,
            next_review_at=existing.next_review_at,
            rule_id=existing.rule_id,
            rule_version=existing.rule_version,
            model_id=existing.model_id,
            model_version=input_snapshot_hash or existing.model_version,
            assigned_roles=existing.assigned_roles,
            version=existing.version + 1,
            evidence=list(finding.evidence),
            missing_data=list(finding.missing_data),
            created_at=existing.created_at,
            updated_at=evaluation_time,
        )

    def reopen(
        self,
        existing: RiskEvent,
        *,
        finding: RiskFinding,
        severity: AlertSeverity,
        priority: Priority,
        evaluation_time: datetime,
        risk_score: float = 0.0,
        input_snapshot_hash: str = "",
    ) -> RiskEvent:
        """Create a reopened version of a resolved RiskEvent.

        Preserves original episode tracking information.

        Args:
            existing: The resolved RiskEvent
            finding: The new RiskFinding triggering reopen
            severity: Mapped severity
            priority: Mapped priority
            evaluation_time: The evaluation timestamp
            risk_score: Updated numeric risk score
            input_snapshot_hash: Updated input snapshot hash

        Returns:
            A new frozen RiskEvent with status=OPEN and incremented version
        """
        return RiskEvent(
            event_id=existing.event_id,
            organization_id=existing.organization_id,
            facility_id=existing.facility_id,
            patient_id=existing.patient_id,
            encounter_id=existing.encounter_id,
            dept_code=existing.dept_code,
            bed_code=existing.bed_code,
            deduplication_key=existing.deduplication_key,
            episode_key=existing.episode_key,
            source_finding_id=finding.finding_id,
            event_type=existing.event_type,
            event_domain=existing.event_domain,
            severity=severity,
            priority=priority,
            status=RiskEventStatus.OPEN,
            risk_score=risk_score,
            risk_window_hours=finding.risk_window_hours,
            confidence=finding.confidence,
            first_detected_at=existing.first_detected_at,
            last_evaluated_at=evaluation_time,
            next_review_at=None,
            rule_id=existing.rule_id,
            rule_version=existing.rule_version,
            model_id=existing.model_id,
            model_version=input_snapshot_hash or existing.model_version,
            assigned_roles=existing.assigned_roles,
            version=existing.version + 1,
            evidence=list(finding.evidence),
            missing_data=list(finding.missing_data),
            created_at=existing.created_at,
            updated_at=evaluation_time,
        )
