"""RiskEvent generation service.

Orchestrates the RiskFinding → RiskEvent pipeline:
1. Check receipt (idempotency)
2. Eligibility check (EventGenerationPolicy)
3. Severity mapping (SeverityMappingPolicy)
4. Deduplication key computation (DeduplicationPolicy)
5. Query existing events (Repository)
6. Decision: CREATE / REFRESH / ESCALATE / REOPEN / IGNORE
7. Persist via Repository/UoW (event + receipt atomically)
8. Return structured EventGenerationResult

Three-layer identity model:
- finding_id: scope + rule + evaluation_time + input_snapshot_hash
- deduplication_key: org + fac + pat + enc + rule + event_type + event_domain
- episode_key: SHA256(deduplication_key + anchor_finding_id)

Idempotency:
- EventGenerationReceipt records every successfully processed finding_id
- Same finding_id + organization_id → exact_duplicate (no version increase)
- Receipt is saved atomically with RiskEvent in the same UoW
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..domain.enums import AlertSeverity, DataQuality, Priority, RiskEventStatus
from ..domain.event_generation.decisions import EventGenerationAction, EventGenerationReason
from ..domain.event_generation.deduplication_policy import DeduplicationKeys, DeduplicationPolicy
from ..domain.event_generation.event_generation_policy import EventGenerationPolicy
from ..domain.event_generation.receipt import EventGenerationReceipt
from ..domain.event_generation.risk_event_factory import RiskEventFactory
from ..domain.event_generation.severity_mapping_policy import SeverityMappingPolicy
from ..domain.repository import EventGenerationReceiptRepository
from ..domain.risk_event import RiskEvent
from .event_generation_models import EventGenerationCommand, EventGenerationResult
from .lifecycle_service import Clock, LifecycleUnitOfWork, OptimisticLockError, SystemClock

# Priority ordering: P0 is highest (most urgent), P3 is lowest
_PRIORITY_RANK: dict[Priority, int] = {
    Priority.P0: 0,  # highest
    Priority.P1: 1,
    Priority.P2: 2,
    Priority.P3: 3,  # lowest
}


def _higher_priority(a: Priority, b: Priority) -> Priority:
    """Return the higher priority (P0 > P1 > P2 > P3)."""
    return a if _PRIORITY_RANK[a] <= _PRIORITY_RANK[b] else b


def _deterministic_receipt_id(organization_id: str, finding_id: str) -> str:
    """Generate a deterministic receipt_id from scope + finding_id.

    Uses canonical JSON encoding with explicit field names to avoid
    boundary ambiguity. Same inputs always produce the same result.
    Field order does not matter (JSON keys are sorted).
    """
    import hashlib
    import json

    payload = json.dumps(
        {"domain": "event-generation-receipt:v1", "organization_id": organization_id, "finding_id": finding_id},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"rcpt-{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:24]}"


class RiskEventService:
    """Generates and manages RiskEvents from RiskFindings."""

    def __init__(
        self,
        uow_factory: Any,
        severity_mapping: SeverityMappingPolicy,
        generation_policy: EventGenerationPolicy | None = None,
        deduplication_policy: DeduplicationPolicy | None = None,
        event_factory: RiskEventFactory | None = None,
        clock: Clock | None = None,
        post_create_hook: Any | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._severity_mapping = severity_mapping
        self._generation_policy = generation_policy or EventGenerationPolicy()
        self._deduplication_policy = deduplication_policy or DeduplicationPolicy()
        self._event_factory = event_factory or RiskEventFactory()
        self._clock = clock or SystemClock()
        self._post_create_hook = post_create_hook

    async def generate(self, command: EventGenerationCommand) -> EventGenerationResult:
        """Generate a RiskEvent from a RiskFinding."""
        finding = command.finding
        current_time = self._clock.now()

        async with self._uow_factory() as uow:
            # Step 1: Check receipt (idempotency)
            receipt_repo: EventGenerationReceiptRepository = uow.receipts
            existing_receipt = await receipt_repo.find_by_finding_id(
                organization_id=command.organization_id,
                finding_id=finding.finding_id,
            )

            if existing_receipt is not None:
                # Already processed → exact duplicate
                existing_event = await uow.events.find_by_id(existing_receipt.event_id)
                return EventGenerationResult(
                    action=EventGenerationAction.IGNORE,
                    reason_code=EventGenerationReason.EXACT_DUPLICATE,
                    event=existing_event,
                    previous_event_version=existing_receipt.event_version,
                    current_event_version=existing_receipt.event_version,
                    deduplication_key=existing_receipt.deduplication_key,
                    episode_key=existing_receipt.episode_key,
                    source_finding_id=finding.finding_id,
                    idempotent_replay=True,
                    correlation_id=command.correlation_id,
                )

            # Step 2: Eligibility check
            dq_flags = [e.data_quality.value for e in finding.evidence if e.data_quality != DataQuality.VALID]
            eligibility = self._generation_policy.check_eligibility(
                result_status=command.evaluation_result_status,
                total_score=finding.score_value if finding.score_name else None,
                severity=finding.severity,
                data_quality_flags=dq_flags,
                evaluation_time=command.evaluation_time,
                current_time=current_time,
                rulepack_approved=command.rulepack_approval_status == "approved",
                rulepack_lifecycle_status=command.rulepack_lifecycle_status,
                rulepack_approval_status=command.rulepack_approval_status,
            )

            if not eligibility.eligible:
                return EventGenerationResult(
                    action=EventGenerationAction.IGNORE,
                    reason_code=EventGenerationReason(eligibility.reason_code)
                    if eligibility.reason_code
                    else EventGenerationReason.UNGRADED_FINDING,
                    source_finding_id=finding.finding_id,
                    warnings=[eligibility.reason],
                    correlation_id=command.correlation_id,
                )

            # Step 3: Severity mapping
            mapping_result = self._severity_mapping.map_severity(finding)
            if not mapping_result.mapped:
                return EventGenerationResult(
                    action=EventGenerationAction.IGNORE,
                    reason_code=EventGenerationReason.MISSING_SEVERITY_MAPPING,
                    source_finding_id=finding.finding_id,
                    warnings=[mapping_result.reason],
                    correlation_id=command.correlation_id,
                )

            mapped_severity = mapping_result.severity
            mapped_priority = mapping_result.priority

            # Step 4: Compute deduplication_key (layer 2 — stable risk stream)
            deduplication_key = self._deduplication_policy.compute_deduplication_key(
                organization_id=command.organization_id,
                facility_id=command.facility_id,
                patient_id=command.patient_id,
                encounter_id=command.encounter_id,
                rule_id=finding.rule_id,
                event_type=finding.event_type,
                event_domain=finding.event_domain.value,
            )

            # Step 5: Query existing events for this risk stream
            existing = await uow.events.find_by_deduplication_key(
                organization_id=command.organization_id,
                deduplication_key=deduplication_key,
            )

            # Step 6: Decision
            if existing is None:
                # CREATE: No existing event in this risk stream
                episode_key = self._deduplication_policy.compute_episode_key(
                    deduplication_key=deduplication_key,
                    anchor_finding_id=finding.finding_id,
                )
                return await self._create_and_save(
                    uow=uow,
                    command=command,
                    finding=finding,
                    severity=mapped_severity,
                    priority=mapped_priority,
                    deduplication_key=deduplication_key,
                    episode_key=episode_key,
                    evaluation_time=command.evaluation_time,
                    risk_score=finding.score_value or 0.0,
                    reason=EventGenerationReason.NEW_EPISODE,
                )

            # Terminal state → CREATE new episode
            if existing.status in {
                RiskEventStatus.DISMISSED_FALSE_POSITIVE,
                RiskEventStatus.CANCELLED_DATA_ERROR,
            }:
                new_episode_key = self._deduplication_policy.compute_episode_key(
                    deduplication_key=deduplication_key,
                    anchor_finding_id=finding.finding_id,
                )
                return await self._create_and_save(
                    uow=uow,
                    command=command,
                    finding=finding,
                    severity=mapped_severity,
                    priority=mapped_priority,
                    deduplication_key=deduplication_key,
                    episode_key=new_episode_key,
                    evaluation_time=command.evaluation_time,
                    risk_score=finding.score_value or 0.0,
                    reason=EventGenerationReason.NEW_EPISODE_AFTER_TERMINAL,
                    warnings=[f"previous event in terminal state '{existing.status.value}'; new episode created"],
                )

            # Resolved event — check reopen window
            if existing.status == RiskEventStatus.RESOLVED:
                reopen_check = self._generation_policy.can_reopen(existing, current_time)
                if reopen_check.allowed:
                    return await self._reopen_and_save(
                        uow=uow,
                        command=command,
                        finding=finding,
                        existing=existing,
                        severity=mapped_severity,
                        priority=mapped_priority,
                        evaluation_time=command.evaluation_time,
                        risk_score=finding.score_value or 0.0,
                    )
                # Window expired → CREATE new episode
                new_episode_key = self._deduplication_policy.compute_episode_key(
                    deduplication_key=deduplication_key,
                    anchor_finding_id=finding.finding_id,
                )
                return await self._create_and_save(
                    uow=uow,
                    command=command,
                    finding=finding,
                    severity=mapped_severity,
                    priority=mapped_priority,
                    deduplication_key=deduplication_key,
                    episode_key=new_episode_key,
                    evaluation_time=command.evaluation_time,
                    risk_score=finding.score_value or 0.0,
                    reason=EventGenerationReason.NEW_EPISODE_AFTER_WINDOW,
                    warnings=[reopen_check.reason],
                )

            # Active event — check escalation (strictly higher severity)
            if self._generation_policy.can_escalate(existing.severity, mapped_severity):
                return await self._escalate_and_save(
                    uow=uow,
                    command=command,
                    finding=finding,
                    existing=existing,
                    severity=mapped_severity,
                    priority=mapped_priority,
                    evaluation_time=command.evaluation_time,
                    risk_score=finding.score_value or 0.0,
                )

            # Active event — REFRESH (same or lower severity, no downgrade)
            effective_priority = _higher_priority(existing.priority, mapped_priority)
            return await self._refresh_and_save(
                uow=uow,
                command=command,
                finding=finding,
                existing=existing,
                severity=existing.severity,
                priority=effective_priority,
                evaluation_time=command.evaluation_time,
                risk_score=finding.score_value or 0.0,
                reason=EventGenerationReason.EXISTING_OPEN_EVENT_REFRESHED,
            )

    async def _create_and_save(
        self,
        uow: LifecycleUnitOfWork,
        command: EventGenerationCommand,
        finding: Any,
        severity: AlertSeverity,
        priority: Any,
        deduplication_key: str,
        episode_key: str,
        evaluation_time: datetime,
        risk_score: float,
        reason: EventGenerationReason = EventGenerationReason.NEW_EPISODE,
        warnings: list[str] | None = None,
    ) -> EventGenerationResult:
        """Create a new RiskEvent and save receipt atomically."""
        dedup_keys = DeduplicationKeys(
            deduplication_key=deduplication_key,
            episode_key=episode_key,
        )
        new_event = self._event_factory.create(
            finding=finding,
            organization_id=command.organization_id,
            facility_id=command.facility_id,
            patient_id=command.patient_id,
            encounter_id=command.encounter_id,
            dept_code=command.dept_code,
            bed_code=command.bed_code,
            severity=severity,
            priority=priority,
            deduplication_keys=dedup_keys,
            evaluation_time=evaluation_time,
            risk_score=risk_score,
            rulepack_hash=command.rulepack_hash,
            input_snapshot_hash=command.input_snapshot_hash,
        )

        try:
            await uow.events.save(new_event, expected_version=0)
            await uow.receipts.save(
                EventGenerationReceipt(
                    receipt_id=_deterministic_receipt_id(command.organization_id, finding.finding_id),
                    organization_id=command.organization_id,
                    facility_id=command.facility_id,
                    patient_id=command.patient_id,
                    encounter_id=command.encounter_id,
                    finding_id=finding.finding_id,
                    event_id=new_event.event_id,
                    deduplication_key=deduplication_key,
                    episode_key=episode_key,
                    original_action=EventGenerationAction.CREATE,
                    original_reason=reason,
                    event_version=new_event.version,
                    processed_at=evaluation_time,
                    correlation_id=command.correlation_id,
                )
            )
            # 自动生成初始任务（在同一事务中）
            if self._post_create_hook is not None:
                await self._post_create_hook(new_event, uow)
            await uow.commit()
        except OptimisticLockError:
            await uow.rollback()
            return EventGenerationResult(
                action=EventGenerationAction.IGNORE,
                reason_code=EventGenerationReason.OPTIMISTIC_LOCK_CONFLICT,
                source_finding_id=finding.finding_id,
                deduplication_key=deduplication_key,
                episode_key=episode_key,
                warnings=["optimistic lock conflict during creation"],
                retryable=True,
                correlation_id=command.correlation_id,
            )

        return EventGenerationResult(
            action=EventGenerationAction.CREATE,
            reason_code=reason,
            event=new_event,
            previous_event_version=None,
            current_event_version=new_event.version,
            deduplication_key=deduplication_key,
            episode_key=episode_key,
            source_finding_id=finding.finding_id,
            warnings=warnings or [],
            correlation_id=command.correlation_id,
        )

    async def _refresh_and_save(
        self,
        uow: LifecycleUnitOfWork,
        command: EventGenerationCommand,
        finding: Any,
        existing: RiskEvent,
        severity: AlertSeverity,
        priority: Any,
        evaluation_time: datetime,
        risk_score: float,
        reason: EventGenerationReason = EventGenerationReason.EXISTING_OPEN_EVENT_REFRESHED,
    ) -> EventGenerationResult:
        """Refresh an existing RiskEvent and save receipt atomically."""
        refreshed = self._event_factory.refresh(
            existing,
            finding=finding,
            severity=severity,
            priority=priority,
            evaluation_time=evaluation_time,
            risk_score=risk_score,
            input_snapshot_hash=command.input_snapshot_hash,
        )

        try:
            await uow.events.save(refreshed, expected_version=existing.version)
            await uow.receipts.save(
                EventGenerationReceipt(
                    receipt_id=_deterministic_receipt_id(command.organization_id, finding.finding_id),
                    organization_id=command.organization_id,
                    facility_id=command.facility_id,
                    patient_id=command.patient_id,
                    encounter_id=command.encounter_id,
                    finding_id=finding.finding_id,
                    event_id=refreshed.event_id,
                    deduplication_key=existing.deduplication_key,
                    episode_key=existing.episode_key,
                    original_action=EventGenerationAction.REFRESH,
                    original_reason=reason,
                    event_version=refreshed.version,
                    processed_at=evaluation_time,
                    correlation_id=command.correlation_id,
                )
            )
            await uow.commit()
        except OptimisticLockError:
            await uow.rollback()
            return EventGenerationResult(
                action=EventGenerationAction.IGNORE,
                reason_code=EventGenerationReason.OPTIMISTIC_LOCK_CONFLICT,
                event=existing,
                previous_event_version=existing.version,
                current_event_version=existing.version,
                deduplication_key=existing.deduplication_key,
                episode_key=existing.episode_key,
                source_finding_id=finding.finding_id,
                warnings=["optimistic lock conflict during refresh"],
                retryable=True,
                correlation_id=command.correlation_id,
            )

        return EventGenerationResult(
            action=EventGenerationAction.REFRESH,
            reason_code=reason,
            event=refreshed,
            previous_event_version=existing.version,
            current_event_version=refreshed.version,
            deduplication_key=existing.deduplication_key,
            episode_key=existing.episode_key,
            source_finding_id=finding.finding_id,
            correlation_id=command.correlation_id,
        )

    async def _escalate_and_save(
        self,
        uow: LifecycleUnitOfWork,
        command: EventGenerationCommand,
        finding: Any,
        existing: RiskEvent,
        severity: AlertSeverity,
        priority: Any,
        evaluation_time: datetime,
        risk_score: float,
    ) -> EventGenerationResult:
        """Escalate an existing RiskEvent and save receipt atomically."""
        escalated = self._event_factory.escalate(
            existing,
            finding=finding,
            severity=severity,
            priority=priority,
            evaluation_time=evaluation_time,
            risk_score=risk_score,
            input_snapshot_hash=command.input_snapshot_hash,
        )

        try:
            await uow.events.save(escalated, expected_version=existing.version)
            await uow.receipts.save(
                EventGenerationReceipt(
                    receipt_id=_deterministic_receipt_id(command.organization_id, finding.finding_id),
                    organization_id=command.organization_id,
                    facility_id=command.facility_id,
                    patient_id=command.patient_id,
                    encounter_id=command.encounter_id,
                    finding_id=finding.finding_id,
                    event_id=escalated.event_id,
                    deduplication_key=existing.deduplication_key,
                    episode_key=existing.episode_key,
                    original_action=EventGenerationAction.ESCALATE,
                    original_reason=EventGenerationReason.SEVERITY_ESCALATED,
                    event_version=escalated.version,
                    processed_at=evaluation_time,
                    correlation_id=command.correlation_id,
                )
            )
            await uow.commit()
        except OptimisticLockError:
            await uow.rollback()
            return EventGenerationResult(
                action=EventGenerationAction.IGNORE,
                reason_code=EventGenerationReason.OPTIMISTIC_LOCK_CONFLICT,
                event=existing,
                previous_event_version=existing.version,
                current_event_version=existing.version,
                deduplication_key=existing.deduplication_key,
                episode_key=existing.episode_key,
                source_finding_id=finding.finding_id,
                warnings=["optimistic lock conflict during escalation"],
                retryable=True,
                correlation_id=command.correlation_id,
            )

        return EventGenerationResult(
            action=EventGenerationAction.ESCALATE,
            reason_code=EventGenerationReason.SEVERITY_ESCALATED,
            event=escalated,
            previous_event_version=existing.version,
            current_event_version=escalated.version,
            deduplication_key=existing.deduplication_key,
            episode_key=existing.episode_key,
            source_finding_id=finding.finding_id,
            correlation_id=command.correlation_id,
        )

    async def _reopen_and_save(
        self,
        uow: LifecycleUnitOfWork,
        command: EventGenerationCommand,
        finding: Any,
        existing: RiskEvent,
        severity: AlertSeverity,
        priority: Any,
        evaluation_time: datetime,
        risk_score: float,
    ) -> EventGenerationResult:
        """Reopen a resolved RiskEvent and save receipt atomically."""
        reopened = self._event_factory.reopen(
            existing,
            finding=finding,
            severity=severity,
            priority=priority,
            evaluation_time=evaluation_time,
            risk_score=risk_score,
            input_snapshot_hash=command.input_snapshot_hash,
        )

        try:
            await uow.events.save(reopened, expected_version=existing.version)
            await uow.receipts.save(
                EventGenerationReceipt(
                    receipt_id=_deterministic_receipt_id(command.organization_id, finding.finding_id),
                    organization_id=command.organization_id,
                    facility_id=command.facility_id,
                    patient_id=command.patient_id,
                    encounter_id=command.encounter_id,
                    finding_id=finding.finding_id,
                    event_id=reopened.event_id,
                    deduplication_key=existing.deduplication_key,
                    episode_key=existing.episode_key,
                    original_action=EventGenerationAction.REOPEN,
                    original_reason=EventGenerationReason.RESOLVED_EVENT_REOPENED,
                    event_version=reopened.version,
                    processed_at=evaluation_time,
                    correlation_id=command.correlation_id,
                )
            )
            # reopen 后自动生成初始任务（在同一事务中）
            if self._post_create_hook is not None:
                await self._post_create_hook(reopened, uow)
            await uow.commit()
        except OptimisticLockError:
            await uow.rollback()
            return EventGenerationResult(
                action=EventGenerationAction.IGNORE,
                reason_code=EventGenerationReason.OPTIMISTIC_LOCK_CONFLICT,
                event=existing,
                previous_event_version=existing.version,
                current_event_version=existing.version,
                deduplication_key=existing.deduplication_key,
                episode_key=existing.episode_key,
                source_finding_id=finding.finding_id,
                warnings=["optimistic lock conflict during reopen"],
                retryable=True,
                correlation_id=command.correlation_id,
            )

        return EventGenerationResult(
            action=EventGenerationAction.REOPEN,
            reason_code=EventGenerationReason.RESOLVED_EVENT_REOPENED,
            event=reopened,
            previous_event_version=existing.version,
            current_event_version=reopened.version,
            deduplication_key=existing.deduplication_key,
            episode_key=existing.episode_key,
            source_finding_id=finding.finding_id,
            correlation_id=command.correlation_id,
        )
