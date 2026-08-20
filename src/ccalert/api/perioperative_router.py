"""围术期与手麻协同 API Router。"""

from __future__ import annotations

from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from .deps import CurrentActor, get_current_actor
from .perioperative_dto import (
    AddTeamMemberRequest,
    AddVitalSignsRequest,
    AdvancePhaseRequest,
    CreatePreOpAssessmentRequest,
    IntraOpRecordDTO,
    IntraOpVitalSignDTO,
    PostOpRecoveryDTO,
    PreOpAssessmentDTO,
    ScheduleSurgeryRequest,
    SurgeryDTO,
    SurgeryListResponse,
    SurgeryTeamMemberDTO,
    TransitionSurgeryRequest,
)

router = APIRouter(prefix="/api/v1/perioperative", tags=["perioperative"])


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _get_service(request: Request) -> object:
    """Get PerioperativeService from app state."""
    from ..application.perioperative_service import PerioperativeService

    state = _get_state(request)
    return PerioperativeService(
        surgery_repo=state.surgery_repo,  # type: ignore[attr-defined]
        preop_repo=state.preop_assessment_repo,  # type: ignore[attr-defined]
        intraop_repo=state.intraop_record_repo,  # type: ignore[attr-defined]
        postop_repo=state.postop_recovery_repo,  # type: ignore[attr-defined]
        clock=state.clock,  # type: ignore[attr-defined]
    )


def _surgery_to_dto(s: object) -> SurgeryDTO:
    from ..domain.perioperative import Surgery

    assert isinstance(s, Surgery)
    return SurgeryDTO(
        surgery_id=s.surgery_id,
        organization_id=s.organization_id,
        patient_id=s.patient_id,
        encounter_id=s.encounter_id,
        patient_name=s.patient_name,
        patient_age=s.patient_age,
        patient_gender=s.patient_gender,
        bed_code=s.bed_code,
        surgery_name=s.surgery_name,
        surgery_type=s.surgery_type,
        or_room=s.or_room,
        scheduled_start=s.scheduled_start.isoformat() if s.scheduled_start else None,
        scheduled_end=s.scheduled_end.isoformat() if s.scheduled_end else None,
        actual_start=s.actual_start.isoformat() if s.actual_start else None,
        actual_end=s.actual_end.isoformat() if s.actual_end else None,
        anesthesia_type=s.anesthesia_type,
        status=s.status,
        version=s.version,
        surgeon_id=s.surgeon_id,
        surgeon_name=s.surgeon_name,
        anesthesiologist_id=s.anesthesiologist_id,
        anesthesiologist_name=s.anesthesiologist_name,
        team_members=[SurgeryTeamMemberDTO(actor_id=m.actor_id, name=m.name, role=m.role) for m in s.team_members],
        bleeding_risk=s.bleeding_risk,
        risk_notes=s.risk_notes,
    )


def _parse_dt(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=UTC)


def _handle_error(exc: Exception) -> JSONResponse:
    from ..application.perioperative_service import SurgeryNotFoundError

    if isinstance(exc, SurgeryNotFoundError):
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": str(exc)})
    return JSONResponse(status_code=500, content={"error": "internal_error", "detail": str(exc)})


# ------------------------------------------------------------------
# 手术排程
# ------------------------------------------------------------------


@router.post("/surgeries", status_code=201)
async def schedule_surgery(
    body: ScheduleSurgeryRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """排程一台手术。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService
    from ..domain.perioperative import AnesthesiaType, RiskLevel

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    try:
        surgery = await service.schedule_surgery(
            organization_id=actor.organization_id,
            patient_id=body.patient_id,
            encounter_id=body.encounter_id,
            surgery_name=body.surgery_name,
            or_room=body.or_room,
            scheduled_start=_parse_dt(body.scheduled_start),
            scheduled_end=_parse_dt(body.scheduled_end),
            anesthesia_type=AnesthesiaType(body.anesthesia_type),
            patient_name=body.patient_name,
            patient_age=body.patient_age,
            patient_gender=body.patient_gender,
            bed_code=body.bed_code,
            surgery_type=body.surgery_type,
            surgeon_id=body.surgeon_id,
            surgeon_name=body.surgeon_name,
            anesthesiologist_id=body.anesthesiologist_id,
            anesthesiologist_name=body.anesthesiologist_name,
            bleeding_risk=RiskLevel(body.bleeding_risk),
            risk_notes=body.risk_notes,
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(status_code=201, content=_surgery_to_dto(surgery).model_dump())


@router.get("/surgeries")
async def list_surgeries(
    request: Request,
    target_date: str | None = Query(None, description="目标日期 YYYY-MM-DD"),
    status: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """按日期查询手术列表。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService
    from ..domain.perioperative import SurgeryStatus

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    status_enum = SurgeryStatus(status) if status else None
    surgeries = await service.list_surgeries_by_date(
        actor.organization_id,
        date.fromisoformat(target_date) if target_date else None,
        status=status_enum,
    )
    return JSONResponse(content=SurgeryListResponse(items=[_surgery_to_dto(s) for s in surgeries]).model_dump())


@router.get("/surgeries/{surgery_id}")
async def get_surgery(
    surgery_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取手术详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    try:
        surgery = await service.get_surgery(surgery_id, actor.organization_id)
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_surgery_to_dto(surgery).model_dump())


@router.post("/surgeries/{surgery_id}/transition")
async def transition_surgery(
    surgery_id: str,
    body: TransitionSurgeryRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """手术状态转换。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService
    from ..domain.perioperative import SurgeryStatus

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    try:
        surgery = await service.transition_surgery(
            surgery_id,
            actor.organization_id,
            SurgeryStatus(body.target_status),
            expected_version=body.expected_version,
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(content=_surgery_to_dto(surgery).model_dump())


@router.post("/surgeries/{surgery_id}/team", status_code=201)
async def add_team_member(
    surgery_id: str,
    body: AddTeamMemberRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """添加团队成员。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    try:
        surgery = await service.add_team_member(
            surgery_id,
            actor.organization_id,
            body.actor_id,
            body.name,
            body.role,
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(status_code=201, content=_surgery_to_dto(surgery).model_dump())


# ------------------------------------------------------------------
# 术前评估
# ------------------------------------------------------------------


@router.post("/surgeries/{surgery_id}/preop", status_code=201)
async def create_preop_assessment(
    surgery_id: str,
    body: CreatePreOpAssessmentRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """创建术前评估。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService
    from ..domain.perioperative import ASAGrade, RiskLevel

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    assessment = await service.create_preop_assessment(
        organization_id=actor.organization_id,
        surgery_id=surgery_id,
        asa_grade=ASAGrade(body.asa_grade),
        cardiac_function=body.cardiac_function,
        lee_score=body.lee_score,
        lee_risk=RiskLevel(body.lee_risk),
        mallampati=body.mallampati,
        mouth_opening=body.mouth_opening,
        neck_mobility=body.neck_mobility,
        difficult_airway_risk=RiskLevel(body.difficult_airway_risk),
        platelet_count=body.platelet_count,
        pt=body.pt,
        aptt=body.aptt,
        bleeding_risk=RiskLevel(body.bleeding_risk),
        checklist=body.checklist,
        assessed_by=actor.actor_id,
    )
    return JSONResponse(
        status_code=201,
        content=PreOpAssessmentDTO(
            assessment_id=assessment.assessment_id,
            surgery_id=assessment.surgery_id,
            asa_grade=assessment.asa_grade,
            cardiac_function=assessment.cardiac_function,
            lee_score=assessment.lee_score,
            lee_risk=assessment.lee_risk,
            mallampati=assessment.mallampati,
            mouth_opening=assessment.mouth_opening,
            neck_mobility=assessment.neck_mobility,
            difficult_airway_risk=assessment.difficult_airway_risk,
            platelet_count=assessment.platelet_count,
            pt=assessment.pt,
            aptt=assessment.aptt,
            bleeding_risk=assessment.bleeding_risk,
            checklist=assessment.checklist,
            assessed_by=assessment.assessed_by,
            assessed_at=assessment.assessed_at.isoformat() if assessment.assessed_at else None,
        ).model_dump(),
    )


@router.get("/surgeries/{surgery_id}/preop")
async def get_preop_assessment(
    surgery_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取术前评估。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    assessment = await service.get_preop_assessment(surgery_id, actor.organization_id)
    if assessment is None:
        return JSONResponse(status_code=404, content={"error": "not_found"})
    return JSONResponse(
        content=PreOpAssessmentDTO(
            assessment_id=assessment.assessment_id,
            surgery_id=assessment.surgery_id,
            asa_grade=assessment.asa_grade,
            cardiac_function=assessment.cardiac_function,
            lee_score=assessment.lee_score,
            lee_risk=assessment.lee_risk,
            mallampati=assessment.mallampati,
            mouth_opening=assessment.mouth_opening,
            neck_mobility=assessment.neck_mobility,
            difficult_airway_risk=assessment.difficult_airway_risk,
            platelet_count=assessment.platelet_count,
            pt=assessment.pt,
            aptt=assessment.aptt,
            bleeding_risk=assessment.bleeding_risk,
            checklist=assessment.checklist,
            assessed_by=assessment.assessed_by,
            assessed_at=assessment.assessed_at.isoformat() if assessment.assessed_at else None,
        ).model_dump(),
    )


# ------------------------------------------------------------------
# 术中记录
# ------------------------------------------------------------------


@router.post("/surgeries/{surgery_id}/intraop", status_code=201)
async def create_intraop_record(
    surgery_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """创建术中记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    record = await service.create_intraop_record(
        organization_id=actor.organization_id,
        surgery_id=surgery_id,
    )
    return JSONResponse(
        status_code=201,
        content=IntraOpRecordDTO(
            record_id=record.record_id,
            surgery_id=record.surgery_id,
            anesthesia_start=record.anesthesia_start.isoformat() if record.anesthesia_start else None,
            anesthesia_end=record.anesthesia_end.isoformat() if record.anesthesia_end else None,
            anesthesia_notes=record.anesthesia_notes,
            surgery_start=record.surgery_start.isoformat() if record.surgery_start else None,
            surgery_end=record.surgery_end.isoformat() if record.surgery_end else None,
            surgery_notes=record.surgery_notes,
            vital_signs=[],
            blood_loss_ml=record.blood_loss_ml,
            urine_output_ml=record.urine_output_ml,
            medications=record.medications,
        ).model_dump(),
    )


@router.post("/surgeries/{surgery_id}/intraop/vitals", status_code=201)
async def add_vital_signs(
    surgery_id: str,
    body: AddVitalSignsRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """添加术中生命体征。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService
    from ..domain.perioperative import IntraOpVitalSign

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    vital = IntraOpVitalSign(
        recorded_at=_parse_dt(body.recorded_at),
        heart_rate=body.heart_rate,
        systolic_bp=body.systolic_bp,
        diastolic_bp=body.diastolic_bp,
        spo2=body.spo2,
        temperature=body.temperature,
        etco2=body.etco2,
    )
    try:
        record = await service.add_vital_signs(surgery_id, actor.organization_id, vital)
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(
        status_code=201,
        content=IntraOpRecordDTO(
            record_id=record.record_id,
            surgery_id=record.surgery_id,
            anesthesia_start=record.anesthesia_start.isoformat() if record.anesthesia_start else None,
            anesthesia_end=record.anesthesia_end.isoformat() if record.anesthesia_end else None,
            anesthesia_notes=record.anesthesia_notes,
            surgery_start=record.surgery_start.isoformat() if record.surgery_start else None,
            surgery_end=record.surgery_end.isoformat() if record.surgery_end else None,
            surgery_notes=record.surgery_notes,
            vital_signs=[
                IntraOpVitalSignDTO(
                    recorded_at=v.recorded_at.isoformat(),
                    heart_rate=v.heart_rate,
                    systolic_bp=v.systolic_bp,
                    diastolic_bp=v.diastolic_bp,
                    spo2=v.spo2,
                    temperature=v.temperature,
                    etco2=v.etco2,
                )
                for v in record.vital_signs
            ],
            blood_loss_ml=record.blood_loss_ml,
            urine_output_ml=record.urine_output_ml,
            medications=record.medications,
        ).model_dump(),
    )


# ------------------------------------------------------------------
# 术后转归
# ------------------------------------------------------------------


@router.post("/surgeries/{surgery_id}/recovery", status_code=201)
async def create_postop_recovery(
    surgery_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """创建术后转归记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    recovery = await service.create_postop_recovery(
        organization_id=actor.organization_id,
        surgery_id=surgery_id,
    )
    return JSONResponse(
        status_code=201,
        content=PostOpRecoveryDTO(
            recovery_id=recovery.recovery_id,
            surgery_id=recovery.surgery_id,
            current_phase=recovery.current_phase,
            phases=recovery.phases,
            aldrete_score=recovery.aldrete_score,
            consciousness=recovery.consciousness,
            respiratory_rate=recovery.respiratory_rate,
            pain_score=recovery.pain_score,
            oxygen_therapy=recovery.oxygen_therapy,
            extubation_status=recovery.extubation_status,
            target_unit=recovery.target_unit,
            transfer_reason=recovery.transfer_reason,
        ).model_dump(),
    )


@router.post("/surgeries/{surgery_id}/recovery/advance")
async def advance_phase(
    surgery_id: str,
    body: AdvancePhaseRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """推进术后转归阶段。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    from ..application.perioperative_service import PerioperativeService
    from ..domain.perioperative import RecoveryPhase

    service: PerioperativeService = _get_service(request)  # type: ignore[assignment]
    try:
        recovery = await service.advance_phase(
            surgery_id,
            actor.organization_id,
            RecoveryPhase(body.target_phase),
            aldrete_score=body.aldrete_score,
            consciousness=body.consciousness,
            respiratory_rate=body.respiratory_rate,
            pain_score=body.pain_score,
            oxygen_therapy=body.oxygen_therapy,
            extubation_status=body.extubation_status,
            assessed_by=actor.actor_id,
        )
    except Exception as exc:
        return _handle_error(exc)
    return JSONResponse(
        content=PostOpRecoveryDTO(
            recovery_id=recovery.recovery_id,
            surgery_id=recovery.surgery_id,
            current_phase=recovery.current_phase,
            phases=recovery.phases,
            aldrete_score=recovery.aldrete_score,
            consciousness=recovery.consciousness,
            respiratory_rate=recovery.respiratory_rate,
            pain_score=recovery.pain_score,
            oxygen_therapy=recovery.oxygen_therapy,
            extubation_status=recovery.extubation_status,
            target_unit=recovery.target_unit,
            transfer_reason=recovery.transfer_reason,
        ).model_dump(),
    )


