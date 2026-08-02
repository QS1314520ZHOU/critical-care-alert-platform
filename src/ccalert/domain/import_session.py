"""导入会话领域模型。"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ImportStatus(StrEnum):
    """导入状态。"""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    EXPIRED = "expired"
    FAILED = "failed"


class ImportRowStatus(StrEnum):
    """导入行状态。"""

    VALID = "valid"
    INVALID = "invalid"
    DUPLICATE = "duplicate"


class ImportSession(BaseModel):
    """导入会话。"""

    model_config = ConfigDict(frozen=True)

    import_id: str
    organization_id: str
    facility_id: str
    encounter_id: str
    actor_id: str
    status: ImportStatus = ImportStatus.PENDING
    source_format: str  # "csv" or "json"
    total_count: int = 0
    valid_count: int = 0
    invalid_count: int = 0
    duplicate_count: int = 0
    content_hash: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    expires_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    confirmed_at: datetime | None = None
    version: int = 1


class ImportRow(BaseModel):
    """导入行。"""

    model_config = ConfigDict(frozen=True)

    row_id: str
    import_id: str
    row_number: int
    status: ImportRowStatus = ImportRowStatus.VALID
    normalized_data: dict[str, Any] = Field(default_factory=dict)
    error_message: str = ""
