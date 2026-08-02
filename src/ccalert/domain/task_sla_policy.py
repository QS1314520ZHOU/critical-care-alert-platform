"""任务 SLA 策略：定义各类型任务的办理时限。

注意：这些是 Demo 运营配置，不是临床评分阈值。
生产使用前需要医院审批。
"""

from __future__ import annotations

from datetime import timedelta

from pydantic import BaseModel, ConfigDict

from .enums import Priority, TaskPriority, TaskType


class SlaRule(BaseModel):
    """单条 SLA 规则。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    task_type: TaskType
    priority: TaskPriority
    duration: timedelta
    escalation_role: str = ""  # 超时后升级给谁
    due_soon_threshold: timedelta = timedelta(minutes=5)  # 多久前算"即将超时"


class TaskSlaPolicy(BaseModel):
    """版本化 SLA 策略。"""

    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_id: str
    version: str
    status: str = "active"  # active, deprecated
    rules: list[SlaRule] = []

    def get_duration(self, task_type: TaskType, priority: TaskPriority) -> timedelta | None:
        """获取指定任务类型和优先级的 SLA 时长。"""
        for rule in self.rules:
            if rule.task_type == task_type and rule.priority == priority:
                return rule.duration
        return None

    def get_rule(self, task_type: TaskType, priority: TaskPriority) -> SlaRule | None:
        """获取完整的 SLA 规则。"""
        for rule in self.rules:
            if rule.task_type == task_type and rule.priority == priority:
                return rule
        return None

    def get_escalation_role(self, task_type: TaskType, priority: TaskPriority) -> str:
        """获取超时升级角色。"""
        rule = self.get_rule(task_type, priority)
        return rule.escalation_role if rule else ""


def priority_to_task_priority(priority: Priority) -> TaskPriority:
    """将 RiskEvent Priority 映射为 TaskPriority。"""
    mapping = {
        Priority.P0: TaskPriority.URGENT,
        Priority.P1: TaskPriority.HIGH,
        Priority.P2: TaskPriority.MEDIUM,
        Priority.P3: TaskPriority.LOW,
    }
    return mapping.get(priority, TaskPriority.MEDIUM)


def create_demo_sla_policy() -> TaskSlaPolicy:
    """创建演示用 SLA 策略。

    这些是 Demo 运营配置，不是临床评分阈值。
    生产使用前需要医院审批。
    """
    rules: list[SlaRule] = []

    # 确认任务 SLA
    for task_priority, duration_min in [
        (TaskPriority.URGENT, 5),
        (TaskPriority.HIGH, 10),
        (TaskPriority.MEDIUM, 30),
        (TaskPriority.LOW, 60),
    ]:
        rules.append(
            SlaRule(
                task_type=TaskType.ACKNOWLEDGE_EVENT,
                priority=task_priority,
                duration=timedelta(minutes=duration_min),
                escalation_role="charge_nurse",
                due_soon_threshold=timedelta(minutes=max(2, duration_min // 5)),
            )
        )

    # 评估任务 SLA
    for task_priority, duration_min in [
        (TaskPriority.URGENT, 15),
        (TaskPriority.HIGH, 30),
        (TaskPriority.MEDIUM, 60),
        (TaskPriority.LOW, 120),
    ]:
        rules.append(
            SlaRule(
                task_type=TaskType.START_ASSESSMENT,
                priority=task_priority,
                duration=timedelta(minutes=duration_min),
                escalation_role="doctor",
                due_soon_threshold=timedelta(minutes=max(5, duration_min // 5)),
            )
        )

    # 处置任务 SLA
    for task_priority, duration_min in [
        (TaskPriority.URGENT, 30),
        (TaskPriority.HIGH, 60),
        (TaskPriority.MEDIUM, 120),
        (TaskPriority.LOW, 240),
    ]:
        rules.append(
            SlaRule(
                task_type=TaskType.RECORD_INTERVENTION,
                priority=task_priority,
                duration=timedelta(minutes=duration_min),
                escalation_role="director",
                due_soon_threshold=timedelta(minutes=max(10, duration_min // 5)),
            )
        )

    # 安排复查 SLA
    for task_priority, duration_min in [
        (TaskPriority.URGENT, 15),
        (TaskPriority.HIGH, 30),
        (TaskPriority.MEDIUM, 60),
        (TaskPriority.LOW, 120),
    ]:
        rules.append(
            SlaRule(
                task_type=TaskType.SCHEDULE_REVIEW,
                priority=task_priority,
                duration=timedelta(minutes=duration_min),
                escalation_role="charge_nurse",
                due_soon_threshold=timedelta(minutes=max(5, duration_min // 5)),
            )
        )

    # 完成复查 SLA
    for task_priority, duration_min in [
        (TaskPriority.URGENT, 60),
        (TaskPriority.HIGH, 120),
        (TaskPriority.MEDIUM, 240),
        (TaskPriority.LOW, 480),
    ]:
        rules.append(
            SlaRule(
                task_type=TaskType.COMPLETE_REVIEW,
                priority=task_priority,
                duration=timedelta(minutes=duration_min),
                escalation_role="doctor",
                due_soon_threshold=timedelta(minutes=max(15, duration_min // 5)),
            )
        )

    return TaskSlaPolicy(
        policy_id="demo-sla-policy",
        version="1.0",
        status="active",
        rules=rules,
    )
