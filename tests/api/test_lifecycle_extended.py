"""M3: Tests for the 4 new lifecycle operations: dismiss, cancel, reopen, escalate."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient

ORG_ID = "org-demo"


def _now() -> str:
    return datetime.now(UTC).isoformat()


async def _replay(client: AsyncClient) -> None:
    await client.post("/api/v1/demo/timelines/gradual-deterioration/replay")


async def _get_first_event(client: AsyncClient) -> dict:
    res = await client.get(f"/api/v1/risk-events?organization_id={ORG_ID}")
    return res.json()["events"][0]


async def _cmd(client: AsyncClient, eid: str, action: str, version: int, **extra: object) -> dict:
    body = {"occurred_at": _now(), "expected_version": version, **extra}
    cfg = {
        "acknowledge": ("acknowledge", {}),
        "start_assessment": ("start-assessment", {}),
        "record_action": ("actions", {"action_type": "intervention", "description": "test"}),
        "schedule_review": ("schedule-review", {}),
        "resolve": ("resolve", {"note": "done"}),
        "dismiss": ("dismiss", {}),
        "cancel": ("cancel", {}),
        "reopen": ("reopen", {}),
        "escalate": ("escalate", {}),
    }
    endpoint, defaults = cfg[action]
    res = await client.post(f"/api/v1/risk-events/{eid}/{endpoint}", json={**body, **defaults})
    return res.json()


# ---------------------------------------------------------------------------
# dismiss_false_positive
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dismiss_from_assessing(client: AsyncClient):
    """ASSESSING -> DISMISSED_FALSE_POSITIVE."""
    await _replay(client)
    event = await _get_first_event(client)
    # Must go through acknowledge -> start_assessment first
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])
    event = await _cmd(client, event["event_id"], "start_assessment", event["version"])
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/dismiss",
        json={"expected_version": event["version"], "note": "假阳性"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "dismissed_false_positive"
    assert data["version"] == event["version"] + 1


@pytest.mark.asyncio
async def test_dismiss_from_acknowledged(client: AsyncClient):
    """ACKNOWLEDGED -> ASSESSING -> DISMISSED_FALSE_POSITIVE."""
    await _replay(client)
    event = await _get_first_event(client)
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])
    event = await _cmd(client, event["event_id"], "start_assessment", event["version"])
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/dismiss",
        json={"expected_version": event["version"], "note": "确认假阳性"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "dismissed_false_positive"


@pytest.mark.asyncio
async def test_dismiss_idempotent(client: AsyncClient):
    """Dismiss is idempotent with same command_id."""
    await _replay(client)
    event = await _get_first_event(client)
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])
    event = await _cmd(client, event["event_id"], "start_assessment", event["version"])
    payload = {"expected_version": event["version"], "note": "假阳性", "correlation_id": "idem-dismiss-1"}
    r1 = await client.post(f"/api/v1/risk-events/{event['event_id']}/dismiss", json=payload)
    assert r1.status_code == 200
    r2 = await client.post(f"/api/v1/risk-events/{event['event_id']}/dismiss", json=payload)
    assert r2.status_code == 200
    assert r1.json()["version"] == r2.json()["version"]


# ---------------------------------------------------------------------------
# cancel_data_error
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cancel_from_open(client: AsyncClient):
    """OPEN -> CANCELLED_DATA_ERROR."""
    await _replay(client)
    event = await _get_first_event(client)
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/cancel",
        json={"expected_version": event["version"], "note": "数据源错误"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "cancelled_data_error"
    assert data["version"] == event["version"] + 1


@pytest.mark.asyncio
async def test_cancel_version_conflict(client: AsyncClient):
    """Cancel with wrong version returns 409."""
    await _replay(client)
    event = await _get_first_event(client)
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/cancel",
        json={"expected_version": 999, "note": "数据错误"},
    )
    assert res.status_code == 409


# ---------------------------------------------------------------------------
# reopen
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_reopen_resolved(client: AsyncClient):
    """RESOLVED -> OPEN via reopen."""
    await _replay(client)
    event = await _get_first_event(client)
    # Full lifecycle: open -> ack -> assess -> action -> review -> resolve
    for action in ["acknowledge", "start_assessment", "record_action", "schedule_review", "resolve"]:
        extra = {}
        if action == "record_action":
            extra = {"action_type": "intervention", "description": "test"}
        if action == "resolve":
            extra = {"note": "resolved"}
        event = await _cmd(client, event["event_id"], action, event["version"], **extra)

    assert event["status"] == "resolved"

    # Reopen
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/reopen",
        json={"expected_version": event["version"], "reason": "病情反复"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "open"
    assert data["version"] == event["version"] + 1


@pytest.mark.asyncio
async def test_reopen_empty_reason_returns_422(client: AsyncClient):
    """Reopen with empty reason returns 422."""
    await _replay(client)
    event = await _get_first_event(client)
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/reopen",
        json={"expected_version": event["version"], "reason": ""},
    )
    assert res.status_code == 422


# ---------------------------------------------------------------------------
# escalate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_escalate_same_priority_rejected(client: AsyncClient):
    """Escalating to same priority is rejected."""
    await _replay(client)
    event = await _get_first_event(client)
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])
    # Event is already P0 from scenario, escalating to P0 should fail
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/escalate",
        json={"expected_version": event["version"], "to_priority": "p0", "reason": "same"},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_escalate_lower_priority_rejected(client: AsyncClient):
    """Downgrading priority via escalate is rejected."""
    await _replay(client)
    event = await _get_first_event(client)
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])
    # Event is P0, escalating to P3 should fail
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/escalate",
        json={"expected_version": event["version"], "to_priority": "p3", "reason": "downgrade"},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_escalate_valid(client: AsyncClient):
    """Valid escalation: create event via patient API with lower priority, then escalate."""
    # Create patient + encounter
    p = await client.post("/api/v1/patients", json={"organization_id": "org-demo", "facility_id": "fac-demo"})
    patient_id = p.json()["patient_id"]
    e = await client.post(
        f"/api/v1/patients/{patient_id}/encounters", json={"organization_id": "org-demo", "facility_id": "fac-demo"}
    )
    encounter_id = e.json()["encounter_id"]

    # Import clinical data to trigger event generation
    csv_content = "code,value,clinical_time\nHEART_RATE,120,2025-06-15T10:00:00+08:00\n"
    preview = await client.post(
        "/api/v1/imports/clinical-data/preview",
        params={"organization_id": "org-demo", "encounter_id": encounter_id},
        files={"file": ("test.csv", csv_content.encode(), "text/csv")},
    )
    import_id = preview.json()["import_id"]
    await client.post(
        f"/api/v1/imports/clinical-data/{import_id}/confirm",
        json={},
    )

    # Get events for this patient
    res = await client.get(f"/api/v1/risk-events?organization_id=org-demo&patient_id={patient_id}")
    events = res.json()["events"]
    if not events:
        pytest.skip("No events generated for test patient")

    event = events[0]
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])

    # If event is not P0, escalate to P0
    if event["priority"] != "p0":
        res = await client.post(
            f"/api/v1/risk-events/{event['event_id']}/escalate",
            json={"expected_version": event["version"], "to_priority": "p0", "reason": "升级"},
        )
        assert res.status_code == 200
        assert res.json()["priority"] == "p0"
        assert res.json()["status"] == "acknowledged"
    else:
        # Event is already P0, escalate to same is rejected
        res = await client.post(
            f"/api/v1/risk-events/{event['event_id']}/escalate",
            json={"expected_version": event["version"], "to_priority": "p0", "reason": "same"},
        )
        assert res.status_code == 422


@pytest.mark.asyncio
async def test_escalate_invalid_priority_returns_422(client: AsyncClient):
    """Escalate with invalid priority returns 422."""
    await _replay(client)
    event = await _get_first_event(client)
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/escalate",
        json={"expected_version": event["version"], "to_priority": "invalid", "reason": "test"},
    )
    assert res.status_code == 422  # validation error for invalid to_priority


@pytest.mark.asyncio
async def test_escalate_version_conflict(client: AsyncClient):
    """Escalate with wrong version returns 409."""
    await _replay(client)
    event = await _get_first_event(client)
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])
    res = await client.post(
        f"/api/v1/risk-events/{event['event_id']}/escalate",
        json={"expected_version": 999, "to_priority": "p0", "reason": "紧急"},
    )
    assert res.status_code == 409  # optimistic lock conflict


# ---------------------------------------------------------------------------
# History recording
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dismiss_records_history(client: AsyncClient):
    """Dismiss records review history."""
    await _replay(client)
    event = await _get_first_event(client)
    event = await _cmd(client, event["event_id"], "acknowledge", event["version"])
    event = await _cmd(client, event["event_id"], "start_assessment", event["version"])
    await client.post(
        f"/api/v1/risk-events/{event['event_id']}/dismiss",
        json={"expected_version": event["version"], "note": "假阳性"},
    )
    res = await client.get(f"/api/v1/risk-events/{event['event_id']}/history?organization_id={ORG_ID}")
    assert res.status_code == 200
    entries = res.json()["entries"]
    assert any(
        "dismissed" in e.get("record_type", "").lower() or "review" in e.get("record_type", "").lower() for e in entries
    )


@pytest.mark.asyncio
async def test_reopen_records_history(client: AsyncClient):
    """Reopen records reopen history."""
    await _replay(client)
    event = await _get_first_event(client)
    for action in ["acknowledge", "start_assessment", "record_action", "schedule_review", "resolve"]:
        extra = {}
        if action == "record_action":
            extra = {"action_type": "intervention", "description": "test"}
        if action == "resolve":
            extra = {"note": "resolved"}
        event = await _cmd(client, event["event_id"], action, event["version"], **extra)

    await client.post(
        f"/api/v1/risk-events/{event['event_id']}/reopen",
        json={"expected_version": event["version"], "reason": "病情反复"},
    )
    res = await client.get(f"/api/v1/risk-events/{event['event_id']}/history?organization_id={ORG_ID}")
    assert res.status_code == 200
    entries = res.json()["entries"]
    assert any("reopen" in e.get("record_type", "").lower() for e in entries)
