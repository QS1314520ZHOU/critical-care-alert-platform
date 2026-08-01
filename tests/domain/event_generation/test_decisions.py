"""Tests for event generation decisions."""

from ccalert.domain.event_generation.decisions import EventGenerationAction, EventGenerationReason


class TestEventGenerationAction:
    def test_all_actions_present(self):
        assert set(EventGenerationAction) == {
            EventGenerationAction.CREATE,
            EventGenerationAction.REFRESH,
            EventGenerationAction.ESCALATE,
            EventGenerationAction.REOPEN,
            EventGenerationAction.IGNORE,
        }

    def test_action_values_are_strings(self):
        for action in EventGenerationAction:
            assert isinstance(action.value, str)
            assert action.value == action.name.lower()


class TestEventGenerationReason:
    def test_create_reasons(self):
        assert EventGenerationReason.NEW_EPISODE.value == "new_episode"

    def test_idempotent_reasons(self):
        assert EventGenerationReason.EXACT_DUPLICATE.value == "exact_duplicate"

    def test_refresh_reasons(self):
        assert EventGenerationReason.EXISTING_OPEN_EVENT_REFRESHED.value == "existing_open_event_refreshed"

    def test_escalate_reasons(self):
        assert EventGenerationReason.SEVERITY_ESCALATED.value == "severity_escalated"

    def test_reopen_reasons(self):
        assert EventGenerationReason.RESOLVED_EVENT_REOPENED.value == "resolved_event_reopened"

    def test_ignore_reasons_covered(self):
        ignore_reasons = [
            "ungraded_finding",
            "insufficient_score",
            "blocked_by_data_quality",
            "scope_mismatch",
            "stale_finding",
            "unsupported_finding_type",
            "lower_severity_no_downgrade",
            "optimistic_lock_conflict",
            "missing_severity_mapping",
            "total_score_none",
            "result_status_not_allowed",
            "reopen_window_expired",
            "rulepack_not_approved",
        ]
        for reason_name in ignore_reasons:
            reason = EventGenerationReason(reason_name)
            assert reason.value == reason_name

    def test_reason_values_are_machine_readable(self):
        """All reason codes must be snake_case and machine-readable."""
        for reason in EventGenerationReason:
            assert reason.value == reason.value.lower()
            assert " " not in reason.value
            assert reason.value.isidentifier() or "_" in reason.value
