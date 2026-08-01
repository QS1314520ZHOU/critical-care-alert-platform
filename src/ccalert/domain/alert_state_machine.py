"""告警状态机：校验 RiskEvent 合法状态转换。"""

from __future__ import annotations

from .enums import RiskEventStatus


class InvalidTransitionError(Exception):
    """非法状态转换。"""

    def __init__(self, current: RiskEventStatus, target: RiskEventStatus) -> None:
        self.current = current
        self.target = target
        super().__init__(f"非法状态转换: {current.value} → {target.value}")


# 绝对终态集合（不可转换到任何其他状态）
# RESOLVED 不在其中，因为可以通过 reopen 命令重新开启
ABSOLUTE_TERMINAL_STATES: frozenset[RiskEventStatus] = frozenset(
    {
        RiskEventStatus.DISMISSED_FALSE_POSITIVE,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    }
)

# 向后兼容别名
TERMINAL_STATES = ABSOLUTE_TERMINAL_STATES

# 合法转换表
VALID_TRANSITIONS: dict[RiskEventStatus, set[RiskEventStatus]] = {
    RiskEventStatus.OPEN: {
        RiskEventStatus.ACKNOWLEDGED,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    },
    RiskEventStatus.ACKNOWLEDGED: {
        RiskEventStatus.ASSESSING,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    },
    RiskEventStatus.ASSESSING: {
        RiskEventStatus.ACTION_IN_PROGRESS,
        RiskEventStatus.DISMISSED_FALSE_POSITIVE,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    },
    RiskEventStatus.ACTION_IN_PROGRESS: {
        RiskEventStatus.PENDING_REVIEW,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    },
    RiskEventStatus.PENDING_REVIEW: {
        RiskEventStatus.RESOLVED,
        RiskEventStatus.CANCELLED_DATA_ERROR,
    },
    # RESOLVED 是关闭状态，允许 reopen → OPEN
    RiskEventStatus.RESOLVED: {
        RiskEventStatus.OPEN,
    },
    RiskEventStatus.DISMISSED_FALSE_POSITIVE: set(),
    RiskEventStatus.CANCELLED_DATA_ERROR: set(),
}


class AlertStateMachine:
    """告警状态机。所有状态转换必须经过此类校验。"""

    @staticmethod
    def validate_transition(current: RiskEventStatus, target: RiskEventStatus) -> None:
        """校验状态转换是否合法。非法则抛出 InvalidTransitionError。"""
        allowed = VALID_TRANSITIONS.get(current, set())
        if target not in allowed:
            raise InvalidTransitionError(current, target)

    @staticmethod
    def allowed_transitions(current: RiskEventStatus) -> frozenset[RiskEventStatus]:
        """返回当前状态允许的目标状态集合。"""
        return frozenset(VALID_TRANSITIONS.get(current, set()))

    @staticmethod
    def is_terminal(status: RiskEventStatus) -> bool:
        """判断是否为终态。"""
        return status in ABSOLUTE_TERMINAL_STATES
