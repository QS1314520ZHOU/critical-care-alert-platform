"""API dependency injection and application wiring.

Provides the shared application state for the FastAPI app.
All services and repositories are created once and shared.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime

from ..application.evaluation_service import EvaluationService
from ..application.event_generation_service import RiskEventService
from ..application.lifecycle_service import (
    Clock,
    FixedClock,
    RiskEventLifecycleService,
)
from ..application.query_services import (
    EventHistoryQueryService,
    PatientRiskQueryService,
    RiskEventQueryService,
)
from ..application.timeline_replay_service import TimelineReplayService
from ..domain.enums import AlertSeverity, Priority
from ..domain.event_generation.deduplication_policy import DeduplicationPolicy
from ..domain.event_generation.event_generation_policy import EventGenerationPolicy, EventGenerationPolicyConfig
from ..domain.event_generation.risk_event_factory import RiskEventFactory
from ..domain.event_generation.severity_mapping_policy import RulepackMetadataSeverityMappingPolicy
from ..infra.memory_repository import (
    MemoryCommandLogRepository,
    MemoryEventGenerationReceiptRepository,
    MemoryEventHistoryRepository,
    MemoryLifecycleUnitOfWork,
    MemoryRiskEventRepository,
)

# ---------------------------------------------------------------------------
# Synthetic actor for demo mode
# ---------------------------------------------------------------------------

DEMO_ACTOR_ID = "demo-clinician-001"
DEMO_ORG_ID = "org-demo"
DEMO_FACILITY_ID = "fac-demo"


# ---------------------------------------------------------------------------
# UoW factory for memory repositories
# ---------------------------------------------------------------------------


class MemoryLifecycleUnitOfWorkFactory:
    """Factory that creates MemoryLifecycleUnitOfWork instances.

    All instances share the same underlying repositories and lock,
    ensuring data persists across requests within the same process.
    """

    def __init__(
        self,
        events: MemoryRiskEventRepository,
        history: MemoryEventHistoryRepository,
        commands: MemoryCommandLogRepository,
        receipts: MemoryEventGenerationReceiptRepository,
    ) -> None:
        self._events = events
        self._history = history
        self._commands = commands
        self._receipts = receipts
        self._lock = asyncio.Lock()

    def __call__(self) -> MemoryLifecycleUnitOfWork:
        return MemoryLifecycleUnitOfWork(
            events=self._events,
            history=self._history,
            commands=self._commands,
            receipts=self._receipts,
            lock=self._lock,
        )


# ---------------------------------------------------------------------------
# Application state
# ---------------------------------------------------------------------------


@dataclass
class AppState:
    """Shared application state for the clinical risk workbench."""

    # Repositories (shared across all requests)
    event_repo: MemoryRiskEventRepository = field(default_factory=MemoryRiskEventRepository)
    history_repo: MemoryEventHistoryRepository = field(default_factory=MemoryEventHistoryRepository)
    command_repo: MemoryCommandLogRepository = field(default_factory=MemoryCommandLogRepository)
    receipt_repo: MemoryEventGenerationReceiptRepository = field(default_factory=MemoryEventGenerationReceiptRepository)

    # UoW factory
    uow_factory: MemoryLifecycleUnitOfWorkFactory | None = None

    # Services (initialized after repos)
    lifecycle_service: RiskEventLifecycleService | None = None
    event_service: RiskEventService | None = None
    evaluation_service: EvaluationService | None = None
    timeline_replay_service: TimelineReplayService | None = None

    # Query services
    patient_query: PatientRiskQueryService | None = None
    event_query: RiskEventQueryService | None = None
    history_query: EventHistoryQueryService | None = None

    # Clock: fixed to demo BASE time so findings are never stale.
    # Demo timelines use BASE=2025-06-15T08:00:00Z with evaluation points
    # from T+1h to T+25h. Using BASE as current_time means all evaluation
    # times are in the future relative to the clock, so age is negative
    # and the stale_finding check always passes (same approach as tests).
    clock: Clock = field(default_factory=lambda: FixedClock(datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)))

    def initialize(self) -> None:
        """Initialize all services from the shared repositories."""
        self.uow_factory = MemoryLifecycleUnitOfWorkFactory(
            events=self.event_repo,
            history=self.history_repo,
            commands=self.command_repo,
            receipts=self.receipt_repo,
        )

        self.lifecycle_service = RiskEventLifecycleService(
            uow_factory=self.uow_factory,
            clock=self.clock,
        )

        # Demo mode: use SOFA-2 score thresholds for severity mapping
        # and allow UNGRADED findings to enter the pipeline (they get mapped by score)
        severity_mapping = RulepackMetadataSeverityMappingPolicy(
            severity_thresholds={
                "SOFA": [
                    (2.0, AlertSeverity.INFO),
                    (5.0, AlertSeverity.WARNING),
                    (8.0, AlertSeverity.HIGH),
                    (12.0, AlertSeverity.CRITICAL),
                ],
            },
            priority_map={
                AlertSeverity.INFO: Priority.P3,
                AlertSeverity.WARNING: Priority.P2,
                AlertSeverity.HIGH: Priority.P1,
                AlertSeverity.CRITICAL: Priority.P0,
            },
        )
        generation_policy = EventGenerationPolicy(EventGenerationPolicyConfig(block_on_ungraded=False))
        self.event_service = RiskEventService(
            uow_factory=self.uow_factory,
            severity_mapping=severity_mapping,
            generation_policy=generation_policy,
            deduplication_policy=DeduplicationPolicy(),
            event_factory=RiskEventFactory(),
            clock=self.clock,
        )

        self.evaluation_service = EvaluationService()

        self.timeline_replay_service = TimelineReplayService(
            evaluation_service=self.evaluation_service,
            event_service=self.event_service,
            lifecycle_service=self.lifecycle_service,
            clock=self.clock,
        )

        # Query services
        self.patient_query = PatientRiskQueryService(event_repo=self.event_repo)
        self.event_query = RiskEventQueryService(event_repo=self.event_repo)
        self.history_query = EventHistoryQueryService(history_repo=self.history_repo)
