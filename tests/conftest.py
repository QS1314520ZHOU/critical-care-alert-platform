"""共享 fixtures。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

import pytest

from ccalert.application.lifecycle_service import FixedClock, RiskEventLifecycleService
from ccalert.domain.enums import (
    AlertDomain,
    AlertSeverity,
    Priority,
    RiskEventStatus,
)
from ccalert.domain.risk_event import RiskEvent
from ccalert.domain.risk_finding import RiskFinding
from ccalert.infra.memory_repository import (
    MemoryCommandLogRepository,
    MemoryEventHistoryRepository,
    MemoryLifecycleUnitOfWork,
    MemoryRiskEventRepository,
)


def utc_now() -> datetime:
    return datetime.now(UTC)


@pytest.fixture
def now() -> datetime:
    return utc_now()


@pytest.fixture
def event_repo() -> MemoryRiskEventRepository:
    return MemoryRiskEventRepository()


@pytest.fixture
def history_repo() -> MemoryEventHistoryRepository:
    return MemoryEventHistoryRepository()


@pytest.fixture
def command_repo() -> MemoryCommandLogRepository:
    return MemoryCommandLogRepository()


@pytest.fixture
def uow_lock() -> asyncio.Lock:
    return asyncio.Lock()


@pytest.fixture
def uow_factory(
    event_repo: MemoryRiskEventRepository,
    history_repo: MemoryEventHistoryRepository,
    command_repo: MemoryCommandLogRepository,
    uow_lock: asyncio.Lock,
) -> Callable[[], MemoryLifecycleUnitOfWork]:
    """返回一个 UoW 工厂，每次调用返回共享同一底层仓库和锁的 UoW。"""

    def _factory() -> MemoryLifecycleUnitOfWork:
        return MemoryLifecycleUnitOfWork(
            events=event_repo,
            history=history_repo,
            commands=command_repo,
            lock=uow_lock,
        )

    return _factory


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(utc_now())


@pytest.fixture
def lifecycle_service(
    uow_factory: Callable[[], MemoryLifecycleUnitOfWork],
    clock: FixedClock,
) -> RiskEventLifecycleService:
    return RiskEventLifecycleService(uow_factory, clock=clock)


def make_event(
    *,
    event_id: str = "evt-001",
    organization_id: str = "org-1",
    facility_id: str = "fac-1",
    patient_id: str = "pat-1",
    encounter_id: str = "enc-1",
    dept_code: str = "ICU",
    bed_code: str = "B01",
    deduplication_key: str = "dedup-001",
    source_finding_id: str = "find-001",
    event_type: str = "vital_sign_high",
    event_domain: AlertDomain = AlertDomain.PHYSIOLOGIC_ALARM,
    severity: AlertSeverity = AlertSeverity.HIGH,
    priority: Priority = Priority.P1,
    status: RiskEventStatus = RiskEventStatus.OPEN,
    rule_id: str = "RULE-001",
    rule_version: str = "1.0",
    version: int = 1,
    now: datetime | None = None,
) -> RiskEvent:
    ts = now or utc_now()
    return RiskEvent(
        event_id=event_id,
        organization_id=organization_id,
        facility_id=facility_id,
        patient_id=patient_id,
        encounter_id=encounter_id,
        dept_code=dept_code,
        bed_code=bed_code,
        deduplication_key=deduplication_key,
        source_finding_id=source_finding_id,
        event_type=event_type,
        event_domain=event_domain,
        severity=severity,
        priority=priority,
        status=status,
        rule_id=rule_id,
        rule_version=rule_version,
        version=version,
        first_detected_at=ts,
        last_evaluated_at=ts,
        created_at=ts,
        updated_at=ts,
    )


def make_finding(
    *,
    finding_id: str = "find-001",
    rule_id: str = "RULE-001",
    scanner_name: str = "vital_signs",
    event_type: str = "vital_sign_high",
    event_domain: AlertDomain = AlertDomain.PHYSIOLOGIC_ALARM,
    severity: AlertSeverity = AlertSeverity.HIGH,
    priority: Priority = Priority.P1,
    probability: float | None = None,
    confidence: float | None = None,
    now: datetime | None = None,
) -> RiskFinding:
    ts = now or utc_now()
    return RiskFinding(
        finding_id=finding_id,
        rule_id=rule_id,
        rule_version="1.0",
        scanner_name=scanner_name,
        event_type=event_type,
        event_domain=event_domain,
        severity=severity,
        priority=priority,
        probability=probability,
        confidence=confidence,
        risk_window_hours=4.0,
        generated_at=ts,
    )
