"""PostgreSQL integration test fixtures.

All tests use CCALERT_TEST_DATABASE_URL.
If the database is not available, tests are skipped.
"""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker, create_async_engine

from ccalert.infra.postgresql.models import Base


def _get_test_database_url() -> str:
    url = os.environ.get("CCALERT_TEST_DATABASE_URL", "")
    return url


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = _get_test_database_url()
    if not url:
        pytest.skip("CCALERT_TEST_DATABASE_URL not set — skipping PostgreSQL integration tests")
    return url


@pytest_asyncio.fixture(scope="session")
async def engine(test_database_url: str):
    """Create async engine for the test session."""
    eng = create_async_engine(test_database_url, echo=False, pool_pre_ping=True)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture(scope="session")
async def _create_tables(engine):
    """Create all tables once for the test session."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def _conn(engine, _create_tables) -> AsyncGenerator[AsyncConnection, None]:
    """Provide a connection wrapped in an outer transaction for test isolation.

    Every test gets its own connection with an open transaction.
    UoW commits release savepoints inside this outer transaction.
    On teardown the outer transaction is rolled back, undoing everything.
    """
    async with engine.connect() as conn:
        tx = await conn.begin()
        yield conn
        await tx.rollback()


@pytest_asyncio.fixture
async def session(_conn: AsyncConnection) -> AsyncGenerator[AsyncSession, None]:
    """Create a fresh session for each test, sharing the outer transaction.

    ``join_transaction_mode="create_savepoint"`` ensures that any
    ``session.commit()`` call (including from UoW) only releases a
    SAVEPOINT, not the outer transaction.
    """
    sess = AsyncSession(
        bind=_conn,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    yield sess
    await sess.close()


@pytest_asyncio.fixture
async def session_factory(_conn: AsyncConnection) -> AsyncGenerator[async_sessionmaker[AsyncSession], None]:
    """Create a session factory for UoW tests.

    Sessions created by this factory share the same connection (and
    therefore the same outer transaction) as the ``session`` fixture.
    UoW commits are savepoints that get rolled back on teardown.
    """
    yield async_sessionmaker(
        bind=_conn,
        class_=AsyncSession,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
