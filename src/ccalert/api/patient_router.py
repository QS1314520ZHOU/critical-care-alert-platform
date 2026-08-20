"""患者管理、住院记录、临床数据录入 API。"""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.clinical_data import (
    CLINICAL_CODE_DISPLAY_NAME,
    CLINICAL_CODE_TYPE_MAP,
    CLINICAL_CODE_UNIT_MAP,
    VALID_CLINICAL_CODES,
    ClinicalDataItem,
)
from ..domain.commands import uuid_hex
from ..domain.enums import DataQuality
from ..domain.patient_record import EncounterRecord, PatientRecord
from .deps import AppState, CurrentActor, get_current_actor
from .m7_dto import (
    ClinicalDataItemDTO,
    ClinicalDataListDTO,
    ClinicalDataRequest,
    CreateEncounterRequest,
    CreatePatientRequest,
    DischargeRequest,
    EncounterListDTO,
    EncounterRecordDTO,
    M7ErrorResponse,
    PatientListDTO,
    PatientRecordDTO,
)

router = APIRouter(prefix="/api/v1")

def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]

def _m7_error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=M7ErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )

def _patient_to_dto(p: PatientRecord) -> PatientRecordDTO:
    return PatientRecordDTO(
        organization_id=p.actor.organization_id,
        facility_id=p.facility_id,
        patient_id=p.patient_id,
        status=p.status,
        created_at=p.created_at.isoformat(),
        archived_at=p.archived_at.isoformat() if p.archived_at else None,
        metadata=dict(p.metadata),
    )

def _encounter_to_dto(e: EncounterRecord) -> EncounterRecordDTO:
    return EncounterRecordDTO(
        organization_id=e.actor.organization_id,
        facility_id=e.facility_id,
        patient_id=e.patient_id,
        encounter_id=e.encounter_id,
        status=e.status,
        admitted_at=e.admitted_at.isoformat(),
        discharged_at=e.discharged_at.isoformat() if e.discharged_at else None,
        care_unit_code=e.care_unit_code,
        created_at=e.created_at.isoformat(),
        version=e.version,
    )

def _clinical_data_to_dto(item: ClinicalDataItem) -> ClinicalDataItemDTO:
    return ClinicalDataItemDTO(
        item_id=item.item_id,
        organization_id=item.actor.organization_id,
        facility_id=item.facility_id,
        patient_id=item.patient_id,
        encounter_id=item.encounter_id,
        item_type=item.item_type,
        code=item.code,
        display_name=CLINICAL_CODE_DISPLAY_NAME.get(item.code, item.code),
        value=item.value,
        unit=item.unit,
        clinical_time=item.clinical_time.isoformat(),
        available_at=item.available_at.isoformat(),
        revision=item.revision,
        supersedes_item_id=item.supersedes_item_id,
        source_code=item.source_code,
        data_quality=item.data_quality.value,
    )

# ---------------------------------------------------------------------------
# Patient CRUD
# ---------------------------------------------------------------------------

@router.post("/patients", response_model=PatientRecordDTO)
async def create_patient(
    body: CreatePatientRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008  # noqa: B008
) -> PatientRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """创建脱敏患者记录。"""
    state = _get_state(request)
    now = datetime.now(UTC)
    patient_id = f"patient-{uuid_hex()[:12]}"

    record = PatientRecord(
        organization_id=actor.organization_id,
        facility_id=body.facility_id,
        patient_id=patient_id,
        status="active",
        created_at=now,
        metadata=body.metadata,
    )

    await state.patient_record_repo.save(record)
    return _patient_to_dto(record)

@router.get("/patients", response_model=PatientListDTO)
async def list_patients(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    facility_id: str | None = Query(None, description="院区 ID"),
    status: str | None = Query(None, description="状态过滤"),
    limit: int = Query(50, ge=1, le=100),
    cursor: str | None = Query(None),
) -> PatientListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """列出患者。"""
    state = _get_state(request)

    patients = await state.patient_record_repo.list_by_org(
        organization_id=actor.organization_id,
        facility_id=facility_id,
        status=status,
        limit=limit + 1,
        cursor=cursor,
    )

    has_more = len(patients) > limit
    patients = patients[:limit]
    next_cursor = patients[-1].patient_id if has_more and patients else None

    return PatientListDTO(
        patients=[_patient_to_dto(p) for p in patients],
        total_count=len(patients),
        next_cursor=next_cursor,
    )

@router.get("/patients/{patient_id}", response_model=PatientRecordDTO)
async def get_patient(
    patient_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> PatientRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """获取患者详情。"""
    state = _get_state(request)

    record = await state.patient_record_repo.find_by_id(actor.organization_id, patient_id)
    if record is None:
        return _m7_error(404, "not_found", "患者不存在")

    return _patient_to_dto(record)

# ---------------------------------------------------------------------------
# Encounter CRUD
# ---------------------------------------------------------------------------

@router.post("/patients/{patient_id}/encounters", response_model=EncounterRecordDTO)
async def create_encounter(
    patient_id: str,
    body: CreateEncounterRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008  # noqa: B008
) -> EncounterRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """为患者创建住院记录。"""
    state = _get_state(request)
    now = datetime.now(UTC)

    # Verify patient exists and belongs to the same org
    patient = await state.patient_record_repo.find_by_id(actor.organization_id, patient_id)
    if patient is None:
        return _m7_error(404, "not_found", "患者不存在")
    if patient.facility_id != body.facility_id:
        return _m7_error(422, "scope_mismatch", "院区不匹配")

    encounter_id = f"encounter-{uuid_hex()[:12]}"
    record = EncounterRecord(
        organization_id=actor.organization_id,
        facility_id=body.facility_id,
        patient_id=patient_id,
        encounter_id=encounter_id,
        status="active",
        admitted_at=body.admitted_at or now,
        care_unit_code=body.care_unit_code,
        created_at=now,
        version=1,
    )

    await state.encounter_record_repo.save(record, expected_version=0)
    return _encounter_to_dto(record)

@router.get("/patients/{patient_id}/encounters", response_model=EncounterListDTO)
async def list_encounters(
    patient_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
) -> EncounterListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """列出患者的住院记录。"""
    state = _get_state(request)

    # Verify patient exists
    patient = await state.patient_record_repo.find_by_id(actor.organization_id, patient_id)
    if patient is None:
        return _m7_error(404, "not_found", "患者不存在")

    encounters = await state.encounter_record_repo.list_by_patient(
        organization_id=actor.organization_id,
        patient_id=patient_id,
        status=status,
        limit=limit,
    )

    return EncounterListDTO(
        encounters=[_encounter_to_dto(e) for e in encounters],
        total_count=len(encounters),
    )

@router.get("/encounters/{encounter_id}", response_model=EncounterRecordDTO)
async def get_encounter(
    encounter_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EncounterRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """获取住院记录详情。"""
    state = _get_state(request)

    record = await state.encounter_record_repo.find_by_id(actor.organization_id, encounter_id)
    if record is None:
        return _m7_error(404, "not_found", "住院记录不存在")

    return _encounter_to_dto(record)

@router.post("/encounters/{encounter_id}/discharge", response_model=EncounterRecordDTO)
async def discharge_encounter(
    encounter_id: str,
    body: DischargeRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008  # noqa: B008
) -> EncounterRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """出院操作。"""
    state = _get_state(request)
    now = datetime.now(UTC)

    record = await state.encounter_record_repo.find_by_id(actor.organization_id, encounter_id)
    if record is None:
        return _m7_error(404, "not_found", "住院记录不存在")
    if record.status == "discharged":
        return _m7_error(409, "already_discharged", "该住院记录已出院")

    discharged = record.model_copy(
        update={
            "status": "discharged",
            "discharged_at": body.discharged_at or now,
            "version": record.version + 1,
        }
    )

    await state.encounter_record_repo.save(discharged, expected_version=record.version)
    return _encounter_to_dto(discharged)

# ---------------------------------------------------------------------------
# Clinical Data
# ---------------------------------------------------------------------------

@router.post("/encounters/{encounter_id}/clinical-data", response_model=ClinicalDataListDTO)
async def create_clinical_data(
    encounter_id: str,
    body: ClinicalDataRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008  # noqa: B008
) -> ClinicalDataListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """录入临床数据。"""
    state = _get_state(request)
    now = datetime.now(UTC)

    # Verify encounter exists and belongs to the same org
    encounter = await state.encounter_record_repo.find_by_id(actor.organization_id, encounter_id)
    if encounter is None:
        return _m7_error(404, "not_found", "住院记录不存在")

    # Validate and create items
    created_items: list[ClinicalDataItem] = []
    errors: list[str] = []

    for idx, entry in enumerate(body.items, 1):
        # Validate code
        if entry.code not in VALID_CLINICAL_CODES:
            errors.append(f"第 {idx} 行: 未知的临床数据代码 '{entry.code}'")
            continue

        # Validate unit
        expected_unit = CLINICAL_CODE_UNIT_MAP.get(entry.code, "")
        if entry.unit and entry.unit != expected_unit:
            errors.append(f"第 {idx} 行: 单位不匹配，期望 '{expected_unit}'，实际 '{entry.unit}'")
            continue

        # Validate value
        if isinstance(entry.value, (int, float)) and entry.value < 0:
            errors.append(f"第 {idx} 行: 数值不能为负数")
            continue

        # Check for revision (supersedes)
        logical_sig = f"{encounter.actor.organization_id}:{encounter_id}:{entry.code}"
        existing = await state.clinical_data_repo.find_latest_by_code(
            encounter.actor.organization_id, encounter_id, entry.code
        )

        revision = 1
        supersedes_id = None
        if existing is not None:
            # Check if this is a revision (same code, newer time)
            if entry.clinical_time <= existing.clinical_time:
                # Could be a correction of the same time point
                revision = existing.revision + 1
                supersedes_id = existing.item_id
                logical_sig = existing.logical_signature or logical_sig
            else:
                # New time point, new logical signature
                logical_sig = f"{logical_sig}:{entry.clinical_time.isoformat()}"
        else:
            logical_sig = f"{logical_sig}:{entry.clinical_time.isoformat()}"

        item = ClinicalDataItem(
            item_id=f"cd-{uuid_hex()[:12]}",
            organization_id=encounter.actor.organization_id,
            facility_id=encounter.facility_id,
            patient_id=encounter.patient_id,
            encounter_id=encounter_id,
            item_type=CLINICAL_CODE_TYPE_MAP[entry.code],
            code=entry.code,
            value=entry.value,
            unit=expected_unit,
            clinical_time=entry.clinical_time,
            available_at=now,
            revision=revision,
            supersedes_item_id=supersedes_id,
            logical_signature=logical_sig,
            source_code=entry.source_code,
            data_quality=DataQuality.VALID,
        )

        await state.clinical_data_repo.save(item)
        created_items.append(item)

    if errors:
        return _m7_error(422, "validation_error", "; ".join(errors))

    # Trigger auto-evaluation if items were created
    if created_items and state.clinical_data_workflow_service is not None:
        with contextlib.suppress(Exception):
            await state.clinical_data_workflow_service.on_clinical_data_saved(
                organization_id=encounter.actor.organization_id,
                facility_id=encounter.facility_id,
                patient_id=encounter.patient_id,
                encounter_id=encounter_id,
            )

    return ClinicalDataListDTO(
        items=[_clinical_data_to_dto(i) for i in created_items],
        total_count=len(created_items),
    )

@router.get("/encounters/{encounter_id}/clinical-data", response_model=ClinicalDataListDTO)
async def list_clinical_data(
    encounter_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    code: str | None = Query(None, description="临床数据代码过滤"),
    start_time: datetime | None = Query(None, description="开始时间"),  # noqa: B008
    end_time: datetime | None = Query(None, description="结束时间"),  # noqa: B008
    limit: int = Query(200, ge=1, le=500),
    include_history: bool = Query(False, description="是否包含历史修订"),
) -> ClinicalDataListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """列出住院记录的临床数据。"""
    state = _get_state(request)

    # Verify encounter exists and belongs to the same org
    encounter = await state.encounter_record_repo.find_by_id(actor.organization_id, encounter_id)
    if encounter is None:
        return _m7_error(404, "not_found", "住院记录不存在")

    items = await state.clinical_data_repo.list_by_encounter(
        organization_id=actor.organization_id,
        encounter_id=encounter_id,
        code=code,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        include_history=include_history,
    )

    return ClinicalDataListDTO(
        items=[_clinical_data_to_dto(i) for i in items],
        total_count=len(items),
    )

@router.get("/encounters/{encounter_id}/clinical-data/latest", response_model=ClinicalDataListDTO)
async def get_latest_clinical_data(
    encounter_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClinicalDataListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """获取住院记录每个代码的最新临床数据。"""
    state = _get_state(request)

    encounter = await state.encounter_record_repo.find_by_id(actor.organization_id, encounter_id)
    if encounter is None:
        return _m7_error(404, "not_found", "住院记录不存在")

    items = await state.clinical_data_repo.list_by_encounter(
        organization_id=actor.organization_id,
        encounter_id=encounter_id,
        limit=500,
        include_history=False,
    )

    return ClinicalDataListDTO(
        items=[_clinical_data_to_dto(i) for i in items],
        total_count=len(items),
    )


