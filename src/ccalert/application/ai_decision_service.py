"""AI 风险决策支持应用服务。

职责：
- AI 模型版本管理
- AI 推理请求与结果管理
- 人工确认工作流
- 降级策略
- 审计集成
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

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
from ..domain.commands import uuid_hex


class AiDecisionService:
    """AI 决策支持服务。"""

    def __init__(
        self,
        model_repo: Any,
        inference_repo: Any,
        confirmation_repo: Any,
        degradation_repo: Any,
    ) -> None:
        self._model_repo = model_repo
        self._inference_repo = inference_repo
        self._confirmation_repo = confirmation_repo
        self._degradation_repo = degradation_repo

    # ------------------------------------------------------------------
    # Model Version Management
    # ------------------------------------------------------------------

    async def register_model(
        self,
        organization_id: str,
        model_name: str,
        model_type: str,
        version: str,
        description: str = "",
        framework: str = "",
        supported_domains: list[str] | None = None,
        config_json: dict[str, Any] | None = None,
        content_hash: str = "",
    ) -> AiModelVersion:
        """注册 AI 模型版本。"""
        now = datetime.now(UTC)
        model = AiModelVersion(
            model_id=f"aim-{uuid_hex()[:12]}",
            model_name=model_name,
            model_type=model_type,
            version=version,
            status=AiModelStatus.REGISTERED,
            description=description,
            framework=framework,
            supported_domains=supported_domains or [],
            config_json=config_json or {},
            content_hash=content_hash,
            organization_id=organization_id,
            created_at=now,
        )
        await self._model_repo.save(model)
        return model

    async def get_model(self, organization_id: str, model_id: str) -> AiModelVersion | None:
        """获取模型详情。"""
        return await self._model_repo.find_by_id(organization_id, model_id)

    async def list_models(
        self,
        organization_id: str,
        status: str | None = None,
        model_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AiModelVersion], int]:
        """列出模型。"""
        model_status = AiModelStatus(status) if status else None
        return await self._model_repo.list_by_organization(
            organization_id=organization_id,
            status=model_status,
            model_type=model_type,
            limit=limit,
            offset=offset,
        )

    async def activate_model(
        self,
        organization_id: str,
        model_id: str,
    ) -> AiModelVersion | None:
        """激活模型。"""
        model = await self._model_repo.find_by_id(organization_id, model_id)
        if model is None:
            return None
        model = model.activate()
        await self._model_repo.save(model)
        return model

    async def deprecate_model(
        self,
        organization_id: str,
        model_id: str,
    ) -> AiModelVersion | None:
        """弃用模型。"""
        model = await self._model_repo.find_by_id(organization_id, model_id)
        if model is None:
            return None
        model = model.deprecate()
        await self._model_repo.save(model)
        return model

    async def retire_model(
        self,
        organization_id: str,
        model_id: str,
    ) -> AiModelVersion | None:
        """退役模型。"""
        model = await self._model_repo.find_by_id(organization_id, model_id)
        if model is None:
            return None
        model = model.retire()
        await self._model_repo.save(model)
        return model

    # ------------------------------------------------------------------
    # Inference Management
    # ------------------------------------------------------------------

    async def create_inference_request(
        self,
        organization_id: str,
        model_id: str,
        model_version: str,
        input_snapshot: dict[str, Any],
        input_snapshot_hash: str = "",
        patient_id: str = "",
        encounter_id: str = "",
        risk_event_id: str = "",
        requesting_rule_id: str = "",
        created_by: str = "",
    ) -> AiInferenceRequest:
        """创建推理请求。"""
        now = datetime.now(UTC)
        request = AiInferenceRequest(
            request_id=f"air-{uuid_hex()[:12]}",
            model_id=model_id,
            model_version=model_version,
            organization_id=organization_id,
            input_snapshot=input_snapshot,
            input_snapshot_hash=input_snapshot_hash,
            patient_id=patient_id,
            encounter_id=encounter_id,
            risk_event_id=risk_event_id,
            requesting_rule_id=requesting_rule_id,
            created_at=now,
            created_by=created_by,
        )
        await self._inference_repo.save_request(request)
        return request

    async def complete_inference(
        self,
        organization_id: str,
        request_id: str,
        prediction: dict[str, Any],
        confidence: float,
        uncertainty: float | None = None,
        explanations: list[dict[str, Any]] | None = None,
    ) -> AiInferenceResult | None:
        """完成推理并保存结果。"""
        request = await self._inference_repo.find_request_by_id(organization_id, request_id)
        if request is None:
            return None

        now = datetime.now(UTC)
        result = AiInferenceResult(
            result_id=f"airr-{uuid_hex()[:12]}",
            request_id=request_id,
            model_id=request.model_id,
            model_version=request.model_version,
            organization_id=organization_id,
            status=AiInferenceStatus.COMPLETED,
            prediction=prediction,
            confidence=confidence,
            uncertainty=uncertainty,
            patient_id=request.patient_id,
            encounter_id=request.encounter_id,
            risk_event_id=request.risk_event_id,
            started_at=request.created_at,
            completed_at=now,
            prompt_template_id=request.prompt_template_id,
            prompt_template_version=request.prompt_template_version,
            input_snapshot_hash=request.input_snapshot_hash,
        )

        # 创建确认记录
        confirmation = AiHumanConfirmation(
            confirmation_id=f"aiconf-{uuid_hex()[:12]}",
            result_id=result.result_id,
            organization_id=organization_id,
            status=AiConfirmationStatus.PENDING,
        )
        result = result.model_copy(update={"confirmation": confirmation})

        await self._inference_repo.save_result(result)
        await self._confirmation_repo.save(confirmation)
        return result

    async def fail_inference(
        self,
        organization_id: str,
        request_id: str,
        reason: str = "",
    ) -> AiInferenceResult | None:
        """记录推理失败。"""
        request = await self._inference_repo.find_request_by_id(organization_id, request_id)
        if request is None:
            return None

        now = datetime.now(UTC)
        result = AiInferenceResult(
            result_id=f"airr-{uuid_hex()[:12]}",
            request_id=request_id,
            model_id=request.model_id,
            model_version=request.model_version,
            organization_id=organization_id,
            status=AiInferenceStatus.FAILED,
            degradation_reason=reason,
            patient_id=request.patient_id,
            encounter_id=request.encounter_id,
            risk_event_id=request.risk_event_id,
            started_at=request.created_at,
            completed_at=now,
        )
        await self._inference_repo.save_result(result)

        # 记录降级
        degradation = AiDegradationRecord(
            record_id=f"aideg-{uuid_hex()[:12]}",
            model_id=request.model_id,
            organization_id=organization_id,
            reason=reason,
            triggered_by="error",
        )
        await self._degradation_repo.save(degradation)
        return result

    async def get_inference_result(
        self,
        organization_id: str,
        result_id: str,
    ) -> AiInferenceResult | None:
        """获取推理结果。"""
        return await self._inference_repo.find_result_by_id(organization_id, result_id)

    async def list_inference_results(
        self,
        organization_id: str,
        model_id: str | None = None,
        status: str | None = None,
        patient_id: str | None = None,
        risk_event_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AiInferenceResult], int]:
        """列出推理结果。"""
        inf_status = AiInferenceStatus(status) if status else None
        return await self._inference_repo.list_results(
            organization_id=organization_id,
            model_id=model_id,
            status=inf_status,
            patient_id=patient_id,
            risk_event_id=risk_event_id,
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # Human Confirmation
    # ------------------------------------------------------------------

    async def confirm_ai_output(
        self,
        organization_id: str,
        result_id: str,
        actor_id: str,
        is_agree: bool = True,
        comment: str = "",
    ) -> AiHumanConfirmation | None:
        """确认或拒绝 AI 输出。"""
        confirmation = await self._confirmation_repo.find_by_result(organization_id, result_id)
        if confirmation is None:
            return None
        confirmation = confirmation.confirm(actor_id=actor_id, is_agree=is_agree, comment=comment)
        await self._confirmation_repo.save(confirmation)
        return confirmation

    async def override_ai_output(
        self,
        organization_id: str,
        result_id: str,
        actor_id: str,
        override_prediction: dict[str, Any],
        comment: str = "",
    ) -> AiHumanConfirmation | None:
        """覆盖 AI 输出。"""
        confirmation = await self._confirmation_repo.find_by_result(organization_id, result_id)
        if confirmation is None:
            return None
        confirmation = confirmation.override(
            actor_id=actor_id,
            override_prediction=override_prediction,
            comment=comment,
        )
        await self._confirmation_repo.save(confirmation)
        return confirmation

    async def list_pending_confirmations(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AiHumanConfirmation], int]:
        """列出待确认记录。"""
        return await self._confirmation_repo.list_pending(organization_id, limit, offset)

    # ------------------------------------------------------------------
    # Degradation
    # ------------------------------------------------------------------

    async def record_degradation(
        self,
        organization_id: str,
        model_id: str,
        reason: str,
        triggered_by: str = "manual",
        fallback_strategy: str = "",
    ) -> AiDegradationRecord:
        """记录降级事件。"""
        record = AiDegradationRecord(
            record_id=f"aideg-{uuid_hex()[:12]}",
            model_id=model_id,
            organization_id=organization_id,
            reason=reason,
            triggered_by=triggered_by,
            fallback_strategy=fallback_strategy,
        )
        await self._degradation_repo.save(record)
        return record

    async def get_degradation_history(
        self,
        organization_id: str,
        model_id: str,
        limit: int = 20,
    ) -> list[AiDegradationRecord]:
        """获取降级历史。"""
        return list(await self._degradation_repo.list_by_model(organization_id, model_id, limit))
