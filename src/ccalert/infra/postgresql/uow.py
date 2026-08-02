"""PostgreSQL UnitOfWork implementations.

Uses SQLAlchemy AsyncSession for transaction management.
Database transactions replace the snapshot/rollback pattern used by Memory UoW.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .repositories import (
    PGClinicalTaskRepository,
    PGCommandLogRepository,
    PGEventGenerationReceiptRepository,
    PGEventHistoryRepository,
    PGInAppNotificationRepository,
    PGRiskEventRepository,
)

# ---------------------------------------------------------------------------
# Lifecycle UoW (events + history + commands + receipts)
# ---------------------------------------------------------------------------


class PGLifecycleUnitOfWork:
    """PostgreSQL lifecycle unit of work.

    Manages a single AsyncSession. Commit/rollback maps directly to
    the database transaction.
    """

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self.events: PGRiskEventRepository  # type: ignore[assignment]
        self.history: PGEventHistoryRepository  # type: ignore[assignment]
        self.commands: PGCommandLogRepository  # type: ignore[assignment]
        self.receipts: PGEventGenerationReceiptRepository  # type: ignore[assignment]
        self._committed = False
        self._entered = False

    async def commit(self) -> None:
        if self._committed:
            raise RuntimeError("UnitOfWork 已提交，不能重复 commit")
        if self._session is not None:
            await self._session.commit()
        self._committed = True

    async def rollback(self) -> None:
        if self._session is not None:
            await self._session.rollback()

    async def __aenter__(self) -> PGLifecycleUnitOfWork:
        if self._entered:
            raise RuntimeError("UnitOfWork 不能重复进入")
        self._entered = True
        self._session = self._session_factory()
        self.events = PGRiskEventRepository(self._session)
        self.history = PGEventHistoryRepository(self._session)
        self.commands = PGCommandLogRepository(self._session)
        self.receipts = PGEventGenerationReceiptRepository(self._session)
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        try:
            if exc_type is not None and not self._committed:
                await self.rollback()
        finally:
            if self._session is not None:
                await self._session.close()
                self._session = None


class PGLifecycleUnitOfWorkFactory:
    """Factory that creates PGLifecycleUnitOfWork instances."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    def __call__(self) -> PGLifecycleUnitOfWork:
        return PGLifecycleUnitOfWork(self._session_factory)


# ---------------------------------------------------------------------------
# Task UoW (tasks + notifications)
# ---------------------------------------------------------------------------


class PGTaskUnitOfWork:
    """PostgreSQL task unit of work."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self.tasks: PGClinicalTaskRepository  # type: ignore[assignment]
        self.notifications: PGInAppNotificationRepository  # type: ignore[assignment]
        self._committed = False
        self._entered = False

    async def commit(self) -> None:
        if self._committed:
            raise RuntimeError("UnitOfWork 已提交，不能重复 commit")
        if self._session is not None:
            await self._session.commit()
        self._committed = True

    async def rollback(self) -> None:
        if self._session is not None:
            await self._session.rollback()

    async def __aenter__(self) -> PGTaskUnitOfWork:
        if self._entered:
            raise RuntimeError("UnitOfWork 不能重复进入")
        self._entered = True
        self._session = self._session_factory()
        self.tasks = PGClinicalTaskRepository(self._session)
        self.notifications = PGInAppNotificationRepository(self._session)
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        try:
            if exc_type is not None and not self._committed:
                await self.rollback()
        finally:
            if self._session is not None:
                await self._session.close()
                self._session = None


# ---------------------------------------------------------------------------
# Full UoW (events + history + commands + receipts + tasks + notifications)
# ---------------------------------------------------------------------------


class PGFullUnitOfWork:
    """PostgreSQL full unit of work covering all core repositories."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None
        self.events: PGRiskEventRepository  # type: ignore[assignment]
        self.history: PGEventHistoryRepository  # type: ignore[assignment]
        self.commands: PGCommandLogRepository  # type: ignore[assignment]
        self.receipts: PGEventGenerationReceiptRepository  # type: ignore[assignment]
        self.tasks: PGClinicalTaskRepository  # type: ignore[assignment]
        self.notifications: PGInAppNotificationRepository  # type: ignore[assignment]
        self._committed = False
        self._entered = False

    async def commit(self) -> None:
        if self._committed:
            raise RuntimeError("UnitOfWork 已提交，不能重复 commit")
        if self._session is not None:
            await self._session.commit()
        self._committed = True

    async def rollback(self) -> None:
        if self._session is not None:
            await self._session.rollback()

    async def __aenter__(self) -> PGFullUnitOfWork:
        if self._entered:
            raise RuntimeError("UnitOfWork 不能重复进入")
        self._entered = True
        self._session = self._session_factory()
        self.events = PGRiskEventRepository(self._session)
        self.history = PGEventHistoryRepository(self._session)
        self.commands = PGCommandLogRepository(self._session)
        self.receipts = PGEventGenerationReceiptRepository(self._session)
        self.tasks = PGClinicalTaskRepository(self._session)
        self.notifications = PGInAppNotificationRepository(self._session)
        self._committed = False
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        try:
            if exc_type is not None and not self._committed:
                await self.rollback()
        finally:
            if self._session is not None:
                await self._session.close()
                self._session = None


class PGFullUnitOfWorkFactory:
    """Factory that creates PGFullUnitOfWork instances."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    def __call__(self) -> PGFullUnitOfWork:
        return PGFullUnitOfWork(self._session_factory)
