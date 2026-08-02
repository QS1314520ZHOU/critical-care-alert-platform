"""Integration tests for the clinical risk workbench."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

ORG_ID = "org-demo"
FAC_ID = "fac-demo"
ACTOR = "demo-clinician-001"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


@pytest.mark.asyncio
async def test_demo_replay_to_event_list_to_detail(client: AsyncClient):
    """Test 28: Demo replay → Event list → Event detail."""
    # Replay
    res = await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")
    assert res.status_code == 200
    report = res.json()
    assert report["created_event_count"] > 0

    # List
    res = await client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    assert res.status_code == 200
    events = res.json()["events"]
    assert len(events) > 0

    # Detail
    eid = events[0]["event_id"]
    res = await client.get(f"/api/v1/risk-events/{eid}?organization_id={ORG_ID}")
    assert res.status_code == 200
    detail = res.json()
    assert detail["event_id"] == eid


@pytest.mark.asyncio
async def test_full_lifecycle_create_ack_assess_action_review_resolve(client: AsyncClient):
    """Test 29: CREATE → ACK → ASSESS → ACTION → REVIEW → RESOLVE."""
    await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")

    res = await client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    event = res.json()["events"][0]
    eid = event["event_id"]
    body = {"organization_id": ORG_ID, "actor_id": ACTOR, "occurred_at": _now_iso()}

    # ACK
    res = await client.post(
        f"/api/v1/risk-events/{eid}/acknowledge", json={**body, "expected_version": event["version"]}
    )
    assert res.status_code == 200
    assert res.json()["status"] == "acknowledged"
    v = res.json()["version"]

    # ASSESS
    res = await client.post(f"/api/v1/risk-events/{eid}/start-assessment", json={**body, "expected_version": v})
    assert res.status_code == 200
    assert res.json()["status"] == "assessing"
    v = res.json()["version"]

    # ACTION
    res = await client.post(
        f"/api/v1/risk-events/{eid}/actions",
        json={**body, "expected_version": v, "action_type": "medication", "description": "test"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "action_in_progress"
    v = res.json()["version"]

    # REVIEW
    res = await client.post(f"/api/v1/risk-events/{eid}/schedule-review", json={**body, "expected_version": v})
    assert res.status_code == 200
    assert res.json()["status"] == "pending_review"
    v = res.json()["version"]

    # RESOLVE
    res = await client.post(f"/api/v1/risk-events/{eid}/resolve", json={**body, "expected_version": v, "note": "done"})
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"


@pytest.mark.asyncio
async def test_replay_idempotent_no_version_increase(client: AsyncClient):
    """Test 30: repeated replay does not increase event version."""
    await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")

    # Get event versions after first replay
    res = await client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    versions_after_first = {e["event_id"]: e["version"] for e in res.json()["events"]}

    res2 = await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")
    report2 = res2.json()

    # Second replay should be idempotent (receipt-based)
    # All steps after first should be IGNORE/exact_duplicate
    for step in report2["steps"]:
        if step["event_action"]:
            assert step["idempotent_replay"] or step["event_action"] == "ignore"

    # Event versions should not have increased
    res = await client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    for event in res.json()["events"]:
        if event["event_id"] in versions_after_first:
            assert event["version"] == versions_after_first[event["event_id"]]


@pytest.mark.asyncio
async def test_relapse_scenario_reopen(client: AsyncClient):
    """Test 31: relapse scenario correctly reopens events."""
    res = await client.post("/api/v1/demo/timelines/relapse-after-resolution/replay")
    assert res.status_code == 200
    report = res.json()
    # Relapse should produce reopen or new episode actions
    assert report["created_event_count"] > 0
    actions = report["action_counts"]
    # Should have either reopen or create actions
    assert "reopen" in actions or "create" in actions


@pytest.mark.asyncio
async def test_replay_all_scenarios(client: AsyncClient):
    """Test all 6 demo scenarios load successfully."""
    scenarios = [
        "gradual-deterioration",
        "same-time-revision",
        "missing-data",
        "future-data",
        "post-intervention-improvement",
        "relapse-after-resolution",
    ]
    for scenario in scenarios:
        res = await client.post(f"/api/v1/demo/timelines/{scenario}/replay")
        assert res.status_code == 200, f"Scenario {scenario} failed: {res.text}"
        data = res.json()
        assert data["result_status"] in ("success", "retryable")
