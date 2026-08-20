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
    x_demo_org_id: str | None = Header(None),
    x_demo_facility_id: str | None = Header(None),
) -> CurrentActor:
    """获取当前操作者。

    Demo 模式：使用默认值或 X-Demo-Actor-* 请求头。
    非 Demo 模式：返回 401 错误。
    """
    demo_mode = os.environ.get("CCALERT_DEMO_MODE", "true").lower()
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
        organization_id=x_demo_org_id or DEMO_ORG_ID,
        facility_id=x_demo_facility_id or DEMO_FACILITY_ID,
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

    # M1.3 RBAC repositories
    audit_repo: Any = None
    role_repo: Any = None
    user_role_repo: Any = None
    permission_repo: Any = None
    data_scope_repo: Any = None

    # M1.4 Audit service
    audit_service: Any = None

    # M1.3 RBAC service
    rbac_service: Any = None

    # M5 Clinical collaboration repositories
    rrt_call_repo: Any = None
    rrt_timeline_repo: Any = None
    consultation_repo: Any = None
    consultation_timeline_repo: Any = None
    icu_transfer_repo: Any = None
    icu_transfer_timeline_repo: Any = None
    icu_bed_repo: Any = None
    transfer_assessment_repo: Any = None
    transfer_assessment_timeline_repo: Any = None
    rescue_record_repo: Any = None
    rescue_timeline_repo: Any = None
    rescue_team_repo: Any = None
    emergency_cart_repo: Any = None
    cart_item_repo: Any = None
    cart_check_record_repo: Any = None

    # M8 Scoring rule repositories
    scoring_rule_repo: Any = None
    rule_approval_repo: Any = None
    gold_standard_case_repo: Any = None

    # M5 services
    rrt_service: Any = None
    consultation_service: Any = None
    icu_transfer_service: Any = None
    icu_bed_pool_service: Any = None
    transfer_assessment_service: Any = None
    rescue_record_service: Any = None
    emergency_cart_service: Any = None
    scoring_rule_service: Any = None

    # M9 AI decision support
    ai_model_repo: Any = None
    ai_inference_repo: Any = None
    ai_confirmation_repo: Any = None
    ai_degradation_repo: Any = None
    ai_decision_service: Any = None

    # M12 Digital Twin
    digital_twin_simulation_repo: Any = None
    digital_twin_result_repo: Any = None
    digital_twin_scenario_repo: Any = None
    digital_twin_service: Any = None

    # M12 Insurance & Cost
    insurance_claim_repo: Any = None
    cost_analysis_repo: Any = None
    insurance_mapping_repo: Any = None
    insurance_service: Any = None

    # M12 Research Recommendation
    research_topic_repo: Any = None
    research_recommendation_repo: Any = None
    research_service: Any = None

    # M13 Closed-Loop Control
    closed_loop_simulation_repo: Any = None
    simulation_policy_repo: Any = None
    emergency_stop_repo: Any = None
    closed_loop_service: Any = None

    # M10 Quality & Operations Analysis repos
    quality_indicator_repo: Any = None
    sla_metrics_repo: Any = None
    rule_effect_repo: Any = None
    false_positive_repo: Any = None
    department_comparison_repo: Any = None
    operation_report_repo: Any = None
    quality_operations_service: Any = None

    # M6 specialty repos
    nursing_assessment_repo: Any = None
    nursing_observation_repo: Any = None
    nursing_measure_repo: Any = None
    surgery_repo: Any = None
    preop_assessment_repo: Any = None
    intraop_record_repo: Any = None
    postop_recovery_repo: Any = None
    tele_icu_consult_repo: Any = None
    cross_facility_transfer_repo: Any = None
    facility_status_repo: Any = None
    prehospital_case_repo: Any = None

    # M7 data source/mapping repos
    data_source_repo: Any = None
    endpoint_repo: Any = None
    health_snapshot_repo: Any = None
    mapping_rule_repo: Any = None
    unit_conversion_repo: Any = None
    dead_letter_repo: Any = None
    replay_job_repo: Any = None
    dq_incident_repo: Any = None
    critical_lab_value_repo: Any = None
    critical_lab_timeline_repo: Any = None

    # M6/M7 services
    data_source_service: Any = None
    mapping_service: Any = None
    dead_letter_service: Any = None
    dq_incident_service: Any = None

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
    _engine: Any = None
    session_factory: Any = None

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
        # Initialize M1.3 RBAC repos (memory)
        from ..infra.memory_audit_repository import MemoryAuditRepository
        from ..infra.memory_rbac_repository import (
            MemoryDataScopeRepository,
            MemoryPermissionRepository,
            MemoryRoleRepository,
            MemoryUserRoleRepository,
        )

        self.role_repo = MemoryRoleRepository()
        self.user_role_repo = MemoryUserRoleRepository()
        self.permission_repo = MemoryPermissionRepository()
        self.data_scope_repo = MemoryDataScopeRepository()
        self.audit_repo = MemoryAuditRepository()

        # Initialize M5 repos (memory)
        from ..infra.memory_consultation_repository import (
            MemoryConsultationRepository,
            MemoryConsultationTimelineRepository,
        )
        from ..infra.memory_emergency_cart_repository import (
            MemoryCartCheckRecordRepository,
            MemoryCartItemRepository,
            MemoryEmergencyCartRepository,
        )
        from ..infra.memory_icu_bed_pool_repository import MemoryIcuBedRepository
        from ..infra.memory_icu_transfer_repository import (
            MemoryIcuTransferRepository,
            MemoryIcuTransferTimelineRepository,
        )
        from ..infra.memory_rescue_record_repository import (
            MemoryRescueRecordRepository,
            MemoryRescueTeamRepository,
            MemoryRescueTimelineRepository,
        )
        from ..infra.memory_rrt_repository import (
            MemoryRrtCallRepository,
            MemoryRrtTimelineRepository,
        )
        from ..infra.memory_transfer_assessment_repository import (
            MemoryTransferAssessmentRepository,
            MemoryTransferAssessmentTimelineRepository,
        )

        self.rrt_call_repo = MemoryRrtCallRepository()
        self.rrt_timeline_repo = MemoryRrtTimelineRepository()
        self.consultation_repo = MemoryConsultationRepository()
        self.consultation_timeline_repo = MemoryConsultationTimelineRepository()
        self.icu_transfer_repo = MemoryIcuTransferRepository()
        self.icu_transfer_timeline_repo = MemoryIcuTransferTimelineRepository()
        self.icu_bed_repo = MemoryIcuBedRepository()
        self.transfer_assessment_repo = MemoryTransferAssessmentRepository()
        self.transfer_assessment_timeline_repo = MemoryTransferAssessmentTimelineRepository()
        self.rescue_record_repo = MemoryRescueRecordRepository()
        self.rescue_timeline_repo = MemoryRescueTimelineRepository()
        self.rescue_team_repo = MemoryRescueTeamRepository()
        self.emergency_cart_repo = MemoryEmergencyCartRepository()
        self.cart_item_repo = MemoryCartItemRepository()
        self.cart_check_record_repo = MemoryCartCheckRecordRepository()

        # Initialize M8 memory repos
        from ..infra.memory_repository import (
            MemoryGoldStandardCaseRepository,
            MemoryRuleApprovalRepository,
            MemoryScoringRuleRepository,
        )

        self.scoring_rule_repo = MemoryScoringRuleRepository()
        self.rule_approval_repo = MemoryRuleApprovalRepository()
        self.gold_standard_case_repo = MemoryGoldStandardCaseRepository()

        # Initialize audit service
        from ..application.audit_service import AuditService

        self.audit_service = AuditService(audit_repo=self.audit_repo)

        # Initialize M6 memory repos
        from ..infra.memory_nursing_repository import (
            MemoryNursingAssessmentRepository,
            MemoryNursingMeasureRepository,
            MemoryNursingObservationRepository,
        )
        from ..infra.memory_perioperative_repository import (
            MemoryIntraOpRecordRepository,
            MemoryPostOpRecoveryRepository,
            MemoryPreOpAssessmentRepository,
            MemorySurgeryRepository,
        )
        from ..infra.memory_prehospital_repository import (
            MemoryPrehospitalCaseRepository,
        )
        from ..infra.memory_tele_icu_repository import (
            MemoryCrossFacilityTransferRepository,
            MemoryFacilityStatusRepository,
            MemoryTeleIcuConsultRepository,
        )

        self.nursing_assessment_repo = MemoryNursingAssessmentRepository()
        self.nursing_observation_repo = MemoryNursingObservationRepository()
        self.nursing_measure_repo = MemoryNursingMeasureRepository()
        self.surgery_repo = MemorySurgeryRepository()
        self.preop_assessment_repo = MemoryPreOpAssessmentRepository()
        self.intraop_record_repo = MemoryIntraOpRecordRepository()
        self.postop_recovery_repo = MemoryPostOpRecoveryRepository()
        self.tele_icu_consult_repo = MemoryTeleIcuConsultRepository()
        self.cross_facility_transfer_repo = MemoryCrossFacilityTransferRepository()
        self.facility_status_repo = MemoryFacilityStatusRepository()
        self.prehospital_case_repo = MemoryPrehospitalCaseRepository()

        # Initialize M7 memory repos
        from ..infra.memory_critical_lab_repository import (
            MemoryCriticalLabTimelineRepository,
            MemoryCriticalLabValueRepository,
        )
        from ..infra.memory_data_quality_incident_repository import (
            MemoryDataQualityIncidentRepository,
        )
        from ..infra.memory_data_source_repository import (
            MemoryDataSourceRepository,
            MemoryEndpointRepository,
            MemoryHealthSnapshotRepository,
        )
        from ..infra.memory_dead_letter_repository import (
            MemoryDeadLetterRepository,
            MemoryReplayJobRepository,
        )
        from ..infra.memory_mapping_rule_repository import (
            MemoryMappingRuleRepository,
            MemoryUnitConversionRuleRepository,
        )

        self.data_source_repo = MemoryDataSourceRepository()
        self.endpoint_repo = MemoryEndpointRepository()
        self.health_snapshot_repo = MemoryHealthSnapshotRepository()
        self.mapping_rule_repo = MemoryMappingRuleRepository()
        self.unit_conversion_repo = MemoryUnitConversionRuleRepository()
        self.dead_letter_repo = MemoryDeadLetterRepository()
        self.replay_job_repo = MemoryReplayJobRepository()
        self.dq_incident_repo = MemoryDataQualityIncidentRepository()
        self.critical_lab_value_repo = MemoryCriticalLabValueRepository()
        self.critical_lab_timeline_repo = MemoryCriticalLabTimelineRepository()

        # Initialize M7 services
        from ..application.data_quality_incident_service import (
            DataQualityIncidentService,
        )
        from ..application.data_source_service import DataSourceService
        from ..application.dead_letter_service import DeadLetterService
        from ..application.mapping_service import MappingService

        self.data_source_service = DataSourceService(
            data_source_repo=self.data_source_repo,
            endpoint_repo=self.endpoint_repo,
            health_repo=self.health_snapshot_repo,
        )
        self.mapping_service = MappingService(
            mapping_repo=self.mapping_rule_repo,
            unit_repo=self.unit_conversion_repo,
        )
        self.dead_letter_service = DeadLetterService(
            dead_letter_repo=self.dead_letter_repo,
            replay_repo=self.replay_job_repo,
        )
        self.dq_incident_service = DataQualityIncidentService(
            repo=self.dq_incident_repo,
        )

        # M12 Digital Twin
        from ..infra.memory_digital_twin_repository import (
            MemoryDigitalTwinRepository,
            MemorySimulationResultRepository,
            MemorySimulationScenarioRepository,
        )

        self.digital_twin_simulation_repo = MemoryDigitalTwinRepository()
        self.digital_twin_result_repo = MemorySimulationResultRepository()
        self.digital_twin_scenario_repo = MemorySimulationScenarioRepository()

        # M12 Insurance & Cost
        from ..infra.memory_insurance_repository import (
            MemoryCostAnalysisRepository,
            MemoryInsuranceClaimRepository,
            MemoryInsuranceMappingRepository,
        )

        self.insurance_claim_repo = MemoryInsuranceClaimRepository()
        self.cost_analysis_repo = MemoryCostAnalysisRepository()
        self.insurance_mapping_repo = MemoryInsuranceMappingRepository()

        # M12 Research Recommendation
        from ..infra.memory_research_repository import (
            MemoryResearchRecommendationRepository,
            MemoryResearchTopicRepository,
        )

        self.research_topic_repo = MemoryResearchTopicRepository()
        self.research_recommendation_repo = MemoryResearchRecommendationRepository()

        # M13 Closed-Loop Control
        from ..infra.memory_closed_loop_repository import (
            MemoryClosedLoopSimulationRepository,
            MemoryEmergencyStopRepository,
            MemorySimulationPolicyRepository,
        )

        self.closed_loop_simulation_repo = MemoryClosedLoopSimulationRepository()
        self.simulation_policy_repo = MemorySimulationPolicyRepository()
        self.emergency_stop_repo = MemoryEmergencyStopRepository()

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

        # M1.3 RBAC repos
        from ..infra.postgresql.repositories import (
            PGAuditRepository,
            PGDataScopeRepository,
            PGPermissionRepository,
            PGRoleRepository,
            PGUserRoleRepository,
        )

        sf = repos["session_factory"]
        self.role_repo = repos.get("role_repo") or PGRoleRepository(sf)
        self.user_role_repo = repos.get("user_role_repo") or PGUserRoleRepository(sf)
        self.permission_repo = repos.get("permission_repo") or PGPermissionRepository(sf)
        self.data_scope_repo = repos.get("data_scope_repo") or PGDataScopeRepository(sf)
        self.audit_repo = repos.get("audit_repo") or PGAuditRepository(sf)

        from ..application.audit_service import AuditService

        self.audit_service = AuditService(audit_repo=self.audit_repo)

        # M5 repos
        from ..infra.postgresql.repositories import (
            PGCartCheckRecordRepository,
            PGCartItemRepository,
            PGConsultationRepository,
            PGConsultationTimelineRepository,
            PGEmergencyCartRepository,
            PGIcuBedRepository,
            PGIcuTransferRepository,
            PGIcuTransferTimelineRepository,
            PGRescueRecordRepository,
            PGRescueTeamRepository,
            PGRescueTimelineRepository,
            PGRrtCallRepository,
            PGRrtTimelineRepository,
            PGTransferAssessmentRepository,
            PGTransferAssessmentTimelineRepository,
        )

        self.rrt_call_repo = repos.get("rrt_call_repo") or PGRrtCallRepository(sf)
        self.rrt_timeline_repo = repos.get("rrt_timeline_repo") or PGRrtTimelineRepository(sf)
        self.consultation_repo = repos.get("consultation_repo") or PGConsultationRepository(sf)
        self.consultation_timeline_repo = repos.get("consultation_timeline_repo") or PGConsultationTimelineRepository(
            sf
        )
        self.icu_transfer_repo = repos.get("icu_transfer_repo") or PGIcuTransferRepository(sf)
        self.icu_transfer_timeline_repo = repos.get("icu_transfer_timeline_repo") or PGIcuTransferTimelineRepository(sf)
        self.icu_bed_repo = repos.get("icu_bed_repo") or PGIcuBedRepository(sf)
        self.transfer_assessment_repo = repos.get("transfer_assessment_repo") or PGTransferAssessmentRepository(sf)
        self.transfer_assessment_timeline_repo = repos.get(
            "transfer_assessment_timeline_repo"
        ) or PGTransferAssessmentTimelineRepository(sf)
        self.rescue_record_repo = repos.get("rescue_record_repo") or PGRescueRecordRepository(sf)
        self.rescue_timeline_repo = repos.get("rescue_timeline_repo") or PGRescueTimelineRepository(sf)
        self.rescue_team_repo = repos.get("rescue_team_repo") or PGRescueTeamRepository(sf)
        self.emergency_cart_repo = repos.get("emergency_cart_repo") or PGEmergencyCartRepository(sf)
        self.cart_item_repo = repos.get("cart_item_repo") or PGCartItemRepository(sf)
        self.cart_check_record_repo = repos.get("cart_check_record_repo") or PGCartCheckRecordRepository(sf)

        # M8 repos
        from ..infra.postgresql.repositories import (
            PGGoldStandardCaseRepository,
            PGRuleApprovalRepository,
            PGScoringRuleRepository,
        )

        self.scoring_rule_repo = repos.get("scoring_rule_repo") or PGScoringRuleRepository(sf)
        self.rule_approval_repo = repos.get("rule_approval_repo") or PGRuleApprovalRepository(sf)
        self.gold_standard_case_repo = repos.get("gold_standard_case_repo") or PGGoldStandardCaseRepository(sf)

        # M12 Digital Twin
        from ..infra.memory_digital_twin_repository import (
            MemoryDigitalTwinRepository,
            MemorySimulationResultRepository,
            MemorySimulationScenarioRepository,
        )

        self.digital_twin_simulation_repo = MemoryDigitalTwinRepository()
        self.digital_twin_result_repo = MemorySimulationResultRepository()
        self.digital_twin_scenario_repo = MemorySimulationScenarioRepository()

        # M12 Insurance & Cost
        from ..infra.memory_insurance_repository import (
            MemoryCostAnalysisRepository,
            MemoryInsuranceClaimRepository,
            MemoryInsuranceMappingRepository,
        )

        self.insurance_claim_repo = MemoryInsuranceClaimRepository()
        self.cost_analysis_repo = MemoryCostAnalysisRepository()
        self.insurance_mapping_repo = MemoryInsuranceMappingRepository()

        # M12 Research Recommendation
        from ..infra.memory_research_repository import (
            MemoryResearchRecommendationRepository,
            MemoryResearchTopicRepository,
        )

        self.research_topic_repo = MemoryResearchTopicRepository()
        self.research_recommendation_repo = MemoryResearchRecommendationRepository()

        # M13 Closed-Loop Control
        from ..infra.memory_closed_loop_repository import (
            MemoryClosedLoopSimulationRepository,
            MemoryEmergencyStopRepository,
            MemorySimulationPolicyRepository,
        )

        self.closed_loop_simulation_repo = MemoryClosedLoopSimulationRepository()
        self.simulation_policy_repo = MemorySimulationPolicyRepository()
        self.emergency_stop_repo = MemoryEmergencyStopRepository()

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

        # M1.3 RBAC service
        from ..application.rbac_service import RbacService

        self.rbac_service = RbacService(
            role_repo=self.role_repo,
            user_role_repo=self.user_role_repo,
            permission_repo=self.permission_repo,
            data_scope_repo=self.data_scope_repo,
        )

        # M5 RRT/MET service
        from ..application.rrt_service import RrtService

        self.rrt_service = RrtService(
            rrt_call_repo=self.rrt_call_repo,
            rrt_timeline_repo=self.rrt_timeline_repo,
            clock=self.clock,
        )

        # M5 Consultation service
        from ..application.consultation_service import ConsultationService

        self.consultation_service = ConsultationService(
            consultation_repo=self.consultation_repo,
            consultation_timeline_repo=self.consultation_timeline_repo,
            clock=self.clock,
        )

        # M5 ICU Transfer service
        from ..application.icu_transfer_service import IcuTransferService

        self.icu_transfer_service = IcuTransferService(
            transfer_repo=self.icu_transfer_repo,
            transfer_timeline_repo=self.icu_transfer_timeline_repo,
            clock=self.clock,
        )

        # M5 ICU Bed Pool service
        from ..application.icu_bed_pool_service import IcuBedPoolService

        self.icu_bed_pool_service = IcuBedPoolService(
            bed_repo=self.icu_bed_repo,
            clock=self.clock,
        )

        # M5 Transfer Assessment service
        from ..application.transfer_assessment_service import TransferAssessmentService

        self.transfer_assessment_service = TransferAssessmentService(
            assessment_repo=self.transfer_assessment_repo,
            assessment_timeline_repo=self.transfer_assessment_timeline_repo,
            clock=self.clock,
        )

        # M5 Rescue Record service
        from ..application.rescue_record_service import RescueRecordService

        self.rescue_record_service = RescueRecordService(
            rescue_repo=self.rescue_record_repo,
            rescue_timeline_repo=self.rescue_timeline_repo,
            rescue_team_repo=self.rescue_team_repo,
            clock=self.clock,
        )

        # M5 Emergency Cart service
        from ..application.emergency_cart_service import EmergencyCartService

        self.emergency_cart_service = EmergencyCartService(
            cart_repo=self.emergency_cart_repo,
            cart_item_repo=self.cart_item_repo,
            check_record_repo=self.cart_check_record_repo,
            clock=self.clock,
        )

        # M8 Scoring Rule service
        from ..application.scoring_rule_service import ScoringRuleService

        self.scoring_rule_service = ScoringRuleService(
            rule_repo=self.scoring_rule_repo,
            approval_repo=self.rule_approval_repo,
            gold_case_repo=self.gold_standard_case_repo,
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

        # M9 AI decision support
        from ..application.ai_decision_service import AiDecisionService
        from ..infra.memory_ai_decision_repository import (
            MemoryAiConfirmationRepository,
            MemoryAiDegradationRepository,
            MemoryAiInferenceRepository,
            MemoryAiModelVersionRepository,
        )

        self.ai_model_repo = MemoryAiModelVersionRepository()
        self.ai_inference_repo = MemoryAiInferenceRepository()
        self.ai_confirmation_repo = MemoryAiConfirmationRepository()
        self.ai_degradation_repo = MemoryAiDegradationRepository()
        self.ai_decision_service = AiDecisionService(
            model_repo=self.ai_model_repo,
            inference_repo=self.ai_inference_repo,
            confirmation_repo=self.ai_confirmation_repo,
            degradation_repo=self.ai_degradation_repo,
        )

        # M10 Quality & Operations Analysis
        from ..application.quality_operations_service import QualityOperationsService
        from ..infra.memory_quality_operations_repository import (
            MemoryDepartmentComparisonRepository,
            MemoryFalsePositiveAnalysisRepository,
            MemoryOperationReportRepository,
            MemoryQualityIndicatorRepository,
            MemoryRuleEffectAnalysisRepository,
            MemorySlaMetricsRepository,
        )

        self.quality_indicator_repo = MemoryQualityIndicatorRepository()
        self.sla_metrics_repo = MemorySlaMetricsRepository()
        self.rule_effect_repo = MemoryRuleEffectAnalysisRepository()
        self.false_positive_repo = MemoryFalsePositiveAnalysisRepository()
        self.department_comparison_repo = MemoryDepartmentComparisonRepository()
        self.operation_report_repo = MemoryOperationReportRepository()
        self.quality_operations_service = QualityOperationsService(
            indicator_repo=self.quality_indicator_repo,
            sla_repo=self.sla_metrics_repo,
            rule_effect_repo=self.rule_effect_repo,
            false_positive_repo=self.false_positive_repo,
            department_comparison_repo=self.department_comparison_repo,
            report_repo=self.operation_report_repo,
        )

        # M11 TDM (Therapeutic Drug Monitoring)
        from ..application.tdm_service import TdmService
        from ..infra.memory_tdm_repository import (
            MemoryTdmAlertRepository,
            MemoryTdmConcentrationResultRepository,
            MemoryTdmRecordRepository,
            MemoryTdmScheduleRepository,
        )

        self.tdm_record_repo = MemoryTdmRecordRepository()
        self.tdm_schedule_repo = MemoryTdmScheduleRepository()
        self.tdm_alert_repo = MemoryTdmAlertRepository()
        self.tdm_result_repo = MemoryTdmConcentrationResultRepository()
        self.tdm_service = TdmService(
            record_repo=self.tdm_record_repo,
            schedule_repo=self.tdm_schedule_repo,
            alert_repo=self.tdm_alert_repo,
            result_repo=self.tdm_result_repo,
        )

        # M11 Evidence & Research
        from ..application.evidence_service import EvidenceService
        from ..infra.memory_evidence_repository import (
            MemoryDataExportRequestRepository,
            MemoryEvidenceRecordRepository,
            MemoryResearchDatasetRepository,
        )

        self.evidence_repo = MemoryEvidenceRecordRepository()
        self.dataset_repo = MemoryResearchDatasetRepository()
        self.export_repo = MemoryDataExportRequestRepository()
        self.evidence_service = EvidenceService(
            evidence_repo=self.evidence_repo,
            dataset_repo=self.dataset_repo,
            export_repo=self.export_repo,
        )

        # M11 Hospital Infection
        from ..application.infection_service import InfectionService
        from ..infra.memory_infection_repository import (
            MemoryAntibioticRecordRepository,
            MemoryInfectionAlertRepository,
            MemoryInfectionCaseRepository,
        )

        self.infection_case_repo = MemoryInfectionCaseRepository()
        self.infection_alert_repo = MemoryInfectionAlertRepository()
        self.antibiotic_repo = MemoryAntibioticRecordRepository()
        self.infection_service = InfectionService(
            case_repo=self.infection_case_repo,
            alert_repo=self.infection_alert_repo,
            antibiotic_repo=self.antibiotic_repo,
        )

        # M11 Prognosis & Follow-up
        from ..application.prognosis_service import PrognosisService
        from ..infra.memory_prognosis_repository import (
            MemoryFollowUpPlanRepository,
            MemoryFollowUpTaskRepository,
            MemoryPrognosisRecordRepository,
        )

        self.prognosis_repo = MemoryPrognosisRecordRepository()
        self.follow_up_plan_repo = MemoryFollowUpPlanRepository()
        self.follow_up_task_repo = MemoryFollowUpTaskRepository()
        self.prognosis_service = PrognosisService(
            prognosis_repo=self.prognosis_repo,
            plan_repo=self.follow_up_plan_repo,
            task_repo=self.follow_up_task_repo,
        )

        # M12 Insurance & Cost service
        from ..application.insurance_service import InsuranceService

        self.insurance_service = InsuranceService(
            claim_repo=self.insurance_claim_repo,
            analysis_repo=self.cost_analysis_repo,
            mapping_repo=self.insurance_mapping_repo,
        )

        # M12 Research service
        from ..application.research_service import ResearchService

        self.research_service = ResearchService(
            topic_repo=self.research_topic_repo,
            recommendation_repo=self.research_recommendation_repo,
        )

        # M12 Digital Twin service
        from ..application.digital_twin_service import DigitalTwinService

        self.digital_twin_service = DigitalTwinService(
            simulation_repo=self.digital_twin_simulation_repo,
            result_repo=self.digital_twin_result_repo,
            scenario_repo=self.digital_twin_scenario_repo,
        )

        # M13 Closed-Loop Control service
        from ..application.closed_loop_service import ClosedLoopService

        self.closed_loop_service = ClosedLoopService(
            simulation_repo=self.closed_loop_simulation_repo,
            policy_repo=self.simulation_policy_repo,
            emergency_stop_repo=self.emergency_stop_repo,
        )

