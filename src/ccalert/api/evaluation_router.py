"""风险评估 API：复用现有 EvaluationService。"""

from __future__ import annotations

import contextlib
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..application.event_generation_models import EventGenerationCommand
from ..domain.clinical_data import CLINICAL_CODE_TYPE_MAP, VALID_CLINICAL_CODES
from ..domain.enums import ScoreVariant
from ..domain.observation import Observation
from ..domain.patient_context import PatientContext
from ..domain.scoring.missing_policy import MissingDataPolicy
from .deps import AppState, CurrentActor, get_current_actor
from .dto import EvidenceItemDTO, MissingDataItemDTO
from .m7_dto import (
    EvaluateRequest,
    EvaluationResponseDTO,
    M7ErrorResponse,
    ScoreComponentDTO,
)

router = APIRouter(prefix="/api/v1")


def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _m7_error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=M7ErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


async def _build_patient_context(
    state: AppState,
    organization_id: str,
    facility_id: str,
    patient_id: str,
    encounter_id: str,
    evaluation_time: datetime,
) -> PatientContext:
    """从临床数据仓库构建 PatientContext。"""
    # Get encounter info
    encounter = await state.encounter_record_repo.find_by_id(organization_id, encounter_id)
    assert encounter is not None

    # Get all clinical data for this encounter
    items = await state.clinical_data_repo.list_by_encounter(
        organization_id=organization_id,
        encounter_id=encounter_id,
        limit=500,
        include_history=False,
    )

    # Convert to observations
    observations: list[Observation] = []
    for item in items:
        if item.code not in VALID_CLINICAL_CODES:
            continue
        # Only include items that are observation or lab type
        item_type = CLINICAL_CODE_TYPE_MAP.get(item.code, "")
        if item_type in ("observation", "lab"):
            from ..domain.enums import ObservationCategory

            category = ObservationCategory.VITAL_SIGN if item_type == "observation" else ObservationCategory.LABORATORY
            obs = Observation(
                category=category,
                code=item.code,
                display_name=item.code,
                value_number=float(item.value) if isinstance(item.value, (int, float)) else None,
                value_text=str(item.value) if isinstance(item.value, str) else None,
                unit=item.unit,
                observed_at=item.clinical_time,
                source_system=item.source_code,
                source_record_id=item.item_id,
                data_quality=item.data_quality,
            )
            observations.append(obs)

    # Build PatientContext
    return PatientContext(
        organization_id=organization_id,
        facility_id=facility_id,
        patient_id=patient_id,
        encounter_id=encounter_id,
        encounter_type="inpatient",
        snapshot_time=evaluation_time,
        observations=observations,
        admission_time=encounter.admitted_at,
    )


@router.post("/encounters/{encounter_id}/evaluate", response_model=EvaluationResponseDTO)
async def evaluate_encounter(
    encounter_id: str,
    body: EvaluateRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EvaluationResponseDTO | JSONResponse:
    """对住院记录执行风险评估。

    复用现有 EvaluationService 和 RiskEventService。
    """
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    organization_id = actor.organization_id

    # Verify encounter exists and belongs to the same org
    encounter = await state.encounter_record_repo.find_by_id(organization_id, encounter_id)
    if encounter is None:
        return _m7_error(404, "not_found", "住院记录不存在")

    # Parse score variant
    try:
        score_variant = ScoreVariant(body.score_variant)
    except ValueError:
        return _m7_error(422, "invalid_variant", f"不支持的评分变体: {body.score_variant}")

    # Build PatientContext from clinical data
    try:
        patient_context = await _build_patient_context(
            state=state,
            organization_id=organization_id,
            facility_id=encounter.facility_id,
            patient_id=encounter.patient_id,
            encounter_id=encounter_id,
            evaluation_time=body.evaluation_time,
        )
    except Exception as e:
        return _m7_error(500, "context_error", f"构建患者上下文失败: {e}")

    # Create evaluation request
    from ..application.evaluation_service import EvaluationRequest

    eval_request = EvaluationRequest(
        organization_id=organization_id,
        facility_id=encounter.facility_id,
        patient_id=encounter.patient_id,
        encounter_id=encounter_id,
        score_variant=score_variant,
        evaluation_time=body.evaluation_time,
        patient_context=patient_context,
        missing_data_policy=MissingDataPolicy.STRICT_PARTIAL,
        correlation_id=body.correlation_id or None,
    )

    # Execute evaluation
    assert state.evaluation_service is not None
    try:
        eval_result = state.evaluation_service.evaluate(eval_request)
    except Exception as e:
        return _m7_error(500, "evaluation_error", f"评估失败: {e}")

    # Try to create RiskEvent if conditions are met
    event_id = ""
    event_action = ""
    event_reason = ""
    deduplication_key = ""
    episode_key = ""
    event_version: int | None = None
    generated_task_id = ""

    if eval_result.can_enter_notification and state.event_service is not None:
        with contextlib.suppress(Exception):
            command = EventGenerationCommand(
                finding=eval_result.finding,
                evaluation_result_status=eval_result.result_status,
                organization_id=organization_id,
                facility_id=encounter.facility_id,
                patient_id=encounter.patient_id,
                encounter_id=encounter_id,
                evaluation_time=body.evaluation_time,
                input_snapshot_hash=eval_result.input_snapshot_hash,
                rulepack_hash=eval_result.rulepack_hash,
                correlation_id=body.correlation_id or None,
            )
            event_result = await state.event_service.generate(command)
            if event_result.event is not None:
                event_id = event_result.event.event_id
                event_action = event_result.action.value if event_result.action else ""
                event_reason = event_result.reason_code.value if event_result.reason_code else ""
                deduplication_key = event_result.event.deduplication_key
                episode_key = event_result.event.episode_key
                event_version = event_result.event.version

                # Try to get generated task
                tasks = await state.task_repo.find_open_by_event(organization_id, event_id)
                if tasks:
                    generated_task_id = tasks[0].task_id

    # Build response
    score_components = [
        ScoreComponentDTO(
            name=comp.name,
            score=comp.score_points,
            max_score=None,
            is_missing=comp.is_missing,
            observed_at=comp.observed_at.isoformat() if comp.observed_at else None,
            value=comp.canonical_value,
            unit=comp.canonical_unit or "",
        )
        for comp in eval_result.score_result.components
    ]

    evidence = [
        EvidenceItemDTO(
            code=ev.code,
            display_name=ev.display_name,
            value_number=ev.value_number,
            value_text=ev.value_text,
            unit=ev.unit,
            observed_at=ev.observed_at.isoformat(),
            data_quality=ev.data_quality.value,
            rationale=ev.rationale,
        )
        for ev in eval_result.evidence
    ]

    missing_data = [
        MissingDataItemDTO(
            code=md.code,
            display_name=md.display_name,
            category=md.category.value,
            reason=md.reason,
            impact=md.impact,
        )
        for md in eval_result.missing_data
    ]

    return EvaluationResponseDTO(
        evaluation_id=eval_result.evaluation_id,
        finding_id=eval_result.finding.finding_id,
        input_snapshot_hash=eval_result.input_snapshot_hash,
        score_total=eval_result.score_result.total_score,
        score_name=eval_result.score_result.score_name,
        score_components=score_components,
        severity=eval_result.finding.severity.value,
        result_status=eval_result.result_status,
        exclusion_reasons=eval_result.warnings,
        data_quality_flags=eval_result.data_quality_flags,
        evidence=evidence,
        missing_data=missing_data,
        event_id=event_id,
        event_action=event_action,
        event_reason=event_reason,
        deduplication_key=deduplication_key,
        episode_key=episode_key,
        event_version=event_version,
        generated_task_id=generated_task_id,
        warnings=eval_result.warnings,
    )
