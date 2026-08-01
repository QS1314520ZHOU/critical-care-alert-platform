"""Event generation decisions: action and reason enums."""

from __future__ import annotations

from enum import StrEnum


class EventGenerationAction(StrEnum):
    """Action taken when generating a RiskEvent from a RiskFinding."""

    CREATE = "create"
    REFRESH = "refresh"
    ESCALATE = "escalate"
    REOPEN = "reopen"
    IGNORE = "ignore"


class EventGenerationReason(StrEnum):
    """Machine-readable reason code for the generation decision."""

    # CREATE reasons
    NEW_EPISODE = "new_episode"
    NEW_EPISODE_AFTER_WINDOW = "new_episode_after_reopen_window"
    NEW_EPISODE_AFTER_TERMINAL = "new_episode_after_terminal_event"

    # Idempotent replay
    EXACT_DUPLICATE = "exact_duplicate"

    # REFRESH reasons
    EXISTING_OPEN_EVENT_REFRESHED = "existing_open_event_refreshed"
    REFRESHED_WITHOUT_DOWNGRADE = "refreshed_without_downgrade"

    # ESCALATE reasons
    SEVERITY_ESCALATED = "severity_escalated"

    # REOPEN reasons
    RESOLVED_EVENT_REOPENED = "resolved_event_reopened"

    # IGNORE reasons
    UNGRADED_FINDING = "ungraded_finding"
    INSUFFICIENT_SCORE = "insufficient_score"
    BLOCKED_BY_DATA_QUALITY = "blocked_by_data_quality"
    SCOPE_MISMATCH = "scope_mismatch"
    STALE_FINDING = "stale_finding"
    UNSUPPORTED_FINDING_TYPE = "unsupported_finding_type"
    LOWER_SEVERITY_NO_DOWNGRADE = "lower_severity_no_downgrade"
    OPTIMISTIC_LOCK_CONFLICT = "optimistic_lock_conflict"
    MISSING_SEVERITY_MAPPING = "missing_severity_mapping"
    TOTAL_SCORE_NONE = "total_score_none"
    RESULT_STATUS_NOT_ALLOWED = "result_status_not_allowed"
    REOPEN_WINDOW_EXPIRED = "reopen_window_expired"
    RULEPACK_NOT_APPROVED = "rulepack_not_approved"
    TERMINAL_EVENT_NOT_REOPENABLE = "terminal_event_not_reopenable"
