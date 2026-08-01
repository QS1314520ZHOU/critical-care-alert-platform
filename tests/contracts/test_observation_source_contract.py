"""ObservationSource 端口契约测试。

使用合成数据的假实现通过全部契约测试。
未来真实 Adapter 必须通过同一套测试。
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from ccalert.domain.enums import ObservationCategory
from ccalert.domain.observation import Observation
from tests.fixtures.synthetic.patient_data import BASE_TIME


class FakeObservationSource:
    """假实现，用于契约测试。"""

    def __init__(self, observations: list[Observation]) -> None:
        self._obs = observations

    async def get_observations(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        *,
        category: ObservationCategory | None = None,
        codes: list[str] | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 500,
    ) -> list[Observation]:
        results = []
        for obs in self._obs:
            if category and obs.category != category:
                continue
            if codes and obs.code not in codes:
                continue
            if since and obs.observed_at <= since:
                continue
            if until and obs.observed_at > until:
                continue
            results.append(obs)
            if len(results) >= limit:
                break
        return results

    async def get_latest_observation(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        *,
        code: str,
    ) -> Observation | None:
        matches = [o for o in self._obs if o.code == code]
        if not matches:
            return None
        return max(matches, key=lambda o: o.observed_at)


# 合成数据
_obs_data = [
    Observation(
        category=ObservationCategory.VITAL_SIGN,
        code="param_HR",
        display_name="心率",
        value_number=82.0,
        unit="bpm",
        observed_at=BASE_TIME - timedelta(hours=2),
        source_system="smartcare",
    ),
    Observation(
        category=ObservationCategory.VITAL_SIGN,
        code="param_HR",
        display_name="心率",
        value_number=85.0,
        unit="bpm",
        observed_at=BASE_TIME - timedelta(hours=1),
        source_system="smartcare",
    ),
    Observation(
        category=ObservationCategory.LABORATORY,
        code="CREA",
        display_name="肌酐",
        value_number=88.0,
        unit="μmol/L",
        observed_at=BASE_TIME - timedelta(hours=6),
        source_system="datacenter",
    ),
]


class TestObservationSourceContract:
    """契约测试：ObservationSource 协议。"""

    @pytest.fixture
    def source(self) -> FakeObservationSource:
        return FakeObservationSource(_obs_data)

    @pytest.mark.asyncio
    async def test_get_observations_returns_list(self, source: FakeObservationSource):
        result = await source.get_observations("org-1", "fac-1", "pat-1")
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_filter_by_category(self, source: FakeObservationSource):
        result = await source.get_observations(
            "org-1",
            "fac-1",
            "pat-1",
            category=ObservationCategory.VITAL_SIGN,
        )
        assert all(o.category == ObservationCategory.VITAL_SIGN for o in result)

    @pytest.mark.asyncio
    async def test_filter_by_codes(self, source: FakeObservationSource):
        result = await source.get_observations(
            "org-1",
            "fac-1",
            "pat-1",
            codes=["param_HR"],
        )
        assert all(o.code == "param_HR" for o in result)

    @pytest.mark.asyncio
    async def test_time_window_left_open_right_closed(self, source: FakeObservationSource):
        """时间窗语义：左开右闭 (since, until]。"""
        result = await source.get_observations(
            "org-1",
            "fac-1",
            "pat-1",
            since=BASE_TIME - timedelta(hours=3),
            until=BASE_TIME - timedelta(hours=1, minutes=30),
        )
        # 应该包含 observed_at = BASE_TIME - 2h 的记录
        # 不包含 observed_at = BASE_TIME - 1h 的记录（超过 until）
        assert len(result) >= 1
        for obs in result:
            assert obs.observed_at > BASE_TIME - timedelta(hours=3)
            assert obs.observed_at <= BASE_TIME - timedelta(hours=1, minutes=30)

    @pytest.mark.asyncio
    async def test_limit_respected(self, source: FakeObservationSource):
        result = await source.get_observations("org-1", "fac-1", "pat-1", limit=1)
        assert len(result) <= 1

    @pytest.mark.asyncio
    async def test_get_latest_observation(self, source: FakeObservationSource):
        result = await source.get_latest_observation(
            "org-1",
            "fac-1",
            "pat-1",
            code="param_HR",
        )
        assert result is not None
        assert result.value_number == 85.0  # 最新的

    @pytest.mark.asyncio
    async def test_get_latest_not_found(self, source: FakeObservationSource):
        result = await source.get_latest_observation(
            "org-1",
            "fac-1",
            "pat-1",
            code="NONEXISTENT",
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_observations_are_frozen(self, source: FakeObservationSource):
        result = await source.get_observations("org-1", "fac-1", "pat-1")
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            result[0].value_number = 999  # type: ignore[misc]

    @pytest.mark.asyncio
    async def test_observations_have_tz_aware_time(self, source: FakeObservationSource):
        result = await source.get_observations("org-1", "fac-1", "pat-1")
        for obs in result:
            assert obs.observed_at.tzinfo is not None
