"""AlertStateMachine 测试。"""

import pytest

from ccalert.domain.alert_state_machine import (
    TERMINAL_STATES,
    VALID_TRANSITIONS,
    AlertStateMachine,
    InvalidTransitionError,
)
from ccalert.domain.enums import RiskEventStatus

S = RiskEventStatus


class TestValidTransitions:
    def test_open_to_acknowledged(self):
        AlertStateMachine.validate_transition(S.OPEN, S.ACKNOWLEDGED)

    def test_open_to_cancelled(self):
        AlertStateMachine.validate_transition(S.OPEN, S.CANCELLED_DATA_ERROR)

    def test_acknowledged_to_assessing(self):
        AlertStateMachine.validate_transition(S.ACKNOWLEDGED, S.ASSESSING)

    def test_assessing_to_action(self):
        AlertStateMachine.validate_transition(S.ASSESSING, S.ACTION_IN_PROGRESS)

    def test_assessing_to_dismissed(self):
        AlertStateMachine.validate_transition(S.ASSESSING, S.DISMISSED_FALSE_POSITIVE)

    def test_action_to_pending_review(self):
        AlertStateMachine.validate_transition(S.ACTION_IN_PROGRESS, S.PENDING_REVIEW)

    def test_pending_review_to_resolved(self):
        AlertStateMachine.validate_transition(S.PENDING_REVIEW, S.RESOLVED)

    def test_resolved_to_open_reopen(self):
        """RESOLVED → OPEN 是合法的 reopen 路径。"""
        AlertStateMachine.validate_transition(S.RESOLVED, S.OPEN)


class TestInvalidTransitions:
    def test_open_to_resolved_rejected(self):
        with pytest.raises(InvalidTransitionError):
            AlertStateMachine.validate_transition(S.OPEN, S.RESOLVED)

    def test_open_to_assessing_rejected(self):
        with pytest.raises(InvalidTransitionError):
            AlertStateMachine.validate_transition(S.OPEN, S.ASSESSING)

    def test_resolved_to_acknowledged_rejected(self):
        with pytest.raises(InvalidTransitionError):
            AlertStateMachine.validate_transition(S.RESOLVED, S.ACKNOWLEDGED)

    def test_dismissed_is_terminal(self):
        with pytest.raises(InvalidTransitionError):
            AlertStateMachine.validate_transition(S.DISMISSED_FALSE_POSITIVE, S.OPEN)

    def test_cancelled_is_terminal(self):
        with pytest.raises(InvalidTransitionError):
            AlertStateMachine.validate_transition(S.CANCELLED_DATA_ERROR, S.OPEN)


class TestTerminalStates:
    def test_absolute_terminal_states(self):
        """DISMISSED_FALSE_POSITIVE 和 CANCELLED_DATA_ERROR 是绝对终态。"""
        assert S.DISMISSED_FALSE_POSITIVE in TERMINAL_STATES
        assert S.CANCELLED_DATA_ERROR in TERMINAL_STATES

    def test_resolved_not_in_absolute_terminal(self):
        """RESOLVED 是关闭状态但不是绝对终态（可 reopen）。"""
        assert S.RESOLVED not in TERMINAL_STATES

    def test_dismissed_is_terminal(self):
        assert AlertStateMachine.is_terminal(S.DISMISSED_FALSE_POSITIVE)

    def test_cancelled_is_terminal(self):
        assert AlertStateMachine.is_terminal(S.CANCELLED_DATA_ERROR)

    def test_resolved_is_not_absolute_terminal(self):
        assert not AlertStateMachine.is_terminal(S.RESOLVED)

    def test_open_is_not_terminal(self):
        assert not AlertStateMachine.is_terminal(S.OPEN)


class TestAllowedTransitions:
    def test_open_allowed(self):
        allowed = AlertStateMachine.allowed_transitions(S.OPEN)
        assert S.ACKNOWLEDGED in allowed
        assert S.CANCELLED_DATA_ERROR in allowed
        assert S.RESOLVED not in allowed

    def test_resolved_allows_reopen(self):
        allowed = AlertStateMachine.allowed_transitions(S.RESOLVED)
        assert S.OPEN in allowed

    def test_dismissed_allows_nothing(self):
        allowed = AlertStateMachine.allowed_transitions(S.DISMISSED_FALSE_POSITIVE)
        assert len(allowed) == 0


class TestEveryStateHasEntry:
    def test_all_states_in_transitions_table(self):
        for status in S:
            assert status in VALID_TRANSITIONS, f"{status} missing from VALID_TRANSITIONS"
