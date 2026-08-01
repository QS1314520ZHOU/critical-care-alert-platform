# 集合访问矩阵

> 调用总数：1028 次
> SmartCare 集合：90 个（89 个 A 级 + 9 个 B 级）
> DataCenter 集合：6 个

## 一、按调用频率排序（Top 20）

| # | 集合 | 数据库 | 调用数 | 主要操作 | 主要使用模块 |
|---|------|--------|--------|---------|-------------|
| 1 | patient | SmartCare | 210 | find, find_one, update_one | alert_engine, routers, services |
| 2 | score | SmartCare | 217 | find, find_one, insert_one | alert_engine, services |
| 3 | alert_records | SmartCare | 125 | find, find_one, insert_one, update_one | alert_engine, services |
| 4 | bedside | SmartCare | 58 | find, find_one, aggregate | alert_engine |
| 5 | drugExe | SmartCare | 28 | find, find_one | alert_engine |
| 6 | deviceBind | SmartCare | 28 | find, find_one | alert_engine |
| 7 | nurse_reminders | SmartCare | 23 | find, find_one, insert_one, update_one | alert_engine, services |
| 8 | deviceCap | SmartCare | 19 | find, aggregate | alert_engine |
| 9 | clinical_tasks | SmartCare | 12 | find, find_one, insert_one, update_one | services |
| 10 | alert_outcomes | SmartCare | 12 | find, find_one, update_one | services |
| 11 | alert_adjudications | SmartCare | 11 | find, find_one, insert_one, aggregate | alert_engine, services |
| 12 | followup_cases | SmartCare | 11 | find, find_one, insert_one, update_one | services |
| 13 | clinical_trials | SmartCare | 8 | find, find_one, insert_one, update_one | services |
| 14 | clinical_trial_candidates | SmartCare | 8 | find, find_one, insert_one, update_one | services |
| 15 | runtime_configs | SmartCare | 8 | find_one, insert_one, update_one | services |
| 16 | field_mapping | SmartCare | 8 | find, find_one, update_one | alert_engine, services |
| 17 | pulse_events | SmartCare | 8 | find_one, insert_one, update_one | services |
| 18 | research_cohorts | SmartCare | 7 | find, find_one, insert_one, delete_one | routers |
| 19 | VI_ICU_EXAM_ITEM | DataCenter | 33 | find, find_one, count_documents | alert_engine |
| 20 | VI_ICU_ZYYZ | DataCenter | 7 | find | routers, clinical_documents |

## 二、按数据所有权分类

### 临床源数据（只读）

| 集合 | 数据库 | 调用数 | 操作 |
|------|--------|--------|------|
| patient | SmartCare | 210 | R/W（注：platform 只读） |
| bedside | SmartCare | 58 | R |
| deviceBind | SmartCare | 28 | R |
| deviceCap | SmartCare | 19 | R |
| deviceOnline | SmartCare | 2 | R |
| deviceInfo | SmartCare | 6 | R |
| drugExe | SmartCare | 28 | R |
| tubeExe | SmartCare | 5 | R |
| nurseRecords | SmartCare | 4 | R |
| bGATemp | SmartCare | 6 | R |
| bloodSugar | SmartCare | 2 | R |
| score | SmartCare | 217 | R |
| drug | SmartCare | 1 | R |
| lab | SmartCare | 1 | R |
| KJ_DDDS | SmartCare | 3 | R |
| VI_ICU_EXAM_ITEM | DataCenter | 33 | R |
| VI_ICU_ZYYZ | DataCenter | 7 | R |
| VI_ICU_REPORT | DataCenter | 1 | R |
| VI_ICU_ICD | DataCenter | 1 | R |
| VI_ICU_HSZ_YYZXJL | DataCenter | 1 | R |
| VI_ICU_report | DataCenter | 1 | R |

### 平台业务数据（读写）

| 集合 | 调用数 | 操作 |
|------|--------|------|
| alert_records | 125 | R/W |
| alert_outcomes | 12 | R/W |
| alert_adjudications | 11 | R/W |
| alert_rules | 6 | R/W |
| clinical_tasks | 12 | R/W |
| nurse_reminders | 23 | R/W |
| runtime_configs | 8 | R/W |
| field_mapping | 8 | R/W |
| scanner_runs | 2 | R/W |
| pulse_events | 8 | R/W |
| followup_cases | 11 | R/W |
| followup_tasks | 4 | R/W |
| rehab_referrals | 4 | R/W |
| airway_plans | 4 | R/W |
| airway_records | 3 | R/W |
| nutrition_tasks | 5 | R/W |
| nutrition_detail_cache | 2 | R/W |
| bundle_compliance_daily | 3 | R/W |
| handover_documents | 3 | R |
| rounding_report_versions | 6 | R/W |
| voice_rounding_drafts | 3 | R/W |
| mobile_bundle_checks | 2 | R/W |
| mobile_review_reminders | 6 | R/W |
| account | 6 | R |
| department | 2 | R |

### AI/科研衍生数据

| 集合 | 调用数 | 操作 |
|------|--------|------|
| integrated_risk_reports | 5 | R/W |
| kg_causal_candidates | 4 | R/W |
| kg_causal_approvals | 4 | R/W |
| ai_monitor_alerts | 4 | R/W |
| ai_monitor_daily_stats | 2 | R/W |
| ai_monitor_logs | 2 | R/W |
| llm_call_logs | 2 | W |
| clinical_trials | 8 | R/W |
| clinical_trial_candidates | 8 | R/W |
| research_cohorts | 7 | R/W |
| research_projects | 5 | R/W |
| research_topic_suggestions | 2 | R/W |
| research_analytics_tasks | 3 | R/W |
| omop_export_tasks | 3 | R/W |
