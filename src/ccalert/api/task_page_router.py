"""临床任务中心页面路由。

仅提供 GET /clinical-task-center 页面路由。
任务 API（/api/v1/tasks/*）由 task_router.py 独占提供，此处不定义。
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

_HTML_FILE = Path(__file__).parent.parent / "web" / "clinical-task-center.html"


@router.get("/clinical-task-center", response_class=HTMLResponse)
async def clinical_task_center() -> HTMLResponse:
    """临床任务中心页面。"""
    if _HTML_FILE.exists():
        return HTMLResponse(
            content=_HTML_FILE.read_text(encoding="utf-8"),
            headers={"Cache-Control": "no-store"},
        )
    return HTMLResponse(
        content="<h1>临床任务中心页面不存在</h1>",
        status_code=404,
    )
