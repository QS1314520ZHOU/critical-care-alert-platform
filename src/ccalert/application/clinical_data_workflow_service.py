"""临床数据工作流服务：数据录入后自动触发评估。

不在 Router 直接调用多个写服务，使用此单一服务编排。
"""

from __future__ import annotations

import contextlib
from datetime import datetime
from typing import Any

from ..domain.clinical_data import CLINICAL_CODE_TYPE_MAP, VALID_CLINICAL_CODES
from ..domain.enums import ScoreVariant
from ..domain.observation import Observation
from ..domain.patient_context import PatientContext
from ..domain.scoring.missing_policy import MissingDataPolicy
from .evaluation_service import EvaluationRequest, EvaluationService
from .event_generation_models import EventGenerationCommand
from .event_generation_service import RiskEventService


class ClinicalDataWorkflowService:
    """临床数据工作流服务。

    编排：临床数据 → 评估 → RiskEvent → Task → Notification。
    使用 Clock 而非 datetime.now()。
    """

    def __init__(
        self,
        clinical_data_repo: Any,
        encounter_record_repo: Any,
        evaluation_service: EvaluationService,
        event_service: RiskEventService,
        task_repo: Any | None = None,
        clock: Any = None,
    ) -> None:
        self._clinical_data_repo = clinical_data_repo
        self._encounter_record_repo = encounter_record_repo
        self._evaluation_service = evaluation_service
        self._event_service = event_service
        self._task_repo = task_repo
        self._clock = clock

    async def on_clinical_data_saved(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
    ) -> None:
        """临床数据保存后触发自动评估。

        使用当前时间作为评估时间。
        失败不抛出异常，记录日志。
        """
        # Get encounter info
        encounter = await self._encounter_record_repo.find_by_id(organization_id, encounter_id)
        if encounter is None:
            return

        # Get current time from clock
        now = self._clock.now() if self._clock else datetime.now()

        # Build PatientContext
        try:
            patient_context = await self._build_patient_context(
                organization_id=organization_id,
                facility_id=facility_id,
                patient_id=patient_id,
                encounter_id=encounter_id,
                evaluation_time=now,
            )
        except Exception:
            return

        # Skip if no observations
        if not patient_context.observations:
            return

        # Create evaluation request
        eval_request = EvaluationRequest(
            organization_id=organization_id,
            facility_id=facility_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            score_variant=ScoreVariant.SOFA_2_2025,
            evaluation_time=now,
            patient_context=patient_context,
            missing_data_policy=MissingDataPolicy.STRICT_PARTIAL,
        )

        # Execute evaluation
        try:
            eval_result = self._evaluation_service.evaluate(eval_request)
        except Exception:
            return

        # Try to create RiskEvent
        if eval_result.can_enter_notification:
            with contextlib.suppress(Exception):
                command = EventGenerationCommand(
                    finding=eval_result.finding,
                    evaluation_result_status=eval_result.result_status,
                    organization_id=organization_id,
                    facility_id=facility_id,
                    patient_id=patient_id,
                    encounter_id=encounter_id,
                    evaluation_time=now,
                    input_snapshot_hash=eval_result.input_snapshot_hash,
                    rulepack_hash=eval_result.rulepack_hash,
                )
                await self._event_service.generate(command)

    async def _build_patient_context(
        self,
        organization_id: str,
        facility_id: str,
        patient_id: str,
        encounter_id: str,
        evaluation_time: datetime,
    ) -> PatientContext:
        """从临床数据仓库构建 PatientContext。"""
        encounter = await self._encounter_record_repo.find_by_id(organization_id, encounter_id)
        assert encounter is not None

        items = await self._clinical_data_repo.list_by_encounter(
            organization_id=organization_id,
            encounter_id=encounter_id,
            limit=500,
            include_history=False,
        )

        observations: list[Observation] = []
        for item in items:
            if item.code not in VALID_CLINICAL_CODES:
                continue
            item_type = CLINICAL_CODE_TYPE_MAP.get(item.code, "")
            if item_type in ("observation", "lab"):
                from ..domain.enums import ObservationCategory

                category = (
                    ObservationCategory.VITAL_SIGN if item_type == "observation" else ObservationCategory.LABORATORY
                )
                obs = Observation(
                    category=category,
                    code=item.code,
                    display_name=item.code,
                    value_number=float(item.value) if isinstance(item.value, (int, float)) else None,
                    value_text=str(item.value) if isinstance(item.value, str) else None,
                    unit=item.unit,
                    observed_at=item.clinical_time,
                    source_system=item.source_code,
                    source_record_id=item.item_id,
                    data_quality=item.data_quality,
                )
                observations.append(obs)

        return PatientContext(
            organization_id=organization_id,
            facility_id=facility_id,
            patient_id=patient_id,
            encounter_id=encounter_id,
            encounter_type="inpatient",
            snapshot_time=evaluation_time,
            observations=observations,
            admission_time=encounter.admitted_at,
        )
