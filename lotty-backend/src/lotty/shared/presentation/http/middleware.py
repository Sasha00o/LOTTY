from logging import getLogger
from time import perf_counter
from uuid import uuid4

from fastapi import Request

from lotty.shared.presentation.http.errors import internal_server_error_handler

logger = getLogger(__name__)


async def request_id_middleware(request: Request, call_next):
    started_at = perf_counter()

    request_id = str(uuid4())
    request.state.request_id = request_id
    try:
        response = await call_next(request)
    except Exception as exc:
        response = await internal_server_error_handler(request, exc)
    response.headers["X-Request-ID"] = request_id

    duration_ms = (perf_counter() - started_at) * 1000
    route = getattr(request.scope.get("route"), "path", "unknown")

    logger.info(
        "request_completed route=%s status=%d duration_ms=%.2f request_id=%s",
        route,
        response.status_code,
        duration_ms,
        request_id,
    )

    return response
