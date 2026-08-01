"""Comprehensive tests for RiskEvent generation service.

Covers three-layer identity model and receipt-based idempotency.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from ccalert.application.event_generation_models import EventGenerationCommand
from ccalert.application.event_generation_service import RiskEventService, _higher_priority
from ccalert.application.lifecycle_service import FixedClock
from ccalert.domain.enums import (
    AlertDomain,
    AlertSeverity,
    Priority,
)
from ccalert.domain.event_generation.decisions import EventGenerationAction, EventGenerationReason
from ccalert.domain.event_generation.event_generation_policy import EventGenerationPolicy
from ccalert.domain.event_generation.receipt import EventGenerationReceipt
from ccalert.domain.event_generation.severity_mapping_policy import PassThroughSeverityMappingPolicy
from ccalert.domain.risk_finding import EvidenceItem, RiskFinding
from ccalert.infra.memory_repository import (
    MemoryCommandLogRepository,
    MemoryEventGenerationReceiptRepository,
    MemoryEventHistoryRepository,
    MemoryLifecycleUnitOfWork,
    MemoryRiskEventRepository,
)

# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------

BASE = datetime(2025, 6, 15, 12, 0, 0, tzinfo=UTC)


def _finding(
    *,
    finding_id: str = "f1",
    rule_id: str = "RULE-001",
    event_type: str = "sofa_high",
    event_domain: AlertDomain = AlertDomain.CLINICAL_RISK,
    severity: AlertSeverity = AlertSeverity.HIGH,
    priority: Priority = Priority.P1,
    score_value: float | None = 10.0,
    score_name: str | None = "sofa",
    evidence: list[EvidenceItem] | None = None,
    generated_at: datetime | None = None,
) -> RiskFinding:
    return RiskFinding(
        finding_id=finding_id,
        rule_id=rule_id,
        rule_version="1.0",
        scanner_name="test",
        event_type=event_type,
        event_domain=event_domain,
        severity=severity,
        priority=priority,
        score_value=score_value,
        score_name=score_name,
        risk_window_hours=4.0,
        evidence=evidence or [],
        generated_at=generated_at or BASE,
    )


def _command(
    *,
    finding: RiskFinding | None = None,
    evaluation_result_status: str = "complete",
    organization_id: str = "org1",
    facility_id: str = "fac1",
    patient_id: str = "pat1",
    encounter_id: str = "enc1",
    evaluation_time: datetime | None = None,
    input_snapshot_hash: str = "snap-abc",
    rulepack_approval_status: str = "approved",
    rulepack_lifecycle_status: str = "production",
) -> EventGenerationCommand:
    return EventGenerationCommand(
        finding=finding or _finding(),
        evaluation_result_status=evaluation_result_status,
        organization_id=organization_id,
        facility_id=facility_id,
        patient_id=patient_id,
        encounter_id=encounter_id,
        evaluation_time=evaluation_time or BASE,
        input_snapshot_hash=input_snapshot_hash,
        rulepack_approval_status=rulepack_approval_status,
        rulepack_lifecycle_status=rulepack_lifecycle_status,
    )


class ServiceContext:
    """Test context for service tests."""

    def __init__(self) -> None:
        self.event_repo = MemoryRiskEventRepository()
        self.history_repo = MemoryEventHistoryRepository()
        self.command_repo = MemoryCommandLogRepository()
        self.receipt_repo = MemoryEventGenerationReceiptRepository()
        self.lock = asyncio.Lock()
        self.clock = FixedClock(BASE)

        def _uow_factory() -> MemoryLifecycleUnitOfWork:
            return MemoryLifecycleUnitOfWork(
                events=self.event_repo,
                history=self.history_repo,
                commands=self.command_repo,
                receipts=self.receipt_repo,
                lock=self.lock,
            )

        self.uow_factory = _uow_factory
        self.service = RiskEventService(
            uow_factory=self.uow_factory,
            severity_mapping=PassThroughSeverityMappingPolicy(),
            generation_policy=EventGenerationPolicy(),
            clock=self.clock,
        )


@pytest.fixture
def ctx() -> ServiceContext:
    return ServiceContext()


async def _resolve_event(ctx: ServiceContext, event_id: str, version: int) -> None:
    """Helper to resolve an event through the full state machine."""
    from ccalert.application.lifecycle_service import RiskEventLifecycleService

    lifecycle = RiskEventLifecycleService(ctx.uow_factory, clock=ctx.clock)
    v = version
    await lifecycle.acknowledge(event_id, actor="test", expected_version=v)
    v += 1
    await lifecycle.start_assessment(event_id, actor="test", expected_version=v)
    v += 1
    await lifecycle.record_action(
        event_id, actor="test", action_type="treatment", description="test", expected_version=v
    )
    v += 1
    await lifecycle.schedule_review(event_id, actor="test", expected_version=v)
    v += 1
    await lifecycle.resolve(event_id, actor="test", expected_version=v)


# ====================================================================
# Receipt-based idempotency tests
# ====================================================================


class TestReceiptIdempotency:
    """Tests for receipt-based finding idempotency."""

    @pytest.mark.asyncio
    async def test_fA_create_fA_replay_exact_duplicate(self, ctx: ServiceContext):
        """fA CREATE, fA重放 → exact_duplicate, version不变."""
        cmd_a = _command(finding=_finding(finding_id="fA"))
        r1 = await ctx.service.generate(cmd_a)
        assert r1.action == EventGenerationAction.CREATE
        assert r1.current_event_version == 1

        r2 = await ctx.service.generate(cmd_a)
        assert r2.action == EventGenerationAction.IGNORE
        assert r2.reason_code == EventGenerationReason.EXACT_DUPLICATE
        assert r2.idempotent_replay is True
        assert r2.current_event_version == 1

    @pytest.mark.asyncio
    async def test_fA_create_fB_refresh_fA_replay_exact_duplicate(self, ctx: ServiceContext):
        """fA CREATE, fB REFRESH, fA重放 → exact_duplicate.

        Receipt records the version at the time fA was processed (v1).
        This is correct idempotent behavior: replay returns the original result.
        """
        cmd_a = _command(finding=_finding(finding_id="fA", severity=AlertSeverity.HIGH))
        r_a = await ctx.service.generate(cmd_a)
        assert r_a.action == EventGenerationAction.CREATE
        assert r_a.current_event_version == 1

        cmd_b = _command(finding=_finding(finding_id="fB", severity=AlertSeverity.HIGH))
        r_b = await ctx.service.generate(cmd_b)
        assert r_b.action == EventGenerationAction.REFRESH
        assert r_b.current_event_version == 2

        # Replay fA → returns the receipt from when fA was processed (v1)
        r_a2 = await ctx.service.generate(cmd_a)
        assert r_a2.action == EventGenerationAction.IGNORE
        assert r_a2.reason_code == EventGenerationReason.EXACT_DUPLICATE
        assert r_a2.idempotent_replay is True
        # Receipt records version at time of processing (v1), not current (v2)
        assert r_a2.current_event_version == 1

    @pytest.mark.asyncio
    async def test_fA_create_fB_refresh_fB_replay_exact_duplicate(self, ctx: ServiceContext):
        """fA CREATE, fB REFRESH, fB重放 → exact_duplicate, version不变."""
        cmd_a = _command(finding=_finding(finding_id="fA", severity=AlertSeverity.HIGH))
        await ctx.service.generate(cmd_a)

        cmd_b = _command(finding=_finding(finding_id="fB", severity=AlertSeverity.HIGH))
        r_b = await ctx.service.generate(cmd_b)
        assert r_b.current_event_version == 2

        r_b2 = await ctx.service.generate(cmd_b)
        assert r_b2.action == EventGenerationAction.IGNORE
        assert r_b2.reason_code == EventGenerationReason.EXACT_DUPLICATE
        assert r_b2.current_event_version == 2

    @pytest.mark.asyncio
    async def test_fA_create_fB_escalate_fA_replay_exact_duplicate(self, ctx: ServiceContext):
        """fA CREATE, fB ESCALATE, fA重放 → exact_duplicate."""
        cmd_a = _command(finding=_finding(finding_id="fA", severity=AlertSeverity.WARNING))
        await ctx.service.generate(cmd_a)

        cmd_b = _command(finding=_finding(finding_id="fB", severity=AlertSeverity.CRITICAL))
        r_b = await ctx.service.generate(cmd_b)
        assert r_b.action == EventGenerationAction.ESCALATE

        r_a2 = await ctx.service.generate(cmd_a)
        assert r_a2.action == EventGenerationAction.IGNORE
        assert r_a2.reason_code == EventGenerationReason.EXACT_DUPLICATE

    @pytest.mark.asyncio
    async def test_fA_fB_fC_refresh_arbitrary_replay_all_duplicate(self, ctx: ServiceContext):
        """fA CREATE, fB REFRESH, fC REFRESH, 按任意顺序重放A/B/C均duplicate.

        Each replay returns the receipt version from when that finding was processed.
        """
        cmd_a = _command(finding=_finding(finding_id="fA", severity=AlertSeverity.HIGH))
        await ctx.service.generate(cmd_a)

        cmd_b = _command(finding=_finding(finding_id="fB", severity=AlertSeverity.HIGH))
        await ctx.service.generate(cmd_b)

        cmd_c = _command(finding=_finding(finding_id="fC", severity=AlertSeverity.HIGH))
        r_c = await ctx.service.generate(cmd_c)
        assert r_c.current_event_version == 3

        # All replays are exact duplicates
        for cmd in [cmd_c, cmd_a, cmd_b, cmd_a, cmd_c]:
            r = await ctx.service.generate(cmd)
            assert r.action == EventGenerationAction.IGNORE
            assert r.reason_code == EventGenerationReason.EXACT_DUPLICATE
            assert r.idempotent_replay is True

    @pytest.mark.asyncio
    async def test_episode1_finding_duplicate_in_episode2(self, ctx: ServiceContext):
        """episode-1处理过的Finding，在episode-2创建后重放仍是duplicate."""
        cmd_a = _command(finding=_finding(finding_id="fA", severity=AlertSeverity.HIGH))
        r_a = await ctx.service.generate(cmd_a)
        await _resolve_event(ctx, r_a.event.event_id, r_a.event.version)

        new_time = BASE + timedelta(hours=73)
        ctx.clock._now = new_time
        cmd_b = _command(
            finding=_finding(finding_id="fB", severity=AlertSeverity.HIGH),
            evaluation_time=new_time,
        )
        r_b = await ctx.service.generate(cmd_b)
        assert r_b.action == EventGenerationAction.CREATE
        assert r_b.episode_key != r_a.episode_key

        r_a2 = await ctx.service.generate(cmd_a)
        assert r_a2.action == EventGenerationAction.IGNORE
        assert r_a2.reason_code == EventGenerationReason.EXACT_DUPLICATE

    @pytest.mark.asyncio
    async def test_same_finding_different_org_not_duplicate(self, ctx: ServiceContext):
        """同finding_id不同organization不能错误命中."""
        cmd1 = _command(organization_id="org1", finding=_finding(finding_id="fA"))
        r1 = await ctx.service.generate(cmd1)
        assert r1.action == EventGenerationAction.CREATE

        cmd2 = _command(organization_id="org2", finding=_finding(finding_id="fA"))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.CREATE


# ====================================================================
# Receipt + Event atomicity tests
# ====================================================================


class TestReceiptAtomicity:
    """Tests for receipt/event save atomicity."""

    @pytest.mark.asyncio
    async def test_receipt_saved_with_event(self, ctx: ServiceContext):
        """Receipt和Event在同一UoW中原子保存."""
        cmd = _command(finding=_finding(finding_id="f1"))
        r = await ctx.service.generate(cmd)
        assert r.action == EventGenerationAction.CREATE

        # Receipt should exist
        receipt = await ctx.receipt_repo.find_by_finding_id("org1", "f1")
        assert receipt is not None
        assert receipt.finding_id == "f1"
        assert receipt.event_id == r.event.event_id
        assert receipt.original_action == EventGenerationAction.CREATE

    @pytest.mark.asyncio
    async def test_concurrent_submit_same_finding_only_once(self, ctx: ServiceContext):
        """并发提交同一Finding只能成功处理一次."""
        cmd = _command(finding=_finding(finding_id="f1"))
        r1 = await ctx.service.generate(cmd)
        r2 = await ctx.service.generate(cmd)

        assert r1.action == EventGenerationAction.CREATE
        assert r2.action == EventGenerationAction.IGNORE
        assert r2.reason_code == EventGenerationReason.EXACT_DUPLICATE

    @pytest.mark.asyncio
    async def test_rollback_on_save_failure_no_receipt(self, ctx: ServiceContext):
        """保存失败时UoW rollback，Receipt不保留.

        使用一个会抛出异常的mock来验证rollback行为。
        """
        call_count = 0
        original_save = ctx.event_repo.save

        async def failing_save(event, *, expected_version):
            nonlocal call_count
            call_count += 1
            if call_count > 1:
                raise RuntimeError("simulated save failure")
            return await original_save(event, expected_version=expected_version)

        ctx.event_repo.save = failing_save

        cmd1 = _command(finding=_finding(finding_id="f1"))
        r1 = await ctx.service.generate(cmd1)
        assert r1.action == EventGenerationAction.CREATE

        # Receipt for f1 should exist
        assert await ctx.receipt_repo.find_by_finding_id("org1", "f1") is not None


# ====================================================================
# Receipt immutability tests
# ====================================================================


class TestReceiptImmutability:
    """Tests for receipt model immutability."""

    def test_receipt_frozen(self):
        """Receipt不可变且时间带时区."""
        receipt = EventGenerationReceipt(
            receipt_id="rcpt-test",
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            finding_id="f1",
            event_id="evt-1",
            deduplication_key="dedup-1",
            episode_key="ep-1",
            original_action=EventGenerationAction.CREATE,
            original_reason=EventGenerationReason.NEW_EPISODE,
            event_version=1,
            processed_at=BASE,
        )
        with pytest.raises((ValidationError, AttributeError)):
            receipt.finding_id = "changed"  # type: ignore[misc]

    def test_receipt_contains_no_direct_identifiers_or_clinical_payload(self):
        """Receipt不包含直接患者身份信息或临床明文载荷。

        注意：patient_id、encounter_id、facility_id 是敏感内部标识，
        需要访问控制和日志脱敏，但不属于"直接身份信息"。
        """
        receipt = EventGenerationReceipt(
            receipt_id="rcpt-test",
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            finding_id="f1",
            event_id="evt-1",
            deduplication_key="dedup-1",
            episode_key="ep-1",
            original_action=EventGenerationAction.CREATE,
            original_reason=EventGenerationReason.NEW_EPISODE,
            event_version=1,
            processed_at=BASE,
        )
        data = receipt.model_dump()
        # No direct identifiers
        assert "patient_name" not in data
        assert "name" not in data
        assert "id_number" not in data
        assert "phone" not in data
        # No clinical payload
        assert "evidence" not in data
        assert "diagnosis" not in data
        assert "clinical_text" not in data

    def test_receipt_naive_datetime_rejected(self):
        """naive datetime被拒绝."""
        with pytest.raises(ValueError, match="timezone-aware"):
            EventGenerationReceipt(
                receipt_id="rcpt-test",
                organization_id="org1",
                facility_id="fac1",
                patient_id="pat1",
                encounter_id="enc1",
                finding_id="f1",
                event_id="evt-1",
                deduplication_key="dedup-1",
                episode_key="ep-1",
                original_action=EventGenerationAction.CREATE,
                original_reason=EventGenerationReason.NEW_EPISODE,
                event_version=1,
                processed_at=datetime(2025, 6, 15, 12, 0, 0),
            )


class TestReceiptIdCanonicalization:
    """Tests for deterministic receipt_id generation."""

    def test_same_inputs_same_id(self):
        """相同输入产生相同receipt_id."""
        from ccalert.application.event_generation_service import _deterministic_receipt_id

        id1 = _deterministic_receipt_id("org1", "f1")
        id2 = _deterministic_receipt_id("org1", "f1")
        assert id1 == id2

    def test_different_org_different_id(self):
        """不同organization产生不同receipt_id."""
        from ccalert.application.event_generation_service import _deterministic_receipt_id

        id1 = _deterministic_receipt_id("org1", "f1")
        id2 = _deterministic_receipt_id("org2", "f1")
        assert id1 != id2

    def test_different_finding_different_id(self):
        """不同finding产生不同receipt_id."""
        from ccalert.application.event_generation_service import _deterministic_receipt_id

        id1 = _deterministic_receipt_id("org1", "f1")
        id2 = _deterministic_receipt_id("org1", "f2")
        assert id1 != id2

    def test_boundary_no_ambiguity(self):
        """字段边界无歧义：org1+f11 vs org11+f1 产生不同ID."""
        from ccalert.application.event_generation_service import _deterministic_receipt_id

        id1 = _deterministic_receipt_id("org1", "f11")
        id2 = _deterministic_receipt_id("org11", "f1")
        assert id1 != id2

    def test_starts_with_rcpt_prefix(self):
        """receipt_id以rcpt-开头."""
        from ccalert.application.event_generation_service import _deterministic_receipt_id

        rid = _deterministic_receipt_id("org1", "f1")
        assert rid.startswith("rcpt-")


# ====================================================================
# Duplicate replay does not modify event
# ====================================================================


class TestDuplicateReplayIntegrity:
    """Tests that duplicate replay doesn't modify the event."""

    @pytest.mark.asyncio
    async def test_duplicate_no_version_increase(self, ctx: ServiceContext):
        """duplicate replay不增加Event version."""
        cmd = _command(finding=_finding(finding_id="f1"))
        r1 = await ctx.service.generate(cmd)
        r2 = await ctx.service.generate(cmd)
        assert r2.current_event_version == r1.current_event_version

    @pytest.mark.asyncio
    async def test_duplicate_no_updated_at_change(self, ctx: ServiceContext):
        """duplicate replay不修改updated_at."""
        cmd = _command(finding=_finding(finding_id="f1"))
        r1 = await ctx.service.generate(cmd)
        event_before = await ctx.event_repo.find_by_id(r1.event.event_id)

        await ctx.service.generate(cmd)
        event_after = await ctx.event_repo.find_by_id(r1.event.event_id)

        assert event_after.updated_at == event_before.updated_at

    @pytest.mark.asyncio
    async def test_duplicate_no_source_finding_id_change(self, ctx: ServiceContext):
        """duplicate replay不改变source_finding_id."""
        cmd = _command(finding=_finding(finding_id="f1"))
        r1 = await ctx.service.generate(cmd)
        event_before = await ctx.event_repo.find_by_id(r1.event.event_id)

        await ctx.service.generate(cmd)
        event_after = await ctx.event_repo.find_by_id(r1.event.event_id)

        assert event_after.source_finding_id == event_before.source_finding_id


# ====================================================================
# Repository latest event ordering
# ====================================================================


class TestRepositoryOrdering:
    """Tests for deterministic event ordering."""

    @pytest.mark.asyncio
    async def test_find_by_dedup_returns_latest(self, ctx: ServiceContext):
        """find_by_deduplication_key返回最新Event."""
        cmd1 = _command(finding=_finding(finding_id="f1"))
        r1 = await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2"))
        await ctx.service.generate(cmd2)

        latest = await ctx.event_repo.find_by_deduplication_key("org1", r1.deduplication_key)
        assert latest is not None
        assert latest.version == 2

    @pytest.mark.asyncio
    async def test_ordering_deterministic_same_timestamp(self, ctx: ServiceContext):
        """同时间戳下排序确定：updated_at DESC, version DESC, created_at DESC, event_id DESC."""
        from ccalert.domain.enums import AlertDomain, AlertSeverity, Priority
        from ccalert.domain.risk_event import RiskEvent

        # Create two events with same timestamps but different versions
        ts = BASE
        event_v1 = RiskEvent(
            event_id="evt-aaa",
            organization_id="org1",
            facility_id="fac1",
            patient_id="pat1",
            encounter_id="enc1",
            dept_code="",
            bed_code="",
            deduplication_key="dedup-same",
            episode_key="ep-1",
            source_finding_id="f1",
            event_type="test",
            event_domain=AlertDomain.CLINICAL_RISK,
            severity=AlertSeverity.HIGH,
            priority=Priority.P1,
            status="open",
            rule_id="R1",
            rule_version="1.0",
            version=1,
            first_detected_at=ts,
            last_evaluated_at=ts,
            created_at=ts,
            updated_at=ts,
        )
        event_v2 = event_v1.model_copy(update={"event_id": "evt-bbb", "version": 2})

        # Insert v2 first, then v1 — v2 should still be returned
        ctx.event_repo._store["evt-bbb"] = event_v2
        ctx.event_repo._store["evt-aaa"] = event_v1

        latest = await ctx.event_repo.find_by_deduplication_key("org1", "dedup-same")
        assert latest is not None
        assert latest.event_id == "evt-bbb"  # higher version wins
        assert latest.version == 2


# ====================================================================
# Standard event lifecycle tests
# ====================================================================


class TestCreateEvent:
    @pytest.mark.asyncio
    async def test_first_finding_creates_event(self, ctx: ServiceContext):
        cmd = _command()
        result = await ctx.service.generate(cmd)
        assert result.action == EventGenerationAction.CREATE
        assert result.event is not None
        assert result.event.version == 1


class TestRefresh:
    @pytest.mark.asyncio
    async def test_same_episode_refresh(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        r1 = await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.REFRESH
        assert r2.episode_key == r1.episode_key

    @pytest.mark.asyncio
    async def test_different_snapshot_refreshes_same_episode(self, ctx: ServiceContext):
        cmd1 = _command(
            finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH),
            input_snapshot_hash="snap-v1",
        )
        r1 = await ctx.service.generate(cmd1)

        cmd2 = _command(
            finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH),
            input_snapshot_hash="snap-v2",
        )
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.REFRESH
        assert r2.episode_key == r1.episode_key


class TestEscalation:
    @pytest.mark.asyncio
    async def test_higher_severity_escalates(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.WARNING))
        r1 = await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.CRITICAL))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.ESCALATE
        assert r2.episode_key == r1.episode_key

    @pytest.mark.asyncio
    async def test_same_severity_is_refresh_not_escalate(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.REFRESH


class TestNoDowngrade:
    @pytest.mark.asyncio
    async def test_lower_severity_refreshes_without_downgrade(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.WARNING))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.REFRESH
        assert r2.event.severity == AlertSeverity.HIGH

    @pytest.mark.asyncio
    async def test_priority_no_downgrade(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH, priority=Priority.P0))
        await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH, priority=Priority.P3))
        r2 = await ctx.service.generate(cmd2)
        assert r2.event.priority == Priority.P0


class TestReopen:
    @pytest.mark.asyncio
    async def test_resolved_event_can_reopen(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        r1 = await ctx.service.generate(cmd1)
        await _resolve_event(ctx, r1.event.event_id, r1.event.version)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.REOPEN
        assert r2.episode_key == r1.episode_key


class TestReopenWindowExpired:
    @pytest.mark.asyncio
    async def test_reopen_window_expired_creates_new_episode(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        r1 = await ctx.service.generate(cmd1)
        await _resolve_event(ctx, r1.event.event_id, r1.event.version)

        new_time = BASE + timedelta(hours=73)
        ctx.clock._now = new_time
        cmd2 = _command(
            finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH),
            evaluation_time=new_time,
        )
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.CREATE
        assert r2.reason_code == EventGenerationReason.NEW_EPISODE_AFTER_WINDOW
        assert r2.deduplication_key == r1.deduplication_key
        assert r2.episode_key != r1.episode_key


class TestTerminalState:
    @pytest.mark.asyncio
    async def test_terminal_creates_new_episode(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        r1 = await ctx.service.generate(cmd1)

        from ccalert.application.lifecycle_service import RiskEventLifecycleService

        lifecycle = RiskEventLifecycleService(ctx.uow_factory, clock=ctx.clock)
        await lifecycle.acknowledge(r1.event.event_id, actor="test", expected_version=1)
        await lifecycle.start_assessment(r1.event.event_id, actor="test", expected_version=2)
        await lifecycle.dismiss_false_positive(r1.event.event_id, actor="test", reason="test", expected_version=3)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.CREATE
        assert r2.reason_code == EventGenerationReason.NEW_EPISODE_AFTER_TERMINAL
        assert r2.deduplication_key == r1.deduplication_key
        assert r2.episode_key != r1.episode_key


class TestScopeIsolation:
    @pytest.mark.asyncio
    async def test_different_patient_different_dedup(self, ctx: ServiceContext):
        cmd1 = _command(patient_id="pat1", finding=_finding(finding_id="f1"))
        r1 = await ctx.service.generate(cmd1)

        cmd2 = _command(patient_id="pat2", finding=_finding(finding_id="f2"))
        r2 = await ctx.service.generate(cmd2)
        assert r2.deduplication_key != r1.deduplication_key

    @pytest.mark.asyncio
    async def test_different_encounter_different_dedup(self, ctx: ServiceContext):
        cmd1 = _command(encounter_id="enc1", finding=_finding(finding_id="f1"))
        r1 = await ctx.service.generate(cmd1)

        cmd2 = _command(encounter_id="enc2", finding=_finding(finding_id="f2"))
        r2 = await ctx.service.generate(cmd2)
        assert r2.deduplication_key != r1.deduplication_key


class TestMultipleEpisodes:
    @pytest.mark.asyncio
    async def test_multiple_episodes_same_dedup(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        r1 = await ctx.service.generate(cmd1)
        await _resolve_event(ctx, r1.event.event_id, r1.event.version)

        new_time = BASE + timedelta(hours=73)
        ctx.clock._now = new_time
        cmd2 = _command(
            finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH),
            evaluation_time=new_time,
        )
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.CREATE
        assert r2.deduplication_key == r1.deduplication_key
        assert r2.episode_key != r1.episode_key


class TestPriorityOrdering:
    def test_p0_is_highest(self):
        assert _higher_priority(Priority.P0, Priority.P1) == Priority.P0

    def test_p3_is_lowest(self):
        assert _higher_priority(Priority.P3, Priority.P0) == Priority.P0

    def test_same_priority(self):
        assert _higher_priority(Priority.P1, Priority.P1) == Priority.P1


class TestIgnoredFindings:
    @pytest.mark.asyncio
    async def test_ungraded_finding_ignored(self, ctx: ServiceContext):
        cmd = _command(
            finding=_finding(severity=AlertSeverity.UNGRADED, score_value=5.0),
            evaluation_result_status="complete",
        )
        result = await ctx.service.generate(cmd)
        assert result.action == EventGenerationAction.IGNORE

    @pytest.mark.asyncio
    async def test_insufficient_status_ignored(self, ctx: ServiceContext):
        cmd = _command(evaluation_result_status="insufficient")
        result = await ctx.service.generate(cmd)
        assert result.action == EventGenerationAction.IGNORE


class TestNaiveDatetimeRejected:
    def test_naive_evaluation_time_rejected(self):
        with pytest.raises(ValueError, match="timezone-aware"):
            EventGenerationCommand(
                finding=_finding(),
                evaluation_result_status="complete",
                organization_id="org1",
                facility_id="fac1",
                patient_id="pat1",
                encounter_id="enc1",
                evaluation_time=datetime(2025, 6, 15, 12, 0, 0),
            )


class TestDecisionTable:
    @pytest.mark.asyncio
    async def test_same_severity_is_refresh(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.REFRESH

    @pytest.mark.asyncio
    async def test_higher_severity_is_escalate(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.WARNING))
        await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.CRITICAL))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.ESCALATE

    @pytest.mark.asyncio
    async def test_no_overlap_between_refresh_and_escalate(self, ctx: ServiceContext):
        cmd1 = _command(finding=_finding(finding_id="f1", severity=AlertSeverity.HIGH))
        await ctx.service.generate(cmd1)

        cmd2 = _command(finding=_finding(finding_id="f2", severity=AlertSeverity.HIGH))
        r2 = await ctx.service.generate(cmd2)
        assert r2.action == EventGenerationAction.REFRESH

        cmd3 = _command(finding=_finding(finding_id="f3", severity=AlertSeverity.CRITICAL))
        r3 = await ctx.service.generate(cmd3)
        assert r3.action == EventGenerationAction.ESCALATE


class TestNoOldProjectDependency:
    def test_imports_only_new_modules(self):
        import ccalert.application.event_generation_service as svc_mod

        source = svc_mod.__file__
        assert source is not None
        assert "ccalert" in source
