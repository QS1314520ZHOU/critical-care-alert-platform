# API_MATRIX.md — API 路由清单

**Created:** 2026-08-18
**Last Updated:** 2026-08-18

---

## API 路由

所有 API 使用前缀 `/api/v1`。

### 核心风险事件

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| GET | /api/v1/health | 健康检查 | ❌ | ❌ | HealthResponse |
| GET | /api/v1/risk-patients | 风险患者列表 | Demo | ❌ | PatientListResponse |
| GET | /api/v1/patients/{patient_id}/events | 患者风险事件 | Demo | ❌ | EventListResponse |
| GET | /api/v1/risk-events | 风险事件列表 | Demo | ❌ | EventListResponse |
| GET | /api/v1/risk-events/{event_id} | 风险事件详情 | Demo | ❌ | RiskEventDTO |
| GET | /api/v1/risk-events/{event_id}/history | 事件历史 | Demo | ❌ | EventHistoryResponse |
| POST | /api/v1/risk-events/{event_id}/acknowledge | 签收 | Demo | ❌ | AcknowledgeRequest |
| POST | /api/v1/risk-events/{event_id}/start-assessment | 开始评估 | Demo | ❌ | StartAssessmentRequest |
| POST | /api/v1/risk-events/{event_id}/actions | 记录干预 | Demo | ❌ | RecordActionRequest |
| POST | /api/v1/risk-events/{event_id}/schedule-review | 安排复核 | Demo | ❌ | ScheduleReviewRequest |
| POST | /api/v1/risk-events/{event_id}/resolve | 解除 | Demo | ❌ | ResolveRequest |

### 患者管理 (M7)

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| POST | /api/v1/patients | 创建患者 | Demo | ❌ | CreatePatientRequest → PatientRecordDTO |
| GET | /api/v1/patients | 患者列表 | Demo | ❌ | PatientListDTO |
| GET | /api/v1/patients/{patient_id} | 患者详情 | Demo | ❌ | PatientRecordDTO |
| POST | /api/v1/patients/{patient_id}/encounters | 创建住院记录 | Demo | ❌ | CreateEncounterRequest |
| GET | /api/v1/patients/{patient_id}/encounters | 住院记录列表 | Demo | ❌ | EncounterListDTO |
| GET | /api/v1/encounters/{encounter_id} | 住院记录详情 | Demo | ❌ | EncounterRecordDTO |
| POST | /api/v1/encounters/{encounter_id}/discharge | 出院 | Demo | ❌ | DischargeRequest |
| POST | /api/v1/encounters/{encounter_id}/clinical-data | 录入临床数据 | Demo | ❌ | ClinicalDataRequest |
| GET | /api/v1/encounters/{encounter_id}/clinical-data | 临床数据列表 | Demo | ❌ | ClinicalDataListDTO |
| GET | /api/v1/encounters/{encounter_id}/clinical-data/latest | 最新临床数据 | Demo | ❌ | ClinicalDataListDTO |
| POST | /api/v1/encounters/{encounter_id}/evaluate | 评分评估 | Demo | ❌ | EvaluateRequest → EvaluationResultDTO |

### 趋势数据

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| GET | /api/v1/encounters/{encounter_id}/trends | 趋势数据 | Demo | ❌ | TrendsResponse |

### 数据导入 (M7)

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| POST | /api/v1/imports/clinical-data/preview | 预览导入 | Demo | ❌ | ImportPreviewResponse |
| POST | /api/v1/imports/clinical-data/{import_id}/confirm | 确认导入 | Demo | ❌ | ImportConfirmResponse |
| GET | /api/v1/imports/clinical-data/template.csv | CSV 模板 | Demo | ❌ | file |
| GET | /api/v1/imports/clinical-data/template.json | JSON 模板 | Demo | ❌ | file |

### 数据源管理 (M7.1)

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| POST | /api/v1/data-sources | 创建数据源 | CurrentActor | middleware | CreateDataSourceRequest |
| GET | /api/v1/data-sources | 数据源列表 | CurrentActor | ❌ | DataSourceListDTO |
| GET | /api/v1/data-sources/{id} | 数据源详情 | CurrentActor | ❌ | DataSourceDTO |
| PUT | /api/v1/data-sources/{id} | 更新数据源 | CurrentActor | middleware | UpdateDataSourceRequest |
| DELETE | /api/v1/data-sources/{id} | 删除数据源 | CurrentActor | middleware | — |
| POST | /api/v1/data-sources/{id}/endpoints | 添加端点 | CurrentActor | middleware | CreateEndpointRequest |
| GET | /api/v1/data-sources/{id}/endpoints | 端点列表 | CurrentActor | ❌ | EndpointListDTO |
| PUT | /api/v1/data-sources/endpoints/{id} | 更新端点 | CurrentActor | middleware | UpdateEndpointRequest |
| DELETE | /api/v1/data-sources/endpoints/{id} | 删除端点 | CurrentActor | middleware | — |
| POST | /api/v1/data-sources/{id}/health-check | 健康检查 | CurrentActor | middleware | HealthSnapshotDTO |
| GET | /api/v1/data-sources/{id}/health | 健康历史 | CurrentActor | ❌ | HealthHistoryDTO |

### 临床任务 (M4)

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| GET | /api/v1/session/current | 当前会话 | Demo | ❌ | SessionDTO |
| GET | /api/v1/tasks | 任务列表 | Demo | ❌ | TaskListDTO |
| GET | /api/v1/tasks/my | 我的任务 | Demo | ❌ | TaskListDTO |
| GET | /api/v1/tasks/available | 可认领任务 | Demo | ❌ | TaskListDTO |
| GET | /api/v1/tasks/status-counts | 状态统计 | Demo | ❌ | StatusCountsDTO |
| GET | /api/v1/tasks/{task_id} | 任务详情 | Demo | ❌ | TaskDTO |
| POST | /api/v1/tasks/{task_id}/assign | 分配任务 | Demo | ❌ | AssignTaskRequest |
| POST | /api/v1/tasks/{task_id}/start | 开始任务 | Demo | ❌ | StartTaskRequest |
| POST | /api/v1/tasks/{task_id}/complete | 完成任务 | Demo | ❌ | CompleteTaskRequest |
| POST | /api/v1/tasks/{task_id}/reassign | 转派任务 | Demo | ❌ | ReassignRequest |
| POST | /api/v1/tasks/{task_id}/handoff | 交接任务 | Demo | ❌ | HandoffRequest |

### 通知 (M4)

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| GET | /api/v1/notifications | 通知列表 | Demo | ❌ | NotificationListDTO |
| GET | /api/v1/notifications/unread-count | 未读计数 | Demo | ❌ | UnreadCountDTO |
| POST | /api/v1/notifications/{notification_id}/read | 标记已读 | Demo | ❌ | — |
| POST | /api/v1/notifications/{notification_id}/acknowledge | 确认通知 | Demo | ❌ | — |

### 监控 (M10)

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| GET | /api/v1/monitoring/summary | 监控摘要 | Demo | ❌ | MonitoringSummaryDTO |
| GET | /api/v1/monitoring/dashboard | 监控详情 | Demo | ❌ | MonitoringDashboardResponseDTO |

### Demo

| Method | Path | 功能 | Auth | Audit | DTO |
|--------|------|------|------|-------|-----|
| POST | /api/v1/demo/timelines/{scenario}/replay | 回放场景 | Demo | ❌ | ReplayReportDTO |
| GET | /api/v1/demo/scenarios | 场景列表 | Demo | ❌ | ScenarioListDTO |
| POST | /api/v1/demo/clock/advance | 推进时钟 | Demo | ❌ | — |

### 页面路由 (非 API)

| Method | Path | 功能 |
|--------|------|------|
| GET | / | 重定向到 /patient-monitor |
| GET | /workbench | 工作台页面 |
| GET | /patient-monitor | 患者监控页面 |
| GET | /monitoring-dashboard | 监控大屏页面 |
| GET | /notification-center | 通知中心页面 |
| GET | /clinical-task-center | 临床任务中心页面 |
| GET | /big-screen | 全院大屏 |
| GET | /nurse-station | 护士站大屏 |
| ... | ... | (共 30+ 页面路由) |

---

## 已知问题

1. 所有 API 的 Auth 为 Demo 模式 — 需 M1 实现真正的认证
2. 所有 API 缺少 Audit 写入 — 需 M1.4
3. LifecycleCommandRequest DTO 含 actor_id/organization_id — 需 M1.5 移除
4. 页面路由直接读文件返回 HTML — 需 M2 Vue 迁移
5. 部分 API 的 organization_id 从请求体/查询参数获取 — 需改为从 CurrentActor 获取
