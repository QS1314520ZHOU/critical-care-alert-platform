"""PostgreSQL AI Decision repositories (M9).

Row classes, domain<->row converters, and PG Repository classes are
self-contained in this module.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Float, Integer, String, Text, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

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


class _M9Base(DeclarativeBase):
    """Base for M9 AI-decision rows."""


# ---------------------------------------------------------------------------
# Row classes
# ---------------------------------------------------------------------------


class AiModelVersionRow(_M9Base):
    __tablename__ = "ai_model_versions"

    model_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(256), nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="registered")

    description: Mapped[str] = mapped_column(Text, default="")
    framework: Mapped[str] = mapped_column(String(64), default="")
    checkpoint_path: Mapped[str] = mapped_column(String(512), default="")
    config_json: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    content_hash: Mapped[str] = mapped_column(String(128), default="")

    supported_domains: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    supported_rule_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)  # type: ignore[assignment]
    input_schema: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    output_schema: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]

    accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    sensitivity: Mapped[float | None] = mapped_column(Float, nullable=True)
    specificity: Mapped[float | None] = mapped_column(Float, nullable=True)
    auroc: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    max_input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    timeout_seconds: Mapped[float] = mapped_column(Float, default=30.0)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=0)


class AiInferenceRequestRow(_M9Base):
    __tablename__ = "ai_inference_requests"

    request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_id: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)

    patient_id: Mapped[str] = mapped_column(String(64), default="")
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    risk_event_id: Mapped[str] = mapped_column(String(64), default="")
    input_snapshot: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    input_snapshot_hash: Mapped[str] = mapped_column(String(128), default="")

    requesting_rule_id: Mapped[str] = mapped_column(String(64), default="")
    evaluation_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    prompt_template_id: Mapped[str] = mapped_column(String(64), default="")
    prompt_template_version: Mapped[str] = mapped_column(String(32), default="")
    created_by: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class AiInferenceResultRow(_M9Base):
    __tablename__ = "ai_inference_results"

    result_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)

    patient_id: Mapped[str] = mapped_column(String(64), default="")
    encounter_id: Mapped[str] = mapped_column(String(64), default="")
    risk_event_id: Mapped[str] = mapped_column(String(64), default="")

    prediction: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)  # type: ignore[assignment]
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    uncertainty: Mapped[float | None] = mapped_column(Float, nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)

    confirmation_json: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)  # type: ignore[assignment]

    prompt_template_id: Mapped[str] = mapped_column(String(64), default="")
    prompt_template_version: Mapped[str] = mapped_column(String(32), default="")
    input_snapshot_hash: Mapped[str] = mapped_column(String(128), default="")

    is_degraded: Mapped[bool] = mapped_column(default=False)
    degradation_reason: Mapped[str] = mapped_column(Text, default="")


class AiHumanConfirmationRow(_M9Base):
    __tablename__ = "ai_human_confirmations"

    confirmation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    result_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), default="")
    actor_name: Mapped[str] = mapped_column(String(128), default="")

    is_agree: Mapped[bool | None] = mapped_column(nullable=True)
    override_prediction: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)  # type: ignore[assignment]
    feedback_comment: Mapped[str] = mapped_column(Text, default="")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AiDegradationRecordRow(_M9Base):
    __tablename__ = "ai_degradation_records"

    record_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    organization_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_by: Mapped[str] = mapped_column(String(32), default="")
    fallback_strategy: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# ---------------------------------------------------------------------------
# Domain <-> Row converters
# ---------------------------------------------------------------------------


def _model_to_row(m: AiModelVersion) -> AiModelVersionRow:
    return AiModelVersionRow(
        model_id=m.model_id,
        organization_id=m.organization_id,
        model_name=m.model_name,
        model_type=m.model_type,
        version=m.version,
        status=m.status.value,
        description=m.description,
        framework=m.framework,
        checkpoint_path=m.checkpoint_path,
        config_json=m.config_json,
        content_hash=m.content_hash,
        supported_domains=m.supported_domains,
        supported_rule_ids=m.supported_rule_ids,
        input_schema=m.input_schema,
        output_schema=m.output_schema,
        accuracy=m.accuracy,
        sensitivity=m.sensitivity,
        specificity=m.specificity,
        auroc=m.auroc,
        created_by=m.created_by,
        created_at=m.created_at,
        activated_at=m.activated_at,
        retired_at=m.retired_at,
        max_input_tokens=m.max_input_tokens,
        timeout_seconds=m.timeout_seconds,
        rate_limit_rpm=m.rate_limit_rpm,
    )


def _row_to_model(row: AiModelVersionRow) -> AiModelVersion:
    return AiModelVersion(
        model_id=row.model_id,
        organization_id=row.organization_id,
        model_name=row.model_name,
        model_type=row.model_type,
        version=row.version,
        status=AiModelStatus(row.status),
        description=row.description,
        framework=row.framework,
        checkpoint_path=row.checkpoint_path,
        config_json=row.config_json,
        content_hash=row.content_hash,
        supported_domains=row.supported_domains,
        supported_rule_ids=row.supported_rule_ids,
        input_schema=row.input_schema,
        output_schema=row.output_schema,
        accuracy=row.accuracy,
        sensitivity=row.sensitivity,
        specificity=row.specificity,
        auroc=row.auroc,
        created_by=row.created_by,
        created_at=row.created_at,
        activated_at=row.activated_at,
        retired_at=row.retired_at,
        max_input_tokens=row.max_input_tokens,
        timeout_seconds=row.timeout_seconds,
        rate_limit_rpm=row.rate_limit_rpm,
    )


def _request_to_row(r: AiInferenceRequest) -> AiInferenceRequestRow:
    return AiInferenceRequestRow(
        request_id=r.request_id,
        organization_id=r.organization_id,
        model_id=r.model_id,
        model_version=r.model_version,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        risk_event_id=r.risk_event_id,
        input_snapshot=r.input_snapshot,
        input_snapshot_hash=r.input_snapshot_hash,
        requesting_rule_id=r.requesting_rule_id,
        evaluation_time=r.evaluation_time,
        prompt_template_id=r.prompt_template_id,
        prompt_template_version=r.prompt_template_version,
        created_by=r.created_by,
        created_at=r.created_at,
    )


def _row_to_request(row: AiInferenceRequestRow) -> AiInferenceRequest:
    return AiInferenceRequest(
        request_id=row.request_id,
        organization_id=row.organization_id,
        model_id=row.model_id,
        model_version=row.model_version,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        risk_event_id=row.risk_event_id,
        input_snapshot=row.input_snapshot,
        input_snapshot_hash=row.input_snapshot_hash,
        requesting_rule_id=row.requesting_rule_id,
        evaluation_time=row.evaluation_time,
        prompt_template_id=row.prompt_template_id,
        prompt_template_version=row.prompt_template_version,
        created_by=row.created_by,
        created_at=row.created_at,
    )


def _result_to_row(r: AiInferenceResult) -> AiInferenceResultRow:
    confirmation_json: dict[str, Any] | None = None
    if r.confirmation is not None:
        confirmation_json = r.confirmation.model_dump(mode="json")
    return AiInferenceResultRow(
        result_id=r.result_id,
        organization_id=r.organization_id,
        request_id=r.request_id,
        model_id=r.model_id,
        model_version=r.model_version,
        status=r.status.value,
        patient_id=r.patient_id,
        encounter_id=r.encounter_id,
        risk_event_id=r.risk_event_id,
        prediction=r.prediction,
        confidence=r.confidence,
        uncertainty=r.uncertainty,
        started_at=r.started_at,
        completed_at=r.completed_at,
        latency_ms=r.latency_ms,
        confirmation_json=confirmation_json,
        prompt_template_id=r.prompt_template_id,
        prompt_template_version=r.prompt_template_version,
        input_snapshot_hash=r.input_snapshot_hash,
        is_degraded=r.is_degraded,
        degradation_reason=r.degradation_reason,
    )


def _row_to_result(row: AiInferenceResultRow) -> AiInferenceResult:
    from ..domain.ai_decision import AiExplanation
    from ..domain.ai_decision import AiHumanConfirmation as AHC

    explanations: list[AiExplanation] = []
    confirmation: AiHumanConfirmation | None = None
    if row.confirmation_json is not None:
        confirmation = AHC.model_validate(row.confirmation_json)
    return AiInferenceResult(
        result_id=row.result_id,
        organization_id=row.organization_id,
        request_id=row.request_id,
        model_id=row.model_id,
        model_version=row.model_version,
        status=AiInferenceStatus(row.status),
        patient_id=row.patient_id,
        encounter_id=row.encounter_id,
        risk_event_id=row.risk_event_id,
        prediction=row.prediction,
        confidence=row.confidence,
        uncertainty=row.uncertainty,
        explanations=explanations,
        started_at=row.started_at,
        completed_at=row.completed_at,
        latency_ms=row.latency_ms,
        confirmation=confirmation,
        prompt_template_id=row.prompt_template_id,
        prompt_template_version=row.prompt_template_version,
        input_snapshot_hash=row.input_snapshot_hash,
        is_degraded=row.is_degraded,
        degradation_reason=row.degradation_reason,
    )


def _confirmation_to_row(c: AiHumanConfirmation) -> AiHumanConfirmationRow:
    return AiHumanConfirmationRow(
        confirmation_id=c.confirmation_id,
        organization_id=c.organization_id,
        result_id=c.result_id,
        status=c.status.value,
        actor_id=c.actor_id,
        actor_name=c.actor_name,
        is_agree=c.is_agree,
        override_prediction=c.override_prediction,
        feedback_comment=c.feedback_comment,
        created_at=c.created_at,
        confirmed_at=c.confirmed_at,
    )


def _row_to_confirmation(row: AiHumanConfirmationRow) -> AiHumanConfirmation:
    return AiHumanConfirmation(
        confirmation_id=row.confirmation_id,
        organization_id=row.organization_id,
        result_id=row.result_id,
        status=AiConfirmationStatus(row.status),
        actor_id=row.actor_id,
        actor_name=row.actor_name,
        is_agree=row.is_agree,
        override_prediction=row.override_prediction,
        feedback_comment=row.feedback_comment,
        created_at=row.created_at,
        confirmed_at=row.confirmed_at,
    )


def _degradation_to_row(d: AiDegradationRecord) -> AiDegradationRecordRow:
    return AiDegradationRecordRow(
        record_id=d.record_id,
        organization_id=d.organization_id,
        model_id=d.model_id,
        reason=d.reason,
        triggered_by=d.triggered_by,
        fallback_strategy=d.fallback_strategy,
        created_at=d.created_at,
    )


def _row_to_degradation(row: AiDegradationRecordRow) -> AiDegradationRecord:
    return AiDegradationRecord(
        record_id=row.record_id,
        organization_id=row.organization_id,
        model_id=row.model_id,
        reason=row.reason,
        triggered_by=row.triggered_by,
        fallback_strategy=row.fallback_strategy,
        created_at=row.created_at,
    )


# ---------------------------------------------------------------------------
# Repository implementations
# ---------------------------------------------------------------------------


class PGAiModelVersionRepository:
    """PostgreSQL AI model version repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, model: AiModelVersion) -> None:
        await self._session.merge(_model_to_row(model))
        await self._session.flush()

    async def find_by_id(self, organization_id: str, model_id: str) -> AiModelVersion | None:
        stmt = select(AiModelVersionRow).where(
            AiModelVersionRow.organization_id == organization_id,
            AiModelVersionRow.model_id == model_id,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _row_to_model(row) if row else None

    async def list_by_organization(
        self,
        organization_id: str,
        status: AiModelStatus | None = None,
        model_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AiModelVersion], int]:
        base = select(AiModelVersionRow).where(AiModelVersionRow.organization_id == organization_id)
        if status is not None:
            base = base.where(AiModelVersionRow.status == status.value)
        if model_type is not None:
            base = base.where(AiModelVersionRow.model_type == model_type)
        total = (await self._session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
        stmt = base.order_by(AiModelVersionRow.created_at.desc()).limit(limit).offset(offset)
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_row_to_model(r) for r in rows], total

    async def delete(self, organization_id: str, model_id: str) -> bool:
        stmt = select(AiModelVersionRow).where(
            AiModelVersionRow.organization_id == organization_id,
            AiModelVersionRow.model_id == model_id,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None:
            return False
        await self._session.delete(row)
        await self._session.flush()
        return True


class PGAiInferenceRequestRepository:
    """PostgreSQL AI inference request repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_request(self, request: AiInferenceRequest) -> None:
        await self._session.merge(_request_to_row(request))
        await self._session.flush()

    async def find_request_by_id(self, organization_id: str, request_id: str) -> AiInferenceRequest | None:
        stmt = select(AiInferenceRequestRow).where(
            AiInferenceRequestRow.organization_id == organization_id,
            AiInferenceRequestRow.request_id == request_id,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _row_to_request(row) if row else None


class PGAiInferenceResultRepository:
    """PostgreSQL AI inference result repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_result(self, result: AiInferenceResult) -> None:
        await self._session.merge(_result_to_row(result))
        await self._session.flush()

    async def find_result_by_id(self, organization_id: str, result_id: str) -> AiInferenceResult | None:
        stmt = select(AiInferenceResultRow).where(
            AiInferenceResultRow.organization_id == organization_id,
            AiInferenceResultRow.result_id == result_id,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _row_to_result(row) if row else None

    async def find_result_by_request(self, organization_id: str, request_id: str) -> AiInferenceResult | None:
        stmt = select(AiInferenceResultRow).where(
            AiInferenceResultRow.organization_id == organization_id,
            AiInferenceResultRow.request_id == request_id,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _row_to_result(row) if row else None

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
        base = select(AiInferenceResultRow).where(AiInferenceResultRow.organization_id == organization_id)
        if model_id is not None:
            base = base.where(AiInferenceResultRow.model_id == model_id)
        if status is not None:
            base = base.where(AiInferenceResultRow.status == status.value)
        if patient_id is not None:
            base = base.where(AiInferenceResultRow.patient_id == patient_id)
        if risk_event_id is not None:
            base = base.where(AiInferenceResultRow.risk_event_id == risk_event_id)
        total = (await self._session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
        stmt = base.order_by(AiInferenceResultRow.created_at.desc()).limit(limit).offset(offset)  # type: ignore[attr-defined]
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_row_to_result(r) for r in rows], total


class PGAiConfirmationRepository:
    """PostgreSQL AI human confirmation repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, confirmation: AiHumanConfirmation) -> None:
        await self._session.merge(_confirmation_to_row(confirmation))
        await self._session.flush()

    async def find_by_result(self, organization_id: str, result_id: str) -> AiHumanConfirmation | None:
        stmt = select(AiHumanConfirmationRow).where(
            AiHumanConfirmationRow.organization_id == organization_id,
            AiHumanConfirmationRow.result_id == result_id,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _row_to_confirmation(row) if row else None

    async def list_pending(
        self,
        organization_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[AiHumanConfirmation], int]:
        base = select(AiHumanConfirmationRow).where(
            AiHumanConfirmationRow.organization_id == organization_id,
            AiHumanConfirmationRow.status == AiConfirmationStatus.PENDING.value,
        )
        total = (await self._session.execute(select(func.count()).select_from(base.subquery()))).scalar_one()
        stmt = base.order_by(AiHumanConfirmationRow.created_at.asc()).limit(limit).offset(offset)
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_row_to_confirmation(r) for r in rows], total


class PGAiDegradationRepository:
    """PostgreSQL AI degradation record repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, record: AiDegradationRecord) -> None:
        await self._session.merge(_degradation_to_row(record))
        await self._session.flush()

    async def list_by_model(
        self,
        organization_id: str,
        model_id: str,
        limit: int = 20,
    ) -> Sequence[AiDegradationRecord]:
        stmt = (
            select(AiDegradationRecordRow)
            .where(
                AiDegradationRecordRow.organization_id == organization_id,
                AiDegradationRecordRow.model_id == model_id,
            )
            .order_by(AiDegradationRecordRow.created_at.desc())
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_row_to_degradation(r) for r in rows]
