"""Memory AI Decision Repository 实现。"""

from __future__ import annotations

from collections.abc import Sequence

from ..domain.ai_decision import (
    AiConfirmationStatus,
    AiDegradationRecord,
    AiHumanConfirmation,
    AiInferenceRequest,
    AiInferenceResult,
    AiInferenceStatus,
    AiModelStatus,
    AiModelVersion,
)


class MemoryAiModelVersionRepository:
    """内存 AI 模型版本 Repository。"""

    def __init__(self) -> None:
        self._models: dict[str, AiModelVersion] = {}  # key: f"{org}:{model_id}"

    async def save(self, model: AiModelVersion) -> None:
        key = f"{model.organization_id}:{model.model_id}"
        self._models[key] = model

    async def find_by_id(self, organization_id: str, model_id: str) -> AiModelVersion | None:
        return self._models.get(f"{organization_id}:{model_id}")

    async def list_by_organization(
        self,
        organization_id: str,
        status: AiModelStatus | None = None,
        model_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AiModelVersion], int]:
        items = [
            m
            for m in self._models.values()
            if m.organization_id == organization_id
            and (status is None or m.status == status)
            and (model_type is None or m.model_type == model_type)
        ]
        items.sort(key=lambda m: m.created_at, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

    async def delete(self, organization_id: str, model_id: str) -> bool:
        key = f"{organization_id}:{model_id}"
        if key in self._models:
            del self._models[key]
            return True
        return False


class MemoryAiInferenceRepository:
    """内存 AI 推理 Repository。"""

    def __init__(self) -> None:
        self._requests: dict[str, AiInferenceRequest] = {}  # key: f"{org}:{request_id}"
        self._results: dict[str, AiInferenceResult] = {}  # key: f"{org}:{result_id}"

    async def save_request(self, request: AiInferenceRequest) -> None:
        key = f"{request.organization_id}:{request.request_id}"
        self._requests[key] = request

    async def save_result(self, result: AiInferenceResult) -> None:
        key = f"{result.organization_id}:{result.result_id}"
        self._results[key] = result

    async def find_request_by_id(self, organization_id: str, request_id: str) -> AiInferenceRequest | None:
        return self._requests.get(f"{organization_id}:{request_id}")

    async def find_result_by_id(self, organization_id: str, result_id: str) -> AiInferenceResult | None:
        return self._results.get(f"{organization_id}:{result_id}")

    async def find_result_by_request(self, organization_id: str, request_id: str) -> AiInferenceResult | None:
        for result in self._results.values():
            if result.organization_id == organization_id and result.request_id == request_id:
                return result
        return None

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
        items = [
            r
            for r in self._results.values()
            if r.organization_id == organization_id
            and (model_id is None or r.model_id == model_id)
            and (status is None or r.status == status)
            and (patient_id is None or r.patient_id == patient_id)
            and (risk_event_id is None or r.risk_event_id == risk_event_id)
        ]
        items.sort(key=lambda r: r.result_id, reverse=True)
        total = len(items)
        return items[offset : offset + limit], total


class MemoryAiConfirmationRepository:
    """内存 AI 确认 Repository。"""

    def __init__(self) -> None:
        self._confirmations: dict[str, AiHumanConfirmation] = {}  # key: f"{org}:{confirmation_id}"

    async def save(self, confirmation: AiHumanConfirmation) -> None:
        key = f"{confirmation.organization_id}:{confirmation.confirmation_id}"
        self._confirmations[key] = confirmation

    async def find_by_result(self, organization_id: str, result_id: str) -> AiHumanConfirmation | None:
        for c in self._confirmations.values():
            if c.organization_id == organization_id and c.result_id == result_id:
                return c
        return None

    async def list_pending(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AiHumanConfirmation], int]:
        items = [
            c
            for c in self._confirmations.values()
            if c.organization_id == organization_id and c.status == AiConfirmationStatus.PENDING
        ]
        items.sort(key=lambda c: c.created_at)
        total = len(items)
        return items[offset : offset + limit], total


class MemoryAiDegradationRepository:
    """内存 AI 降级记录 Repository。"""

    def __init__(self) -> None:
        self._records: list[AiDegradationRecord] = []

    async def save(self, record: AiDegradationRecord) -> None:
        self._records.append(record)

    async def list_by_model(
        self,
        organization_id: str,
        model_id: str,
        limit: int = 20,
    ) -> Sequence[AiDegradationRecord]:
        items = [r for r in self._records if r.organization_id == organization_id and r.model_id == model_id]
        items.sort(key=lambda r: r.record_id, reverse=True)
        return items[:limit]
