"""PostgreSQL async engine and session factory.

Reads database URL from CCALERT_DATABASE_URL environment variable.
Engine and session factory are managed by the FastAPI lifespan.
"""

from __future__ import annotations

import os

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


def get_database_url() -> str:
    """Get database URL from environment variable."""
    url = os.environ.get("CCALERT_DATABASE_URL", "")
    if not url:
        raise RuntimeError(
            "CCALERT_DATABASE_URL 环境变量未设置。"
            "请设置为 PostgreSQL 连接字符串，例如: "
            "postgresql+asyncpg://ccalert_app:***@localhost:5432/ccalert"
        )
    return url


def create_engine_from_env() -> object:
    """Create async SQLAlchemy engine from environment."""
    url = get_database_url()
    return create_async_engine(url, echo=False, pool_pre_ping=True)


def create_session_factory(engine: object) -> async_sessionmaker[AsyncSession]:
    """Create async session factory."""
    return async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)  # type: ignore[arg-type]


async def dispose_engine(engine: object) -> None:
    """Dispose the async engine, closing all connections."""
    if hasattr(engine, "dispose"):
        await engine.dispose()  # type: ignore[union-attr]
