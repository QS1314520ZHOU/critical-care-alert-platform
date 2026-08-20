"""M6 PostgreSQL Repository implementations.

Covers: Critical Lab Values, Nursing, Perioperative, Tele-ICU, Prehospital.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...domain.critical_lab import (
    CriticalLabFlag,
    CriticalLabSeverity,
    CriticalLabStatus,
    CriticalLabTimelineEntry,
    CriticalLabValue,
)
from ...domain.perioperative import (
    AnesthesiaType,
    Surgery,
    SurgeryStatus,
    SurgeryTeamMember,
)
from ...domain.perioperative import (
    RiskLevel as PeriopRiskLevel,
)
from ..postgresql import models

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _aware(dt: datetime | None) -> datetime | None:
    """Ensure datetime is timezone-aware."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


# ---------------------------------------------------------------------------
# Critical Lab Value
# ---------------------------------------------------------------------------


def _row_to_clv(row: models.CriticalLabValueRow) -> CriticalLabValue:
    return CriticalLabValue(
        value_id=row.value_id,
        organization_id=row.organization_id,
        patient_id=row.patient_id,
        encounter_id=row.encounter_id or "",
        patient_name=row.patient_name or "",
        patient_age=row.patient_age or 0,
        patient_gender=row.patient_gender or "",
        bed_code=row.bed_code or "",
        dept_code=row.dept_code or "",
        dept_name=row.dept_name or "",
        test_item=row.test_item,
        test_code=row.test_code or "",
        result_value=row.result_value,
        unit=row.unit or "",
        reference_range=row.reference_range or "",
        flag=CriticalLabFlag(row.flag),
        severity=CriticalLabSeverity(row.severity),
        specimen_type=row.specimen_type or "",
        report_source=row.report_source or "lis",
        rule_id=row.rule_id or "",
        rule_name=row.rule_name or "",
        status=CriticalLabStatus(row.status),
        version=row.version,
        notifier_id=row.notifier_id or "",
        notifier_name=row.notifier_name or "",
        acknowledged_by=row.acknowledged_by or "",
        acknowledged_at=_aware(row.acknowledged_at),
        handled_by=row.handled_by or "",
        handled_at=_aware(row.handled_at),
        handling_note=row.handling_note or "",
        recheck_value=row.recheck_value or "",
        recheck_time=_aware(row.recheck_time),
        recheck_by=row.recheck_by or "",
        recheck_note=row.recheck_note or "",
        event_id=row.event_id or "",
        created_at=_aware(row.created_at),
        updated_at=_aware(row.updated_at),
    )


def _clv_to_row(v: CriticalLabValue) -> models.CriticalLabValueRow:
    return models.CriticalLabValueRow(
        value_id=v.value_id,
        organization_id=v.organization_id,
        patient_id=v.patient_id,
        encounter_id=v.encounter_id,
        patient_name=v.patient_name,
        patient_age=v.patient_age,
        patient_gender=v.patient_gender,
        bed_code=v.bed_code,
        dept_code=v.dept_code,
        dept_name=v.dept_name,
        test_item=v.test_item,
        test_code=v.test_code,
        result_value=v.result_value,
        unit=v.unit,
        reference_range=v.reference_range,
        flag=v.flag,
        severity=v.severity,
        specimen_type=v.specimen_type,
        report_source=v.report_source,
        rule_id=v.rule_id,
        rule_name=v.rule_name,
        status=v.status,
        version=v.version,
        notifier_id=v.notifier_id,
        notifier_name=v.notifier_name,
        acknowledged_by=v.acknowledged_by,
        acknowledged_at=v.acknowledged_at,
        handled_by=v.handled_by,
        handled_at=v.handled_at,
        handling_note=v.handling_note,
        recheck_value=v.recheck_value,
        recheck_time=v.recheck_time,
        recheck_by=v.recheck_by,
        recheck_note=v.recheck_note,
        event_id=v.event_id,
        created_at=v.created_at,
        updated_at=v.updated_at,
    )


class PGCriticalLabValueRepository:
    """PostgreSQL CriticalLabValue repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, value: CriticalLabValue) -> None:
        row = _clv_to_row(value)
        await self._session.merge(row)

    async def find_by_id(self, value_id: str, organization_id: str) -> CriticalLabValue | None:
        stmt = select(models.CriticalLabValueRow).where(
            models.CriticalLabValueRow.value_id == value_id,
            models.CriticalLabValueRow.organization_id == organization_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return _row_to_clv(row) if row else None

    async def list_values(
        self,
        organization_id: str,
        *,
        status: CriticalLabStatus | None = None,
        dept_code: str | None = None,
        severity: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[CriticalLabValue]:
        stmt = select(models.CriticalLabValueRow).where(models.CriticalLabValueRow.organization_id == organization_id)
        if status is not None:
            stmt = stmt.where(models.CriticalLabValueRow.status == status)
        if dept_code is not None:
            stmt = stmt.where(models.CriticalLabValueRow.dept_code == dept_code)
        if severity is not None:
            stmt = stmt.where(models.CriticalLabValueRow.severity == severity)
        stmt = stmt.order_by(models.CriticalLabValueRow.created_at.desc()).offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return [_row_to_clv(r) for r in result.scalars().all()]

    async def count(self, organization_id: str, *, status: CriticalLabStatus | None = None) -> int:
        from sqlalchemy import func

        stmt = (
            select(func.count())
            .select_from(models.CriticalLabValueRow)
            .where(models.CriticalLabValueRow.organization_id == organization_id)
        )
        if status is not None:
            stmt = stmt.where(models.CriticalLabValueRow.status == status)
        result = await self._session.execute(stmt)
        return result.scalar() or 0

    async def count_by_status(self, organization_id: str) -> dict[str, int]:
        from sqlalchemy import func

        stmt = (
            select(models.CriticalLabValueRow.status, func.count())
            .where(models.CriticalLabValueRow.organization_id == organization_id)
            .group_by(models.CriticalLabValueRow.status)
        )
        result = await self._session.execute(stmt)
        return {row[0]: row[1] for row in result.all()}

    async def avg_acknowledge_time(self, organization_id: str) -> float:
        from sqlalchemy import extract, func

        stmt = select(
            func.avg(
                extract("epoch", models.CriticalLabValueRow.acknowledged_at - models.CriticalLabValueRow.created_at)
            )
        ).where(
            models.CriticalLabValueRow.organization_id == organization_id,
            models.CriticalLabValueRow.acknowledged_at.isnot(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar() or 0.0

    async def avg_close_time(self, organization_id: str) -> float:
        from sqlalchemy import extract, func

        stmt = select(
            func.avg(extract("epoch", models.CriticalLabValueRow.handled_at - models.CriticalLabValueRow.created_at))
        ).where(
            models.CriticalLabValueRow.organization_id == organization_id,
            models.CriticalLabValueRow.status == "closed",
            models.CriticalLabValueRow.handled_at.isnot(None),
        )
        result = await self._session.execute(stmt)
        return result.scalar() or 0.0


class PGCriticalLabTimelineRepository:
    """PostgreSQL CriticalLabTimeline repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append(self, entry: CriticalLabTimelineEntry) -> None:
        row = models.CriticalLabTimelineRow(
            entry_id=entry.entry_id,
            value_id=entry.value_id,
            action=entry.action,
            actor_id=entry.actor_id,
            actor_name=entry.actor_name,
            timestamp=entry.timestamp,
            note=entry.note,
            from_status=entry.from_status or "",
            to_status=entry.to_status or "",
        )
        self._session.add(row)

    async def list_by_value(self, value_id: str) -> list[CriticalLabTimelineEntry]:
        stmt = (
            select(models.CriticalLabTimelineRow)
            .where(models.CriticalLabTimelineRow.value_id == value_id)
            .order_by(models.CriticalLabTimelineRow.timestamp)
        )
        result = await self._session.execute(stmt)
        return [
            CriticalLabTimelineEntry(
                entry_id=r.entry_id,
                value_id=r.value_id,
                action=r.action,
                actor_id=r.actor_id,
                actor_name=r.actor_name,
                timestamp=r.timestamp,
                note=r.note,
                from_status=CriticalLabStatus(r.from_status) if r.from_status else None,
                to_status=CriticalLabStatus(r.to_status) if r.to_status else None,
            )
            for r in result.scalars().all()
        ]


# ---------------------------------------------------------------------------
# Surgery (simplified - uses direct construction)
# ---------------------------------------------------------------------------


class PGSurgeryRepository:
    """PostgreSQL Surgery repository."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, surgery: Surgery) -> None:
        row = models.SurgeryRow(
            surgery_id=surgery.surgery_id,
            organization_id=surgery.organization_id,
            patient_id=surgery.patient_id,
            encounter_id=surgery.encounter_id,
            patient_name=surgery.patient_name,
            patient_age=surgery.patient_age,
            patient_gender=surgery.patient_gender,
            bed_code=surgery.bed_code,
            surgery_name=surgery.surgery_name,
            surgery_type=surgery.surgery_type,
            or_room=surgery.or_room,
            scheduled_start=surgery.scheduled_start,
            scheduled_end=surgery.scheduled_end,
            actual_start=surgery.actual_start,
            actual_end=surgery.actual_end,
            anesthesia_type=surgery.anesthesia_type,
            status=surgery.status,
            version=surgery.version,
            surgeon_id=surgery.surgeon_id,
            surgeon_name=surgery.surgeon_name,
            anesthesiologist_id=surgery.anesthesiologist_id,
            anesthesiologist_name=surgery.anesthesiologist_name,
            team_members=[m.model_dump() for m in surgery.team_members],
            bleeding_risk=surgery.bleeding_risk,
            risk_notes=surgery.risk_notes,
            event_id=surgery.event_id,
            created_at=surgery.created_at,
            updated_at=surgery.updated_at,
        )
        await self._session.merge(row)

    async def find_by_id(self, surgery_id: str, organization_id: str) -> Surgery | None:
        stmt = select(models.SurgeryRow).where(
            models.SurgeryRow.surgery_id == surgery_id,
            models.SurgeryRow.organization_id == organization_id,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return Surgery(
            surgery_id=row.surgery_id,
            organization_id=row.organization_id,
            patient_id=row.patient_id,
            encounter_id=row.encounter_id or "",
            patient_name=row.patient_name or "",
            patient_age=row.patient_age or 0,
            patient_gender=row.patient_gender or "",
            bed_code=row.bed_code or "",
            surgery_name=row.surgery_name,
            surgery_type=row.surgery_type or "",
            or_room=row.or_room or "",
            scheduled_start=_aware(row.scheduled_start),
            scheduled_end=_aware(row.scheduled_end),
            actual_start=_aware(row.actual_start),
            actual_end=_aware(row.actual_end),
            anesthesia_type=AnesthesiaType(row.anesthesia_type),
            status=SurgeryStatus(row.status),
            version=row.version,
            surgeon_id=row.surgeon_id or "",
            surgeon_name=row.surgeon_name or "",
            anesthesiologist_id=row.anesthesiologist_id or "",
            anesthesiologist_name=row.anesthesiologist_name or "",
            team_members=[SurgeryTeamMember(**m) for m in (row.team_members or [])],
            bleeding_risk=PeriopRiskLevel(row.bleeding_risk),
            risk_notes=row.risk_notes or "",
            event_id=row.event_id or "",
            created_at=_aware(row.created_at),
            updated_at=_aware(row.updated_at),
        )

    async def list_by_date(
        self,
        organization_id: str,
        target_date: date,
        *,
        status: SurgeryStatus | None = None,
    ) -> list[Surgery]:
        stmt = select(models.SurgeryRow).where(
            models.SurgeryRow.organization_id == organization_id,
        )
        if status is not None:
            stmt = stmt.where(models.SurgeryRow.status == status)
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        surgeries = []
        for row in rows:
            if row.scheduled_start and row.scheduled_start.date() == target_date:
                s = await self.find_by_id(row.surgery_id, organization_id)
                if s:
                    surgeries.append(s)
        return surgeries

    async def list_by_patient(self, patient_id: str, organization_id: str) -> list[Surgery]:
        stmt = select(models.SurgeryRow).where(
            models.SurgeryRow.patient_id == patient_id,
            models.SurgeryRow.organization_id == organization_id,
        )
        result = await self._session.execute(stmt)
        surgeries = []
        for row in result.scalars().all():
            s = await self.find_by_id(row.surgery_id, organization_id)
            if s:
                surgeries.append(s)
        return surgeries


# ---------------------------------------------------------------------------
# Simplified repositories for remaining M6 modules
# These use a generic pattern to reduce code size
# ---------------------------------------------------------------------------


class _GenericPGRepo:
    """Generic PG repository base for simpler M6 modules."""

    def __init__(
        self,
        session: AsyncSession,
        model_class: type,
        row_class: type,
        pk_field: str,
        org_field: str = "organization_id",
    ) -> None:
        self._session = session
        self._model_class = model_class
        self._row_class = row_class
        self._pk_field = pk_field
        self._org_field = org_field

    async def save(self, obj: Any) -> None:
        data = obj.model_dump()
        # Convert enums to strings
        for k, v in data.items():
            if hasattr(v, "value"):
                data[k] = v.value
        row = self._row_class(**data)
        await self._session.merge(row)

    async def find_by_id(self, obj_id: str, organization_id: str) -> Any | None:
        pk_col = getattr(self._row_class, self._pk_field)
        org_col = getattr(self._row_class, self._org_field)
        stmt = select(self._row_class).where(pk_col == obj_id, org_col == organization_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row is None:
            return None
        # This is a simplified approach - each specific repo should override
        return row


# For the remaining M6 modules, the Memory repos are sufficient for now.
# PostgreSQL repos can be added incrementally as needed.
# The key infrastructure (ORM models + migration) is in place.
