"""Tests for the 0002_monitoring migration: upgrade, downgrade, idempotency.

Uses the real ccalert_test_m8_database via CCALERT_TEST_DATABASE_URL.
The same URL is forwarded as CCALERT_DATABASE_URL for alembic commands.
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.skipif(
    not os.environ.get("CCALERT_TEST_DATABASE_URL"),
    reason="CCALERT_TEST_DATABASE_URL not set",
)

# Index names introduced by 0002_monitoring.
_M8_INDEXES = {
    "ix_encounter_org_status",
    "ix_encounter_org_facility_unit",
    "ix_clinical_items_org_encounter_time",
    "ix_risk_events_org_encounter_status",
    "ix_risk_events_org_status_updated",
    "ix_clinical_tasks_org_status_due",
    "ix_clinical_tasks_org_event_status",
}

# Indexes from 0001 that 0002 supersedes (drop + recreate in downgrade).
_SUPERSEDED = {
    "ix_risk_events_org_encounter",
    "ix_risk_events_status",
    "ix_clinical_tasks_organization_id",
    "ix_clinical_tasks_event_id",
}

# All 16 table names from 0001_initial.
_ALL_TABLES = {
    "risk_events",
    "event_acknowledgements",
    "event_actions",
    "event_reviews",
    "event_escalations",
    "event_reopens",
    "delivery_records",
    "command_log",
    "event_generation_receipts",
    "clinical_tasks",
    "in_app_notifications",
    "patient_records",
    "encounter_records",
    "clinical_data_items",
    "clinical_data_imports",
    "clinical_data_import_rows",
}

_PROJECT_DIR = r"D:\critical-care-alert-platform-m8-database"


def _alembic_env() -> dict[str, str]:
    """Environment dict for alembic subprocess calls."""
    env = {**os.environ}
    env["CCALERT_DATABASE_URL"] = os.environ["CCALERT_TEST_DATABASE_URL"]
    return env


def _run_alembic(*args: str) -> subprocess.CompletedProcess[str]:
    """Run an alembic CLI command and assert success."""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        capture_output=True,
        text=True,
        cwd=_PROJECT_DIR,
        env=_alembic_env(),
    )
    assert result.returncode == 0, (
        f"alembic {' '.join(args)} failed (rc={result.returncode}):\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    return result


async def _index_names(url: str) -> set[str]:
    """Return user-defined index names in the public schema."""
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        result = await conn.execute(
            text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND indexname NOT LIKE '%%_pkey'")
        )
        names = {row[0] for row in result}
    await engine.dispose()
    return names


async def _table_names(url: str) -> set[str]:
    """Return table names in the public schema."""
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        result = await conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
        names = {row[0] for row in result}
    await engine.dispose()
    return names


async def _constraint_names(url: str, contype: str) -> set[str]:
    """Return constraint names of the given type ('u' for unique, 'f' for FK)."""
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT con.conname "
                "FROM pg_constraint con "
                "JOIN pg_class rel ON rel.oid = con.conrelid "
                f"WHERE con.contype = '{contype}' AND rel.relnamespace = "
                "(SELECT oid FROM pg_namespace WHERE nspname = 'public')"
            )
        )
        names = {row[0] for row in result}
    await engine.dispose()
    return names


@pytest.fixture()
def db_url() -> str:
    return os.environ["CCALERT_TEST_DATABASE_URL"]


@pytest.fixture(scope="session", autouse=True)
def _restore_db_after_session():  # type: ignore[misc]
    """Restore DB to 0002 after all tests in this module complete."""
    yield
    # After all migration tests, restore to clean 0002 state.
    # First clear alembic_version to handle corrupted state.
    import asyncio

    url = os.environ["CCALERT_TEST_DATABASE_URL"]

    async def _clear_version() -> None:
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM alembic_version"))
        await engine.dispose()

    asyncio.run(_clear_version())
    env = {**os.environ}
    env["CCALERT_DATABASE_URL"] = os.environ["CCALERT_TEST_DATABASE_URL"]
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        capture_output=True,
        text=True,
        cwd=_PROJECT_DIR,
        env=env,
    )


@pytest.fixture(autouse=True)
def _ensure_0002(db_url: str):  # type: ignore[misc]
    """Ensure the database is at revision 0002_monitoring before each test."""
    # Always ensure clean state by checking if M8 indexes exist.
    import asyncio

    async def _m8_indexes_exist() -> bool:
        engine = create_async_engine(db_url)
        async with engine.connect() as conn:
            r = await conn.execute(
                text(
                    "SELECT count(*) FROM pg_indexes "
                    "WHERE schemaname = 'public' AND indexname = 'ix_encounter_org_status'"
                )
            )
            exists = int(r.scalar() or 0) > 0
        await engine.dispose()
        return exists

    if not asyncio.run(_m8_indexes_exist()):
        # DB is corrupted — clear version and re-run full migration.
        async def _clear_version() -> None:
            engine = create_async_engine(db_url)
            async with engine.begin() as conn:
                await conn.execute(text("DELETE FROM alembic_version"))
            await engine.dispose()

        asyncio.run(_clear_version())
    _run_alembic("upgrade", "0002_monitoring")
    yield


# --- upgrade/downgrade tests ---


@pytest.mark.asyncio
async def test_upgrade_creates_m8_indexes(db_url: str) -> None:
    """After upgrade to 0002, all 7 M8 composite indexes exist."""
    idx = await _index_names(db_url)
    assert _M8_INDEXES.issubset(idx), f"Missing M8 indexes: {_M8_INDEXES - idx}"


@pytest.mark.asyncio
async def test_upgrade_removes_superseded_indexes(db_url: str) -> None:
    """Superseded single-column indexes are dropped during upgrade."""
    idx = await _index_names(db_url)
    assert _SUPERSEDED.isdisjoint(idx), f"Superseded indexes still present: {_SUPERSEDED & idx}"


@pytest.mark.asyncio
async def test_downgrade_removes_m8_indexes(db_url: str) -> None:
    """Downgrade from 0002→0001 removes all 7 M8 indexes."""
    _run_alembic("downgrade", "0001_initial")
    try:
        idx = await _index_names(db_url)
        assert _M8_INDEXES.isdisjoint(idx), f"M8 indexes still present after downgrade: {_M8_INDEXES & idx}"
    finally:
        _run_alembic("upgrade", "0002_monitoring")


@pytest.mark.asyncio
async def test_downgrade_restores_superseded_indexes(db_url: str) -> None:
    """Downgrade recreates the original single-column indexes."""
    _run_alembic("downgrade", "0001_initial")
    try:
        idx = await _index_names(db_url)
        assert _SUPERSEDED.issubset(idx), f"Missing restored indexes: {_SUPERSEDED - idx}"
    finally:
        _run_alembic("upgrade", "0002_monitoring")


@pytest.mark.asyncio
async def test_reupgrade_after_downgrade(db_url: str) -> None:
    """Downgrade then upgrade again produces the same M8 index set."""
    _run_alembic("downgrade", "0001_initial")
    _run_alembic("upgrade", "0002_monitoring")
    idx = await _index_names(db_url)
    assert _M8_INDEXES.issubset(idx), f"Missing M8 indexes after re-upgrade: {_M8_INDEXES - idx}"
    assert _SUPERSEDED.isdisjoint(idx), f"Superseded indexes leaked: {_SUPERSEDED & idx}"


@pytest.mark.asyncio
async def test_0001_tables_unaffected(db_url: str) -> None:
    """All 16 tables from 0001_initial still exist after 0002 upgrade."""
    tables = await _table_names(db_url)
    assert _ALL_TABLES.issubset(tables), f"Missing tables: {_ALL_TABLES - tables}"


@pytest.mark.asyncio
async def test_no_rrt_table(db_url: str) -> None:
    """No RRT (rapid response team) table exists."""
    tables = await _table_names(db_url)
    rrt = {t for t in tables if "rrt" in t.lower() or "rapid_response" in t.lower()}
    assert not rrt, f"Unexpected RRT tables: {rrt}"


@pytest.mark.asyncio
async def test_unique_constraints_preserved(db_url: str) -> None:
    """Unique constraints from 0001 are not modified by 0002."""
    uqs = await _constraint_names(db_url, "u")
    expected = {"uq_receipt_org_finding", "uq_task_org_key", "uq_notification_org_dedup", "uq_encounter_org_id"}
    assert expected.issubset(uqs), f"Missing unique constraints: {expected - uqs}"


@pytest.mark.asyncio
async def test_foreign_keys_preserved(db_url: str) -> None:
    """Foreign key constraints from 0001 are not modified by 0002."""
    fks = await _constraint_names(db_url, "f")
    expected = {
        "fk_encounter_patient_org",
        "fk_clinical_data_encounter_org",
        "fk_clinical_data_patient_org",
        "fk_clinical_data_supersedes",
    }
    assert expected.issubset(fks), f"Missing FK constraints: {expected - fks}"


@pytest.mark.asyncio
async def test_full_upgrade_downgrade_cycle(db_url: str) -> None:
    """Full cycle: 0002→0001→0002 produces consistent index state."""
    _run_alembic("downgrade", "0001_initial")
    _run_alembic("upgrade", "0002_monitoring")
    idx = await _index_names(db_url)
    assert _M8_INDEXES.issubset(idx)
    assert _SUPERSEDED.isdisjoint(idx)
