"""M9 AI 决策支持 API Router。

端点：
- POST /api/v1/ai/models — 注册模型
- GET /api/v1/ai/models — 模型列表
- GET /api/v1/ai/models/{model_id} — 模型详情
- POST /api/v1/ai/models/{model_id}/activate — 激活
- POST /api/v1/ai/models/{model_id}/deprecate — 弃用
- POST /api/v1/ai/models/{model_id}/retire — 退役
- POST /api/v1/ai/inference — 创建推理请求
- POST /api/v1/ai/inference/{request_id}/complete — 完成推理
- POST /api/v1/ai/inference/{request_id}/fail — 推理失败
- GET /api/v1/ai/inference — 推理结果列表
- GET /api/v1/ai/inference/results/{result_id} — 结果详情
- POST /api/v1/ai/inference/results/{result_id}/confirm — 确认
- POST /api/v1/ai/inference/results/{result_id}/override — 覆盖
- GET /api/v1/ai/confirmations/pending — 待确认列表
- POST /api/v1/ai/degradation — 记录降级
- GET /api/v1/ai/degradation/{model_id} — 降级历史
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.ai_decision_service import AiDecisionService
from .ai_decision_dto import (
    AiConfirmationDTO,
    AiConfirmationListDTO,
    AiDecisionErrorResponse,
    AiDegradationListDTO,
    AiDegradationRecordDTO,
    AiInferenceResultDTO,
    AiInferenceResultListDTO,
    AiModelDTO,
    AiModelListDTO,
    CompleteInferenceRequest,
    ConfirmAiOutputRequest,
    CreateInferenceRequest,
    FailInferenceRequest,
    OverrideAiOutputRequest,
    RecordDegradationRequest,
    RegisterModelRequest,
)
from .deps import CurrentActor, get_current_actor

router = APIRouter(prefix="/api/v1/ai")


def _get_service(request: Request) -> AiDecisionService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.ai_decision_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=AiDecisionErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _model_to_dto(m: Any) -> AiModelDTO:
    return AiModelDTO(
        model_id=m.model_id,
        model_name=m.model_name,
        model_type=m.model_type,
        version=m.version,
        status=m.status.value,
        description=m.description,
        framework=m.framework,
        supported_domains=m.supported_domains,
        accuracy=m.accuracy,
        sensitivity=m.sensitivity,
        specificity=m.specificity,
        auroc=m.auroc,
        organization_id=m.organization_id,
        created_at=m.created_at.isoformat(),
        activated_at=m.activated_at.isoformat() if m.activated_at else None,
    )


def _result_to_dto(r: Any) -> AiInferenceResultDTO:
    return AiInferenceResultDTO(
        result_id=r.result_id,
        request_id=r.request_id,
        model_id=r.model_id,
        model_version=r.model_version,
        organization_id=r.organization_id,
        status=r.status.value,
        prediction=r.prediction,
        confidence=r.confidence,
        uncertainty=r.uncertainty,
        explanation_count=len(r.explanations),
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        risk_event_id=r.risk_event_id,
        started_at=r.started_at.isoformat() if r.started_at else None,
        completed_at=r.completed_at.isoformat() if r.completed_at else None,
        latency_ms=r.latency_ms,
        is_degraded=r.is_degraded,
        degradation_reason=r.degradation_reason,
        confirmation_status=r.confirmation.status.value if r.confirmation else "",
    )


def _confirmation_to_dto(c: Any) -> AiConfirmationDTO:
    return AiConfirmationDTO(
        confirmation_id=c.confirmation_id,
        result_id=c.result_id,
        organization_id=c.organization_id,
        status=c.status.value,
        actor_id=c.actor_id,
        is_agree=c.is_agree,
        feedback_comment=c.feedback_comment,
        created_at=c.created_at.isoformat(),
        confirmed_at=c.confirmed_at.isoformat() if c.confirmed_at else None,
    )


def _degradation_to_dto(r: Any) -> AiDegradationRecordDTO:
    return AiDegradationRecordDTO(
        record_id=r.record_id,
        model_id=r.model_id,
        organization_id=r.organization_id,
        reason=r.reason,
        triggered_by=r.triggered_by,
        fallback_strategy=r.fallback_strategy,
        created_at=r.created_at.isoformat(),
    )


# ------------------------------------------------------------------
# Model Version Management
# ------------------------------------------------------------------


@router.post("/models", response_model=AiModelDTO)
async def register_model(
    request: Request,
    body: RegisterModelRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiModelDTO | JSONResponse:
    """注册 AI 模型。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    try:
        model = await service.register_model(
            organization_id=actor.organization_id,
            model_name=body.model_name,
            model_type=body.model_type,
            version=body.version,
            description=body.description,
            framework=body.framework,
            supported_domains=body.supported_domains,
            config_json=body.config_json,
            content_hash=body.content_hash,
        )
        return _model_to_dto(model)
    except ValueError as e:
        return _error(422, "validation_error", str(e))


@router.get("/models", response_model=AiModelListDTO)
async def list_models(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    status: str | None = Query(None),
    model_type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> AiModelListDTO | JSONResponse:
    """列出 AI 模型。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    models, total = await service.list_models(
        actor.organization_id,
        status=status,
        model_type=model_type,
        limit=limit,
        offset=offset,
    )
    return AiModelListDTO(
        items=[_model_to_dto(m) for m in models],
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/models/{model_id}", response_model=AiModelDTO)
async def get_model(
    model_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiModelDTO | JSONResponse:
    """获取模型详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    model = await service.get_model(actor.organization_id, model_id)
    if model is None:
        return _error(404, "not_found", "模型不存在")
    return _model_to_dto(model)


@router.post("/models/{model_id}/activate", response_model=AiModelDTO)
async def activate_model(
    model_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiModelDTO | JSONResponse:
    """激活模型。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    model = await service.activate_model(actor.organization_id, model_id)
    if model is None:
        return _error(404, "not_found", "模型不存在")
    return _model_to_dto(model)


@router.post("/models/{model_id}/deprecate", response_model=AiModelDTO)
async def deprecate_model(
    model_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiModelDTO | JSONResponse:
    """弃用模型。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    model = await service.deprecate_model(actor.organization_id, model_id)
    if model is None:
        return _error(404, "not_found", "模型不存在")
    return _model_to_dto(model)


@router.post("/models/{model_id}/retire", response_model=AiModelDTO)
async def retire_model(
    model_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiModelDTO | JSONResponse:
    """退役模型。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    model = await service.retire_model(actor.organization_id, model_id)
    if model is None:
        return _error(404, "not_found", "模型不存在")
    return _model_to_dto(model)


# ------------------------------------------------------------------
# Inference
# ------------------------------------------------------------------


@router.post("/inference", response_model=AiInferenceResultDTO)
async def create_inference(
    request: Request,
    body: CreateInferenceRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiInferenceResultDTO | JSONResponse:
    """创建推理请求。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    try:
        req = await service.create_inference_request(
            organization_id=actor.organization_id,
            model_id=body.model_id,
            model_version=body.model_version,
            input_snapshot=body.input_snapshot,
            input_snapshot_hash=body.input_snapshot_hash,
            patient_id=body.patient_id,
            encounter_id=body.encounter_id,
            risk_event_id=body.risk_event_id,
            requesting_rule_id=body.requesting_rule_id,
            created_by=actor.actor_id,
        )
        # Auto-complete for demo mode (no real AI backend)
        result = await service.complete_inference(
            organization_id=actor.organization_id,
            request_id=req.request_id,
            prediction={"risk_level": "moderate", "factors": ["age", "comorbidity"]},
            confidence=0.75,
            uncertainty=0.15,
        )
        if result is None:
            return _error(500, "internal_error", "推理结果创建失败")
        return _result_to_dto(result)
    except ValueError as e:
        return _error(422, "validation_error", str(e))


@router.post("/inference/{request_id}/complete", response_model=AiInferenceResultDTO)
async def complete_inference(
    request_id: str,
    request: Request,
    body: CompleteInferenceRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiInferenceResultDTO | JSONResponse:
    """完成推理。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    result = await service.complete_inference(
        organization_id=actor.organization_id,
        request_id=request_id,
        prediction=body.prediction,
        confidence=body.confidence,
        uncertainty=body.uncertainty,
    )
    if result is None:
        return _error(404, "not_found", "推理请求不存在")
    return _result_to_dto(result)


@router.post("/inference/{request_id}/fail", response_model=AiInferenceResultDTO)
async def fail_inference(
    request_id: str,
    request: Request,
    body: FailInferenceRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiInferenceResultDTO | JSONResponse:
    """记录推理失败。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    result = await service.fail_inference(
        organization_id=actor.organization_id,
        request_id=request_id,
        reason=body.reason,
    )
    if result is None:
        return _error(404, "not_found", "推理请求不存在")
    return _result_to_dto(result)


@router.get("/inference", response_model=AiInferenceResultListDTO)
async def list_inference_results(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    model_id: str | None = Query(None),
    status: str | None = Query(None),
    patient_id: str | None = Query(None),
    risk_event_id: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> AiInferenceResultListDTO | JSONResponse:
    """列出推理结果。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    results, total = await service.list_inference_results(
        organization_id=actor.organization_id,
        model_id=model_id,
        status=status,
        patient_id=patient_id,
        risk_event_id=risk_event_id,
        limit=limit,
        offset=offset,
    )
    return AiInferenceResultListDTO(
        items=[_result_to_dto(r) for r in results],
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/inference/results/{result_id}", response_model=AiInferenceResultDTO)
async def get_inference_result(
    result_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiInferenceResultDTO | JSONResponse:
    """获取推理结果详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    result = await service.get_inference_result(actor.organization_id, result_id)
    if result is None:
        return _error(404, "not_found", "推理结果不存在")
    return _result_to_dto(result)


# ------------------------------------------------------------------
# Human Confirmation
# ------------------------------------------------------------------


@router.post("/inference/results/{result_id}/confirm", response_model=AiConfirmationDTO)
async def confirm_ai_output(
    result_id: str,
    request: Request,
    body: ConfirmAiOutputRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiConfirmationDTO | JSONResponse:
    """确认 AI 输出。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    confirmation = await service.confirm_ai_output(
        organization_id=actor.organization_id,
        result_id=result_id,
        actor_id=actor.actor_id,
        is_agree=body.is_agree,
        comment=body.comment,
    )
    if confirmation is None:
        return _error(404, "not_found", "确认记录不存在")
    return _confirmation_to_dto(confirmation)


@router.post("/inference/results/{result_id}/override", response_model=AiConfirmationDTO)
async def override_ai_output(
    result_id: str,
    request: Request,
    body: OverrideAiOutputRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiConfirmationDTO | JSONResponse:
    """覆盖 AI 输出。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    confirmation = await service.override_ai_output(
        organization_id=actor.organization_id,
        result_id=result_id,
        actor_id=actor.actor_id,
        override_prediction=body.override_prediction,
        comment=body.comment,
    )
    if confirmation is None:
        return _error(404, "not_found", "确认记录不存在")
    return _confirmation_to_dto(confirmation)


@router.get("/confirmations/pending", response_model=AiConfirmationListDTO)
async def list_pending_confirmations(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> AiConfirmationListDTO | JSONResponse:
    """列出待确认记录。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    items, total = await service.list_pending_confirmations(
        actor.organization_id,
        limit,
        offset,
    )
    return AiConfirmationListDTO(
        items=[_confirmation_to_dto(c) for c in items],
        total_count=total,
    )


# ------------------------------------------------------------------
# Degradation
# ------------------------------------------------------------------


@router.post("/degradation", response_model=AiDegradationRecordDTO)
async def record_degradation(
    request: Request,
    body: RecordDegradationRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> AiDegradationRecordDTO | JSONResponse:
    """记录降级。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    record = await service.record_degradation(
        organization_id=actor.organization_id,
        model_id=body.model_id,
        reason=body.reason,
        triggered_by=body.triggered_by,
        fallback_strategy=body.fallback_strategy,
    )
    return _degradation_to_dto(record)


@router.get("/degradation/{model_id}", response_model=AiDegradationListDTO)
async def get_degradation_history(
    model_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    limit: int = Query(20, ge=1, le=100),
) -> AiDegradationListDTO | JSONResponse:
    """获取降级历史。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    records = await service.get_degradation_history(
        actor.organization_id,
        model_id,
        limit,
    )
    return AiDegradationListDTO(items=[_degradation_to_dto(r) for r in records], total_count=len(records))
