"""EventEscalation 测试。"""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from ccalert.domain.enums import Priority, RiskEventStatus
from ccalert.domain.event_history import EventEscalation, EventReopened
from tests.conftest import make_event, utc_now


class TestEventEscalation:
    def test_construction(self):
        e = EventEscalation(
            escalation_id="esc-001",
            event_id="evt-001",
            previous_priority=Priority.P2,
            new_priority=Priority.P1,
            reason="病情恶化",
            escalated_by="doctor-1",
            triggered_at=utc_now(),
        )
        assert e.new_priority == Priority.P1

    def test_escalation_does_not_change_status(self):
        event = make_event(status=RiskEventStatus.ACKNOWLEDGED)
        EventEscalation(
            escalation_id="esc-001",
            event_id=event.event_id,
            previous_priority=Priority.P2,
            new_priority=Priority.P0,
            reason="危急",
            escalated_by="doctor-1",
            triggered_at=utc_now(),
        )
        assert event.status == RiskEventStatus.ACKNOWLEDGED

    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            EventEscalation(
                escalation_id="esc-001",
                event_id="evt-001",
                previous_priority=Priority.P2,
                new_priority=Priority.P1,
                reason="r",
                escalated_by="a",
                triggered_at=datetime(2025, 1, 1),
            )

    def test_extra_field_rejected(self):
        with pytest.raises(ValidationError):
            EventEscalation(
                escalation_id="esc-001",
                event_id="evt-001",
                previous_priority=Priority.P2,
                new_priority=Priority.P1,
                reason="r",
                escalated_by="a",
                triggered_at=utc_now(),
                bad="no",  # type: ignore[arg-type]
            )

    def test_json_roundtrip(self):
        e = EventEscalation(
            escalation_id="esc-001",
            event_id="evt-001",
            previous_priority=Priority.P2,
            new_priority=Priority.P0,
            escalation_level=1,
            reason="恶化",
            escalated_by="doctor-1",
            triggered_at=utc_now(),
            policy_id="pol-001",
            target_roles=["doctor"],
        )
        data = e.model_dump_json()
        restored = EventEscalation.model_validate_json(data)
        assert restored.escalation_id == e.escalation_id
        assert restored.escalation_level == 1
        assert restored.policy_id == "pol-001"


class TestEventReopened:
    def test_construction(self):
        r = EventReopened(
            reopen_id="ro-001",
            event_id="evt-001",
            reason="新发现",
            reopened_by="doctor-1",
            reopened_at=utc_now(),
            from_status=RiskEventStatus.RESOLVED,
        )
        assert r.from_status == RiskEventStatus.RESOLVED

    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            EventReopened(
                reopen_id="ro-001",
                event_id="evt-001",
                reason="r",
                reopened_by="a",
                reopened_at=datetime(2025, 1, 1),
                from_status=RiskEventStatus.RESOLVED,
            )
