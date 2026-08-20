# DATA_MODEL.md — 数据模型现状

**Created:** 2026-08-18

---

## ORM 模型 (Alembic 迁移)

### 已有表（2 次迁移）

| 表名 | 模型 | 迁移 | 说明 |
|------|------|------|------|
| risk_events | RiskEventRow | 0001 | 风险事件快照 |
| event_acknowledgements | EventAcknowledgementRow | 0001 | 签收记录 |
| event_actions | EventActionRow | 0001 | 干预记录 |
| event_reviews | EventReviewRow | 0001 | 复核记录 |
| event_escalations | EventEscalationRow | 0001 | 升级记录 |
| event_reopens | EventReopenRow | 0001 | 重开记录 |
| delivery_records | DeliveryRecordRow | 0001 | 投递记录 |
| clinical_tasks | ClinicalTaskRow | 0001 | 临床任务 |
| in_app_notifications | InAppNotificationRow | 0001 | 站内通知 |
| command_log | CommandLogRow | 0001 | 命令幂等日志 |
| event_generation_receipts | EventGenerationReceiptRow | 0001 | 事件生成回执 |
| patient_records | PatientRecordRow | 0001 | 患者记录 |
| encounter_records | EncounterRecordRow | 0001 | 住院记录 |
| clinical_data_items | ClinicalDataItemRow | 0001 | 临床数据项 |
| clinical_data_imports | ImportSessionRow | 0001 | 导入会话 |
| clinical_data_import_rows | ImportRowRow | 0001 | 导入行 |
| monitoring_events_idx | (索引) | 0002 | 监控查询优化 |
| monitoring_patient_idx | (索引) | 0002 | 监控查询优化 |
| data_sources | DataSourceRow | 0006 | 数据源管理 |
| endpoints | EndpointRow | 0006 | 数据接口端点 |
| source_health_snapshots | SourceHealthSnapshotRow | 0006 | 数据源健康快照 |

### 待建表

| 表 | 用途 | 里程碑 |
|---|------|--------|
| users | 用户管理 | M1.3 |
| roles | 角色管理 | M1.3 |
| permissions | 权限定义 | M1.3 |
| user_roles | 用户角色关联 | M1.3 |
| data_scope | 数据范围 | M1.3 |
| audit_events | 审计日志 | M1.4 |
| connectors | 数据连接器 | M7 |
| rule_versions | 规则版本 | M8 |
| rule_approvals | 规则审批 | M8 |
| gold_standard_cases | 金标准病例 | M8 |
| ai_model_versions | AI 模型版本 | M9 |
| devices | 设备资产 | M7 |

---

## 领域模型

### 核心聚合
- RiskEvent（不可变快照，乐观锁）
- ClinicalTask（任务状态机）
- InAppNotification（站内通知）
- ClinicalDataItem（临床数据 + revision）
- PatientRecord / EncounterRecord
- DeliveryRecord（投递记录）
- EventGenerationReceipt（幂等回执）
- ImportSession / ImportRow

### 值对象
- EvidenceItem, MissingDataItem
- EventAcknowledgement, EventAction, EventReview, EventEscalation, EventReopened

### 策略
- DeduplicationPolicy
- SeverityMappingPolicy
- EventGenerationPolicy
- TaskSlaPolicy
- ResponsePolicy

---

## 多租户

所有核心表包含 `organization_id` 字段。
查询强制应用组织范围过滤。
外键约束包含组织维度。
