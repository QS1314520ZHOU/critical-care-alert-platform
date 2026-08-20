"""Operational endpoints: readiness, liveness, metrics."""

from __future__ import annotations

import time
from datetime import UTC, datetime

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/v1/ops", tags=["ops"])

_start_time = time.monotonic()


@router.get("/ready")
async def readiness(request: Request) -> JSONResponse:
    """Readiness probe — returns 200 if the app can serve requests."""
    state = getattr(request.app.state, "app_state", None)
    if state is None:
        return JSONResponse(content={"status": "not_ready"}, status_code=503)
    return JSONResponse(content={"status": "ready"})


@router.get("/alive")
async def liveness(request: Request) -> JSONResponse:
    """Liveness probe — always returns 200 if the process is running."""
    return JSONResponse(content={"status": "alive"})


@router.get("/metrics")
async def metrics(request: Request) -> JSONResponse:
    """Basic Prometheus-compatible metrics."""
    state = getattr(request.app.state, "app_state", None)
    storage = getattr(state, "storage_backend", "memory") if state else "unknown"

    return JSONResponse(
        content={
            "uptime_seconds": round(time.monotonic() - _start_time, 1),
            "storage_backend": storage,
            "version": "0.1.0",
            "timestamp": datetime.now(UTC).isoformat(),
        }
    )
