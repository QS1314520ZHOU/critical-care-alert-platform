"""Storage backend selection.

Reads CCALERT_STORAGE_BACKEND environment variable to determine
which persistence backend to use.

Values:
  - memory: In-memory repositories (default, for testing/demo)
  - postgresql: PostgreSQL repositories via SQLAlchemy async

When postgresql is selected:
  - CCALERT_DATABASE_URL must be set
  - All repositories use PostgreSQL
  - No fallback to memory

When memory is selected:
  - No database connection needed
  - Data lost on restart
"""

from __future__ import annotations

import os
from typing import Any


def get_storage_backend() -> str:
    """Get the configured storage backend."""
    backend = os.environ.get("CCALERT_STORAGE_BACKEND", "memory").lower()
    if backend not in ("memory", "postgresql"):
        raise ValueError(f"CCALERT_STORAGE_BACKEND must be 'memory' or 'postgresql', got '{backend}'")
    return backend


def is_postgresql_backend() -> bool:
    """Check if PostgreSQL backend is configured."""
    return get_storage_backend() == "postgresql"


def create_repositories_and_uow() -> dict[str, Any]:
    """Create repositories and UoW factories based on storage backend.

    Returns a dict with keys:
      - uow_factory: LifecycleUnitOfWork factory
      - full_uow_factory: FullUnitOfWork factory
      - event_repo, history_repo, command_repo, receipt_repo,
        task_repo, notification_repo: individual repositories
      - patient_record_repo, encounter_record_repo, clinical_data_repo
    """
    backend = get_storage_backend()

    if backend == "postgresql":
        return _create_postgresql_repositories()
    else:
        return _create_memory_repositories()


def _create_memory_repositories() -> dict[str, Any]:
    """Create in-memory repositories (default)."""
    from .memory_repository import (
        MemoryClinicalDataRepository,
        MemoryClinicalTaskRepository,
        MemoryCommandLogRepository,
        MemoryEncounterRecordRepository,
        MemoryEventGenerationReceiptRepository,
        MemoryEventHistoryRepository,
        MemoryFullUnitOfWorkFactory,
        MemoryImportSessionRepository,
        MemoryInAppNotificationRepository,
        MemoryPatientRecordRepository,
        MemoryRiskEventRepository,
    )

    event_repo = MemoryRiskEventRepository()
    history_repo = MemoryEventHistoryRepository()
    command_repo = MemoryCommandLogRepository()
    receipt_repo = MemoryEventGenerationReceiptRepository()
    task_repo = MemoryClinicalTaskRepository()
    notification_repo = MemoryInAppNotificationRepository()
    patient_record_repo = MemoryPatientRecordRepository()
    encounter_record_repo = MemoryEncounterRecordRepository()
    clinical_data_repo = MemoryClinicalDataRepository()
    import_session_repo = MemoryImportSessionRepository()

    # Use memory factories with shared locks
    import asyncio

    from .memory_repository import MemoryLifecycleUnitOfWork

    lock = asyncio.Lock()

    class _LifecycleFactory:
        def __call__(self) -> MemoryLifecycleUnitOfWork:
            return MemoryLifecycleUnitOfWork(
                events=event_repo,
                history=history_repo,
                commands=command_repo,
                receipts=receipt_repo,
                lock=lock,
            )

    uow_factory = _LifecycleFactory()

    full_uow_factory = MemoryFullUnitOfWorkFactory(
        events=event_repo,
        history=history_repo,
        commands=command_repo,
        receipts=receipt_repo,
        tasks=task_repo,
        notifications=notification_repo,
    )

    return {
        "uow_factory": uow_factory,
        "full_uow_factory": full_uow_factory,
        "event_repo": event_repo,
        "history_repo": history_repo,
        "command_repo": command_repo,
        "receipt_repo": receipt_repo,
        "task_repo": task_repo,
        "notification_repo": notification_repo,
        "patient_record_repo": patient_record_repo,
        "encounter_record_repo": encounter_record_repo,
        "clinical_data_repo": clinical_data_repo,
        "import_session_repo": import_session_repo,
    }


def _create_postgresql_repositories() -> dict[str, Any]:
    """Create PostgreSQL repositories."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    from .postgresql.engine import get_database_url
    from .postgresql.uow import (
        PGFullUnitOfWorkFactory,
        PGLifecycleUnitOfWorkFactory,
    )

    url = get_database_url()
    engine = create_async_engine(url, echo=False, pool_pre_ping=True)
    session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,  # type: ignore[arg-type]
    )

    uow_factory = PGLifecycleUnitOfWorkFactory(session_factory)
    full_uow_factory = PGFullUnitOfWorkFactory(session_factory)

    # For standalone repo access (outside UoW), create a session
    # These are used by query services that don't go through UoW
    from .postgresql.repositories import (
        PGClinicalDataRepository,
        PGClinicalTaskRepository,
        PGCommandLogRepository,
        PGEncounterRecordRepository,
        PGEventGenerationReceiptRepository,
        PGEventHistoryRepository,
        PGImportSessionRepository,
        PGInAppNotificationRepository,
        PGPatientRecordRepository,
        PGRiskEventRepository,
    )

    # Create a long-lived session for read-only query services
    session = session_factory()
    event_repo = PGRiskEventRepository(session)
    history_repo = PGEventHistoryRepository(session)
    command_repo = PGCommandLogRepository(session)
    receipt_repo = PGEventGenerationReceiptRepository(session)
    task_repo = PGClinicalTaskRepository(session)
    notification_repo = PGInAppNotificationRepository(session)
    patient_record_repo = PGPatientRecordRepository(session)
    encounter_record_repo = PGEncounterRecordRepository(session)
    clinical_data_repo = PGClinicalDataRepository(session)
    import_session_repo = PGImportSessionRepository(session)

    return {
        "uow_factory": uow_factory,
        "full_uow_factory": full_uow_factory,
        "event_repo": event_repo,
        "history_repo": history_repo,
        "command_repo": command_repo,
        "receipt_repo": receipt_repo,
        "task_repo": task_repo,
        "notification_repo": notification_repo,
        "patient_record_repo": patient_record_repo,
        "encounter_record_repo": encounter_record_repo,
        "clinical_data_repo": clinical_data_repo,
        "import_session_repo": import_session_repo,
        "session_factory": session_factory,
    }
