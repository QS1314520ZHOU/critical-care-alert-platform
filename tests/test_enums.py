"""枚举测试。"""

from ccalert.domain.enums import (
    AlertDomain,
    AlertSeverity,
    DataQuality,
    DeliveryStatus,
    ObservationCategory,
    OwnerRole,
    Priority,
    RiskEventStatus,
)


class TestEnumValues:
    def test_alert_severity_values(self):
        assert set(AlertSeverity) == {
            AlertSeverity.UNGRADED,
            AlertSeverity.INFO,
            AlertSeverity.WARNING,
            AlertSeverity.HIGH,
            AlertSeverity.CRITICAL,
        }

    def test_priority_values(self):
        assert set(Priority) == {Priority.P0, Priority.P1, Priority.P2, Priority.P3}

    def test_risk_event_status_values(self):
        expected = {
            "open",
            "acknowledged",
            "assessing",
            "action_in_progress",
            "pending_review",
            "resolved",
            "dismissed_false_positive",
            "cancelled_data_error",
        }
        assert {s.value for s in RiskEventStatus} == expected

    def test_delivery_status_values(self):
        expected = {"pending", "sent", "delivered", "read", "failed", "cancelled"}
        assert {s.value for s in DeliveryStatus} == expected

    def test_alert_domain_values(self):
        assert len(AlertDomain) == 6

    def test_observation_category_values(self):
        assert len(ObservationCategory) == 5

    def test_data_quality_values(self):
        assert len(DataQuality) == 8

    def test_owner_role_values(self):
        assert OwnerRole.CHARGE_NURSE.value == "charge_nurse"
        assert OwnerRole.DIRECTOR.value == "director"
        assert OwnerRole.RRT.value == "rrt"
        assert OwnerRole.RESPIRATORY_THERAPIST.value == "respiratory_therapist"
