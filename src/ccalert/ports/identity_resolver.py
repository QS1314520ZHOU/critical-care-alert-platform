"""身份解析协议。"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, field_validator


class IdentityType:
    """身份类型常量。"""

    PATIENT = "patient"  # 人的长期身份
    ENCOUNTER = "encounter"  # 一次就诊
    ADMISSION = "admission"  # 一次住院
    ICU_STAY = "icu_stay"  # 一次 ICU 入住
    LOCATION_STAY = "location_stay"  # 一次科室停留
    BED_STAY = "bed_stay"  # 一次床位停留
    DEVICE_BINDING = "device_binding"  # 一次设备绑定


class ResolvedIdentity(BaseModel):
    """解析后的标准身份。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    patient_id: str
    encounter_id: str = ""
    organization_id: str
    facility_id: str
    resolution_rule: str  # 使用的映射规则标识
    confidence: str = "high"  # high, medium, low

    @field_validator("patient_id", "organization_id", "facility_id", "resolution_rule")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


@runtime_checkable
class IdentityResolver(Protocol):
    """身份解析器。

    输入来源标识及其类型，输出标准 Patient/Encounter 标识。
    无法确定时必须抛出 IdentityResolutionError，严禁静默猜测。
    """

    async def resolve(
        self,
        organization_id: str,
        source_identity: str,
        identity_type: str,
        *,
        facility_id: str = "",
    ) -> ResolvedIdentity:
        """解析来源标识为标准身份。

        Args:
            organization_id: 组织标识（必须）
            source_identity: 来源标识值
            identity_type: 标识类型（IdentityType 常量）
            facility_id: 院区标识（可选）

        Raises:
            IdentityResolutionError: 无法解析
        """
        ...
