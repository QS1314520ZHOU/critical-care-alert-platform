"""验证 model_dump+model_validate 不绕过 Pydantic 验证。"""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from ccalert.application.lifecycle_service import FixedClock, RiskEventLifecycleService
from ccalert.domain.enums import RiskEventStatus
from tests.conftest import make_event, utc_now


class TestAdvanceValidation:
    """测试 _advance 使用 model_dump+model_validate。"""

    def test_valid_advance(self):
        """正常更新通过验证。"""

        from ccalert.application.lifecycle_service import FixedClock, RiskEventLifecycleService
        from ccalert.infra.memory_repository import (
            MemoryRiskEventRepository,
        )

        MemoryRiskEventRepository()
        e = make_event()

        # 直接测试 _advance（通过 LifecycleService 内部方法）
        svc = RiskEventLifecycleService(lambda: None, clock=FixedClock(utc_now()))
        new_e = svc._advance(e, status=RiskEventStatus.ACKNOWLEDGED)
        assert new_e.status == RiskEventStatus.ACKNOWLEDGED
        assert new_e.version == 2

    def test_advance_rejects_invalid_status(self):
        """非法 status 在 _advance 时被拒绝。"""
        svc = RiskEventLifecycleService(lambda: None, clock=FixedClock(utc_now()))
        e = make_event()
        with pytest.raises(ValidationError):
            svc._advance(e, status="invalid_status")  # type: ignore[arg-type]

    def test_advance_rejects_invalid_version(self):
        """非法 version 在 _advance 时被拒绝。"""
        svc = RiskEventLifecycleService(lambda: None, clock=FixedClock(utc_now()))
        e = make_event()
        with pytest.raises(ValidationError):
            svc._advance(e, version=0)

    def test_advance_rejects_naive_datetime(self):
        """naive datetime 在 _advance 时被拒绝。"""
        svc = RiskEventLifecycleService(lambda: None, clock=FixedClock(utc_now()))
        e = make_event()
        with pytest.raises(ValidationError):
            svc._advance(e, updated_at=datetime(2025, 1, 1))

    def test_advance_rejects_extra_field(self):
        """extra 字段在 _advance 时被拒绝。"""
        svc = RiskEventLifecycleService(lambda: None, clock=FixedClock(utc_now()))
        e = make_event()
        with pytest.raises(ValidationError):
            svc._advance(e, garbage="bad")  # type: ignore[arg-type]

    def test_advance_rejects_invalid_priority(self):
        """非法 priority 在 _advance 时被拒绝。"""
        svc = RiskEventLifecycleService(lambda: None, clock=FixedClock(utc_now()))
        e = make_event()
        with pytest.raises(ValidationError):
            svc._advance(e, priority="P99")  # type: ignore[arg-type]
