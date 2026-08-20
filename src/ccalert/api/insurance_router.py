"""M12 医保与费用 API Router。

端点：
- POST /api/v1/insurance/claims — 创建结算
- GET /api/v1/insurance/claims — 列表
- GET /api/v1/insurance/claims/{claim_id} — 详情
- POST /api/v1/insurance/claims/{claim_id}/submit — 提交
- POST /api/v1/insurance/claims/{claim_id}/approve — 审批
- POST /api/v1/insurance/claims/{claim_id}/reject — 拒绝
- POST /api/v1/insurance/claims/{claim_id}/pay — 支付
- POST /api/v1/insurance/claims/{claim_id}/cancel — 取消
- POST /api/v1/insurance/claims/{claim_id}/items — 添加项目
- POST /api/v1/insurance/cost-analysis — 创建费用分析
- GET /api/v1/insurance/cost-analysis/{analysis_id} — 费用分析详情
- GET /api/v1/insurance/cost-analysis/encounter/{encounter_id} — 就诊费用列表
- POST /api/v1/insurance/mappings — 创建映射
- GET /api/v1/insurance/mappings — 映射列表
- GET /api/v1/insurance/mappings/{mapping_id} — 映射详情
- DELETE /api/v1/insurance/mappings/{mapping_id} — 删除映射
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.insurance_service import InsuranceService
from .deps import CurrentActor, get_current_actor
from .insurance_dto import (
    AddClaimItemRequest,
    ApproveClaimRequest,
    ClaimDTO,
    ClaimItemDTO,
    ClaimListDTO,
    CostAnalysisDTO,
    CostAnalysisListDTO,
    CreateClaimRequest,
    CreateCostAnalysisRequest,
    CreateMappingRequest,
    InsuranceErrorResponse,
    InsuranceMappingDTO,
    InsuranceMappingListDTO,
)

router = APIRouter(prefix="/api/v1/insurance")


def _get_service(request: Request) -> InsuranceService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.insurance_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=InsuranceErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _claim_item_to_dto(item: Any) -> ClaimItemDTO:
    return ClaimItemDTO(
        item_id=item.item_id,
        name=item.name,
        category=item.category.value,
        unit_price=item.unit_price,
        quantity=item.quantity,
        total_price=item.total_price,
        insurance_covered=item.insurance_covered,
        notes=item.notes,
    )


def _claim_to_dto(c: Any) -> ClaimDTO:
    return ClaimDTO(
        claim_id=c.claim_id,
        organization_id=c.organization_id,
        patient_id=c.patient_id,
        encounter_id=c.encounter_id,
        insurance_code=c.insurance_code,
        insurance_name=c.insurance_name,
        claim_amount=c.claim_amount,
        approved_amount=c.approved_amount,
        status=c.status.value,
        items=tuple(_claim_item_to_dto(i) for i in c.items),
        submitted_at=c.submitted_at.isoformat() if c.submitted_at else None,
        processed_at=c.processed_at.isoformat() if c.processed_at else None,
        created_at=c.created_at.isoformat(),
        updated_at=c.updated_at.isoformat(),
        version=c.version,
    )


def _analysis_to_dto(a: Any) -> CostAnalysisDTO:
    return CostAnalysisDTO(
        analysis_id=a.analysis_id,
        organization_id=a.organization_id,
        encounter_id=a.encounter_id,
        patient_id=a.patient_id,
        total_cost=a.total_cost,
        insurance_covered=a.insurance_covered,
        self_pay=a.self_pay,
        cost_by_category=a.cost_by_category,
        created_at=a.created_at.isoformat(),
    )


def _mapping_to_dto(m: Any) -> InsuranceMappingDTO:
    return InsuranceMappingDTO(
        mapping_id=m.mapping_id,
        organization_id=m.organization_id,
        internal_code=m.internal_code,
        insurance_code=m.insurance_code,
        insurance_name=m.insurance_name,
        category=m.category.value,
        coverage_rate=m.coverage_rate,
        created_at=m.created_at.isoformat(),
        updated_at=m.updated_at.isoformat(),
        version=m.version,
    )


# ---------------------------------------------------------------------------
# Claim CRUD
# ---------------------------------------------------------------------------


@router.post("/claims", response_model=ClaimDTO)
async def create_claim(
    request: Request,
    body: CreateClaimRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """创建医保结算记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    claim = await svc.create_claim(
        organization_id=actor.organization_id,
        patient_id=body.patient_id,
        encounter_id=body.encounter_id,
        insurance_code=body.insurance_code,
        insurance_name=body.insurance_name,
        claim_amount=body.claim_amount,
    )
    return _claim_to_dto(claim)


@router.get("/claims", response_model=ClaimListDTO)
async def list_claims(
    request: Request,
    status: str | None = Query(None),
    patient_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimListDTO | JSONResponse:
    """列出结算记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_claims(
        organization_id=actor.organization_id,
        status=status,
        patient_id=patient_id,
        limit=limit,
        offset=offset,
    )
    return ClaimListDTO(
        items=tuple(_claim_to_dto(c) for c in items),
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/claims/{claim_id}", response_model=ClaimDTO)
async def get_claim(
    request: Request,
    claim_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """获取结算详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    claim = await svc.get_claim(actor.organization_id, claim_id)
    if claim is None:
        return _error(404, "结算记录不存在")
    return _claim_to_dto(claim)


@router.post("/claims/{claim_id}/submit", response_model=ClaimDTO)
async def submit_claim(
    request: Request,
    claim_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """提交结算。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        claim = await svc.submit_claim(actor.organization_id, claim_id)
        return _claim_to_dto(claim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/claims/{claim_id}/start-processing", response_model=ClaimDTO)
async def start_processing_claim(
    request: Request,
    claim_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """开始处理结算。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        claim = await svc.start_processing_claim(actor.organization_id, claim_id)
        return _claim_to_dto(claim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/claims/{claim_id}/approve", response_model=ClaimDTO)
async def approve_claim(
    request: Request,
    claim_id: str,
    body: ApproveClaimRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """审批结算。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        claim = await svc.approve_claim(
            actor.organization_id,
            claim_id,
            body.approved_amount,
        )
        return _claim_to_dto(claim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/claims/{claim_id}/reject", response_model=ClaimDTO)
async def reject_claim(
    request: Request,
    claim_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """拒绝结算。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        claim = await svc.reject_claim(actor.organization_id, claim_id)
        return _claim_to_dto(claim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/claims/{claim_id}/pay", response_model=ClaimDTO)
async def pay_claim(
    request: Request,
    claim_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """标记已支付。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        claim = await svc.pay_claim(actor.organization_id, claim_id)
        return _claim_to_dto(claim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/claims/{claim_id}/cancel", response_model=ClaimDTO)
async def cancel_claim(
    request: Request,
    claim_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """取消结算。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        claim = await svc.cancel_claim(actor.organization_id, claim_id)
        return _claim_to_dto(claim)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/claims/{claim_id}/items", response_model=ClaimDTO)
async def add_claim_item(
    request: Request,
    claim_id: str,
    body: AddClaimItemRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ClaimDTO | JSONResponse:
    """向结算添加项目。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        claim = await svc.add_claim_item(
            organization_id=actor.organization_id,
            claim_id=claim_id,
            name=body.name,
            category=body.category,
            unit_price=body.unit_price,
            quantity=body.quantity,
            insurance_covered=body.insurance_covered,
        )
        return _claim_to_dto(claim)
    except ValueError as e:
        return _error(400, str(e))


# ---------------------------------------------------------------------------
# Cost Analysis
# ---------------------------------------------------------------------------


@router.post("/cost-analysis", response_model=CostAnalysisDTO)
async def create_cost_analysis(
    request: Request,
    body: CreateCostAnalysisRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> CostAnalysisDTO | JSONResponse:
    """创建费用分析。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    analysis = await svc.create_cost_analysis(
        organization_id=actor.organization_id,
        encounter_id=body.encounter_id,
        patient_id=body.patient_id,
        total_cost=body.total_cost,
        insurance_covered=body.insurance_covered,
        cost_by_category=body.cost_by_category,
    )
    return _analysis_to_dto(analysis)


@router.get("/cost-analysis/{analysis_id}", response_model=CostAnalysisDTO)
async def get_cost_analysis(
    request: Request,
    analysis_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> CostAnalysisDTO | JSONResponse:
    """获取费用分析详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    analysis = await svc.get_cost_analysis(analysis_id)
    if analysis is None:
        return _error(404, "费用分析不存在")
    return _analysis_to_dto(analysis)


@router.get("/cost-analysis/encounter/{encounter_id}", response_model=CostAnalysisListDTO)
async def list_cost_analyses(
    request: Request,
    encounter_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> CostAnalysisListDTO | JSONResponse:
    """列出就诊的费用分析。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items = await svc.list_cost_analyses(actor.organization_id, encounter_id)
    return CostAnalysisListDTO(
        items=tuple(_analysis_to_dto(a) for a in items),
        total_count=len(items),
    )


# ---------------------------------------------------------------------------
# Insurance Mapping
# ---------------------------------------------------------------------------


@router.post("/mappings", response_model=InsuranceMappingDTO)
async def create_mapping(
    request: Request,
    body: CreateMappingRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InsuranceMappingDTO | JSONResponse:
    """创建医保编码映射。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    mapping = await svc.create_mapping(
        organization_id=actor.organization_id,
        internal_code=body.internal_code,
        insurance_code=body.insurance_code,
        insurance_name=body.insurance_name,
        category=body.category,
        coverage_rate=body.coverage_rate,
    )
    return _mapping_to_dto(mapping)


@router.get("/mappings", response_model=InsuranceMappingListDTO)
async def list_mappings(
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InsuranceMappingListDTO | JSONResponse:
    """列出医保编码映射。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_mappings(
        organization_id=actor.organization_id,
        limit=limit,
        offset=offset,
    )
    return InsuranceMappingListDTO(
        items=tuple(_mapping_to_dto(m) for m in items),
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/mappings/{mapping_id}", response_model=InsuranceMappingDTO)
async def get_mapping(
    request: Request,
    mapping_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> InsuranceMappingDTO | JSONResponse:
    """获取映射详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    mapping = await svc.get_mapping(actor.organization_id, mapping_id)
    if mapping is None:
        return _error(404, "映射不存在")
    return _mapping_to_dto(mapping)


@router.delete("/mappings/{mapping_id}", response_model=None)
async def delete_mapping(
    request: Request,
    mapping_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> dict[str, str] | JSONResponse:
    """删除映射。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_mapping(actor.organization_id, mapping_id)
    if not deleted:
        return _error(404, "映射不存在")
    return {"status": "deleted"}
