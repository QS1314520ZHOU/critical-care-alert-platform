"""转运评估 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..domain.transfer_assessment import TransferAssessment, TransferAssessmentTimelineEntry
from .deps import CurrentActor, get_current_actor
from .transfer_assessment_dto import (
    AssessmentListResponse,
    AssessmentStatsDTO,
    AssessmentTimelineEntryDTO,
    AssessmentTimelineResponse,
    AssessmentTransitionRequest,
    CreateAssessmentRequest,
    TransferAssessmentDTO,
)

router = APIRouter(prefix="/api/v1/transfer-assessments")

_STATUS_LABELS = {
    "draft": "草稿",
    "submitted": "已提交",
    "reviewed": "已审核",
    "approved": "已批准",
    "rejected": "已拒绝",
    "cancelled": "已取消",
}

_RISK_LABELS = {
    "low": "低风险",
    "moderate": "中风险",
    "high": "高风险",
    "critical": "极高风险",
}


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _to_dto(a: TransferAssessment) -> TransferAssessmentDTO:
    return TransferAssessmentDTO(
        assessment_id=a.assessment_id,
        organization_id=a.organization_id,
        patient_id=a.patient_id,
        encounter_id=a.encounter_id,
        patient_name=a.patient_name,
        patient_age=a.patient_age,
        patient_gender=a.patient_gender,
        bed_code=a.bed_code,
        dept_code=a.dept_code,
        dept_name=a.dept_name,
        diagnosis=a.diagnosis,
        transfer_type=a.transfer_type.value,
        source_location=a.source_location,
        destination_location=a.destination_location,
        transfer_reason=a.transfer_reason,
        vital_signs_score=a.vital_signs_score,
        respiratory_score=a.respiratory_score,
        circulatory_score=a.circulatory_score,
        neurological_score=a.neurological_score,
        medication_score=a.medication_score,
        equipment_score=a.equipment_score,
        total_score=a.total_score,
        risk_level=a.risk_level.value,
        risk_level_label=_RISK_LABELS.get(a.risk_level.value, a.risk_level.value),
        is_transferable=a.is_transferable,
        required_equipment=a.required_equipment,
        required_personnel=a.required_personnel,
        notes=a.notes,
        event_id=a.event_id,
        consultation_id=a.consultation_id,
        assessor_id=a.assessor_id,
        assessor_name=a.assessor_name,
        assessed_at=a.assessed_at.isoformat() if a.assessed_at else "",
        reviewer_id=a.reviewer_id,
        reviewer_name=a.reviewer_name,
        reviewed_at=a.reviewed_at.isoformat() if a.reviewed_at else "",
        review_notes=a.review_notes,
        status=a.status.value,
        status_label=_STATUS_LABELS.get(a.status.value, a.status.value),
        version=a.version,
    )


def _timeline_to_dto(entry: TransferAssessmentTimelineEntry) -> AssessmentTimelineEntryDTO:
    return AssessmentTimelineEntryDTO(
        entry_id=entry.entry_id,
        status=entry.status.value,
        actor_id=entry.actor_id,
        actor_name=entry.actor_name,
        timestamp=entry.timestamp.isoformat(),
        note=entry.note,
    )


@router.post("", response_model=TransferAssessmentDTO)
async def create_assessment(
    body: CreateAssessmentRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TransferAssessmentDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "transfer_assessment_service") and state.transfer_assessment_service is not None
    assessment = await state.transfer_assessment_service.create_assessment(
        organization_id=actor.organization_id,
        facility_id=actor.facility_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        patient_name=body.patient_name,
        patient_age=body.patient_age,
        patient_gender=body.patient_gender,
        bed_code=body.bed_code,
        dept_code=body.dept_code,
        dept_name=body.dept_name,
        diagnosis=body.diagnosis,
        transfer_type=body.transfer_type,
        source_location=body.source_location,
        destination_location=body.destination_location,
        transfer_reason=body.transfer_reason,
        vital_signs_score=body.vital_signs_score,
        respiratory_score=body.respiratory_score,
        circulatory_score=body.circulatory_score,
        neurological_score=body.neurological_score,
        medication_score=body.medication_score,
        equipment_score=body.equipment_score,
        required_equipment=body.required_equipment,
        required_personnel=body.required_personnel,
        notes=body.notes,
        assessor_id=actor.actor_id,
        assessor_name=body.assessor_name,
        event_id=body.event_id,
        consultation_id=body.consultation_id,
    )
    return _to_dto(assessment)


@router.get("", response_model=AssessmentListResponse)
async def list_pending_review(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AssessmentListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "transfer_assessment_service") and state.transfer_assessment_service is not None
    assessments = await state.transfer_assessment_service.list_pending_review(actor.organization_id)
    return AssessmentListResponse(
        assessments=[_to_dto(a) for a in assessments],
        total_count=len(assessments),
    )


@router.get("/stats/summary", response_model=AssessmentStatsDTO)
async def get_assessment_stats(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AssessmentStatsDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "transfer_assessment_service") and state.transfer_assessment_service is not None
    stats = await state.transfer_assessment_service.get_stats(actor.organization_id)
    return AssessmentStatsDTO(**stats)


@router.get("/{assessment_id}", response_model=TransferAssessmentDTO)
async def get_assessment(
    assessment_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TransferAssessmentDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "transfer_assessment_service") and state.transfer_assessment_service is not None
    assessment = await state.transfer_assessment_service.get_assessment(assessment_id, actor.organization_id)
    if assessment is None:
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": "转运评估不存在"})
    return _to_dto(assessment)


@router.post("/{assessment_id}/transition", response_model=TransferAssessmentDTO)
async def transition_assessment(
    assessment_id: str,
    body: AssessmentTransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TransferAssessmentDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "transfer_assessment_service") and state.transfer_assessment_service is not None
    try:
        assessment = await state.transfer_assessment_service.transition(
            assessment_id,
            organization_id=actor.organization_id,
            target_status=body.target_status,
            actor_id=actor.actor_id,
            note=body.note,
            expected_version=body.expected_version,
            review_notes=body.review_notes,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    except Exception as e:
        error_str = str(e)
        if "乐观锁" in error_str:
            return JSONResponse(status_code=409, content={"error": "version_conflict", "detail": error_str})
        if "非法状态转换" in error_str:
            return JSONResponse(status_code=409, content={"error": "invalid_transition", "detail": error_str})
        return JSONResponse(status_code=500, content={"error": "internal_error", "detail": error_str})
    return _to_dto(assessment)


@router.get("/{assessment_id}/timeline", response_model=AssessmentTimelineResponse)
async def get_assessment_timeline(
    assessment_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AssessmentTimelineResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "transfer_assessment_service") and state.transfer_assessment_service is not None
    entries = await state.transfer_assessment_service.get_timeline(assessment_id)
    return AssessmentTimelineResponse(
        assessment_id=assessment_id,
        entries=[_timeline_to_dto(e) for e in entries],
    )
