"""AI 决策支持 Repository 协议。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from .ai_decision import (
    AiDegradationRecord,
    AiHumanConfirmation,
    AiInferenceRequest,
    AiInferenceResult,
    AiInferenceStatus,
    AiModelStatus,
    AiModelVersion,
)


class AiModelVersionRepository(Protocol):
    """AI 模型版本 Repository 接口。"""

    async def save(self, model: AiModelVersion) -> None:
        """保存模型版本。"""
        ...

    async def find_by_id(self, organization_id: str, model_id: str) -> AiModelVersion | None:
        """按 ID 查找模型。"""
        ...

    async def list_by_organization(
        self,
        organization_id: str,
        status: AiModelStatus | None = None,
        model_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AiModelVersion], int]:
        """列出组织下的模型版本。"""
        ...

    async def delete(self, organization_id: str, model_id: str) -> bool:
        """删除模型版本。"""
        ...


class AiInferenceRepository(Protocol):
    """AI 推理记录 Repository 接口。"""

    async def save_request(self, request: AiInferenceRequest) -> None:
        """保存推理请求。"""
        ...

    async def save_result(self, result: AiInferenceResult) -> None:
        """保存推理结果。"""
        ...

    async def find_request_by_id(self, organization_id: str, request_id: str) -> AiInferenceRequest | None:
        """按 ID 查找请求。"""
        ...

    async def find_result_by_id(self, organization_id: str, result_id: str) -> AiInferenceResult | None:
        """按 ID 查找结果。"""
        ...

    async def find_result_by_request(self, organization_id: str, request_id: str) -> AiInferenceResult | None:
        """按请求 ID 查找结果。"""
        ...

    async def list_results(
        self,
        organization_id: str,
        model_id: str | None = None,
        status: AiInferenceStatus | None = None,
        patient_id: str | None = None,
        risk_event_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AiInferenceResult], int]:
        """列出推理结果。"""
        ...


class AiConfirmationRepository(Protocol):
    """AI 人工确认 Repository 接口。"""

    async def save(self, confirmation: AiHumanConfirmation) -> None:
        """保存确认记录。"""
        ...

    async def find_by_result(self, organization_id: str, result_id: str) -> AiHumanConfirmation | None:
        """按结果 ID 查找确认。"""
        ...

    async def list_pending(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AiHumanConfirmation], int]:
        """列出待确认记录。"""
        ...


class AiDegradationRepository(Protocol):
    """AI 降级记录 Repository 接口。"""

    async def save(self, record: AiDegradationRecord) -> None:
        """保存降级记录。"""
        ...

    async def list_by_model(
        self,
        organization_id: str,
        model_id: str,
        limit: int = 20,
    ) -> Sequence[AiDegradationRecord]:
        """列出模型降级历史。"""
        ...
