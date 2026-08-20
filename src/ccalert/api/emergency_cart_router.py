"""抢救车管理 API Router。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.emergency_cart import CartCheckRecord, CartItem, EmergencyCart
from .deps import CurrentActor, get_current_actor
from .emergency_cart_dto import (
    AddCartItemRequest,
    CartCheckListResponse,
    CartCheckRecordDTO,
    CartItemDTO,
    CartItemListResponse,
    CartListResponse,
    CartTransitionRequest,
    CheckCartRequest,
    CreateCartRequest,
    EmergencyCartDTO,
)

router = APIRouter(prefix="/api/v1/emergency-carts")

_CART_STATUS_LABELS = {
    "ready": "就绪",
    "in_use": "使用中",
    "restocking": "补给中",
    "maintenance": "维护中",
    "expired": "过期",
}


def _get_state(request: Request) -> object:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _cart_to_dto(c: EmergencyCart) -> EmergencyCartDTO:
    return EmergencyCartDTO(
        cart_id=c.cart_id,
        organization_id=c.organization_id,
        cart_code=c.cart_code,
        cart_name=c.cart_name,
        location=c.location,
        dept_code=c.dept_code,
        dept_name=c.dept_name,
        status=c.status.value,
        status_label=_CART_STATUS_LABELS.get(c.status.value, c.status.value),
        last_checked_at=c.last_checked_at.isoformat() if c.last_checked_at else "",
        last_checked_by=c.last_checked_by,
        version=c.version,
    )


def _item_to_dto(i: CartItem) -> CartItemDTO:
    return CartItemDTO(
        item_id=i.item_id,
        cart_id=i.cart_id,
        item_type=i.item_type.value,
        name=i.name,
        specification=i.specification,
        quantity=i.quantity,
        required_quantity=i.required_quantity,
        unit=i.unit,
        expiry_date=i.expiry_date.isoformat() if i.expiry_date else "",
        batch_number=i.batch_number,
        status=i.status.value,
    )


def _check_to_dto(r: CartCheckRecord) -> CartCheckRecordDTO:
    return CartCheckRecordDTO(
        check_id=r.check_id,
        cart_id=r.cart_id,
        checked_at=r.checked_at.isoformat() if r.checked_at else "",
        checked_by=r.checked_by,
        checker_name=r.checker_name,
        check_type=r.check_type,
        is_complete=r.is_complete,
        missing_items=r.missing_items,
        expired_items=r.expired_items,
        notes=r.notes,
    )


@router.post("", response_model=EmergencyCartDTO)
async def create_cart(
    body: CreateCartRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EmergencyCartDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "emergency_cart_service") and state.emergency_cart_service is not None
    cart = await state.emergency_cart_service.create_cart(
        organization_id=actor.organization_id,
        facility_id=actor.facility_id,
        cart_code=body.cart_code,
        cart_name=body.cart_name,
        location=body.location,
        dept_code=body.dept_code,
        dept_name=body.dept_name,
    )
    return _cart_to_dto(cart)


@router.get("", response_model=CartListResponse)
async def list_carts(
    request: Request,
    dept_code: str | None = Query(None),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> CartListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "emergency_cart_service") and state.emergency_cart_service is not None
    carts = await state.emergency_cart_service.list_carts(actor.organization_id, dept_code=dept_code)
    return CartListResponse(carts=[_cart_to_dto(c) for c in carts], total_count=len(carts))


@router.get("/{cart_id}", response_model=EmergencyCartDTO)
async def get_cart(
    cart_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EmergencyCartDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "emergency_cart_service") and state.emergency_cart_service is not None
    cart = await state.emergency_cart_service.get_cart(cart_id, actor.organization_id)
    if cart is None:
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": "抢救车不存在"})
    return _cart_to_dto(cart)


@router.post("/{cart_id}/items", response_model=CartItemDTO)
async def add_item(
    cart_id: str,
    body: AddCartItemRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> CartItemDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "emergency_cart_service") and state.emergency_cart_service is not None
    try:
        item = await state.emergency_cart_service.add_item(
            cart_id,
            organization_id=actor.organization_id,
            item_type=body.item_type,
            name=body.name,
            specification=body.specification,
            quantity=body.quantity,
            required_quantity=body.required_quantity,
            unit=body.unit,
            batch_number=body.batch_number,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _item_to_dto(item)


@router.get("/{cart_id}/items", response_model=CartItemListResponse)
async def list_items(
    cart_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> CartItemListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "emergency_cart_service") and state.emergency_cart_service is not None
    items = await state.emergency_cart_service.list_items(cart_id)
    return CartItemListResponse(items=[_item_to_dto(i) for i in items], total_count=len(items))


@router.post("/{cart_id}/check", response_model=CartCheckRecordDTO)
async def check_cart(
    cart_id: str,
    body: CheckCartRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> CartCheckRecordDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "emergency_cart_service") and state.emergency_cart_service is not None
    try:
        record = await state.emergency_cart_service.check_cart(
            cart_id,
            organization_id=actor.organization_id,
            checked_by=actor.actor_id,
            checker_name=body.checker_name,
            check_type=body.check_type,
            notes=body.notes,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    return _check_to_dto(record)


@router.get("/{cart_id}/checks", response_model=CartCheckListResponse)
async def get_check_history(
    cart_id: str,
    request: Request,
    limit: int = Query(10),
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> CartCheckListResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "emergency_cart_service") and state.emergency_cart_service is not None
    records = await state.emergency_cart_service.get_check_history(cart_id, limit=limit)
    return CartCheckListResponse(records=[_check_to_dto(r) for r in records])


@router.post("/{cart_id}/transition", response_model=EmergencyCartDTO)
async def transition_cart(
    cart_id: str,
    body: CartTransitionRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> EmergencyCartDTO | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    state = _get_state(request)
    assert hasattr(state, "emergency_cart_service") and state.emergency_cart_service is not None
    try:
        cart = await state.emergency_cart_service.transition_cart(
            cart_id,
            organization_id=actor.organization_id,
            target_status=body.target_status,
            expected_version=body.expected_version,
        )
    except ValueError as e:
        return JSONResponse(status_code=422, content={"error": "invalid_input", "detail": str(e)})
    except Exception as e:
        error_str = str(e)
        if "非法状态转换" in error_str:
            return JSONResponse(status_code=409, content={"error": "invalid_transition", "detail": error_str})
        return JSONResponse(status_code=500, content={"error": "internal_error", "detail": error_str})
    return _cart_to_dto(cart)
