"""护理评估与记录 API Router。"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from .deps import CurrentActor, get_current_actor
from .nursing_dto import (
    AssessmentListResponse,
    CreateAssessmentRequest,
    MeasureListResponse,
    NursingAssessmentDTO,
    NursingMeasureDTO,
    NursingObservationDTO,
    ObservationListResponse,
    RecordGCSRequest,
    RecordIntakeOutputRequest,
    RecordMeasureRequest,
    RecordVitalSignsRequest,
)

router = APIRouter(prefix="/api/v1/nursing", tags=["nursing"])


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _get_service(request: Request) -> object:
    """Get NursingService from app state."""
    from ..application.nursing_service import NursingService

    state = _get_state(request)
    return NursingService(
        assessment_repo=state.nursing_assessment_repo,  # type: ignore[attr-defined]
        observation_repo=state.nursing_observation_repo,  # type: ignore[attr-defined]
        measure_repo=state.nursing_measure_repo,  # type: ignore[attr-defined]
        clock=state.clock,  # type: ignore[attr-defined]
    )


def _assessment_to_dto(a: object) -> NursingAssessmentDTO:
    from ..domain.nursing import NursingAssessment

    assert isinstance(a, NursingAssessment)
    return NursingAssessmentDTO(
        assessment_id=a.assessment_id,
        organization_id=a.organization_id,
        patient_id=a.patient_id,
        encounter_id=a.encounter_id,
        patient_name=a.patient_name,
        bed_code=a.bed_code,
        dept_code=a.dept_code,
        assessment_type=a.assessment_type,
        status=a.status,
        score=a.score,
        risk_level=a.risk_level if a.risk_level else None,
        details=a.details,
        assessed_by=a.assessed_by,
        assessed_by_name=a.assessed_by_name,
        assessed_at=a.assessed_at.isoformat() if a.assessed_at else None,
        version=a.version,
    )


def _observation_to_dto(o: object) -> NursingObservationDTO:
    from ..domain.nursing import NursingObservation

    assert isinstance(o, NursingObservation)
    return NursingObservationDTO(
        observation_id=o.observation_id,
        organization_id=o.organization_id,
        patient_id=o.patient_id,
        encounter_id=o.encounter_id,
        observation_type=o.observation_type,
        observed_at=o.observed_at.isoformat(),
        heart_rate=o.heart_rate,
        systolic_bp=o.systolic_bp,
        diastolic_bp=o.diastolic_bp,
        spo2=o.spo2,
        respiratory_rate=o.respiratory_rate,
        temperature=o.temperature,
        intake_total_ml=o.intake_total_ml,
        output_total_ml=o.output_total_ml,
        intake_details=o.intake_details,
        output_details=o.output_details,
        drainage_type=o.drainage_type,
        drainage_ml=o.drainage_ml,
        drainage_character=o.drainage_character,
        gcs_eye=o.gcs_eye,
        gcs_verbal=o.gcs_verbal,
        gcs_motor=o.gcs_motor,
        gcs_total=o.gcs_total,
        note=o.note,
        recorded_by=o.recorded_by,
        recorded_by_name=o.recorded_by_name,
    )


def _measure_to_dto(m: object) -> NursingMeasureDTO:
    from ..domain.nursing import NursingMeasure

    assert isinstance(m, NursingMeasure)
    return NursingMeasureDTO(
        measure_id=m.measure_id,
        organization_id=m.organization_id,
        patient_id=m.patient_id,
        encounter_id=m.encounter_id,
        category=m.category,
        items=m.items,
        performed_at=m.performed_at.isoformat() if m.performed_at else None,
        performed_by=m.performed_by,
        performed_by_name=m.performed_by_name,
    )


def _parse_datetime(s: str) -> datetime:
    """Parse ISO format datetime string."""
    return datetime.fromisoformat(s).replace(tzinfo=UTC)


# ------------------------------------------------------------------
# 评估
# ------------------------------------------------------------------


@router.post("/assessments", status_code=201)
async def create_assessment(
    body: CreateAssessmentRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """创建护理评估。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingService
    from ..domain.nursing import AssessmentType, RiskLevel

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    assessment = await service.create_assessment(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        assessment_type=AssessmentType(body.assessment_type),
        patient_name=body.patient_name,
        bed_code=body.bed_code,
        dept_code=body.dept_code,
        assessed_by=actor.actor_id,
        assessed_by_name=actor.actor_id,
        score=body.score,
        risk_level=RiskLevel(body.risk_level) if body.risk_level else None,
        details=body.details,
    )
    return JSONResponse(status_code=201, content=_assessment_to_dto(assessment).model_dump())


@router.get("/assessments")
async def list_assessments(
    request: Request,
    patient_id: str | None = Query(None),
    assessment_type: str | None = Query(None),
    status: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """查询患者护理评估列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingService
    from ..domain.nursing import AssessmentStatus, AssessmentType

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    type_enum = AssessmentType(assessment_type) if assessment_type else None
    status_enum = AssessmentStatus(status) if status else None
    assessments = await service.list_patient_assessments(
        patient_id,
        actor.organization_id,
        assessment_type=type_enum,
        status=status_enum,
    )
    return JSONResponse(content=AssessmentListResponse(items=[_assessment_to_dto(a) for a in assessments]).model_dump())


@router.get("/assessments/{assessment_id}")
async def get_assessment(
    assessment_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取评估详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingAssessmentNotFoundError, NursingService

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    try:
        assessment = await service.get_assessment(assessment_id, actor.organization_id)
    except NursingAssessmentNotFoundError:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return JSONResponse(content=_assessment_to_dto(assessment).model_dump())


# ------------------------------------------------------------------
# 生命体征
# ------------------------------------------------------------------


@router.post("/vital-signs", status_code=201)
async def record_vital_signs(
    body: RecordVitalSignsRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """记录生命体征。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingService

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    observation = await service.record_vital_signs(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        observed_at=_parse_datetime(body.observed_at),
        heart_rate=body.heart_rate,
        systolic_bp=body.systolic_bp,
        diastolic_bp=body.diastolic_bp,
        spo2=body.spo2,
        respiratory_rate=body.respiratory_rate,
        temperature=body.temperature,
        recorded_by=actor.actor_id,
        recorded_by_name=body.recorded_by_name or actor.actor_id,
        note=body.note,
    )
    return JSONResponse(status_code=201, content=_observation_to_dto(observation).model_dump())


@router.get("/vital-signs")
async def list_vital_signs(
    request: Request,
    patient_id: str | None = Query(None),
    limit: int = Query(10, ge=1, le=100),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """查询患者最近的生命体征记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingService

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    observations = await service.get_latest_vital_signs(
        patient_id,
        actor.organization_id,
        limit=limit,
    )
    return JSONResponse(
        content=ObservationListResponse(items=[_observation_to_dto(o) for o in observations]).model_dump()
    )


# ------------------------------------------------------------------
# 出入量
# ------------------------------------------------------------------


@router.post("/intake-output", status_code=201)
async def record_intake_output(
    body: RecordIntakeOutputRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """记录出入量。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingService

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    observation = await service.record_intake_output(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        observed_at=_parse_datetime(body.observed_at),
        intake_total_ml=body.intake_total_ml,
        output_total_ml=body.output_total_ml,
        intake_details=body.intake_details,
        output_details=body.output_details,
        recorded_by=actor.actor_id,
        recorded_by_name=body.recorded_by_name or actor.actor_id,
        note=body.note,
    )
    return JSONResponse(status_code=201, content=_observation_to_dto(observation).model_dump())


# ------------------------------------------------------------------
# GCS
# ------------------------------------------------------------------


@router.post("/gcs", status_code=201)
async def record_gcs(
    body: RecordGCSRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """记录 GCS 评分。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingService

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    observation = await service.record_gcs(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        observed_at=_parse_datetime(body.observed_at),
        gcs_eye=body.gcs_eye,
        gcs_verbal=body.gcs_verbal,
        gcs_motor=body.gcs_motor,
        recorded_by=actor.actor_id,
        recorded_by_name=body.recorded_by_name or actor.actor_id,
        note=body.note,
    )
    return JSONResponse(status_code=201, content=_observation_to_dto(observation).model_dump())


# ------------------------------------------------------------------
# 护理措施
# ------------------------------------------------------------------


@router.post("/measures", status_code=201)
async def record_measure(
    body: RecordMeasureRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """记录护理措施。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingService
    from ..domain.nursing import MeasureCategory

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    measure = await service.record_measure(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        category=MeasureCategory(body.category),
        items=body.items,
        performed_by=actor.actor_id,
        performed_by_name=body.performed_by_name or actor.actor_id,
    )
    return JSONResponse(status_code=201, content=_measure_to_dto(measure).model_dump())


@router.get("/measures")
async def list_measures(
    request: Request,
    encounter_id: str = Query(...),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """查询护理措施列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.nursing_service import NursingService

    service: NursingService = _get_service(request)  # type: ignore[assignment]
    measures = await service.list_measures(encounter_id, actor.organization_id)
    return JSONResponse(content=MeasureListResponse(items=[_measure_to_dto(m) for m in measures]).model_dump())


