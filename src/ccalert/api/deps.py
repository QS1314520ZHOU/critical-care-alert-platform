"""API dependency injection and application wiring.

Provides the shared application state for the FastAPI app.
All services and repositories are created once and shared.
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime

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
    MemoryClinicalTaskRepository,
    MemoryCommandLogRepository,
    MemoryEventGenerationReceiptRepository,
    MemoryEventHistoryRepository,
    MemoryFullUnitOfWorkFactory,
    MemoryInAppNotificationRepository,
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

    # Repositories (shared across all requests)
    event_repo: MemoryRiskEventRepository = field(default_factory=MemoryRiskEventRepository)
    history_repo: MemoryEventHistoryRepository = field(default_factory=MemoryEventHistoryRepository)
    command_repo: MemoryCommandLogRepository = field(default_factory=MemoryCommandLogRepository)
    receipt_repo: MemoryEventGenerationReceiptRepository = field(default_factory=MemoryEventGenerationReceiptRepository)
    task_repo: MemoryClinicalTaskRepository = field(default_factory=MemoryClinicalTaskRepository)
    notification_repo: MemoryInAppNotificationRepository = field(default_factory=MemoryInAppNotificationRepository)

    # UoW factory
    uow_factory: MemoryLifecycleUnitOfWorkFactory | None = None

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

    # Query services
    patient_query: PatientRiskQueryService | None = None
    event_query: RiskEventQueryService | None = None
    history_query: EventHistoryQueryService | None = None
    task_query: ClinicalTaskQueryService | None = None
    notification_query: NotificationQueryService | None = None

    # Clock: fixed to demo BASE time so findings are never stale.
    # Demo timelines use BASE=2025-06-15T08:00:00Z with evaluation points
    # from T+1h to T+25h. Using BASE as current_time means all evaluation
    # times are in the future relative to the clock, so age is negative
    # and the stale_finding check always passes (same approach as tests).
    clock: Clock = field(default_factory=lambda: FixedClock(datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)))

    # SLA policy
    sla_policy: object = field(default_factory=create_demo_sla_policy)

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

        # Create FullUoW factory for workflow service (covers event + task + notification)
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
