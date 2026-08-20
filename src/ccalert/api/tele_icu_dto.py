"""Tele-ICU 远程协同 API DTO。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

# ------------------------------------------------------------------
# Request DTOs
# ------------------------------------------------------------------


class ISBARRequest(BaseModel):
    """ISBAR 结构化记录请求。"""

    model_config = ConfigDict(extra="forbid")

    identification: str = ""
    situation: str = ""
    assessment: str = ""
    recommendation: str = ""


class RequestConsultRequest(BaseModel):
    """申请远程会诊请求。"""

    model_config = ConfigDict(extra="forbid")

    requesting_facility_id: str
    requesting_facility_name: str = ""
    requesting_doctor_id: str = ""
    requesting_doctor_name: str = ""
    requesting_dept: str = ""
    receiving_facility_id: str
    receiving_facility_name: str = ""
    patient_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    bed_code: str = ""
    primary_diagnosis: str = ""
    isbar: ISBARRequest = ISBARRequest()
    clinical_summary: str = ""
    vital_signs: dict[str, object] = {}

    @field_validator("requesting_facility_id", "receiving_facility_id", "patient_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class RequestTransferRequest(BaseModel):
    """申请跨院转诊请求。"""

    model_config = ConfigDict(extra="forbid")

    patient_id: str
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    from_facility_id: str
    from_facility_name: str = ""
    to_facility_id: str
    to_facility_name: str = ""
    risk_level: str = "medium"
    diagnosis: str = ""
    transfer_reason: str = ""
    eta_minutes: int = 0

    @field_validator("patient_id", "from_facility_id", "to_facility_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class UpdateFacilityStatusRequest(BaseModel):
    """更新院区状态请求。"""

    model_config = ConfigDict(extra="forbid")

    facility_id: str
    facility_name: str = ""
    icu_total_beds: int
    icu_occupied_beds: int
    critical_patients: int = 0
    experts_on_duty: int = 0

    @field_validator("facility_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class AcceptConsultRequest(BaseModel):
    """接受会诊请求。"""

    model_config = ConfigDict(extra="forbid")

    receiving_doctor_id: str
    receiving_doctor_name: str = ""

    @field_validator("receiving_doctor_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


class TransitionTransferRequest(BaseModel):
    """转诊状态转换请求。"""

    model_config = ConfigDict(extra="forbid")

    target_status: str

    @field_validator("target_status")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v


# ------------------------------------------------------------------
# Response DTOs
# ------------------------------------------------------------------


class ISBARDTO(BaseModel):
    """ISBAR 响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    identification: str
    situation: str
    assessment: str
    recommendation: str


class TeleIcuConsultDTO(BaseModel):
    """远程会诊响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    consult_id: str
    organization_id: str
    requesting_facility_id: str
    requesting_facility_name: str
    requesting_doctor_id: str
    requesting_doctor_name: str
    requesting_dept: str
    receiving_facility_id: str
    receiving_facility_name: str
    receiving_doctor_id: str
    receiving_doctor_name: str
    patient_id: str
    patient_name: str
    patient_age: int
    patient_gender: str
    bed_code: str
    primary_diagnosis: str
    isbar: ISBARDTO
    clinical_summary: str
    vital_signs: dict[str, object]
    status: str
    version: int


class TransferDTO(BaseModel):
    """跨院转诊响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    transfer_id: str
    organization_id: str
    patient_id: str
    patient_name: str
    patient_age: int
    patient_gender: str
    from_facility_id: str
    from_facility_name: str
    to_facility_id: str
    to_facility_name: str
    risk_level: str
    diagnosis: str
    transfer_reason: str
    status: str
    version: int
    eta_minutes: int


class FacilityStatusDTO(BaseModel):
    """院区状态响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)

    facility_id: str
    facility_name: str
    icu_total_beds: int
    icu_occupied_beds: int
    icu_occupancy_rate: float
    critical_patients: int
    experts_on_duty: int


class ConsultListResponse(BaseModel):
    """会诊列表响应。"""

    items: list[TeleIcuConsultDTO]


class TransferListResponse(BaseModel):
    """转诊列表响应。"""

    items: list[TransferDTO]


class FacilityListResponse(BaseModel):
    """院区列表响应。"""

    items: list[FacilityStatusDTO]
