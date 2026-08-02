"""Tests for lifecycle command endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

ORG_ID = "org-demo"
ACTOR = "demo-clinician-001"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


@pytest.fixture
async def replayed_client(client: AsyncClient) -> AsyncClient:
    """Client with demo data loaded."""
    await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")
    return client


async def _get_first_event(client: AsyncClient) -> dict:
    res = await client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    return res.json()["events"][0]


@pytest.mark.asyncio
async def test_acknowledge_success(replayed_client: AsyncClient):
    """Test 6: acknowledge succeeds."""
    event = await _get_first_event(replayed_client)
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/acknowledge",
        json={
            "organization_id": ORG_ID,
            "actor_id": ACTOR,
            "occurred_at": _now_iso(),
            "expected_version": event["version"],
            "correlation_id": "test-ack-1",
            "note": "Acknowledged for testing",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "acknowledged"
    assert data["version"] == event["version"] + 1


@pytest.mark.asyncio
async def test_start_assessment_success(replayed_client: AsyncClient):
    """Test 7: start-assessment succeeds after acknowledge."""
    event = await _get_first_event(replayed_client)
    # First acknowledge
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/acknowledge",
        json={
            "organization_id": ORG_ID,
            "actor_id": ACTOR,
            "occurred_at": _now_iso(),
            "expected_version": event["version"],
        },
    )
    acked = res.json()

    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/start-assessment",
        json={
            "organization_id": ORG_ID,
            "actor_id": ACTOR,
            "occurred_at": _now_iso(),
            "expected_version": acked["version"],
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "assessing"


@pytest.mark.asyncio
async def test_record_action_success(replayed_client: AsyncClient):
    """Test 8: record-action succeeds."""
    event = await _get_first_event(replayed_client)
    # ack → assess
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/acknowledge",
        json={
            "organization_id": ORG_ID,
            "actor_id": ACTOR,
            "occurred_at": _now_iso(),
            "expected_version": event["version"],
        },
    )
    v = res.json()["version"]
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/start-assessment",
        json={"organization_id": ORG_ID, "actor_id": ACTOR, "occurred_at": _now_iso(), "expected_version": v},
    )
    v = res.json()["version"]

    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/actions",
        json={
            "organization_id": ORG_ID,
            "actor_id": ACTOR,
            "occurred_at": _now_iso(),
            "expected_version": v,
            "action_type": "medication_change",
            "description": "Increased vasopressor dose",
        },
    )
    assert res.status_code == 200
    assert res.json()["status"] == "action_in_progress"


@pytest.mark.asyncio
async def test_schedule_review_success(replayed_client: AsyncClient):
    """Test 9: schedule-review succeeds after action_in_progress."""
    event = await _get_first_event(replayed_client)
    body = {
        "organization_id": ORG_ID,
        "actor_id": ACTOR,
        "occurred_at": _now_iso(),
    }

    # open → acknowledged
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/acknowledge",
        json={**body, "expected_version": event["version"]},
    )
    v = res.json()["version"]

    # acknowledged → assessing
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/start-assessment",
        json={**body, "expected_version": v},
    )
    v = res.json()["version"]

    # assessing → action_in_progress
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/actions",
        json={**body, "expected_version": v, "action_type": "intervention", "description": "test"},
    )
    v = res.json()["version"]

    # action_in_progress → pending_review
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/schedule-review",
        json={**body, "expected_version": v},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "pending_review"


@pytest.mark.asyncio
async def test_resolve_success(replayed_client: AsyncClient):
    """Test 10: resolve succeeds via full lifecycle path."""
    event = await _get_first_event(replayed_client)
    body = {
        "organization_id": ORG_ID,
        "actor_id": ACTOR,
        "occurred_at": _now_iso(),
    }

    # open → acknowledged
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/acknowledge",
        json={**body, "expected_version": event["version"]},
    )
    v = res.json()["version"]

    # acknowledged → assessing
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/start-assessment",
        json={**body, "expected_version": v},
    )
    v = res.json()["version"]

    # assessing → action_in_progress
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/actions",
        json={**body, "expected_version": v, "action_type": "intervention", "description": "test"},
    )
    v = res.json()["version"]

    # action_in_progress → pending_review
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/schedule-review",
        json={**body, "expected_version": v},
    )
    v = res.json()["version"]

    # pending_review → resolved
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/resolve",
        json={**body, "expected_version": v, "note": "Resolved"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"


@pytest.mark.asyncio
async def test_version_conflict_returns_409(replayed_client: AsyncClient):
    """Test 12: expected_version conflict returns 409."""
    event = await _get_first_event(replayed_client)
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/acknowledge",
        json={
            "organization_id": ORG_ID,
            "actor_id": ACTOR,
            "occurred_at": _now_iso(),
            "expected_version": 999,  # wrong version
        },
    )
    assert res.status_code == 409
    assert "version_conflict" in res.json()["error"]


@pytest.mark.asyncio
async def test_invalid_transition_returns_409(replayed_client: AsyncClient):
    """Test 13: illegal state transition returns 409."""
    event = await _get_first_event(replayed_client)
    # Try to resolve directly from OPEN (not allowed)
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/resolve",
        json={
            "organization_id": ORG_ID,
            "actor_id": ACTOR,
            "occurred_at": _now_iso(),
            "expected_version": event["version"],
        },
    )
    assert res.status_code == 409
    assert "invalid_transition" in res.json()["error"]


@pytest.mark.asyncio
async def test_naive_datetime_rejected(replayed_client: AsyncClient):
    """Test 18: naive datetime is rejected."""
    event = await _get_first_event(replayed_client)
    res = await replayed_client.post(
        f"/api/v1/risk-events/{event['event_id']}/acknowledge",
        json={
            "organization_id": ORG_ID,
            "actor_id": ACTOR,
            "occurred_at": "2025-06-15T08:00:00",  # naive, no timezone
            "expected_version": event["version"],
        },
    )
    assert res.status_code == 422
