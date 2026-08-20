from __future__ import annotations

from fastapi import FastAPI
from fastapi.routing import APIRoute


def get_all_api_routes(app: FastAPI) -> list[APIRoute]:
    """Recursively discover all APIRoute instances from a FastAPI app.

    Starlette >= 1.3 wraps included routers in ``_IncludedRouter`` objects
    that no longer flatten child routes into ``app.routes``.  This helper
    walks ``original_router.routes`` (and plain ``.routes``) to collect every
    ``APIRoute``.
    """
    return _collect_routes(app.routes)


def _collect_routes(routes: object) -> list[APIRoute]:
    result: list[APIRoute] = []
    for r in routes:  # type: ignore[union-attr]
        if isinstance(r, APIRoute):
            result.append(r)
        elif hasattr(r, "original_router") and hasattr(r.original_router, "routes"):
            result.extend(_collect_routes(r.original_router.routes))
        elif hasattr(r, "routes"):
            result.extend(_collect_routes(r.routes))
    return result
