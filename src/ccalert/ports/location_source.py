"""位置时间线只读端口协议。"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict


class LocationStay(BaseModel):
    """位置停留记录。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    stay_id: str
    organization_id: str
    facility_id: str
    encounter_id: str
    location_id: str = ""
    location_type: str = ""  # ward, icu, ed, or, pacu
    dept_code: str = ""
    ward_code: str = ""
    room_code: str = ""
    bed_code: str = ""
    start_at: datetime | None = None
    end_at: datetime | None = None
    source_system: str = ""
    source_record_id: str = ""
    data_completeness: str = "partial"  # complete, partial, current_only


class LocationTimeline(BaseModel):
    """位置时间线。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str
    stays: list[LocationStay]
    data_completeness: str = "partial"
    missing_sources: list[str] = []


@runtime_checkable
class LocationSource(Protocol):
    """位置时间线只读源。"""

    async def get_location_timeline(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
    ) -> LocationTimeline:
        """获取患者在一次就诊中的位置时间线。

        当前实现可能只能返回当前位置（data_completeness="current_only"）。
        不得因数据不足而删除此接口。
        """
        ...
