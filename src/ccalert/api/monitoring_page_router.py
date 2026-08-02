"""实时监测大屏页面路由。

仅提供 GET /monitoring-dashboard 页面路由。
监测 API（/api/v1/monitoring/summary, /api/v1/monitoring/dashboard）
由后端 monitoring_router.py 独占提供，此处不定义。
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()


@router.get("/monitoring-dashboard", response_class=HTMLResponse)
async def monitoring_dashboard() -> HTMLResponse:
    """实时监测大屏页面。"""
    html_file = Path(__file__).parent.parent / "web" / "monitoring-dashboard.html"
    if html_file.exists():
        return HTMLResponse(
            content=html_file.read_text(encoding="utf-8"),
            headers={"Cache-Control": "no-store"},
        )
    return HTMLResponse(
        content="<h1>监测大屏页面未找到</h1>",
        status_code=404,
    )
