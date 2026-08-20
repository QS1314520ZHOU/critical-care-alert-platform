"""FastAPI application factory.

Creates and configures the FastAPI app with all routes and static files.
Uses lifespan context manager for Engine and resource lifecycle management.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import Response as StarletteResponse

from .ai_decision_router import router as ai_decision_router
from .audit_router import router as audit_router
from .closed_loop_router import router as closed_loop_router
from .consultation_router import router as consultation_router
from .critical_lab_router import router as critical_lab_router
from .data_quality_router import router as data_quality_router
from .data_source_router import router as data_source_router
from .dead_letter_router import router as dead_letter_router
from .deps import AppState
from .digital_twin_router import router as digital_twin_router
from .emergency_cart_router import router as emergency_cart_router
from .evaluation_router import router as evaluation_router
from .evidence_router import router as evidence_router
from .health_router import router as health_router
from .icu_bed_pool_router import router as icu_bed_pool_router
from .icu_transfer_router import router as icu_transfer_router
from .import_router import router as import_router
from .infection_router import router as infection_router
from .insurance_router import router as insurance_router
from .mapping_router import router as mapping_router
from .monitoring_page_router import router as monitoring_page_router
from .monitoring_router import router as monitoring_router
from .new_pages_router import router as new_pages_router
from .notification_page_router import router as notification_page_router
from .nursing_router import router as nursing_router
from .patient_router import router as patient_router
from .perioperative_router import router as perioperative_router
from .prehospital_router import router as prehospital_router
from .prognosis_router import router as prognosis_router
from .quality_operations_router import router as quality_operations_router
from .rbac_router import router as rbac_router
from .rescue_record_router import router as rescue_record_router
from .research_router import router as research_router
from .router import router
from .rrt_router import router as rrt_router
from .scoring_rule_router import router as scoring_rule_router
from .task_page_router import router as task_page_router
from .task_router import router as task_router
from .tdm_router import router as tdm_router
from .tele_icu_router import router as tele_icu_router
from .transfer_assessment_router import router as transfer_assessment_router
from .trends_router import router as trends_router

logger = logging.getLogger(__name__)


def _setup_structured_logging() -> None:
    """Configure JSON structured logging if CCALERT_JSON_LOGS is set."""
    import json
    import logging
    import os

    if os.environ.get("CCALERT_JSON_LOGS", "").lower() not in ("true", "1", "yes"):
        return

    class _JsonFormatter(logging.Formatter):
        def format(self, record: logging.LogRecord) -> str:
            log_entry = {
                "timestamp": self.formatTime(record),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
            if hasattr(record, "correlation_id"):
                log_entry["correlation_id"] = record.correlation_id
            if record.exc_info and record.exc_info[0] is not None:
                log_entry["exception"] = self.formatException(record.exc_info)
            return json.dumps(log_entry, ensure_ascii=False)

    handler = logging.StreamHandler()
    handler.setFormatter(_JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Manage Engine and resource lifecycle for the application.

    On startup:
      - Initialize AppState (creates repos, services, engine if PG)
    On shutdown:
      - Dispose PostgreSQL engine (closes all connections)
      - Log shutdown
    """
    state: AppState = app.state.app_state

    # Engine disposal on shutdown
    engine: Any = getattr(state, "_engine", None)
    try:
        yield
    finally:
        if engine is not None and hasattr(engine, "dispose"):
            await engine.dispose()  # type: ignore[union-attr]
            logger.info("PostgreSQL engine disposed")
        logger.info("Application shutdown complete")


class _CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> StarletteResponse:
        correlation_id = request.headers.get("x-correlation-id", uuid.uuid4().hex)
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers["x-correlation-id"] = correlation_id
        return response


class _AuditWriteInterceptorMiddleware(BaseHTTPMiddleware):
    """Automatically record audit events for write operations (POST/PUT/PATCH/DELETE)."""

    WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> StarletteResponse:
        response = await call_next(request)
        if request.method not in self.WRITE_METHODS:
            return response
        try:
            state = getattr(request.app.state, "app_state", None)
            audit_service = getattr(state, "audit_service", None) if state else None
            if audit_service is None:
                return response
            from ..domain.audit import AuditAction, AuditResource

            actor_id = getattr(getattr(request, "state", None), "actor_id", "")
            org_id = getattr(getattr(request, "state", None), "organization_id", "")
            if not actor_id or not org_id:
                return response

            method_action_map = {
                "POST": AuditAction.CREATE,
                "PUT": AuditAction.UPDATE,
                "PATCH": AuditAction.UPDATE,
                "DELETE": AuditAction.DELETE,
            }
            path = request.url.path
            resource = AuditResource.SYSTEM
            if "/risk-events" in path:
                resource = AuditResource.RISK_EVENT
            elif "/tasks" in path:
                resource = AuditResource.CLINICAL_TASK
            elif "/notifications" in path:
                resource = AuditResource.NOTIFICATION
            elif "/patients" in path:
                resource = AuditResource.PATIENT_RECORD
            elif "/encounters" in path:
                resource = AuditResource.ENCOUNTER_RECORD
            elif "/clinical-data" in path:
                resource = AuditResource.CLINICAL_DATA
            elif "/roles" in path or "/permissions" in path or "/user-roles" in path:
                resource = AuditResource.ROLE

            resource_id = ""
            segments = [s for s in path.strip("/").split("/") if s]
            skip_ids = {"", "create", "list", "search", "import", "tasks", "my", "available", "status-counts"}
            if segments and segments[-1] not in skip_ids:
                resource_id = segments[-1]

            correlation_id = getattr(getattr(request, "state", None), "correlation_id", "")
            ip_address = request.client.host if request.client else ""
            user_agent = request.headers.get("user-agent", "")

            await audit_service.record(
                actor_id=actor_id,
                organization_id=org_id,
                action=method_action_map.get(request.method, AuditAction.UPDATE),
                resource=resource,
                resource_id=resource_id,
                correlation_id=correlation_id,
                ip_address=ip_address,
                user_agent=user_agent,
                detail=f"{request.method} {path}",
            )
        except Exception:
            logger.debug("Audit write interception failed for %s %s", request.method, request.url.path)

        return response


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    _setup_structured_logging()
    app = FastAPI(
        title="Clinical Risk Event Workbench",
        description=(
            "临床风险事件工作台 — 仅用于本地开发和功能演示。\n\n"
            "**⚠️ 非生产环境：服务重启后数据丢失，不可用于临床生产。**"
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=_lifespan,
    )

    # Add correlation ID middleware
    app.add_middleware(_CorrelationIdMiddleware)
    app.add_middleware(_AuditWriteInterceptorMiddleware)

    # CORS for frontend development
    import os
    cors_origins = os.environ.get("CCALERT_CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in cors_origins],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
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
    app.include_router(rbac_router)
    app.include_router(audit_router)
    app.include_router(rrt_router)
    app.include_router(scoring_rule_router)
    app.include_router(consultation_router)
    app.include_router(icu_transfer_router)
    app.include_router(icu_bed_pool_router)
    app.include_router(transfer_assessment_router)
    app.include_router(rescue_record_router)
    app.include_router(emergency_cart_router)
    app.include_router(critical_lab_router)
    app.include_router(nursing_router)
    app.include_router(perioperative_router)
    app.include_router(tele_icu_router)
    app.include_router(prehospital_router)
    app.include_router(monitoring_page_router)
    app.include_router(notification_page_router)
    app.include_router(task_page_router)
    app.include_router(new_pages_router)
    app.include_router(data_source_router)
    app.include_router(mapping_router)
    app.include_router(dead_letter_router)
    app.include_router(data_quality_router)
    app.include_router(ai_decision_router)
    # M11: TDM, Evidence, Infection, Prognosis
    app.include_router(tdm_router)
    app.include_router(evidence_router)
    app.include_router(infection_router)
    app.include_router(prognosis_router)
    app.include_router(digital_twin_router)
    app.include_router(insurance_router)
    app.include_router(research_router)
    app.include_router(closed_loop_router)
    app.include_router(quality_operations_router)
    app.include_router(health_router)

    # Serve static files
    static_dir = Path(__file__).parent.parent / "web" / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")





    # --- Vue SPA frontend ---
    frontend_dist = Path(__file__).parent.parent.parent.parent / "frontend" / "dist"

    if frontend_dist.exists():
        # Serve Vue SPA static assets (JS, CSS, images)
        app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="frontend-assets")

        # Serve root: Vue SPA index.html
        _index_html = (frontend_dist / "index.html").read_text(encoding="utf-8")

        @app.get("/", response_class=HTMLResponse)
        async def serve_spa_root() -> HTMLResponse:  # pyright: ignore[reportUnusedFunction]
            return HTMLResponse(content=_index_html, headers={"Cache-Control": "no-store"})

        # SPA catch-all: serve index.html for any non-API, non-asset route
        @app.get("/{path:path}", response_class=HTMLResponse)
        async def serve_spa_fallback(path: str) -> HTMLResponse:  # pyright: ignore[reportUnusedFunction]
            # If the path matches a static asset, let the mounted StaticFiles handle it
            asset_file = frontend_dist / path
            _asset_exts = (".js", ".css", ".png", ".jpg", ".svg", ".ico", ".woff", ".woff2", ".ttf")
            if asset_file.is_file() and asset_file.suffix in _asset_exts:
                from starlette.responses import FileResponse as StarletteFileResponse
                return StarletteFileResponse(str(asset_file))  # type: ignore[return-value]
            return HTMLResponse(content=_index_html, headers={"Cache-Control": "no-store"})
    else:
        # Fallback when frontend not built
        @app.get("/", response_class=HTMLResponse)
        async def serve_fallback_root() -> HTMLResponse:  # pyright: ignore[reportUnusedFunction]
            return HTMLResponse(content="<h1>Frontend not built. Run: cd frontend && npm run build</h1>")

    return app



