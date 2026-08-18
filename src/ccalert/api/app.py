"""FastAPI application factory.

Creates and configures the FastAPI app with all routes and static files.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from .deps import AppState
from .evaluation_router import router as evaluation_router
from .import_router import router as import_router
from .monitoring_page_router import router as monitoring_page_router
from .monitoring_router import router as monitoring_router
from .notification_page_router import router as notification_page_router
from .patient_router import router as patient_router
from .router import router
from .task_page_router import router as task_page_router
from .task_router import router as task_router
from .trends_router import router as trends_router
from .new_pages_router import router as new_pages_router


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
    app.include_router(patient_router)
    app.include_router(trends_router)
    app.include_router(import_router)
    app.include_router(evaluation_router)
    app.include_router(monitoring_router)
    app.include_router(monitoring_page_router)
    app.include_router(notification_page_router)
    app.include_router(task_page_router)
    app.include_router(new_pages_router)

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

    # Serve patient monitor page
    @app.get("/patient-monitor", response_class=HTMLResponse)
    async def patient_monitor() -> HTMLResponse:  # pyright: ignore[reportUnusedFunction]
        html_file = Path(__file__).parent.parent / "web" / "patient-monitor.html"
        if html_file.exists():
            return HTMLResponse(
                content=html_file.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store"},
            )
        return HTMLResponse(content="<h1>Patient monitor page not found</h1>", status_code=404)

    # Serve root redirect
    @app.get("/", response_class=HTMLResponse)
    async def root() -> HTMLResponse:  # pyright: ignore[reportUnusedFunction]
        redirect_html = '<html><head><meta http-equiv="refresh" content="0;url=/patient-monitor"></head></html>'
        return HTMLResponse(content=redirect_html)

    return app

