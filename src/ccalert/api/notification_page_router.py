"""通知中心页面路由。

仅提供 HTML 页面，不定义 API 端点。
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

_HTML_FILE = Path(__file__).parent.parent / "web" / "notification-center.html"


@router.get("/notification-center", response_class=HTMLResponse)
async def notification_center() -> HTMLResponse:
    """通知中心页面。"""
    if _HTML_FILE.exists():
        return HTMLResponse(
            content=_HTML_FILE.read_text(encoding="utf-8"),
            headers={"Cache-Control": "no-store"},
        )
    return HTMLResponse(
        content="<h1>通知中心页面不存在</h1>",
        status_code=404,
    )
