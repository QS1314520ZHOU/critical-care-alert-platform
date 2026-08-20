"""临床任务和通知 API 路由。

所有端点遵循只读查询或基于命令的操作模式。
不直接修改 RiskEvent 字段。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..application.lifecycle_service import OptimisticLockError
from ..application.task_query_service import TaskWithTimeStatus
from ..domain.clinical_task import ClinicalTask
from ..domain.enums import TaskType
from ..domain.notification import InAppNotification
from .deps import AppState, CurrentActor, get_current_actor
from .task_dto import (
    AssignTaskRequest,
    ClockAdvanceRequest,
    CompleteTaskRequest,
    HandoffTaskRequest,
    NotificationDTO,
    NotificationListResponse,
    ReassignTaskRequest,
    TaskDTO,
    TaskListResponse,
    TaskStatusCountsDTO,
    TaskTimeStatusDTO,
    UnreadCountDTO,
)

router = APIRouter(prefix="/api/v1")


def _get_state(request: Request) -> AppState:
    return request.app.state.app_state  # type: ignore[no-any-return]


def _error_response(status_code: int, error: str, detail: str = "", code: str = "") -> JSONResponse:
    """Return a safe error response without stack traces."""
    content: dict[str, str] = {"error": error, "detail": detail}
    if code:
        content["code"] = code
    return JSONResponse(
        status_code=status_code,
        content=content,
    )


def _task_to_dto(task_with_status: TaskWithTimeStatus) -> TaskDTO:
    """Convert a TaskWithTimeStatus to a TaskDTO."""
    task: ClinicalTask = task_with_status.task
    ts = task_with_status.time_status
    return TaskDTO(
        task_id=task.task_id,
        task_key=task.task_key,
        organization_id=task.organization_id,
        facility_id=task.facility_id,
        patient_id=task.patient_id,
        encounter_id=task.encounter_id,
        event_id=task.event_id,
        episode_key=task.episode_key,
        task_type=task.task_type.value,
        status=task.status.value,
        priority=task.priority.value,
        title=task.title,
        description_code=task.description_code,
        assigned_role=task.assigned_role,
        assigned_actor_id=task.assigned_actor_id or None,
        created_at=task.created_at.isoformat(),
        due_at=task.due_at.isoformat() if task.due_at else None,
        started_at=task.started_at.isoformat() if task.started_at else None,
        completed_at=task.completed_at.isoformat() if task.completed_at else None,
        cancelled_at=task.cancelled_at.isoformat() if task.cancelled_at else None,
        escalated_at=task.escalated_at.isoformat() if task.escalated_at else None,
        source_event_version=task.source_event_version,
        required_event_status=task.required_event_status,
        target_event_status=task.target_event_status,
        correlation_id=task.correlation_id or None,
        version=task.version,
        time_status=TaskTimeStatusDTO(
            due_soon=ts.due_soon,
            overdue=ts.overdue,
            remaining_seconds=ts.remaining_seconds,
        ),
    )


def _notification_to_dto(notification: InAppNotification) -> NotificationDTO:
    """Convert an InAppNotification to a NotificationDTO."""
    return NotificationDTO(
        notification_id=notification.notification_id,
        deduplication_key=notification.deduplication_key,
        organization_id=notification.organization_id,
        facility_id=notification.facility_id,
        recipient_actor_id=notification.recipient_actor_id,
        recipient_role=notification.recipient_role,
        event_id=notification.event_id,
        task_id=notification.task_id,
        notification_type=notification.notification_type.value,
        severity=notification.severity,
        title_code=notification.title_code,
        message_code=notification.message_code,
        message_params=dict(notification.message_params),
        status=notification.status.value,
        created_at=notification.created_at.isoformat(),
        read_at=notification.read_at.isoformat() if notification.read_at else None,
        acknowledged_at=notification.acknowledged_at.isoformat() if notification.acknowledged_at else None,
        correlation_id=notification.correlation_id,
    )


# ---------------------------------------------------------------------------
# Session endpoints
# ---------------------------------------------------------------------------

# 角色中文映射
_ROLE_CN: dict[str, str] = {
    "nurse": "护士",
    "clinician": "临床医生",
    "physician": "医师",
    "rapid_response_team": "快速反应团队",
    "administrator": "管理员",
}

# 组织展示映射（仅 Demo）
_ORG_DISPLAY: dict[str, str] = {
    "org-demo": "演示机构",
    "fac-demo": "演示院区",
}


@router.get("/session/current")
async def get_session_current(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取当前会话信息。"""
    if isinstance(actor, JSONResponse):
        return actor

    import os

    demo_mode = os.environ.get("CCALERT_DEMO_MODE", "").lower() in ("true", "1", "yes")

    roles_cn = [_ROLE_CN.get(r, r) for r in actor.roles]
    org_display = _ORG_DISPLAY.get(actor.organization_id, actor.organization_id)
    fac_display = _ORG_DISPLAY.get(actor.facility_id, actor.facility_id)

    return JSONResponse(
        content={
            "authenticated": True,
            "demo_mode": demo_mode,
            "actor_id": actor.actor_id,
            "display_name": "演示临床人员" if demo_mode else actor.actor_id,
            "organization_id": actor.organization_id,
            "organization_display": org_display,
            "facility_id": actor.facility_id,
            "facility_display": fac_display,
            "roles": list(actor.roles),
            "roles_cn": roles_cn,
        }
    )


# ---------------------------------------------------------------------------
# Task endpoints
# ---------------------------------------------------------------------------


@router.get("/tasks", response_model=TaskListResponse)
async def list_tasks(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    facility_id: str | None = Query(None),
    assigned_actor_id: str | None = Query(None),
    assigned_role: str | None = Query(None),
    status: str | None = Query(None),
    task_type: str | None = Query(None),
    event_id: str | None = Query(None),
    overdue: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    cursor: str | None = Query(None),
) -> TaskListResponse | JSONResponse:
    """List tasks with filtering.

    身份信息从 CurrentActor 获取，不允许客户端指定 organization_id。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_query is not None
        tasks = await state.task_query.list_tasks(
            organization_id=actor.organization_id,
            facility_id=facility_id,
            assigned_actor_id=assigned_actor_id,
            assigned_role=assigned_role,
            status=status,
            task_type=task_type,
            event_id=event_id,
            overdue=overdue,
            limit=limit,
            cursor=cursor,
        )
    except Exception:
        return _error_response(500, "query_error", "Failed to query tasks")

    dtos = [_task_to_dto(t) for t in tasks]
    next_cursor = dtos[-1].task_id if len(dtos) == limit and len(tasks) > limit else None

    return TaskListResponse(
        tasks=dtos,
        next_cursor=next_cursor,
        total_count=len(tasks),
    )


@router.get("/tasks/my", response_model=TaskListResponse)
async def list_my_tasks(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TaskListResponse | JSONResponse:
    """列出当前操作者的待办任务。

    从 CurrentActor 获取身份，不要求客户端传入 actor_id。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_query is not None
        tasks = await state.task_query.get_my_tasks(
            organization_id=actor.organization_id,
            assigned_actor_id=actor.actor_id,
        )
    except Exception:
        return _error_response(500, "query_error", "任务加载失败，请检查当前用户信息")

    return TaskListResponse(
        tasks=[_task_to_dto(t) for t in tasks],
        total_count=len(tasks),
    )


@router.get("/tasks/available", response_model=TaskListResponse)
async def list_available_tasks(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TaskListResponse | JSONResponse:
    """列出当前操作者可领取的角色池任务。

    条件：
    - assigned_actor_id 为空（未分配）
    - assigned_role 匹配当前操作者的角色之一
    - organization_id 和 facility_id 匹配
    - 状态为 PENDING（可领取）
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_query is not None
        tasks = await state.task_query.get_available_tasks(
            organization_id=actor.organization_id,
            facility_id=actor.facility_id,
            roles=actor.roles,
        )
    except Exception:
        return _error_response(500, "query_error", "任务加载失败")

    return TaskListResponse(
        tasks=[_task_to_dto(t) for t in tasks],
        total_count=len(tasks),
    )


@router.get("/tasks/status-counts", response_model=TaskStatusCountsDTO)
async def get_task_status_counts(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    actor_id: str | None = Query(None),
) -> TaskStatusCountsDTO | JSONResponse:
    """Get task counts by status.

    身份信息从 CurrentActor 获取，不允许客户端指定 organization_id。
    actor_id 参数可用于查询特定人员的任务统计。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_query is not None
        counts = await state.task_query.get_status_counts(
            organization_id=actor.organization_id,
            assigned_actor_id=actor_id,
        )
    except Exception:
        return _error_response(500, "query_error", "Failed to query task counts")

    return TaskStatusCountsDTO(counts=counts)


@router.get("/tasks/{task_id}", response_model=TaskDTO)
async def get_task(
    task_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TaskDTO | JSONResponse:
    """Get a single task by ID.

    身份信息从 CurrentActor 获取，跨组织返回 404。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_query is not None
        task = await state.task_query.get_task(task_id=task_id, organization_id=actor.organization_id)
    except Exception:
        return _error_response(500, "query_error", "Failed to query task")

    if task is None:
        return _error_response(404, "not_found", "Task not found")

    return _task_to_dto(task)


@router.post("/tasks/{task_id}/assign", response_model=TaskDTO)
async def assign_task(
    task_id: str,
    body: AssignTaskRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TaskDTO | JSONResponse:
    """Assign a task to an actor.

    身份信息从 CurrentActor 获取，不允许客户端伪造 organization_id 和 assigned_actor_id。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_operations_service is not None
        task = await state.task_operations_service.assign_task(
            task_id=task_id,
            organization_id=actor.organization_id,
            assigned_actor_id=actor.actor_id,
            assigned_role=body.assigned_role,
            expected_version=body.expected_version,
        )
    except OptimisticLockError:
        return _error_response(409, "version_conflict", "该任务已被其他用户更新。")
    except ValueError as e:
        return _error_response(422, "invalid_input", str(e))

    # Fetch with time status
    assert state.task_query is not None
    task_with_status = await state.task_query.get_task(task_id=task.task_id, organization_id=actor.organization_id)
    if task_with_status is None:
        return _error_response(404, "not_found", "Task not found after assign")

    return _task_to_dto(task_with_status)


@router.post("/tasks/{task_id}/start", response_model=TaskDTO)
async def start_task(
    task_id: str,
    body: AssignTaskRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TaskDTO | JSONResponse:
    """Start working on a task.

    身份信息从 CurrentActor 获取，不允许客户端伪造 organization_id 和 assigned_actor_id。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_operations_service is not None
        task = await state.task_operations_service.start_task(
            task_id=task_id,
            organization_id=actor.organization_id,
            assigned_actor_id=actor.actor_id,
            expected_version=body.expected_version,
        )
    except OptimisticLockError:
        return _error_response(409, "version_conflict", "该任务已被其他用户更新。")
    except ValueError as e:
        return _error_response(422, "invalid_input", str(e))

    assert state.task_query is not None
    task_with_status = await state.task_query.get_task(task_id=task.task_id, organization_id=actor.organization_id)
    if task_with_status is None:
        return _error_response(404, "not_found", "Task not found after start")

    return _task_to_dto(task_with_status)


@router.post("/tasks/{task_id}/complete", response_model=TaskDTO)
async def complete_task(
    task_id: str,
    body: CompleteTaskRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TaskDTO | JSONResponse:
    """Complete a task and execute the corresponding lifecycle action.

    For clinical tasks (ACKNOWLEDGE_EVENT, START_ASSESSMENT, etc.),
    this executes the lifecycle action via ClinicalWorkflowService,
    ensuring RiskEvent status is updated atomically with task completion.

    身份信息从 CurrentActor 获取，不允许客户端伪造 organization_id 和 assigned_actor_id。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    # Look up the task to determine the lifecycle action
    assert state.task_query is not None
    task_with_status = await state.task_query.get_task(task_id=task_id, organization_id=actor.organization_id)
    if task_with_status is None:
        return _error_response(404, "not_found", "任务不存在")

    task = task_with_status.task
    if task.is_terminal:
        return _error_response(422, "invalid_input", "任务已完成或取消")

    # Map task type to lifecycle action
    _TASK_TYPE_TO_ACTION: dict[TaskType, str] = {
        TaskType.ACKNOWLEDGE_EVENT: "acknowledge",
        TaskType.START_ASSESSMENT: "start_assessment",
        TaskType.RECORD_INTERVENTION: "record_action",
        TaskType.SCHEDULE_REVIEW: "schedule_review",
        TaskType.COMPLETE_REVIEW: "resolve",
    }

    action = _TASK_TYPE_TO_ACTION.get(task.task_type)
    if action is None:
        return _error_response(422, "invalid_input", f"任务类型 {task.task_type.value} 不支持通过此接口完成")

    # Validate required fields for specific actions
    if action == "record_action" and not body.action_type:
        return _error_response(422, "invalid_input", "record_action 需要 action_type")
    if action == "resolve" and not body.note:
        return _error_response(422, "invalid_input", "resolve 需要 note")

    # Fetch the current event to get its version
    assert state.event_query is not None
    event = await state.event_query.get_event(event_id=task.event_id, organization_id=actor.organization_id)
    if event is None:
        return _error_response(404, "not_found", "关联事件不存在")

    # Execute via ClinicalWorkflowService
    try:
        assert state.workflow_service is not None
        result = await state.workflow_service.execute_lifecycle_action(
            action=action,
            event_id=task.event_id,
            actor=actor.actor_id,
            organization_id=actor.organization_id,
            expected_version=event.version,
            note=body.note,
            action_type=body.action_type,
            description=body.description,
            command_id=body.correlation_id or None,
        )
    except OptimisticLockError:
        return _error_response(409, "version_conflict", "该事件或任务已被其他用户更新。")
    except ValueError as e:
        return _error_response(422, "invalid_input", str(e))

    # Find the completed task or the new task to return
    for completed in result.completed_tasks:
        if completed.task_id == task_id:
            task_with_status = await state.task_query.get_task(task_id=task_id, organization_id=actor.organization_id)
            if task_with_status:
                return _task_to_dto(task_with_status)

    # If the original task was completed, fetch it
    task_with_status = await state.task_query.get_task(task_id=task_id, organization_id=actor.organization_id)
    if task_with_status:
        return _task_to_dto(task_with_status)

    return _error_response(404, "not_found", "任务未找到")


@router.post("/tasks/{task_id}/reassign", response_model=TaskDTO)
async def reassign_task(
    task_id: str,
    body: ReassignTaskRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TaskDTO | JSONResponse:
    """Reassign a task to another actor.

    身份信息从 CurrentActor 获取，不允许客户端伪造 organization_id。
    new_actor_id 作为操作目标保留。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_operations_service is not None
        task = await state.task_operations_service.reassign_task(
            task_id=task_id,
            organization_id=actor.organization_id,
            new_actor_id=body.new_actor_id,
            new_role=body.new_role,
            expected_version=body.expected_version,
        )
    except OptimisticLockError:
        return _error_response(409, "version_conflict", "该任务已被其他用户更新。")
    except ValueError as e:
        return _error_response(422, "invalid_input", str(e))

    assert state.task_query is not None
    task_with_status = await state.task_query.get_task(task_id=task.task_id, organization_id=actor.organization_id)
    if task_with_status is None:
        return _error_response(404, "not_found", "Task not found after reassign")

    return _task_to_dto(task_with_status)


@router.post("/tasks/{task_id}/handoff", response_model=TaskDTO)
async def handoff_task(
    task_id: str,
    body: HandoffTaskRequest,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> TaskDTO | JSONResponse:
    """Hand off a task to another actor (shift change).

    身份信息从 CurrentActor 获取，不允许客户端伪造 organization_id。
    handoff_to_actor_id 作为操作目标保留。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.task_operations_service is not None
        task = await state.task_operations_service.handoff_task(
            task_id=task_id,
            organization_id=actor.organization_id,
            handoff_to_actor_id=body.handoff_to_actor_id,
            handoff_to_role=body.handoff_to_role,
            handoff_reason=body.handoff_reason,
            expected_version=body.expected_version,
        )
    except OptimisticLockError:
        return _error_response(409, "version_conflict", "该任务已被其他用户更新。")
    except ValueError as e:
        return _error_response(422, "invalid_input", str(e))

    assert state.task_query is not None
    task_with_status = await state.task_query.get_task(task_id=task.task_id, organization_id=actor.organization_id)
    if task_with_status is None:
        return _error_response(404, "not_found", "Task not found after handoff")

    return _task_to_dto(task_with_status)


# ---------------------------------------------------------------------------
# Notification endpoints
# ---------------------------------------------------------------------------


@router.get("/notifications", response_model=NotificationListResponse)
async def list_notifications(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
    status: str | None = Query(None),
    notification_type: str | None = Query(None),
    severity: str | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    cursor: str | None = Query(None),
) -> NotificationListResponse | JSONResponse:
    """列出当前用户的通知。

    身份信息从 CurrentActor 获取，不允许客户端指定。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.notification_query is not None
        # Fetch limit+1 to determine if there are more items
        notifications = await state.notification_query.list_notifications(
            organization_id=actor.organization_id,
            recipient_actor_id=actor.actor_id,
            status=status,
            notification_type=notification_type,
            severity=severity,
            limit=limit + 1,
            cursor=cursor,
        )
    except Exception:
        return _error_response(500, "query_error", "查询通知失败")

    has_more = len(notifications) > limit
    if has_more:
        notifications = notifications[:limit]

    dtos = [_notification_to_dto(n) for n in notifications]
    next_cursor = dtos[-1].notification_id if has_more else None

    return NotificationListResponse(
        notifications=dtos,
        next_cursor=next_cursor,
        total_count=len(dtos),
    )


@router.get("/notifications/unread-count", response_model=UnreadCountDTO)
async def get_unread_count(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> UnreadCountDTO | JSONResponse:
    """获取当前用户的未读通知数量。

    身份信息从 CurrentActor 获取，未登录返回 401。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.notification_query is not None
        count = await state.notification_query.get_unread_count(
            organization_id=actor.organization_id,
            recipient_actor_id=actor.actor_id,
        )
    except Exception:
        return _error_response(500, "query_error", "查询未读数量失败")

    return UnreadCountDTO(unread_count=count)


@router.post("/notifications/{notification_id}/read", response_model=NotificationDTO)
async def mark_notification_read(
    notification_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> NotificationDTO | JSONResponse:
    """标记通知为已读。

    身份信息从 CurrentActor 获取，重复标记已读幂等。
    不存在或不属于当前用户的通知返回 404。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.notification_service is not None
        notification = await state.notification_service.mark_read(
            notification_id=notification_id,
            organization_id=actor.organization_id,
            recipient_actor_id=actor.actor_id,
        )
    except Exception:
        return _error_response(500, "operation_error", "标记已读失败")

    if notification is None:
        return _error_response(404, "not_found", "通知不存在")

    return _notification_to_dto(notification)


@router.post("/notifications/{notification_id}/acknowledge", response_model=NotificationDTO)
async def acknowledge_notification(
    notification_id: str,
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> NotificationDTO | JSONResponse:
    """确认通知。

    身份信息从 CurrentActor 获取，重复确认幂等。
    不存在或不属于当前用户的通知返回 404。
    """
    if isinstance(actor, JSONResponse):
        return actor

    state = _get_state(request)

    try:
        assert state.notification_service is not None
        notification = await state.notification_service.acknowledge_notification(
            notification_id=notification_id,
            organization_id=actor.organization_id,
            recipient_actor_id=actor.actor_id,
        )
    except Exception:
        return _error_response(500, "operation_error", "确认通知失败")

    if notification is None:
        return _error_response(404, "not_found", "通知不存在")

    return _notification_to_dto(notification)


# ---------------------------------------------------------------------------
# Demo clock advance (Demo mode only)
# ---------------------------------------------------------------------------


@router.get("/tasks/sla/status")
async def get_sla_status(
    request: Request,
    actor: CurrentActor = Depends(get_current_actor),  # noqa: B008
) -> JSONResponse:
    """获取 SLA 监控状态：即将超时和已超时任务。"""
    if isinstance(actor, JSONResponse):
        return actor
    state = _get_state(request)
    assert state.task_sla_service is not None
    overdue_tasks = await state.task_sla_service.check_overdue_tasks()
    due_soon_tasks = await state.task_sla_service.check_due_soon_tasks()
    return JSONResponse(
        content={
            "overdue_count": len(overdue_tasks),
            "due_soon_count": len(due_soon_tasks),
            "overdue_tasks": overdue_tasks,
            "due_soon_tasks": due_soon_tasks,
        }
    )


@router.post("/demo/clock/advance")
async def advance_demo_clock(
    body: ClockAdvanceRequest,
    request: Request,
) -> JSONResponse:
    """Advance the demo clock. Only available in demo mode.

    Used for demonstrating:
    - 即将超时
    - 已超时
    - 升级

    Security: Requires CCALERT_DEMO_MODE=true environment variable.
    """
    import os

    demo_mode = os.environ.get("CCALERT_DEMO_MODE", "").lower()
    if demo_mode not in ("true", "1", "yes"):
        return _error_response(
            403,
            "demo_feature_disabled",
            "Demo clock advance is only available when CCALERT_DEMO_MODE=true",
            code="demo_feature_disabled",
        )

    state = _get_state(request)

    # Check if we're in demo mode (FixedClock)
    from ..application.lifecycle_service import FixedClock

    if not isinstance(state.clock, FixedClock):
        return _error_response(403, "forbidden", "Demo clock advance requires FixedClock")

    # Advance the clock
    from datetime import timedelta

    current = state.clock.now()
    new_time = current + timedelta(minutes=body.minutes)
    state.clock._now = new_time  # type: ignore[attr-defined]  # noqa: SLF001

    # Run SLA check after advancing
    overdue_tasks: list[dict[str, object]] = []
    due_soon_tasks: list[dict[str, object]] = []

    if state.task_sla_service is not None:
        overdue_tasks = await state.task_sla_service.check_overdue_tasks()
        due_soon_tasks = await state.task_sla_service.check_due_soon_tasks()

        # Create notifications for overdue tasks
        if state.notification_service is not None:
            for task_info in overdue_tasks:
                task_id = str(task_info.get("task_id", ""))
                task = await state.task_repo.find_by_id(task_id)
                if task is None:
                    continue
                await state.notification_service.create_notification(
                    organization_id=task.organization_id,
                    facility_id=task.facility_id,
                    recipient_actor_id=task.assigned_actor_id or "system",
                    recipient_role=task.assigned_role,
                    event_id=task.event_id,
                    task_id=task.task_id,
                    notification_type="task_overdue",
                    severity="critical",
                    title_code="notification.task_overdue",
                    message_code="notification.task_overdue.message",
                    message_params={"task_title": task.title},
                    deduplication_key=f"overdue:{task.task_id}",
                )

            for task_info in due_soon_tasks:
                task_id = str(task_info.get("task_id", ""))
                task = await state.task_repo.find_by_id(task_id)
                if task is None:
                    continue
                remaining = task_info.get("remaining_seconds", 0)
                await state.notification_service.create_notification(
                    organization_id=task.organization_id,
                    facility_id=task.facility_id,
                    recipient_actor_id=task.assigned_actor_id or "system",
                    recipient_role=task.assigned_role,
                    event_id=task.event_id,
                    task_id=task.task_id,
                    notification_type="task_due_soon",
                    severity="warning",
                    title_code="notification.task_due_soon",
                    message_code="notification.task_due_soon.message",
                    message_params={
                        "task_title": task.title,
                        "remaining_minutes": str(int(float(str(remaining)) / 60)),
                    },
                    deduplication_key=f"due_soon:{task.task_id}",
                )

    return JSONResponse(
        content={
            "clock": new_time.isoformat(),
            "minutes_advanced": body.minutes,
            "overdue_tasks": len(overdue_tasks),
            "due_soon_tasks": len(due_soon_tasks),
        }
    )
