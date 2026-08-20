"""循证与科研数据 API Router。

端点：
- POST /api/v1/evidence/records — 创建循证记录
- GET /api/v1/evidence/records — 列表
- GET /api/v1/evidence/records/{evidence_id} — 详情
- PUT /api/v1/evidence/records/{evidence_id} — 更新
- POST /api/v1/evidence/records/{evidence_id}/publish — 发布
- POST /api/v1/evidence/records/{evidence_id}/archive — 归档
- DELETE /api/v1/evidence/records/{evidence_id} — 删除
- POST /api/v1/evidence/datasets — 创建数据集
- GET /api/v1/evidence/datasets — 列表
- GET /api/v1/evidence/datasets/{dataset_id} — 详情
- POST /api/v1/evidence/datasets/{dataset_id}/prepare — 准备
- DELETE /api/v1/evidence/datasets/{dataset_id} — 删除
- POST /api/v1/evidence/exports — 创建导出请求
- GET /api/v1/evidence/exports — 列表
- GET /api/v1/evidence/exports/{export_id} — 详情
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.evidence_service import EvidenceService
from .deps import CurrentActor, get_current_actor
from .evidence_dto import (
    CreateDatasetRequest,
    CreateEvidenceRecordRequest,
    CreateExportRequest,
    DataExportRequestDTO,
    DataExportRequestListDTO,
    EvidenceErrorResponse,
    EvidenceRecordDTO,
    EvidenceRecordListDTO,
    PrepareDatasetRequest,
    ResearchDatasetDTO,
    ResearchDatasetListDTO,
    UpdateEvidenceRecordRequest,
)

router = APIRouter(prefix="/api/v1/evidence")


def _get_service(request: Request) -> EvidenceService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.evidence_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=EvidenceErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _evidence_to_dto(r: Any) -> EvidenceRecordDTO:
    return EvidenceRecordDTO(
        evidence_id=r.evidence_id,
        organization_id=r.organization_id,
        title=r.title,
        source_type=r.source_type.value,
        source_ref=r.source_ref,
        clinical_question=r.clinical_question,
        recommendation=r.recommendation,
        strength_of_evidence=r.strength_of_evidence,
        applicable_drugs=r.applicable_drugs,
        applicable_conditions=r.applicable_conditions,
        status=r.status.value,
        version=r.version,
        created_by=r.created_by,
        created_at=r.created_at.isoformat(),
        updated_at=r.updated_at.isoformat(),
        version_num=r.version_num,
    )


def _dataset_to_dto(d: Any) -> ResearchDatasetDTO:
    return ResearchDatasetDTO(
        dataset_id=d.dataset_id,
        organization_id=d.organization_id,
        name=d.name,
        description=d.description,
        criteria=d.criteria,
        patient_count=d.patient_count,
        status=d.status.value,
        created_by=d.created_by,
        created_at=d.created_at.isoformat(),
        updated_at=d.updated_at.isoformat(),
        version=d.version,
    )


def _export_to_dto(e: Any) -> DataExportRequestDTO:
    return DataExportRequestDTO(
        export_id=e.export_id,
        organization_id=e.organization_id,
        dataset_id=e.dataset_id,
        format=e.format.value,
        include_fields=e.include_fields,
        filters=e.filters,
        status=e.status.value,
        file_path=e.file_path,
        file_size=e.file_size,
        error_message=e.error_message,
        requested_by=e.requested_by,
        created_at=e.created_at.isoformat(),
        completed_at=e.completed_at.isoformat() if e.completed_at else None,
        version=e.version,
    )


# ------------------------------------------------------------------
# Evidence Record CRUD
# ------------------------------------------------------------------


@router.post("/records", response_model=EvidenceRecordDTO)
async def create_evidence_record(
    request: Request,
    body: CreateEvidenceRecordRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EvidenceRecordDTO | JSONResponse:
    """创建循证记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.create_evidence_record(
        organization_id=actor.organization_id,
        title=body.title,
        source_type=body.source_type,
        source_ref=body.source_ref,
        clinical_question=body.clinical_question,
        recommendation=body.recommendation,
        strength_of_evidence=body.strength_of_evidence,
        created_by=actor.actor_id,
    )
    return _evidence_to_dto(record)


@router.get("/records", response_model=EvidenceRecordListDTO)
async def list_evidence_records(
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EvidenceRecordListDTO | JSONResponse:
    """列出循证记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_evidence_records(
        organization_id=actor.organization_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return EvidenceRecordListDTO(
        items=[_evidence_to_dto(r) for r in items],
        total_count=total,
    )


@router.get("/records/{evidence_id}", response_model=EvidenceRecordDTO)
async def get_evidence_record(
    request: Request,
    evidence_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EvidenceRecordDTO | JSONResponse:
    """获取循证记录详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.get_evidence_record(actor.organization_id, evidence_id)
    if record is None:
        return _error(404, "循证记录不存在")
    return _evidence_to_dto(record)


@router.put("/records/{evidence_id}", response_model=EvidenceRecordDTO)
async def update_evidence_record(
    request: Request,
    evidence_id: str,
    body: UpdateEvidenceRecordRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EvidenceRecordDTO | JSONResponse:
    """更新循证记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        record = await svc.update_evidence_record(
            organization_id=actor.organization_id,
            evidence_id=evidence_id,
            title=body.title,
            clinical_question=body.clinical_question,
            recommendation=body.recommendation,
            strength_of_evidence=body.strength_of_evidence,
            expected_version=body.expected_version,
        )
        if record is None:
            return _error(404, "循证记录不存在")
        return _evidence_to_dto(record)
    except ValueError as e:
        return _error(400, str(e))


@router.api_route("/records/{evidence_id}/publish", methods=["POST", "PUT"], response_model=EvidenceRecordDTO)
async def publish_evidence(
    request: Request,
    evidence_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EvidenceRecordDTO | JSONResponse:
    """发布循证记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.publish_evidence(actor.organization_id, evidence_id)
    if record is None:
        return _error(404, "循证记录不存在")
    return _evidence_to_dto(record)


@router.api_route("/records/{evidence_id}/archive", methods=["POST", "PUT"], response_model=EvidenceRecordDTO)
async def archive_evidence(
    request: Request,
    evidence_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EvidenceRecordDTO | JSONResponse:
    """归档循证记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    record = await svc.archive_evidence(actor.organization_id, evidence_id)
    if record is None:
        return _error(404, "循证记录不存在")
    return _evidence_to_dto(record)


@router.delete("/records/{evidence_id}")
async def delete_evidence_record(
    request: Request,
    evidence_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除循证记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_evidence_record(actor.organization_id, evidence_id)
    if not deleted:
        return _error(404, "循证记录不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Research Dataset CRUD
# ------------------------------------------------------------------


@router.post("/datasets", response_model=ResearchDatasetDTO)
async def create_dataset(
    request: Request,
    body: CreateDatasetRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchDatasetDTO | JSONResponse:
    """创建科研数据集。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    dataset = await svc.create_dataset(
        organization_id=actor.organization_id,
        name=body.name,
        description=body.description,
        criteria=body.criteria,
        created_by=actor.actor_id,
    )
    return _dataset_to_dto(dataset)


@router.get("/datasets", response_model=ResearchDatasetListDTO)
async def list_datasets(
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchDatasetListDTO | JSONResponse:
    """列出科研数据集。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_datasets(
        organization_id=actor.organization_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return ResearchDatasetListDTO(
        items=[_dataset_to_dto(d) for d in items],
        total_count=total,
    )


@router.get("/datasets/{dataset_id}", response_model=ResearchDatasetDTO)
async def get_dataset(
    request: Request,
    dataset_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchDatasetDTO | JSONResponse:
    """获取数据集详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    dataset = await svc.get_dataset(actor.organization_id, dataset_id)
    if dataset is None:
        return _error(404, "数据集不存在")
    return _dataset_to_dto(dataset)


@router.put("/datasets/{dataset_id}/prepare", response_model=ResearchDatasetDTO)
async def prepare_dataset(
    request: Request,
    dataset_id: str,
    body: PrepareDatasetRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchDatasetDTO | JSONResponse:
    """准备数据集。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    dataset = await svc.prepare_dataset(
        organization_id=actor.organization_id,
        dataset_id=dataset_id,
        patient_count=body.patient_count,
    )
    if dataset is None:
        return _error(404, "数据集不存在")
    return _dataset_to_dto(dataset)


@router.delete("/datasets/{dataset_id}")
async def delete_dataset(
    request: Request,
    dataset_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """删除数据集。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_dataset(actor.organization_id, dataset_id)
    if not deleted:
        return _error(404, "数据集不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# Data Export Request
# ------------------------------------------------------------------


@router.post("/exports", response_model=DataExportRequestDTO)
async def create_export_request(
    request: Request,
    body: CreateExportRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DataExportRequestDTO | JSONResponse:
    """创建数据导出请求。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    req = await svc.create_export_request(
        organization_id=actor.organization_id,
        dataset_id=body.dataset_id,
        format=body.format,
        include_fields=body.include_fields,
        filters=body.filters,
        requested_by=actor.actor_id,
    )
    return _export_to_dto(req)


@router.get("/exports", response_model=DataExportRequestListDTO)
async def list_export_requests(
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DataExportRequestListDTO | JSONResponse:
    """列出导出请求。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_export_requests(
        organization_id=actor.organization_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return DataExportRequestListDTO(
        items=[_export_to_dto(e) for e in items],
        total_count=total,
    )


@router.get("/exports/{export_id}", response_model=DataExportRequestDTO)
async def get_export_request(
    request: Request,
    export_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> DataExportRequestDTO | JSONResponse:
    """获取导出请求详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    req = await svc.get_export_request(actor.organization_id, export_id)
    if req is None:
        return _error(404, "导出请求不存在")
    return _export_to_dto(req)


@router.put("/exports/{export_id}/process")
async def process_export(export_id: str, request: Request, actor: CurrentActor = Depends(get_current_actor)):  # noqa: B008
    """开始处理导出。"""
    if isinstance(actor, JSONResponse):
        return actor
    svc = _get_service(request)
    result = await svc.process_export(actor.organization_id, export_id)
    if result is None:
        return _error(404, "not_found", "导出请求不存在")
    return _export_to_dto(result)


@router.put("/exports/{export_id}/complete")
async def complete_export(export_id: str, request: Request, actor: CurrentActor = Depends(get_current_actor)):  # noqa: B008
    """完成导出。"""
    if isinstance(actor, JSONResponse):
        return actor
    svc = _get_service(request)
    result = await svc.complete_export(actor.organization_id, export_id, "/data/export.csv", 1024)
    if result is None:
        return _error(404, "not_found", "导出请求不存在")
    return _export_to_dto(result)


@router.put("/exports/{export_id}/fail")
async def fail_export(export_id: str, request: Request, actor: CurrentActor = Depends(get_current_actor)):  # noqa: B008
    """标记导出失败。"""
    if isinstance(actor, JSONResponse):
        return actor
    svc = _get_service(request)
    result = await svc.fail_export(actor.organization_id, export_id, error_message="")
    if result is None:
        return _error(404, "not_found", "导出请求不存在")
    return _export_to_dto(result)
