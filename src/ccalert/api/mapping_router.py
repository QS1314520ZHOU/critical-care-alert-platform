"""编码映射与单位转换 API Router。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.mapping_service import MappingService, UnitConversionError
from .deps import CurrentActor, get_current_actor
from .mapping_dto import (
    ConversionResultDTO,
    ConvertUnitRequest,
    CreateMappingRuleRequest,
    CreateUnitConversionRequest,
    MappingErrorResponse,
    MappingResultDTO,
    MappingRuleDTO,
    MappingRuleListDTO,
    TranslateRequest,
    TranslateResponseDTO,
    UnitConversionListDTO,
    UnitConversionRuleDTO,
)

router = APIRouter(prefix="/api/v1")


def _get_service(request: Request) -> MappingService:
    state = request.app.state.app_state  # type: ignore[no-any-return]
    return state.mapping_service  # type: ignore[no-any-return]


def _error(status_code: int, error: str, detail: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=MappingErrorResponse(error=error, detail=detail).model_dump(),
    )


def _rule_to_dto(rule: Any) -> MappingRuleDTO:
    return MappingRuleDTO(
        rule_id=rule.rule_id,
        organization_id=rule.organization_id,
        source_system=rule.source_system,
        source_code=rule.source_code,
        target_code=rule.target_code,
        source_display=rule.source_display,
        target_display=rule.target_display,
        mapping_type=rule.mapping_type.value,
        transform_config=rule.transform_config,
        active=rule.active,
        created_at=rule.created_at.isoformat(),
        updated_at=rule.updated_at.isoformat(),
    )


def _unit_to_dto(rule: Any) -> UnitConversionRuleDTO:
    return UnitConversionRuleDTO(
        rule_id=rule.rule_id,
        organization_id=rule.organization_id,
        from_unit=rule.from_unit,
        to_unit=rule.to_unit,
        concept=rule.concept,
        formula_type=rule.formula_type.value,
        factor=rule.factor,
        offset=rule.offset,
        custom_formula=rule.custom_formula,
        precision=rule.precision,
        reference=rule.reference,
        active=rule.active,
        created_at=rule.created_at.isoformat(),
        updated_at=rule.updated_at.isoformat(),
    )


# ------------------------------------------------------------------
# MappingRule
# ------------------------------------------------------------------


@router.post("/mapping-rules", response_model=MappingRuleDTO)
async def create_mapping_rule(
    request: Request,
    body: CreateMappingRuleRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> MappingRuleDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    try:
        rule = await service.create_mapping_rule(
            organization_id=actor.organization_id,
            source_system=body.source_system,
            source_code=body.source_code,
            target_code=body.target_code,
            source_display=body.source_display,
            target_display=body.target_display,
            mapping_type=body.mapping_type,
            transform_config=body.transform_config,
        )
        return _rule_to_dto(rule)
    except ValueError as e:
        return _error(422, "validation_error", str(e))


@router.get("/mapping-rules", response_model=MappingRuleListDTO)
async def list_mapping_rules(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    source_system: str | None = Query(None),
    active_only: bool = Query(True),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> MappingRuleListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    rules, total = await service.list_mapping_rules(
        organization_id=actor.organization_id,
        source_system=source_system,
        active_only=active_only,
        limit=limit,
        offset=offset,
    )
    return MappingRuleListDTO(
        items=[_rule_to_dto(r) for r in rules],
        total_count=total,
    )


@router.post("/mapping-rules/translate", response_model=TranslateResponseDTO)
async def translate_codes(
    request: Request,
    body: TranslateRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TranslateResponseDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    results = await service.translate(
        organization_id=actor.organization_id,
        source_system=body.source_system,
        codes=body.codes,
    )
    return TranslateResponseDTO(
        source_system=body.source_system,
        results=[
            MappingResultDTO(
                source_code=r.source_code,
                target_code=r.target_code,
                mapped=r.mapped,
                rule_id=r.rule_id,
                mapping_type=r.mapping_type,
                detail=r.detail,
            )
            for r in results
        ],
    )


@router.delete("/mapping-rules/{rule_id}")
async def delete_mapping_rule(
    rule_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    deleted = await service.delete_mapping_rule(actor.organization_id, rule_id)
    if not deleted:
        return _error(404, "not_found", "映射规则不存在")
    return JSONResponse(content={"deleted": True})


# ------------------------------------------------------------------
# UnitConversionRule
# ------------------------------------------------------------------


@router.post("/unit-conversions", response_model=UnitConversionRuleDTO)
async def create_unit_conversion(
    request: Request,
    body: CreateUnitConversionRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> UnitConversionRuleDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    try:
        rule = await service.create_unit_conversion(
            organization_id=actor.organization_id,
            from_unit=body.from_unit,
            to_unit=body.to_unit,
            factor=body.factor,
            offset=body.offset,
            concept=body.concept,
            formula_type=body.formula_type,
            custom_formula=body.custom_formula,
            precision=body.precision,
            reference=body.reference,
        )
        return _unit_to_dto(rule)
    except ValueError as e:
        return _error(422, "validation_error", str(e))


@router.get("/unit-conversions", response_model=UnitConversionListDTO)
async def list_unit_conversions(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    active_only: bool = Query(True),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> UnitConversionListDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    rules, total = await service.list_unit_conversions(
        organization_id=actor.organization_id,
        active_only=active_only,
        limit=limit,
        offset=offset,
    )
    return UnitConversionListDTO(
        items=[_unit_to_dto(r) for r in rules],
        total_count=total,
    )


@router.post("/unit-conversions/convert", response_model=ConversionResultDTO)
async def convert_unit(
    request: Request,
    body: ConvertUnitRequest,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> ConversionResultDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    try:
        result = await service.convert_unit(
            organization_id=actor.organization_id,
            value=body.value,
            from_unit=body.from_unit,
            to_unit=body.to_unit,
            concept=body.concept,
        )
        return ConversionResultDTO(
            original_value=result.original_value,
            from_unit=result.from_unit,
            converted_value=result.converted_value,
            to_unit=result.to_unit,
            rule_id=result.rule_id,
            formula_type=result.formula_type,
            precision=result.precision,
        )
    except UnitConversionError as e:
        return _error(422, "conversion_error", str(e))


@router.delete("/unit-conversions/{rule_id}")
async def delete_unit_conversion(
    rule_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    service = _get_service(request)
    deleted = await service.delete_unit_conversion(actor.organization_id, rule_id)
    if not deleted:
        return _error(404, "not_found", "转换规则不存在")
    return JSONResponse(content={"deleted": True})
