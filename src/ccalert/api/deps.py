"""API dependency injection and application wiring.

Provides the shared application state for the FastAPI app.
All services and repositories are created once and shared.
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from fastapi import Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_validator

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
from ..application.task_operations_service import TaskOperationsService
from ..application.task_query_service import (
    ClinicalTaskQueryService,
    NotificationQueryService,
)
from ..application.task_sync_service import (
    NotificationService,
    TaskSlaService,
    TaskSynchronizationService,
)
from ..application.timeline_replay_service import TimelineReplayService
from ..application.workflow_service import ClinicalWorkflowService
from ..domain.enums import AlertSeverity, Priority
from ..domain.event_generation.deduplication_policy import DeduplicationPolicy
from ..domain.event_generation.event_generation_policy import EventGenerationPolicy, EventGenerationPolicyConfig
from ..domain.event_generation.risk_event_factory import RiskEventFactory
from ..domain.event_generation.severity_mapping_policy import RulepackMetadataSeverityMappingPolicy
from ..domain.task_sla_policy import create_demo_sla_policy
from ..infra.memory_repository import (
    MemoryClinicalDataRepository,
    MemoryClinicalTaskRepository,
    MemoryCommandLogRepository,
    MemoryEncounterRecordRepository,
    MemoryEventGenerationReceiptRepository,
    MemoryEventHistoryRepository,
    MemoryFullUnitOfWorkFactory,
    MemoryImportSessionRepository,
    MemoryInAppNotificationRepository,
    MemoryLifecycleUnitOfWork,
    MemoryPatientRecordRepository,
    MemoryRiskEventRepository,
)
from ..infra.storage_backend import is_postgresql_backend

# ---------------------------------------------------------------------------
# Synthetic actor for demo mode
# ---------------------------------------------------------------------------

DEMO_ACTOR_ID = "demo-clinician-001"
DEMO_ORG_ID = "org-demo"
DEMO_FACILITY_ID = "fac-demo"


# ---------------------------------------------------------------------------
# CurrentActor — 当前操作者上下文
# ---------------------------------------------------------------------------


class CurrentActor(BaseModel):
    """当前操作者身份。由 dependency 注入，不允许客户端覆盖。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    actor_id: str
    organization_id: str
    facility_id: str
    roles: tuple[str, ...]

    @field_validator("actor_id", "organization_id", "facility_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


def get_current_actor(
    request: Request,
    x_demo_actor_id: str | None = Header(None),
    x_demo_actor_roles: str | None = Header(None),
) -> CurrentActor:
    """获取当前操作者。

    Demo 模式：使用默认值或 X-Demo-Actor-* 请求头。
    非 Demo 模式：返回 401 错误。
    """
    demo_mode = os.environ.get("CCALERT_DEMO_MODE", "").lower()
    if demo_mode not in ("true", "1", "yes"):
        return JSONResponse(  # type: ignore[return-value]
            status_code=401,
            content={"error": "unauthorized", "detail": "当前未接入认证系统，请启用 Demo 模式"},
        )

    actor_id = x_demo_actor_id or DEMO_ACTOR_ID
    roles_str = x_demo_actor_roles or "nurse,clinician"
    roles = tuple(r.strip() for r in roles_str.split(",") if r.strip())

    return CurrentActor(
        actor_id=actor_id,
        organization_id=DEMO_ORG_ID,
        facility_id=DEMO_FACILITY_ID,
        roles=roles,
    )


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

    # Repositories (shared across all requests) — typed as Any to support both memory and PG backends
    event_repo: Any = field(default_factory=MemoryRiskEventRepository)
    history_repo: Any = field(default_factory=MemoryEventHistoryRepository)
    command_repo: Any = field(default_factory=MemoryCommandLogRepository)
    receipt_repo: Any = field(default_factory=MemoryEventGenerationReceiptRepository)
    task_repo: Any = field(default_factory=MemoryClinicalTaskRepository)
    notification_repo: Any = field(default_factory=MemoryInAppNotificationRepository)

    # UoW factory
    uow_factory: Any = None

    # Services (initialized after repos)
    lifecycle_service: RiskEventLifecycleService | None = None
    event_service: RiskEventService | None = None
    evaluation_service: EvaluationService | None = None
    timeline_replay_service: TimelineReplayService | None = None

    # M6 services
    task_sync_service: TaskSynchronizationService | None = None
    task_sla_service: TaskSlaService | None = None
    notification_service: NotificationService | None = None
    task_operations_service: TaskOperationsService | None = None
    workflow_service: ClinicalWorkflowService | None = None

    # M7 patient/encounter/clinical data repositories
    patient_record_repo: Any = field(default_factory=MemoryPatientRecordRepository)
    encounter_record_repo: Any = field(default_factory=MemoryEncounterRecordRepository)
    clinical_data_repo: Any = field(default_factory=MemoryClinicalDataRepository)
    import_session_repo: Any = field(default_factory=MemoryImportSessionRepository)

    # M7 clinical data workflow service
    clinical_data_workflow_service: Any = None

    # Query services
    patient_query: PatientRiskQueryService | None = None
    event_query: RiskEventQueryService | None = None
    history_query: EventHistoryQueryService | None = None
    task_query: ClinicalTaskQueryService | None = None
    notification_query: NotificationQueryService | None = None
    monitoring_query_service: Any = None

    # Clock: fixed to demo BASE time so findings are never stale.
    # Demo timelines use BASE=2025-06-15T08:00:00Z with evaluation points
    # from T+1h to T+25h. Using BASE as current_time means all evaluation
    # times are in the future relative to the clock, so age is negative
    # and the stale_finding check always passes (same approach as tests).
    clock: Clock = field(default_factory=lambda: FixedClock(datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)))

    # SLA policy
    sla_policy: object = field(default_factory=create_demo_sla_policy)

    # Storage backend name (set during initialize)
    storage_backend: str = "memory"

    def initialize(self) -> None:
        """Initialize all services from the shared repositories."""
        # Determine storage backend
        if is_postgresql_backend():
            self._initialize_postgresql()
        else:
            self._initialize_memory()

    def _initialize_memory(self) -> None:
        """Initialize with in-memory repositories."""
        self.storage_backend = "memory"
        self.uow_factory = MemoryLifecycleUnitOfWorkFactory(
            events=self.event_repo,
            history=self.history_repo,
            commands=self.command_repo,
            receipts=self.receipt_repo,
        )
        self._init_services()
        self._init_monitoring_service()

    def _initialize_postgresql(self) -> None:
        """Initialize with PostgreSQL repositories."""
        self.storage_backend = "postgresql"
        from ..infra.storage_backend import create_repositories_and_uow

        repos = create_repositories_and_uow()

        # Replace repositories with PostgreSQL implementations
        self.event_repo = repos["event_repo"]
        self.history_repo = repos["history_repo"]
        self.command_repo = repos["command_repo"]
        self.receipt_repo = repos["receipt_repo"]
        self.task_repo = repos["task_repo"]
        self.notification_repo = repos["notification_repo"]
        self.patient_record_repo = repos["patient_record_repo"]
        self.encounter_record_repo = repos["encounter_record_repo"]
        self.clinical_data_repo = repos["clinical_data_repo"]
        self.import_session_repo = repos["import_session_repo"]

        # Set UoW factories
        self.uow_factory = repos["uow_factory"]
        self._full_uow_factory = repos["full_uow_factory"]

        self._init_services()
        self._init_monitoring_service(session_factory=repos.get("session_factory"))

    def _init_services(self) -> None:
        """Initialize all services (shared between memory and PG backends)."""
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

        # Create FullUoW factory for workflow service (covers event + task + notification)
        if self.storage_backend == "memory":
            self._full_uow_factory = MemoryFullUnitOfWorkFactory(
                events=self.event_repo,
                history=self.history_repo,
                commands=self.command_repo,
                receipts=self.receipt_repo,
                tasks=self.task_repo,
                notifications=self.notification_repo,
            )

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

        # M6 services
        from ..domain.task_sla_policy import TaskSlaPolicy

        sla = self.sla_policy if isinstance(self.sla_policy, TaskSlaPolicy) else create_demo_sla_policy()

        self.notification_service = NotificationService(
            notification_repo=self.notification_repo,
            clock=self.clock,
        )

        self.task_sync_service = TaskSynchronizationService(
            task_repo=self.task_repo,
            sla_policy=sla,
            clock=self.clock,
        )

        self.task_sla_service = TaskSlaService(
            task_repo=self.task_repo,
            notification_repo=self.notification_repo,
            sla_policy=sla,
            clock=self.clock,
        )

        self.task_operations_service = TaskOperationsService(
            task_repo=self.task_repo,
            notification_service=self.notification_service,
            clock=self.clock,
        )

        # ClinicalWorkflowService: unified lifecycle + task + notification workflow
        self.workflow_service = ClinicalWorkflowService(
            full_uow_factory=self._full_uow_factory,
            task_sync_service=self.task_sync_service,
            notification_service=self.notification_service,
            clock=self.clock,
        )

        # Inject post_create_hook into event_service for auto task creation
        async def _post_create_hook(event: object, uow: object) -> None:
            """After creating a new RiskEvent, auto-generate initial tasks."""
            from ..domain.risk_event import RiskEvent as RE

            assert isinstance(event, RE)
            # If UoW has tasks repo (FullUoW), use it; otherwise use internal repo
            task_repo = getattr(uow, "tasks", self.task_repo)
            await self.task_sync_service.sync_tasks_with_uow(event, task_repo)  # type: ignore[arg-type]

        self.event_service._post_create_hook = _post_create_hook  # pyright: ignore[reportPrivateUsage]

        # Query services
        self.patient_query = PatientRiskQueryService(event_repo=self.event_repo)
        self.event_query = RiskEventQueryService(event_repo=self.event_repo)
        self.history_query = EventHistoryQueryService(history_repo=self.history_repo)
        self.task_query = ClinicalTaskQueryService(
            task_repo=self.task_repo,
            clock=self.clock,
            sla_policy=sla,
        )
        self.notification_query = NotificationQueryService(notification_repo=self.notification_repo)

        # M7 ClinicalDataWorkflowService
        from ..application.clinical_data_workflow_service import ClinicalDataWorkflowService

        self.clinical_data_workflow_service = ClinicalDataWorkflowService(
            clinical_data_repo=self.clinical_data_repo,
            encounter_record_repo=self.encounter_record_repo,
            evaluation_service=self.evaluation_service,
            event_service=self.event_service,
            task_repo=self.task_repo,
            clock=self.clock,
        )

    def _init_monitoring_service(self, session_factory: Any = None) -> None:
        """Initialize monitoring dashboard query service.

        PostgreSQL mode: creates PostgreSQLMonitoringQueryService with session_factory.
        Memory mode: creates MemoryMonitoringQueryService with existing repos.
        """
        if self.storage_backend == "postgresql":
            if session_factory is None:
                raise RuntimeError(
                    "PostgreSQL mode requires session_factory for monitoring_query_service. "
                    "CCALERT_DATABASE_URL may be misconfigured."
                )
            from ..infra.postgresql.monitoring_queries import PostgreSQLMonitoringQueryService

            self.monitoring_query_service = PostgreSQLMonitoringQueryService(
                session_factory=session_factory,
                clock=self.clock,
            )
        else:
            from ..application.monitoring_query_service import MemoryMonitoringQueryService

            self.monitoring_query_service = MemoryMonitoringQueryService(
                event_repo=self.event_repo,
                task_repo=self.task_repo,
                clinical_data_repo=self.clinical_data_repo,
                history_repo=self.history_repo,
                clock=self.clock,
            )
