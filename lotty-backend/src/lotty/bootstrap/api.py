from asyncio import timeout
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()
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


@app.get("/health")
async def health_check():
    return {
        "ok": 200,
    }


@app.get("/ready")
async def ready(
    session: Annotated[AsyncSession, Depends(get_session, scope="function")],
):
    try:
        async with timeout(3):
            await session.execute(text("SELECT 1"))
    except (DBAPIError, PoolTimeoutError, TimeoutError) as exc:
        raise HTTPException(status_code=503, detail="Database unavailable") from exc

    return {"status": "ready"}
