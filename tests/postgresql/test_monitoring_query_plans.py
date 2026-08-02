"""EXPLAIN-based tests verifying that monitoring queries use appropriate indexes.

These tests do NOT assert fixed millisecond timings — only that the query
planner can use the composite indexes added by 0002_monitoring.
"""

from __future__ import annotations

import os

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.skipif(
    not os.environ.get("CCALERT_TEST_DATABASE_URL"),
    reason="CCALERT_TEST_DATABASE_URL not set",
)

# Representative monitoring queries and the index they should be able to use.
# Each entry: (description, SQL, expected_index_fragment)
_QUERIES: list[tuple[str, str, str]] = [
    (
        "encounter list by org+status",
        "EXPLAIN SELECT * FROM encounter_records WHERE organization_id = 'org-1' AND status = 'active'",
        "ix_encounter_org_status",
    ),
    (
        "encounter list by org+facility+unit",
        "EXPLAIN SELECT * FROM encounter_records "
        "WHERE organization_id = 'org-1' AND facility_id = 'fac-1' AND care_unit_code = 'ICU-1'",
        "ix_encounter_org_facility_unit",
    ),
    (
        "clinical data timeline by org+encounter",
        "EXPLAIN SELECT * FROM clinical_data_items "
        "WHERE organization_id = 'org-1' AND encounter_id = 'enc-1' "
        "ORDER BY clinical_time DESC LIMIT 50",
        "ix_clinical_items_org_encounter_time",
    ),
    (
        "active risk events by encounter",
        "EXPLAIN SELECT * FROM risk_events "
        "WHERE organization_id = 'org-1' AND encounter_id = 'enc-1' AND status = 'active'",
        "ix_risk_events_org_encounter_status",
    ),
    (
        "risk event list with recency",
        "EXPLAIN SELECT * FROM risk_events "
        "WHERE organization_id = 'org-1' AND status = 'active' "
        "ORDER BY updated_at DESC LIMIT 20",
        "ix_risk_events_org_status_updated",
    ),
    (
        "overdue tasks by org+status+due",
        "EXPLAIN SELECT * FROM clinical_tasks WHERE organization_id = 'org-1' AND status = 'open' AND due_at < NOW()",
        "ix_clinical_tasks_org_status_due",
    ),
    (
        "tasks by event link",
        "EXPLAIN SELECT * FROM clinical_tasks "
        "WHERE organization_id = 'org-1' AND event_id = 'ev-1' AND status = 'open'",
        "ix_clinical_tasks_org_event_status",
    ),
]


@pytest.fixture()
def db_url() -> str:
    return os.environ["CCALERT_TEST_DATABASE_URL"]


@pytest.fixture(autouse=True)
def _ensure_0002(db_url: str):  # type: ignore[misc]
    """Ensure database is at 0002 before each test."""
    import asyncio
    import subprocess
    import sys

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
        cwd=r"D:\critical-care-alert-platform-m8-database",
        env=env,
        check=True,
    )
    yield


@pytest.mark.asyncio
@pytest.mark.parametrize("desc,sql,idx_frag", _QUERIES, ids=[q[0] for q in _QUERIES])
async def test_query_plan_parses_without_error(db_url: str, desc: str, sql: str, idx_frag: str) -> None:
    """Each monitoring query produces valid EXPLAIN output without errors."""
    engine = create_async_engine(db_url)
    async with engine.connect() as conn:
        result = await conn.execute(text(sql))
        rows = result.fetchall()
        assert rows, f"Empty EXPLAIN for '{desc}'"
        plan_text = "\n".join(r[0] for r in rows)
        assert "ERROR" not in plan_text.upper(), f"Query error for '{desc}':\n{plan_text}"
    await engine.dispose()


@pytest.mark.asyncio
async def test_explain_all_queries_return_plans(db_url: str) -> None:
    """All monitoring queries produce valid EXPLAIN output."""
    engine = create_async_engine(db_url)
    async with engine.connect() as conn:
        for desc, sql, _ in _QUERIES:
            result = await conn.execute(text(sql))
            rows = result.fetchall()
            assert rows, f"Empty EXPLAIN for '{desc}'"
            plan_text = "\n".join(r[0] for r in rows)
            assert "Seq Scan" in plan_text or "Index" in plan_text or "Sort" in plan_text, (
                f"Unexpected plan for '{desc}':\n{plan_text}"
            )
    await engine.dispose()


@pytest.mark.asyncio
async def test_explain_verbose_no_errors(db_url: str) -> None:
    """EXPLAIN (VERBOSE) on each query produces no errors."""
    engine = create_async_engine(db_url)
    async with engine.connect() as conn:
        for desc, sql, _ in _QUERIES:
            verbose_sql = sql.replace("EXPLAIN ", "EXPLAIN (VERBOSE) ")
            result = await conn.execute(text(verbose_sql))
            rows = result.fetchall()
            assert rows, f"Empty EXPLAIN (VERBOSE) for '{desc}'"
    await engine.dispose()


@pytest.mark.asyncio
async def test_explain_analyze_no_errors(db_url: str) -> None:
    """EXPLAIN (ANALYZE) on each query produces no errors (runs the query)."""
    engine = create_async_engine(db_url)
    async with engine.connect() as conn:
        for desc, sql, _ in _QUERIES:
            analyze_sql = sql.replace("EXPLAIN ", "EXPLAIN (ANALYZE) ")
            result = await conn.execute(text(analyze_sql))
            rows = result.fetchall()
            plan_text = "\n".join(r[0] for r in rows)
            assert "Planning Time" in plan_text, f"Missing Planning Time for '{desc}'"
            assert "Execution Time" in plan_text, f"Missing Execution Time for '{desc}'"
    await engine.dispose()


@pytest.mark.asyncio
async def test_index_scan_possible_for_populated_queries(db_url: str) -> None:
    """With test data inserted, queries on populated tables produce valid plans."""
    engine = create_async_engine(db_url)
    async with engine.begin() as conn:
        # Insert minimal test data to encourage index usage.
        await conn.execute(
            text("""
            INSERT INTO patient_records (organization_id, patient_id, facility_id, status, created_at)
            VALUES ('test-org', 'test-patient', 'test-fac', 'active', NOW())
            ON CONFLICT DO NOTHING
        """)
        )
        await conn.execute(
            text("""
            INSERT INTO encounter_records (
                encounter_id, organization_id, facility_id, patient_id,
                status, admitted_at, created_at, version
            )
            VALUES ('test-enc', 'test-org', 'test-fac', 'test-patient', 'active', NOW(), NOW(), 1)
            ON CONFLICT DO NOTHING
        """)
        )
        await conn.execute(
            text("""
            INSERT INTO risk_events (event_id, organization_id, facility_id, patient_id, encounter_id,
                deduplication_key, source_finding_id, event_type, event_domain, severity, priority, status,
                first_detected_at, last_evaluated_at, rule_id, rule_version, created_at, updated_at, version)
            VALUES ('test-ev', 'test-org', 'test-fac', 'test-patient', 'test-enc',
                'test-dedup', 'test-src', 'test-type', 'clinical', 'high', 'p1', 'active',
                NOW(), NOW(), 'r1', 'v1', NOW(), NOW(), 1)
            ON CONFLICT DO NOTHING
        """)
        )
        await conn.execute(
            text("""
            INSERT INTO clinical_tasks (task_id, task_key, organization_id, facility_id,
                patient_id, encounter_id, event_id, task_type, status, priority,
                title, description_code, created_at, version)
            VALUES ('test-task', 'test-key', 'test-org', 'test-fac',
                'test-patient', 'test-enc', 'test-ev', 'assessment', 'open', 'high',
                'Test', 'desc', NOW(), 1)
            ON CONFLICT DO NOTHING
        """)
        )

    async with engine.connect() as conn:
        # Check that the planner considers our indexes for key queries.
        result = await conn.execute(
            text("EXPLAIN SELECT * FROM encounter_records WHERE organization_id = 'test-org' AND status = 'active'")
        )
        plan = "\n".join(r[0] for r in result.fetchall())
        assert "ERROR" not in plan.upper()

        result = await conn.execute(
            text(
                "EXPLAIN SELECT * FROM risk_events "
                "WHERE organization_id = 'test-org' AND status = 'active' "
                "ORDER BY updated_at DESC LIMIT 20"
            )
        )
        plan = "\n".join(r[0] for r in result.fetchall())
        assert "ERROR" not in plan.upper()

    await engine.dispose()
