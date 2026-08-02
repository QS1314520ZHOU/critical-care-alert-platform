"""FastAPI application factory.

Creates and configures the FastAPI app with all routes and static files.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from .deps import AppState
from .router import router
from .task_router import router as task_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Clinical Risk Event Workbench",
        description=(
            "临床风险事件工作台 — 仅用于本地开发和功能演示。\n\n"
            "**⚠️ 非生产环境：服务重启后数据丢失，不可用于临床生产。**"
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Initialize application state
    state = AppState()
    state.initialize()
    app.state.app_state = state

    # Include API routers
    app.include_router(router)
    app.include_router(task_router)

    # Serve static files
    static_dir = Path(__file__).parent.parent / "web" / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # Serve workbench page (no-cache for development)
    @app.get("/workbench", response_class=HTMLResponse)
    async def workbench() -> HTMLResponse:  # pyright: ignore[reportUnusedFunction]
        html_file = Path(__file__).parent.parent / "web" / "workbench.html"
        if html_file.exists():
            return HTMLResponse(
                content=html_file.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(content="<h1>Workbench page not found</h1>", status_code=404)

    # Serve root redirect
    @app.get("/", response_class=HTMLResponse)
    async def root() -> HTMLResponse:  # pyright: ignore[reportUnusedFunction]
        return HTMLResponse(content='<html><head><meta http-equiv="refresh" content="0;url=/workbench"></head></html>')

    return app
