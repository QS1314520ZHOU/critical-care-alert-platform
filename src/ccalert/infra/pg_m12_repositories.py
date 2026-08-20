"""PostgreSQL M12+M13 repositories: DigitalTwin, Insurance, Research, ClosedLoop."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from ..domain.closed_loop import ClosedLoopSimulation, EmergencyStop, SimulationControlStatus, SimulationPolicy
from ..domain.digital_twin import DigitalTwinSimulation, SimulationResult, SimulationScenario, SimulationStatus
from ..domain.insurance import ClaimStatus, CostAnalysis, InsuranceClaim, InsuranceMapping
from ..domain.research import RecommendationType, ResearchRecommendation, ResearchStatus, ResearchTopic


class _Base12(DeclarativeBase):
    pass


class DigitalTwinSimulationRow(_Base12):
    __tablename__ = "digital_twin_simulations"
    simulation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), default="")
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    simulation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created")
    name: Mapped[str] = mapped_column(String(256), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class SimulationResultRow(_Base12):
    __tablename__ = "simulation_results"
    result_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    simulation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    events_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    interventions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    vital_signs_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SimulationScenarioRow(_Base12):
    __tablename__ = "simulation_scenarios"
    scenario_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    simulation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    is_template: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class InsuranceClaimRow(_Base12):
    __tablename__ = "insurance_claims"
    claim_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), default="")
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    claim_type: Mapped[str] = mapped_column(String(64), default="")
    status: Mapped[str] = mapped_column(String(32), default="draft")
    total_amount: Mapped[float] = mapped_column(Float, default=0.0)
    items_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    diagnosis_codes_json: Mapped[list[str]] = mapped_column(JSONB, default=list)
    procedure_codes_json: Mapped[list[str]] = mapped_column(JSONB, default=list)
    insurance_type: Mapped[str] = mapped_column(String(64), default="")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class CostAnalysisRow(_Base12):
    __tablename__ = "cost_analyses"
    analysis_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    encounter_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    total_cost: Mapped[float] = mapped_column(Float, default=0.0)
    daily_costs_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    cost_by_category_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    comparison_baseline_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class InsuranceMappingRow(_Base12):
    __tablename__ = "insurance_mappings"
    mapping_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    internal_code: Mapped[str] = mapped_column(String(64), nullable=False)
    internal_name: Mapped[str] = mapped_column(String(256), default="")
    insurance_code: Mapped[str] = mapped_column(String(64), nullable=False)
    insurance_name: Mapped[str] = mapped_column(String(256), default="")
    insurance_type: Mapped[str] = mapped_column(String(64), default="")
    category: Mapped[str] = mapped_column(String(64), default="")
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ResearchTopicRow(_Base12):
    __tablename__ = "research_topics"
    topic_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="draft")
    keywords_json: Mapped[list[str]] = mapped_column(JSONB, default=list)
    domain: Mapped[str] = mapped_column(String(128), default="")
    hypothesis: Mapped[str] = mapped_column(Text, default="")
    methodology: Mapped[str] = mapped_column(Text, default="")
    patient_criteria_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    estimated_patients: Mapped[int] = mapped_column(Integer, default=0)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class ResearchRecommendationRow(_Base12):
    __tablename__ = "research_recommendations"
    recommendation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    topic_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    recommendation_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    description_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    evidence_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    feasibility_score: Mapped[float] = mapped_column(Float, default=0.0)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class ClosedLoopSimulationRow(_Base12):
    __tablename__ = "closed_loop_simulations"
    simulation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(64), default="")
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    device_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="created")
    name: Mapped[str] = mapped_column(String(256), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    target_values_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    current_values_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class SimulationPolicyRow(_Base12):
    __tablename__ = "simulation_policies"
    policy_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    device_type: Mapped[str] = mapped_column(String(64), nullable=False)
    rules_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1)


class EmergencyStopRow(_Base12):
    __tablename__ = "emergency_stops"
    stop_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    simulation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_by: Mapped[str] = mapped_column(String(64), default="")
    reason_detail_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ===== Converters =====


def _dt_from(r: DigitalTwinSimulationRow) -> DigitalTwinSimulation:
    return DigitalTwinSimulation(
        simulation_id=r.simulation_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        simulation_type=r.simulation_type,
        status=SimulationStatus(r.status),
        name=r.name,
        description=r.description,
        config=r.config_json,
        parameters=r.parameters_json,
        start_time=r.start_time,
        end_time=r.end_time,
        duration_seconds=r.duration_seconds,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _dt_to(m: DigitalTwinSimulation) -> DigitalTwinSimulationRow:
    return DigitalTwinSimulationRow(
        simulation_id=m.simulation_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        simulation_type=m.simulation_type,
        status=m.status.value,
        name=m.name,
        description=m.description,
        config_json=m.config,
        parameters_json=m.parameters,
        start_time=m.start_time,
        end_time=m.end_time,
        duration_seconds=m.duration_seconds,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _sr_from(r: SimulationResultRow) -> SimulationResult:
    return SimulationResult(
        result_id=r.result_id,
        simulation_id=r.simulation_id,
        organization_id=r.organization_id,
        timestamp=r.timestamp,
        metrics=r.metrics_json,
        events=r.events_json,
        interventions=r.interventions_json,
        vital_signs=r.vital_signs_json,
        notes=r.notes,
        created_at=r.created_at,
    )


def _sr_to(m: SimulationResult) -> SimulationResultRow:
    return SimulationResultRow(
        result_id=m.result_id,
        simulation_id=m.simulation_id,
        organization_id=m.organization_id,
        timestamp=m.timestamp,
        metrics_json=m.metrics,
        events_json=m.events,
        interventions_json=m.interventions,
        vital_signs_json=m.vital_signs,
        notes=m.notes,
        created_at=m.created_at,
    )


def _ssc_from(r: SimulationScenarioRow) -> SimulationScenario:
    return SimulationScenario(
        scenario_id=r.scenario_id,
        organization_id=r.organization_id,
        name=r.name,
        description=r.description,
        simulation_type=r.simulation_type,
        config=r.config_json,
        parameters=r.parameters_json,
        is_template=r.is_template,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _ssc_to(m: SimulationScenario) -> SimulationScenarioRow:
    return SimulationScenarioRow(
        scenario_id=m.scenario_id,
        organization_id=m.organization_id,
        name=m.name,
        description=m.description,
        simulation_type=m.simulation_type,
        config_json=m.config,
        parameters_json=m.parameters,
        is_template=m.is_template,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _clm_from(r: InsuranceClaimRow) -> InsuranceClaim:
    return InsuranceClaim(
        claim_id=r.claim_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        claim_type=r.claim_type,
        status=ClaimStatus(r.status),
        total_amount=r.total_amount,
        items=r.items_json,
        diagnosis_codes=r.diagnosis_codes_json,
        procedure_codes=r.procedure_codes_json,
        insurance_type=r.insurance_type,
        submitted_at=r.submitted_at,
        approved_at=r.approved_at,
        paid_at=r.paid_at,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _clm_to(m: InsuranceClaim) -> InsuranceClaimRow:
    return InsuranceClaimRow(
        claim_id=m.claim_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        claim_type=m.claim_type,
        status=m.status.value,
        total_amount=m.total_amount,
        items_json=m.items,
        diagnosis_codes_json=m.diagnosis_codes,
        procedure_codes_json=m.procedure_codes,
        insurance_type=m.insurance_type,
        submitted_at=m.submitted_at,
        approved_at=m.approved_at,
        paid_at=m.paid_at,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _ca_from(r: CostAnalysisRow) -> CostAnalysis:
    return CostAnalysis(
        analysis_id=r.analysis_id,
        organization_id=r.organization_id,
        encounter_id=r.encounter_id,
        total_cost=r.total_cost,
        daily_costs=r.daily_costs_json,
        cost_by_category=r.cost_by_category_json,
        comparison_baseline=r.comparison_baseline_json,
        notes=r.notes,
        created_at=r.created_at,
    )


def _ca_to(m: CostAnalysis) -> CostAnalysisRow:
    return CostAnalysisRow(
        analysis_id=m.analysis_id,
        organization_id=m.organization_id,
        encounter_id=m.encounter_id,
        total_cost=m.total_cost,
        daily_costs_json=m.daily_costs,
        cost_by_category_json=m.cost_by_category,
        comparison_baseline_json=m.comparison_baseline,
        notes=m.notes,
        created_at=m.created_at,
    )


def _im_from(r: InsuranceMappingRow) -> InsuranceMapping:
    return InsuranceMapping(
        mapping_id=r.mapping_id,
        organization_id=r.organization_id,
        internal_code=r.internal_code,
        internal_name=r.internal_name,
        insurance_code=r.insurance_code,
        insurance_name=r.insurance_name,
        insurance_type=r.insurance_type,
        category=r.category,
        valid_from=r.valid_from,
        valid_to=r.valid_to,
        created_at=r.created_at,
    )


def _im_to(m: InsuranceMapping) -> InsuranceMappingRow:
    return InsuranceMappingRow(
        mapping_id=m.mapping_id,
        organization_id=m.organization_id,
        internal_code=m.internal_code,
        internal_name=m.internal_name,
        insurance_code=m.insurance_code,
        insurance_name=m.insurance_name,
        insurance_type=m.insurance_type,
        category=m.category,
        valid_from=m.valid_from,
        valid_to=m.valid_to,
        created_at=m.created_at,
    )


def _rt_from(r: ResearchTopicRow) -> ResearchTopic:
    return ResearchTopic(
        topic_id=r.topic_id,
        organization_id=r.organization_id,
        title=r.title,
        description=r.description,
        status=ResearchStatus(r.status),
        keywords=r.keywords_json,
        domain=r.domain,
        hypothesis=r.hypothesis,
        methodology=r.methodology,
        patient_criteria=r.patient_criteria_json,
        estimated_patients=r.estimated_patients,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _rt_to(m: ResearchTopic) -> ResearchTopicRow:
    return ResearchTopicRow(
        topic_id=m.topic_id,
        organization_id=m.organization_id,
        title=m.title,
        description=m.description,
        status=m.status.value,
        keywords_json=m.keywords,
        domain=m.domain,
        hypothesis=m.hypothesis,
        methodology=m.methodology,
        patient_criteria_json=m.patient_criteria,
        estimated_patients=m.estimated_patients,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _rr_from(r: ResearchRecommendationRow) -> ResearchRecommendation:
    return ResearchRecommendation(
        recommendation_id=r.recommendation_id,
        organization_id=r.organization_id,
        topic_id=r.topic_id,
        recommendation_type=RecommendationType(r.recommendation_type),
        title=r.title,
        description=r.description_json,
        evidence=r.evidence_json,
        confidence=r.confidence,
        feasibility_score=r.feasibility_score,
        priority=r.priority,
        status=r.status,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _rr_to(m: ResearchRecommendation) -> ResearchRecommendationRow:
    return ResearchRecommendationRow(
        recommendation_id=m.recommendation_id,
        organization_id=m.organization_id,
        topic_id=m.topic_id,
        recommendation_type=m.recommendation_type.value,
        title=m.title,
        description_json=m.description,
        evidence_json=m.evidence,
        confidence=m.confidence,
        feasibility_score=m.feasibility_score,
        priority=m.priority,
        status=m.status,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _cls_from(r: ClosedLoopSimulationRow) -> ClosedLoopSimulation:
    return ClosedLoopSimulation(
        simulation_id=r.simulation_id,
        organization_id=r.organization_id,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        device_type=r.device_type,
        status=SimulationControlStatus(r.status),
        name=r.name,
        description=r.description,
        config=r.config_json,
        parameters=r.parameters_json,
        target_values=r.target_values_json,
        current_values=r.current_values_json,
        start_time=r.start_time,
        end_time=r.end_time,
        duration_seconds=r.duration_seconds,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _cls_to(m: ClosedLoopSimulation) -> ClosedLoopSimulationRow:
    return ClosedLoopSimulationRow(
        simulation_id=m.simulation_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        device_type=m.device_type,
        status=m.status.value,
        name=m.name,
        description=m.description,
        config_json=m.config,
        parameters_json=m.parameters,
        target_values_json=m.target_values,
        current_values_json=m.current_values,
        start_time=m.start_time,
        end_time=m.end_time,
        duration_seconds=m.duration_seconds,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _sp_from(r: SimulationPolicyRow) -> SimulationPolicy:
    return SimulationPolicy(
        policy_id=r.policy_id,
        organization_id=r.organization_id,
        name=r.name,
        description=r.description,
        device_type=r.device_type,
        rules=r.rules_json,
        parameters=r.parameters_json,
        is_active=r.is_active,
        created_by=r.created_by,
        created_at=r.created_at,
        updated_at=r.updated_at,
        version=r.version,
    )


def _sp_to(m: SimulationPolicy) -> SimulationPolicyRow:
    return SimulationPolicyRow(
        policy_id=m.policy_id,
        organization_id=m.organization_id,
        name=m.name,
        description=m.description,
        device_type=m.device_type,
        rules_json=m.rules,
        parameters_json=m.parameters,
        is_active=m.is_active,
        created_by=m.created_by,
        created_at=m.created_at,
        updated_at=m.updated_at,
        version=m.version,
    )


def _es_from(r: EmergencyStopRow) -> EmergencyStop:
    return EmergencyStop(
        stop_id=r.stop_id,
        simulation_id=r.simulation_id,
        organization_id=r.organization_id,
        reason=r.reason,
        triggered_by=r.triggered_by,
        reason_detail=r.reason_detail_json,
        created_at=r.created_at,
    )


def _es_to(m: EmergencyStop) -> EmergencyStopRow:
    return EmergencyStopRow(
        stop_id=m.stop_id,
        simulation_id=m.simulation_id,
        organization_id=m.organization_id,
        reason=m.reason,
        triggered_by=m.triggered_by,
        reason_detail_json=m.reason_detail,
        created_at=m.created_at,
    )


class PGDigitalTwinRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: DigitalTwinSimulation) -> None:
        existing = await self._session.get(DigitalTwinSimulationRow, obj.simulation_id)
        if existing:
            for k, v in _dt_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_dt_to(obj))
        await self._session.flush()

    async def find_by_id(self, org_id: str, id_val: str) -> DigitalTwinSimulation | None:
        row = await self._session.get(DigitalTwinSimulationRow, id_val)
        if row and row.organization_id == org_id:
            return _dt_from(row)
        return None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[DigitalTwinSimulation], int]:
        base = select(DigitalTwinSimulationRow).where(DigitalTwinSimulationRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(DigitalTwinSimulationRow)
            .where(DigitalTwinSimulationRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(DigitalTwinSimulationRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_dt_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(DigitalTwinSimulationRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGSimulationResultRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, result: SimulationResult) -> None:
        existing = await self._session.get(SimulationResultRow, result.result_id)
        if existing:
            for k, v in _sr_to(result).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_sr_to(result))
        await self._session.flush()

    async def find_by_id(self, result_id: str) -> SimulationResult | None:
        row = await self._session.get(SimulationResultRow, result_id)
        return _sr_from(row) if row else None

    async def list_by_simulation(self, simulation_id: str, limit: int = 50) -> Sequence[SimulationResult]:
        stmt = (
            select(SimulationResultRow)
            .where(SimulationResultRow.simulation_id == simulation_id)
            .order_by(SimulationResultRow.timestamp.desc())
            .limit(limit)
        )
        res = await self._session.execute(stmt)
        return [_sr_from(r) for r in res.scalars().all()]


class PGSimulationScenarioRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: SimulationScenario) -> None:
        existing = await self._session.get(SimulationScenarioRow, obj.scenario_id)
        if existing:
            for k, v in _ssc_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_ssc_to(obj))
        await self._session.flush()

    async def find_by_id(self, org_id: str, id_val: str) -> SimulationScenario | None:
        row = await self._session.get(SimulationScenarioRow, id_val)
        if row and row.organization_id == org_id:
            return _ssc_from(row)
        return None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[SimulationScenario], int]:
        base = select(SimulationScenarioRow).where(SimulationScenarioRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(SimulationScenarioRow)
            .where(SimulationScenarioRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(SimulationScenarioRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_ssc_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(SimulationScenarioRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGInsuranceClaimRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: InsuranceClaim) -> None:
        existing = await self._session.get(InsuranceClaimRow, obj.claim_id)
        if existing:
            for k, v in _clm_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_clm_to(obj))
        await self._session.flush()

    async def find_by_id(self, org_id: str, id_val: str) -> InsuranceClaim | None:
        row = await self._session.get(InsuranceClaimRow, id_val)
        if row and row.organization_id == org_id:
            return _clm_from(row)
        return None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[InsuranceClaim], int]:
        base = select(InsuranceClaimRow).where(InsuranceClaimRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(InsuranceClaimRow)
            .where(InsuranceClaimRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(InsuranceClaimRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_clm_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(InsuranceClaimRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGCostAnalysisRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, analysis: CostAnalysis) -> None:
        existing = await self._session.get(CostAnalysisRow, analysis.analysis_id)
        if existing:
            for k, v in _ca_to(analysis).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_ca_to(analysis))
        await self._session.flush()

    async def find_by_id(self, analysis_id: str) -> CostAnalysis | None:
        row = await self._session.get(CostAnalysisRow, analysis_id)
        return _ca_from(row) if row else None

    async def list_by_encounter(self, organization_id: str, encounter_id: str) -> Sequence[CostAnalysis]:
        stmt = select(CostAnalysisRow).where(
            CostAnalysisRow.organization_id == organization_id, CostAnalysisRow.encounter_id == encounter_id
        )
        res = await self._session.execute(stmt)
        return [_ca_from(r) for r in res.scalars().all()]


class PGInsuranceMappingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: InsuranceMapping) -> None:
        existing = await self._session.get(InsuranceMappingRow, obj.mapping_id)
        if existing:
            for k, v in _im_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_im_to(obj))
        await self._session.flush()

    async def find_by_id(self, org_id: str, id_val: str) -> InsuranceMapping | None:
        row = await self._session.get(InsuranceMappingRow, id_val)
        if row and row.organization_id == org_id:
            return _im_from(row)
        return None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[InsuranceMapping], int]:
        base = select(InsuranceMappingRow).where(InsuranceMappingRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(InsuranceMappingRow)
            .where(InsuranceMappingRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(InsuranceMappingRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_im_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(InsuranceMappingRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGResearchTopicRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: ResearchTopic) -> None:
        existing = await self._session.get(ResearchTopicRow, obj.topic_id)
        if existing:
            for k, v in _rt_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_rt_to(obj))
        await self._session.flush()

    async def find_by_id(self, org_id: str, id_val: str) -> ResearchTopic | None:
        row = await self._session.get(ResearchTopicRow, id_val)
        if row and row.organization_id == org_id:
            return _rt_from(row)
        return None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[ResearchTopic], int]:
        base = select(ResearchTopicRow).where(ResearchTopicRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(ResearchTopicRow)
            .where(ResearchTopicRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(base.order_by(ResearchTopicRow.created_at.desc()).offset(offset).limit(limit))
        return [_rt_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(ResearchTopicRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGResearchRecommendationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, rec: ResearchRecommendation) -> None:
        existing = await self._session.get(ResearchRecommendationRow, rec.recommendation_id)
        if existing:
            for k, v in _rr_to(rec).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_rr_to(rec))
        await self._session.flush()

    async def find_by_id(self, recommendation_id: str) -> ResearchRecommendation | None:
        row = await self._session.get(ResearchRecommendationRow, recommendation_id)
        return _rr_from(row) if row else None

    async def list_by_topic(
        self,
        organization_id: str,
        topic_id: str,
        recommendation_type: RecommendationType | None = None,
        limit: int = 50,
    ) -> Sequence[ResearchRecommendation]:
        base = select(ResearchRecommendationRow).where(
            ResearchRecommendationRow.organization_id == organization_id, ResearchRecommendationRow.topic_id == topic_id
        )
        if recommendation_type:
            base = base.where(ResearchRecommendationRow.recommendation_type == recommendation_type.value)
        stmt = base.order_by(ResearchRecommendationRow.created_at.desc()).limit(limit)
        res = await self._session.execute(stmt)
        return [_rr_from(r) for r in res.scalars().all()]


class PGClosedLoopSimulationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: ClosedLoopSimulation) -> None:
        existing = await self._session.get(ClosedLoopSimulationRow, obj.simulation_id)
        if existing:
            for k, v in _cls_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_cls_to(obj))
        await self._session.flush()

    async def find_by_id(self, org_id: str, id_val: str) -> ClosedLoopSimulation | None:
        row = await self._session.get(ClosedLoopSimulationRow, id_val)
        if row and row.organization_id == org_id:
            return _cls_from(row)
        return None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[ClosedLoopSimulation], int]:
        base = select(ClosedLoopSimulationRow).where(ClosedLoopSimulationRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(ClosedLoopSimulationRow)
            .where(ClosedLoopSimulationRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(ClosedLoopSimulationRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_cls_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(ClosedLoopSimulationRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGSimulationPolicyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, obj: SimulationPolicy) -> None:
        existing = await self._session.get(SimulationPolicyRow, obj.policy_id)
        if existing:
            for k, v in _sp_to(obj).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_sp_to(obj))
        await self._session.flush()

    async def find_by_id(self, org_id: str, id_val: str) -> SimulationPolicy | None:
        row = await self._session.get(SimulationPolicyRow, id_val)
        if row and row.organization_id == org_id:
            return _sp_from(row)
        return None

    async def list_by_organization(
        self, organization_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[Sequence[SimulationPolicy], int]:
        base = select(SimulationPolicyRow).where(SimulationPolicyRow.organization_id == organization_id)
        cnt = (
            select(func.count())
            .select_from(SimulationPolicyRow)
            .where(SimulationPolicyRow.organization_id == organization_id)
        )
        total = (await self._session.execute(cnt)).scalar() or 0
        res = await self._session.execute(
            base.order_by(SimulationPolicyRow.created_at.desc()).offset(offset).limit(limit)
        )
        return [_sp_from(r) for r in res.scalars().all()], total

    async def delete(self, organization_id: str, id_val: str) -> bool:
        row = await self._session.get(SimulationPolicyRow, id_val)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGEmergencyStopRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, stop: EmergencyStop) -> None:
        existing = await self._session.get(EmergencyStopRow, stop.stop_id)
        if existing:
            for k, v in _es_to(stop).__dict__.items():
                if k != "_sa_instance_state":
                    setattr(existing, k, v)
        else:
            self._session.add(_es_to(stop))
        await self._session.flush()

    async def find_by_id(self, stop_id: str) -> EmergencyStop | None:
        row = await self._session.get(EmergencyStopRow, stop_id)
        return _es_from(row) if row else None

    async def list_by_simulation(self, simulation_id: str, limit: int = 50) -> Sequence[EmergencyStop]:
        stmt = (
            select(EmergencyStopRow)
            .where(EmergencyStopRow.simulation_id == simulation_id)
            .order_by(EmergencyStopRow.created_at.desc())
            .limit(limit)
        )
        res = await self._session.execute(stmt)
        return [_es_from(r) for r in res.scalars().all()]
