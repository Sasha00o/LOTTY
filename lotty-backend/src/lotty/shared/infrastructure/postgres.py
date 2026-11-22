from pydantic import SecretStr
from sqlalchemy import URL
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_url(
    *, username: str, password: SecretStr, host: str, database: str, port: int
) -> URL:
    return URL.create(
        "postgresql+psycopg",
        username=username,
        password=password.get_secret_value(),
        host=host,
        database=database,
        port=port,
    )


def create_postgres_engine(url: URL) -> AsyncEngine:
    engine = create_async_engine(
        url=url, pool_pre_ping=True, connect_args={"connect_timeout": 5}
    )
    return engine


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )
    return factory
