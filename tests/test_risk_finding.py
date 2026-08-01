"""RiskFinding 测试。"""

from datetime import datetime

import pytest
from pydantic import ValidationError

from ccalert.domain.enums import AlertDomain, AlertSeverity, Priority
from ccalert.domain.risk_finding import RiskFinding
from tests.conftest import utc_now


class TestRiskFindingConstruction:
    def test_minimal(self):
        f = RiskFinding(
            finding_id="f-001",
            rule_id="R-001",
            rule_version="1.0",
            scanner_name="vital_signs",
            event_type="vital_sign_high",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            risk_window_hours=4.0,
            generated_at=utc_now(),
        )
        assert f.finding_id == "f-001"
        assert f.probability is None
        assert f.confidence is None
        assert f.evidence == []

    def test_with_probability_and_confidence(self):
        f = RiskFinding(
            finding_id="f-001",
            rule_id="R-001",
            rule_version="1.0",
            scanner_name="sepsis",
            event_type="sepsis_risk",
            event_domain=AlertDomain.CLINICAL_RISK,
            severity=AlertSeverity.CRITICAL,
            priority=Priority.P0,
            risk_window_hours=2.0,
            probability=0.85,
            confidence=0.9,
            generated_at=utc_now(),
        )
        assert f.probability == 0.85
        assert f.confidence == 0.9


class TestRiskFindingValidation:
    def test_empty_finding_id_rejected(self):
        with pytest.raises(ValidationError, match="不能为空"):
            RiskFinding(
                finding_id="",
                rule_id="R-001",
                rule_version="1.0",
                scanner_name="vs",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.INFO,
                priority=Priority.P3,
                risk_window_hours=1.0,
                generated_at=utc_now(),
            )

    def test_probability_out_of_range_rejected(self):
        with pytest.raises(ValidationError, match="0~1"):
            RiskFinding(
                finding_id="f-001",
                rule_id="R-001",
                rule_version="1.0",
                scanner_name="vs",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.INFO,
                priority=Priority.P3,
                risk_window_hours=1.0,
                probability=1.5,
                generated_at=utc_now(),
            )

    def test_confidence_negative_rejected(self):
        with pytest.raises(ValidationError, match="0~1"):
            RiskFinding(
                finding_id="f-001",
                rule_id="R-001",
                rule_version="1.0",
                scanner_name="vs",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.INFO,
                priority=Priority.P3,
                risk_window_hours=1.0,
                confidence=-0.1,
                generated_at=utc_now(),
            )

    def test_naive_datetime_rejected(self):
        with pytest.raises(ValidationError, match="timezone-aware"):
            RiskFinding(
                finding_id="f-001",
                rule_id="R-001",
                rule_version="1.0",
                scanner_name="vs",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.INFO,
                priority=Priority.P3,
                risk_window_hours=1.0,
                generated_at=datetime(2025, 1, 1),
            )

    def test_extra_field_rejected(self):
        with pytest.raises(ValidationError):
            RiskFinding(
                finding_id="f-001",
                rule_id="R-001",
                rule_version="1.0",
                scanner_name="vs",
                event_type="t",
                event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
                severity=AlertSeverity.INFO,
                priority=Priority.P3,
                risk_window_hours=1.0,
                generated_at=utc_now(),
                garbage="bad",  # type: ignore[arg-type]
            )

    def test_deterministic_rule_no_probability(self):
        """确定性阈值规则可以不设置 probability 和 confidence。"""
        f = RiskFinding(
            finding_id="f-001",
            rule_id="R-001",
            rule_version="1.0",
            scanner_name="vs",
            event_type="vital_sign_high",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            risk_window_hours=4.0,
            generated_at=utc_now(),
        )
        assert f.probability is None
        assert f.confidence is None


class TestRiskFindingJsonRoundTrip:
    def test_roundtrip(self):
        f = RiskFinding(
            finding_id="f-001",
            rule_id="R-001",
            rule_version="1.0",
            scanner_name="vs",
            event_type="vital_sign_high",
            event_domain=AlertDomain.PHYSIOLOGIC_ALARM,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            risk_window_hours=4.0,
            probability=0.75,
            generated_at=utc_now(),
        )
        data = f.model_dump_json()
        restored = RiskFinding.model_validate_json(data)
        assert restored.finding_id == f.finding_id
        assert restored.probability == f.probability
        assert restored.generated_at == f.generated_at
