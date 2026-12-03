from asyncio import timeout
from contextlib import asynccontextmanager
from logging import basicConfig, getLogger
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.ext.asyncio import AsyncSession

from lotty.bootstrap.settings import Settings
from lotty.shared.infrastructure.postgres import (
    create_postgres_engine,
    create_session_factory,
    create_url,
)
from lotty.shared.presentation.http.dependencies import get_session
from lotty.shared.presentation.http.errors import (
    AuthentificationError,
    authentication_error_handler,
    error_response,
    internal_server_error_handler,
    not_allowed_method_error_handler,
    not_found_error_handler,
    validation_error_handler,
)
from lotty.shared.presentation.http.middleware import request_id_middleware

logger = getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
    basicConfig(level=settings.LOTTY_LOG_LEVEL)
    url = create_url(
        username=settings.LOTTY_DB_USER,
        password=settings.LOTTY_DB_PASSWORD,
        host=settings.LOTTY_DB_HOST,
        port=settings.LOTTY_DB_PORT,
        database=settings.LOTTY_DB_NAME,
    )
    engine = create_postgres_engine(url=url)

    try:
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        yield
    finally:
        await engine.dispose()


app = FastAPI(lifespan=lifespan)

app.middleware("http")(request_id_middleware)
app.add_exception_handler(AuthentificationError, authentication_error_handler)
app.add_exception_handler(404, not_found_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(405, not_allowed_method_error_handler)
app.add_exception_handler(
    500,
    internal_server_error_handler,
)

api_v1 = APIRouter(prefix="/api/v1")

app.include_router(api_v1)


@app.get("/health")
async def health_check():
    return {
        "ok": 200,
    }


@app.get("/ready")
async def ready(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session, scope="function")],
):
    try:
        async with timeout(3):
            await session.execute(text("SELECT 1"))
    except (DBAPIError, PoolTimeoutError, TimeoutError) as exc:
        request_id = request.state.request_id
        logger.warning(
            "GET /ready returned 503 (request_id=%s, error=%s)",
            request_id,
            type(exc).__name__,
        )
        return error_response(
            status_code=503,
            code="service_unavailable",
            message="Database unavailable",
            request_id=request_id,
        )

    return {"status": "ready"}
