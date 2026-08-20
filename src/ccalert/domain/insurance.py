"""医保与费用领域模型。

覆盖：
- InsuranceClaim: 医保结算记录
- CostAnalysis: 费用分析
- InsuranceMapping: 医保编码映射
- ClaimStatus / CostCategory: 状态枚举
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ClaimStatus(StrEnum):
    """结算状态。"""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    PROCESSING = "processing"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPEALED = "appealed"
    PAID = "paid"
    CANCELLED = "cancelled"


class CostCategory(StrEnum):
    """费用类别。"""

    DIAGNOSIS = "diagnosis"
    TREATMENT = "treatment"
    MEDICATION = "medication"
    EXAMINATION = "examination"
    LABORATORY = "laboratory"
    NURSING = "nursing"
    MATERIAL = "material"
    OTHER = "other"


class ClaimItem(BaseModel):
    """结算项目。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str
    name: str
    category: CostCategory
    unit_price: float = 0.0
    quantity: int = 1
    total_price: float = 0.0
    insurance_covered: bool = True
    notes: str = ""


class InsuranceClaim(BaseModel):
    """医保结算记录聚合根。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str
    organization_id: str
    patient_id: str
    encounter_id: str
    insurance_code: str
    insurance_name: str = ""
    claim_amount: float = 0.0
    approved_amount: float = 0.0
    status: ClaimStatus = ClaimStatus.DRAFT
    items: tuple[ClaimItem, ...] = ()
    submitted_at: datetime | None = None
    processed_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("organization_id", "patient_id", "encounter_id", "insurance_code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("字段不能为空")
        return v

    @field_validator("created_at", "updated_at")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("datetime 必须为 timezone-aware")
        return v

    def submit(self) -> InsuranceClaim:
        """提交结算。"""
        if self.status != ClaimStatus.DRAFT:
            raise ValueError(f"当前状态 {self.status} 不允许提交")
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": ClaimStatus.SUBMITTED,
                "submitted_at": now,
                "updated_at": now,
                "version": self.version + 1,
            }
        )

    def start_processing(self) -> InsuranceClaim:
        """开始处理。"""
        if self.status != ClaimStatus.SUBMITTED:
            raise ValueError(f"当前状态 {self.status} 不允许开始处理")
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": ClaimStatus.PROCESSING,
                "updated_at": now,
                "version": self.version + 1,
            }
        )

    def approve(self, approved_amount: float) -> InsuranceClaim:
        """审批通过。"""
        if self.status != ClaimStatus.PROCESSING:
            raise ValueError(f"当前状态 {self.status} 不允许审批")
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": ClaimStatus.APPROVED,
                "approved_amount": approved_amount,
                "processed_at": now,
                "updated_at": now,
                "version": self.version + 1,
            }
        )

    def reject(self) -> InsuranceClaim:
        """拒绝结算。"""
        if self.status != ClaimStatus.PROCESSING:
            raise ValueError(f"当前状态 {self.status} 不允许拒绝")
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": ClaimStatus.REJECTED,
                "processed_at": now,
                "updated_at": now,
                "version": self.version + 1,
            }
        )

    def pay(self) -> InsuranceClaim:
        """标记已支付。"""
        if self.status != ClaimStatus.APPROVED:
            raise ValueError(f"当前状态 {self.status} 不允许支付")
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": ClaimStatus.PAID,
                "updated_at": now,
                "version": self.version + 1,
            }
        )

    def cancel(self) -> InsuranceClaim:
        """取消结算。"""
        if self.status in (ClaimStatus.PAID,):
            raise ValueError(f"当前状态 {self.status} 不允许取消")
        now = datetime.now(UTC)
        return self.model_copy(
            update={
                "status": ClaimStatus.CANCELLED,
                "updated_at": now,
                "version": self.version + 1,
            }
        )


class DailyCost(BaseModel):
    """每日费用。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    date: str
    amount: float = 0.0
    category_breakdown: dict[str, float] = Field(default_factory=dict)


class CostAnalysis(BaseModel):
    """费用分析。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    analysis_id: str
    organization_id: str
    encounter_id: str
    patient_id: str
    total_cost: float = 0.0
    insurance_covered: float = 0.0
    self_pay: float = 0.0
    cost_by_category: dict[str, float] = Field(default_factory=dict)
    daily_costs: tuple[DailyCost, ...] = ()
    comparison_with_average: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class InsuranceMapping(BaseModel):
    """医保编码映射。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mapping_id: str
    organization_id: str
    internal_code: str
    insurance_code: str
    insurance_name: str = ""
    category: CostCategory = CostCategory.OTHER
    coverage_rate: float = 1.0
    effective_from: datetime = Field(default_factory=lambda: datetime.now(UTC))
    effective_to: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("internal_code", "insurance_code")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("编码不能为空")
        return v
