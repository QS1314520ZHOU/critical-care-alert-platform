"""M12 科研推荐 API Router。

端点：
- POST /api/v1/research/topics — 创建课题
- GET /api/v1/research/topics — 列表
- GET /api/v1/research/topics/{topic_id} — 详情
- POST /api/v1/research/topics/{topic_id}/activate — 激活
- POST /api/v1/research/topics/{topic_id}/complete — 完成
- POST /api/v1/research/topics/{topic_id}/archive — 归档
- DELETE /api/v1/research/topics/{topic_id} — 删除
- POST /api/v1/research/recommendations — 创建推荐
- GET /api/v1/research/recommendations/{recommendation_id} — 详情
- GET /api/v1/research/recommendations/topic/{topic_id} — 课题推荐列表
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.research_service import ResearchService
from .deps import CurrentActor, get_current_actor
from .research_dto import (
    CreateRecommendationRequest,
    CreateTopicRequest,
    RecommendationListDTO,
    ResearchErrorResponse,
    ResearchRecommendationDTO,
    ResearchTopicDTO,
    ResearchTopicListDTO,
)

router = APIRouter(prefix="/api/v1/research")


def _get_service(request: Request) -> ResearchService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.research_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ResearchErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )


def _topic_to_dto(t: Any) -> ResearchTopicDTO:
    return ResearchTopicDTO(
        topic_id=t.topic_id,
        organization_id=t.organization_id,
        title=t.title,
        description=t.description,
        status=t.status.value,
        tags=t.tags,
        keywords=t.keywords,
        created_at=t.created_at.isoformat(),
        updated_at=t.updated_at.isoformat(),
        version=t.version,
    )


def _recommendation_to_dto(r: Any) -> ResearchRecommendationDTO:
    return ResearchRecommendationDTO(
        recommendation_id=r.recommendation_id,
        organization_id=r.organization_id,
        topic_id=r.topic_id,
        recommendation_type=r.recommendation_type.value,
        title=r.title,
        description=r.description,
        confidence=r.confidence,
        created_at=r.created_at.isoformat(),
    )


# ---------------------------------------------------------------------------
# Topic CRUD
# ---------------------------------------------------------------------------


@router.post("/topics", response_model=ResearchTopicDTO)
async def create_topic(
    request: Request,
    body: CreateTopicRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchTopicDTO | JSONResponse:
    """创建研究课题。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    topic = await svc.create_topic(
        organization_id=actor.organization_id,
        title=body.title,
        description=body.description,
        tags=body.tags,
        keywords=body.keywords,
    )
    return _topic_to_dto(topic)


@router.get("/topics", response_model=ResearchTopicListDTO)
async def list_topics(
    request: Request,
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchTopicListDTO | JSONResponse:
    """列出研究课题。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items, total = await svc.list_topics(
        organization_id=actor.organization_id,
        status=status,
        limit=limit,
        offset=offset,
    )
    return ResearchTopicListDTO(
        items=tuple(_topic_to_dto(t) for t in items),
        total_count=total,
        limit=limit,
        offset=offset,
    )


@router.get("/topics/{topic_id}", response_model=ResearchTopicDTO)
async def get_topic(
    request: Request,
    topic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchTopicDTO | JSONResponse:
    """获取课题详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    topic = await svc.get_topic(actor.organization_id, topic_id)
    if topic is None:
        return _error(404, "研究课题不存在")
    return _topic_to_dto(topic)


@router.post("/topics/{topic_id}/activate", response_model=ResearchTopicDTO)
async def activate_topic(
    request: Request,
    topic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchTopicDTO | JSONResponse:
    """激活课题。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        topic = await svc.activate_topic(actor.organization_id, topic_id)
        return _topic_to_dto(topic)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/topics/{topic_id}/complete", response_model=ResearchTopicDTO)
async def complete_topic(
    request: Request,
    topic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchTopicDTO | JSONResponse:
    """完成课题。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        topic = await svc.complete_topic(actor.organization_id, topic_id)
        return _topic_to_dto(topic)
    except ValueError as e:
        return _error(400, str(e))


@router.post("/topics/{topic_id}/archive", response_model=ResearchTopicDTO)
async def archive_topic(
    request: Request,
    topic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchTopicDTO | JSONResponse:
    """归档课题。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        topic = await svc.archive_topic(actor.organization_id, topic_id)
        return _topic_to_dto(topic)
    except ValueError as e:
        return _error(400, str(e))


@router.delete("/topics/{topic_id}", response_model=None)
async def delete_topic(
    request: Request,
    topic_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> dict[str, str] | JSONResponse:
    """删除课题。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    deleted = await svc.delete_topic(actor.organization_id, topic_id)
    if not deleted:
        return _error(404, "研究课题不存在")
    return {"status": "deleted"}


# ---------------------------------------------------------------------------
# Recommendation CRUD
# ---------------------------------------------------------------------------


@router.post("/recommendations", response_model=ResearchRecommendationDTO)
async def create_recommendation(
    request: Request,
    body: CreateRecommendationRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchRecommendationDTO | JSONResponse:
    """创建科研推荐。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    try:
        rec = await svc.create_recommendation(
            organization_id=actor.organization_id,
            topic_id=body.topic_id,
            recommendation_type=body.recommendation_type,
            title=body.title,
            description=body.description,
            confidence=body.confidence,
        )
        return _recommendation_to_dto(rec)
    except ValueError as e:
        return _error(400, str(e))


@router.get("/recommendations/{recommendation_id}", response_model=ResearchRecommendationDTO)
async def get_recommendation(
    request: Request,
    recommendation_id: str,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ResearchRecommendationDTO | JSONResponse:
    """获取推荐详情。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    rec = await svc.get_recommendation(recommendation_id)
    if rec is None:
        return _error(404, "科研推荐不存在")
    return _recommendation_to_dto(rec)


@router.get("/recommendations/topic/{topic_id}", response_model=RecommendationListDTO)
async def list_recommendations(
    request: Request,
    topic_id: str,
    recommendation_type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> RecommendationListDTO | JSONResponse:
    """列出课题的推荐。"""
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    svc = _get_service(request)
    items = await svc.list_recommendations(
        organization_id=actor.organization_id,
        topic_id=topic_id,
        recommendation_type=recommendation_type,
        limit=limit,
    )
    return RecommendationListDTO(
        items=tuple(_recommendation_to_dto(r) for r in items),
        total_count=len(items),
    )
