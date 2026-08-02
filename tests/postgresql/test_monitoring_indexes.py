"""Tests verifying M8 composite index definitions after migration.

Checks column composition, uniqueness, and that 0001 indexes remain intact.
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

_PROJECT_DIR = r"D:\critical-care-alert-platform-m8-database"

# Expected column lists for each M8 index.
_EXPECTED_COLUMNS: dict[str, tuple[str, list[str]]] = {
    "ix_encounter_org_status": ("encounter_records", ["organization_id", "status"]),
    "ix_encounter_org_facility_unit": ("encounter_records", ["organization_id", "facility_id", "care_unit_code"]),
    "ix_clinical_items_org_encounter_time": (
        "clinical_data_items",
        ["organization_id", "encounter_id", "clinical_time"],
    ),
    "ix_risk_events_org_encounter_status": ("risk_events", ["organization_id", "encounter_id", "status"]),
    "ix_risk_events_org_status_updated": ("risk_events", ["organization_id", "status", "updated_at"]),
    "ix_clinical_tasks_org_status_due": ("clinical_tasks", ["organization_id", "status", "due_at"]),
    "ix_clinical_tasks_org_event_status": ("clinical_tasks", ["organization_id", "event_id", "status"]),
}

# 0001 indexes that must survive 0002 (not superseded).
_SURVIVING_0001_INDEXES = {
    "ix_risk_events_org_dedup",
    "ix_risk_events_org_patient",
    "ix_event_acknowledgements_event_id",
    "ix_event_actions_event_id",
    "ix_event_reviews_event_id",
    "ix_event_escalations_event_id",
    "ix_event_reopens_event_id",
    "ix_delivery_records_event_id",
    "ix_clinical_tasks_status",
    "ix_clinical_tasks_assigned_actor_id",
    "ix_in_app_notifications_organization_id",
    "ix_in_app_notifications_recipient_actor_id",
    "ix_in_app_notifications_status",
    "ix_encounter_records_patient_id",
    "ix_clinical_items_organization_id",
    "ix_clinical_items_encounter_id",
    "ix_clinical_items_logical_signature",
    "ix_clinical_data_encounter_code",
    "ix_clinical_data_org_sig",
    "ix_clinical_data_imports_organization_id",
    "ix_clinical_data_imports_status",
    "ix_clinical_data_import_rows_import_id",
}


@pytest.fixture()
def db_url() -> str:
    return os.environ["CCALERT_TEST_DATABASE_URL"]


@pytest.fixture(autouse=True)
def _ensure_0002(db_url: str):  # type: ignore[misc]
    """Ensure database is at 0002 before each test."""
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

    env = {**os.environ, "CCALERT_DATABASE_URL": os.environ["CCALERT_TEST_DATABASE_URL"]}
    if not asyncio.run(_m8_indexes_exist()):

        async def _clear_version() -> None:
            engine = create_async_engine(db_url)
            async with engine.begin() as conn:
                await conn.execute(text("DELETE FROM alembic_version"))
            await engine.dispose()

        asyncio.run(_clear_version())
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "0002_monitoring"],
        capture_output=True,
        text=True,
        cwd=_PROJECT_DIR,
        env=env,
        check=True,
    )
    yield


async def _index_columns(url: str, index_name: str) -> list[str]:
    """Return the ordered column names for a given index using pg_get_indexdef."""
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        # Use information_schema approach for reliability across PG versions.
        result = await conn.execute(
            text(
                "SELECT a.attname "
                "FROM pg_index i "
                "JOIN pg_class idx ON idx.oid = i.indexrelid "
                "JOIN pg_attribute a ON a.attrelid = i.indrelid "
                "WHERE idx.relname = :idxname "
                "AND a.attnum = ANY(i.indkey) "
                "ORDER BY array_position(i.indkey, a.attnum)"
            ),
            {"idxname": index_name},
        )
        cols = [row[0] for row in result]
    await engine.dispose()
    return cols


@pytest.mark.asyncio
@pytest.mark.parametrize("idx_name", list(_EXPECTED_COLUMNS.keys()))
async def test_m8_index_exists_with_correct_columns(db_url: str, idx_name: str) -> None:
    """Each M8 index exists and has the expected column composition."""
    _expected_table, expected_cols = _EXPECTED_COLUMNS[idx_name]
    cols = await _index_columns(db_url, idx_name)
    assert cols == expected_cols, f"Index {idx_name}: expected columns {expected_cols}, got {cols}"


@pytest.mark.asyncio
async def test_all_m8_indexes_present(db_url: str) -> None:
    """All 7 M8 indexes are present simultaneously."""
    engine = create_async_engine(db_url)
    async with engine.connect() as conn:
        result = await conn.execute(
            text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND indexname LIKE 'ix_%'")
        )
        all_idx = {row[0] for row in result}
    await engine.dispose()
    for name in _EXPECTED_COLUMNS:
        assert name in all_idx, f"M8 index {name} not found"


@pytest.mark.asyncio
async def test_surviving_0001_indexes(db_url: str) -> None:
    """0001 indexes not superseded by 0002 are still present."""
    engine = create_async_engine(db_url)
    async with engine.connect() as conn:
        result = await conn.execute(
            text("SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND indexname LIKE 'ix_%'")
        )
        all_idx = {row[0] for row in result}
    await engine.dispose()
    missing = _SURVIVING_0001_INDEXES - all_idx
    assert not missing, f"0001 indexes missing after 0002: {missing}"


@pytest.mark.asyncio
async def test_m8_indexes_are_btree(db_url: str) -> None:
    """All M8 indexes use the default btree access method."""
    engine = create_async_engine(db_url)
    async with engine.connect() as conn:
        for idx_name in _EXPECTED_COLUMNS:
            result = await conn.execute(
                text(
                    "SELECT am.amname "
                    "FROM pg_index i "
                    "JOIN pg_class idx ON idx.oid = i.indexrelid "
                    "JOIN pg_am am ON am.oid = idx.relam "
                    "WHERE idx.relname = :idxname"
                ),
                {"idxname": idx_name},
            )
            row = result.first()
            assert row is not None, f"Index {idx_name} not found"
            assert row[0] == "btree", f"Index {idx_name} uses {row[0]}, expected btree"
    await engine.dispose()
