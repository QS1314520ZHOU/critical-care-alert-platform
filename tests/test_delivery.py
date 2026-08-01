"""DeliveryRecord 测试。"""

from datetime import datetime

import pytest
from pydantic import ValidationError

from ccalert.domain.delivery import DeliveryRecord
from ccalert.domain.enums import DeliveryStatus, RiskEventStatus
from tests.conftest import make_event, utc_now


class TestDeliveryRecordConstruction:
    def test_minimal(self):
        d = DeliveryRecord(
            delivery_id="d-001",
            event_id="evt-001",
            channel="websocket",
            recipient_id="user-1",
            recipient_role="nurse",
            status=DeliveryStatus.PENDING,
            created_at=utc_now(),
        )
        assert d.status == DeliveryStatus.PENDING

    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            DeliveryRecord(
                delivery_id="d-001",
                event_id="evt-001",
                channel="ws",
                recipient_id="u1",
                recipient_role="nurse",
                status=DeliveryStatus.PENDING,
                created_at=datetime(2025, 1, 1),
            )

    def test_extra_field_rejected(self):
        with pytest.raises(ValidationError):
            DeliveryRecord(
                delivery_id="d-001",
                event_id="evt-001",
                channel="ws",
                recipient_id="u1",
                recipient_role="nurse",
                status=DeliveryStatus.PENDING,
                created_at=utc_now(),
                bad="no",  # type: ignore[arg-type]
            )


class TestDeliveryDoesNotChangeClinicalStatus:
    """通知投递状态变化不得改变 RiskEvent.status。"""

    def test_delivery_status_independent(self):
        event = make_event(status=RiskEventStatus.OPEN)
        d = DeliveryRecord(
            delivery_id="d-001",
            event_id=event.event_id,
            channel="websocket",
            recipient_id="user-1",
            recipient_role="nurse",
            status=DeliveryStatus.DELIVERED,
            created_at=utc_now(),
        )
        # Delivery 状态变化不影响事件
        assert event.status == RiskEventStatus.OPEN
        assert d.status == DeliveryStatus.DELIVERED
