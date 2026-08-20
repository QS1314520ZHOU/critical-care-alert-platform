"""评分规则管理 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.scoring_rule import RuleLifecycleStatus
from .deps import AppState, CurrentActor, get_current_actor
from .scoring_rule_dto import (
    CreateGoldCaseRequest,
    CreateNewVersionRequest,
    CreateScoringRuleRequest,
    GoldStandardCaseDTO,
    RuleApprovalDTO,
    ScoringRuleDTO,
    ScoringRuleListResponse,
    TransitionRuleRequest,
)

router = APIRouter(prefix="/api/v1/scoring-rules")


def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _rule_to_dto(rule: object) -> ScoringRuleDTO:
    return ScoringRuleDTO(
        rule_id=rule.rule_id,
        version=rule.version,
        rule_name=rule.rule_name,
        rule_type=rule.rule_type,
        score_system=rule.score_system,
        config_json=rule.config_json,
        content_hash=rule.content_hash,
        description=rule.description,
        authority=rule.authority,
        authority_reference=rule.authority_reference,
        clinical_evidence=rule.clinical_evidence,
        lifecycle_status=rule.lifecycle_status.value,
        is_active=rule.is_active,
        created_by=rule.created_by,
        created_at=rule.created_at.isoformat() if hasattr(rule.created_at, "isoformat") else str(rule.created_at),
        submitted_by=rule.submitted_by,
        submitted_at=rule.submitted_at.isoformat() if rule.submitted_at else None,
        approved_by=rule.approved_by,
        approved_at=rule.approved_at.isoformat() if rule.approved_at else None,
        review_comment=rule.review_comment,
        rejection_reason=rule.rejection_reason,
    )


def _approval_to_dto(record: object) -> RuleApprovalDTO:
    return RuleApprovalDTO(
        record_id=record.record_id,
        rule_id=record.rule_id,
        version=record.version,
        action=record.action,
        actor_id=record.actor_id,
        actor_name=record.actor_name,
        comment=record.comment,
        timestamp=record.timestamp.isoformat() if hasattr(record.timestamp, "isoformat") else str(record.timestamp),
    )


def _gold_case_to_dto(case: object) -> GoldStandardCaseDTO:
    return GoldStandardCaseDTO(
        case_id=case.case_id,
        organization_id=case.organization_id,
        rule_id=case.rule_id,
        rule_version=case.rule_version,
        description=case.description,
        source=case.source,
        expected_score=case.expected_score,
        expected_severity=case.expected_severity,
        expected_priority=case.expected_priority,
        expected_event_generated=case.expected_event_generated,
        last_verified_result=case.last_verified_result,
        created_by=case.created_by,
        created_at=case.created_at.isoformat() if hasattr(case.created_at, "isoformat") else str(case.created_at),
    )


# ------------------------------------------------------------------
# CRUD
# ------------------------------------------------------------------


@router.get("", response_model=ScoringRuleListResponse)
async def list_rules(
    request: Request,
    status: str | None = Query(None),
    rule_type: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ScoringRuleListResponse | JSONResponse:
    """列出评分规则。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    rules = await state.scoring_rule_service.list_rules(
        organization_id=actor.organization_id,
        status=status,
        rule_type=rule_type,
        limit=limit,
        offset=offset,
    )
    total = await state.scoring_rule_service.count_rules(
        organization_id=actor.organization_id,
        status=status,
    )
    return ScoringRuleListResponse(
        rules=[_rule_to_dto(r) for r in rules],
        total_count=total,
    )


@router.post("", response_model=ScoringRuleDTO)
async def create_rule(
    body: CreateScoringRuleRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ScoringRuleDTO | JSONResponse:
    """创建评分规则。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    try:
        rule = await state.scoring_rule_service.create_rule(
            organization_id=actor.organization_id,
            rule_name=body.rule_name,
            rule_type=body.rule_type,
            score_system=body.score_system,
            config_json=body.config_json,
            description=body.description,
            authority=body.authority,
            authority_reference=body.authority_reference,
            clinical_evidence=body.clinical_evidence,
            methodology=body.methodology,
            created_by=actor.actor_id,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _rule_to_dto(rule)


@router.get("/{rule_id}", response_model=ScoringRuleDTO)
async def get_rule(
    rule_id: str,
    version: int = Query(0, ge=0),
    request: Request = None,  # type: ignore[assignment]
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ScoringRuleDTO | JSONResponse:
    """获取评分规则详情。version=0 获取激活版本。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    if version > 0:
        rule = await state.scoring_rule_service.get_rule(rule_id, version)
    else:
        rule = await state.scoring_rule_service.get_active_version(rule_id)
        if rule is None:
            # Fallback to latest version
            versions = await state.scoring_rule_service.list_versions(rule_id)
            rule = versions[-1] if versions else None
    if rule is None:
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": "规则不存在"})
    return _rule_to_dto(rule)


@router.get("/{rule_id}/versions", response_model=list[ScoringRuleDTO])
async def list_rule_versions(
    rule_id: str,
    request: Request = None,  # type: ignore[assignment]
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> list[ScoringRuleDTO] | JSONResponse:
    """列出规则所有版本。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    versions = await state.scoring_rule_service.list_versions(rule_id)
    return [_rule_to_dto(v) for v in versions]


@router.post("/{rule_id}/versions", response_model=ScoringRuleDTO)
async def create_new_version(
    rule_id: str,
    body: CreateNewVersionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ScoringRuleDTO | JSONResponse:
    """创建新版本。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    try:
        rule = await state.scoring_rule_service.create_new_version(
            rule_id,
            actor=actor.actor_id,
            config_json=body.config_json,
            rule_name=body.rule_name,
            description=body.description,
            authority=body.authority,
            clinical_evidence=body.clinical_evidence,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _rule_to_dto(rule)


@router.post("/{rule_id}/versions/{version}/transition", response_model=ScoringRuleDTO)
async def transition_rule(
    rule_id: str,
    version: int,
    body: TransitionRuleRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ScoringRuleDTO | JSONResponse:
    """规则状态转换。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    try:
        target = RuleLifecycleStatus(body.target_status)
        rule = await state.scoring_rule_service.transition_rule(
            rule_id,
            version,
            target,
            actor=actor.actor_id,
            comment=body.comment,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _rule_to_dto(rule)


@router.get("/{rule_id}/approvals", response_model=list[RuleApprovalDTO])
async def list_approvals(
    rule_id: str,
    request: Request = None,  # type: ignore[assignment]
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> list[RuleApprovalDTO] | JSONResponse:
    """列出规则审批记录。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    records = await state.scoring_rule_service.list_approvals(rule_id)
    return [_approval_to_dto(r) for r in records]


# ------------------------------------------------------------------
# 金标准病例
# ------------------------------------------------------------------


@router.get("/gold-standard/cases", response_model=list[GoldStandardCaseDTO])
async def list_gold_cases(
    request: Request,
    rule_id: str = Query(""),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> list[GoldStandardCaseDTO] | JSONResponse:
    """列出金标准病例。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    cases = await state.scoring_rule_service.list_gold_cases(
        organization_id=actor.organization_id,
        rule_id=rule_id,
    )
    return [_gold_case_to_dto(c) for c in cases]


@router.post("/gold-standard/cases", response_model=GoldStandardCaseDTO)
async def create_gold_case(
    body: CreateGoldCaseRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> GoldStandardCaseDTO | JSONResponse:
    """创建金标准病例。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.scoring_rule_service is not None
    try:
        case = await state.scoring_rule_service.create_gold_case(
            organization_id=actor.organization_id,
            rule_id=body.rule_id,
            rule_version=body.rule_version,
            patient_snapshot=body.patient_snapshot,
            clinical_data=body.clinical_data,
            expected_score=body.expected_score,
            expected_severity=body.expected_severity,
            expected_priority=body.expected_priority,
            expected_event_generated=body.expected_event_generated,
            description=body.description,
            source=body.source,
            created_by=actor.actor_id,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _gold_case_to_dto(case)
