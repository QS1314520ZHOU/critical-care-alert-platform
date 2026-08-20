"""趋势查询 API。"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..domain.clinical_data import CLINICAL_CODE_DISPLAY_NAME, CLINICAL_CODE_UNIT_MAP, VALID_CLINICAL_CODES
from .deps import AppState, CurrentActor, get_current_actor
from .m7_dto import M7ErrorResponse, TrendPointDTO, TrendSeriesDTO, TrendsResponse

router = APIRouter(prefix="/api/v1")

def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]

def _m7_error(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=M7ErrorResponse(error=error, detail=detail, code=code).model_dump(),
    )

@router.get("/encounters/{encounter_id}/trends", response_model=TrendsResponse)
async def get_trends(
    encounter_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    codes: str | None = Query(None, description="逗号分隔的临床数据代码"),
    start_time: datetime | None = Query(None, description="开始时间"),  # noqa: B008
    end_time: datetime | None = Query(None, description="结束时间"),  # noqa: B008
    limit: int = Query(200, ge=1, le=500, description="每个代码的最大数据点数"),
) -> TrendsResponse | JSONResponse:
    if isinstance(actor, JSONResponse):
        return actor  # type: ignore[return-value]
    """查询临床数据趋势。

    返回按 clinical_time 升序排列的数据点。
    同一 logical_signature 只返回当前可用修订。
    """
    state = _get_state(request)

    # Verify encounter exists and belongs to the same org
    encounter = await state.encounter_record_repo.find_by_id(actor.organization_id, encounter_id)
    if encounter is None:
        return _m7_error(404, "not_found", "住院记录不存在")

    # Parse codes
    code_list: list[str] | None = None
    if codes:
        code_list = [c.strip() for c in codes.split(",") if c.strip()]
        for code in code_list:
            if code not in VALID_CLINICAL_CODES:
                return _m7_error(422, "unknown_code", f"未知的临床数据代码: {code}")

    # If no codes specified, return all available codes
    if not code_list:
        code_list = list(VALID_CLINICAL_CODES)

    series_list: list[TrendSeriesDTO] = []
    for code in code_list:
        items = await state.clinical_data_repo.list_by_encounter(
            organization_id=actor.organization_id,
            encounter_id=encounter_id,
            code=code,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
            include_history=False,
        )

        if not items:
            continue

        points = [
            TrendPointDTO(
                clinical_time=item.clinical_time.isoformat(),
                available_at=item.available_at.isoformat(),
                value=item.value,
                unit=item.unit,
                data_quality=item.data_quality.value,
                revision=item.revision,
            )
            for item in items
        ]

        series_list.append(
            TrendSeriesDTO(
                code=code,
                display_name=CLINICAL_CODE_DISPLAY_NAME.get(code, code),
                unit=CLINICAL_CODE_UNIT_MAP.get(code, ""),
                points=points,
            )
        )

    return TrendsResponse(
        encounter_id=encounter_id,
        series=series_list,
    )




