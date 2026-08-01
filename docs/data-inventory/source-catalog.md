# 数据源目录

> 扫描范围：`icu-alert-system/backend/app/` 下 269 个 Python 文件
> 扫描方法：静态代码分析，提取 `db.col()`, `db.dc_col()`, Redis 调用
> 扫描日期：2026-08-01
> 总调用数：1028 次
> 数据源总数：96 个（SmartCare 90 + DataCenter 6 + Redis）

## 一、SmartCare 集合（ICU 专用库）

### A 级证据（代码中实际查询或写入）

| # | 集合名 | 调用数 | 读/写 | 主要使用文件 | 数据所有权 |
|---|--------|--------|-------|-------------|-----------|
| 1 | patient | 210 | R/W | alert_engine/base.py, routers/patients.py, services/home_service.py 等 117 文件 | 临床源数据 |
| 2 | score | 217 | R/W | alert_engine/base.py, alert_engine/adaptive_threshold_advisor.py 等 56 文件 | 临床源数据 |
| 3 | alert_records | 125 | R/W | alert_engine/*, services/alert_outcome_service.py 等 55 文件 | 平台业务数据 |
| 4 | bedside | 58 | R | alert_engine/base.py, alert_engine/scanner_ards.py 等 28 文件 | 设备采集数据 |
| 5 | drugExe | 28 | R | alert_engine/antibiotic_stewardship.py, alert_engine/scanner_drug_safety.py 等 24 文件 | 临床源数据 |
| 6 | deviceBind | 28 | R | alert_engine/base.py, alert_engine/antimicrobial_pk.py 等 18 文件 | 设备绑定数据 |
| 7 | nurse_reminders | 23 | R/W | alert_engine/nurse_reminder.py, services/home_service.py | 平台业务数据 |
| 8 | deviceCap | 19 | R | alert_engine/base.py, alert_engine/scanner_ards.py 等 14 文件 | 设备采集数据 |
| 9 | clinical_tasks | 12 | R/W | services/home_service.py, services/clinical_adoption_service.py | 平台业务数据 |
| 10 | alert_outcomes | 12 | R/W | services/alert_outcome_service.py, services/agent_failure_library.py | 平台业务数据 |
| 11 | alert_adjudications | 11 | R/W | alert_engine/alert_actionability.py, services/alert_outcome_service.py | 平台业务数据 |
| 12 | clinical_trials | 8 | R/W | services/clinical_trial_service.py | 科研衍生数据 |
| 13 | clinical_trial_candidates | 8 | R/W | services/clinical_trial_service.py | 科研衍生数据 |
| 14 | runtime_configs | 8 | R/W | services/runtime_config_service.py, routers/system.py | 平台配置数据 |
| 15 | field_mapping | 8 | R/W | alert_engine/base.py, services/runtime_config_service.py | 平台配置数据 |
| 16 | research_cohorts | 7 | R/W | research_cohort_router.py, routers/research_analytics.py | 科研衍生数据 |
| 17 | nutrition_tasks | 5 | R/W | services/nutrition_service.py | 平台业务数据 |
| 18 | integrated_risk_reports | 5 | R/W | alert_engine/alert_reasoning_agent.py | AI 衍生数据 |
| 19 | account | 6 | R | routers/mobile.py, services/home_service.py | 平台配置数据 |
| 20 | alert_rules | 6 | R/W | alert_engine/vital_signs_scanner.py, services/runtime_config_service.py | 平台配置数据 |
| 21 | research_projects | 5 | R/W | services/research_support_service.py | 科研衍生数据 |
| 22 | bGATemp | 6 | R | alert_engine/base.py, services/respiratory_service.py | 临床源数据 |
| 23 | tubeExe | 5 | R | clinical_documents/context_builder.py, routers/patient_data.py | 临床源数据 |
| 24 | deviceInfo | 6 | R | alert_engine/base.py, routers/patient_data.py | 设备配置数据 |
| 25 | pulse_events | 8 | R/W | services/pulse_service.py | 平台业务数据 |
| 26 | runtime_config_versions | 4 | R/W | services/runtime_config_service.py | 平台配置数据 |
| 27 | followup_cases | 11 | R/W | services/followup_service.py | 平台业务数据 |
| 28 | followup_tasks | 4 | R/W | services/followup_service.py | 平台业务数据 |
| 29 | rehab_referrals | 4 | R/W | services/followup_service.py | 平台业务数据 |
| 30 | airway_plans | 4 | R/W | services/respiratory_service.py | 平台业务数据 |
| 31 | airway_records | 3 | R/W | services/respiratory_service.py | 平台业务数据 |
| 32 | ai_monitor_alerts | 4 | R/W | services/ai_monitor.py | AI 监控数据 |
| 33 | ai_monitor_daily_stats | 2 | R/W | services/ai_monitor.py | AI 监控数据 |
| 34 | ai_monitor_logs | 2 | R/W | services/ai_monitor.py | AI 监控数据 |
| 35 | kg_causal_approvals | 4 | R/W | routers/admin.py, services/clinical_knowledge_graph.py | AI 衍生数据 |
| 36 | kg_causal_candidates | 4 | R/W | routers/admin.py | AI 衍生数据 |
| 37 | nurseRecords | 4 | R | alert_engine/alert_reasoning_agent.py, services/home_service.py | 临床源数据 |
| 38 | llm_call_logs | 2 | W | services/ai_monitor.py, services/llm_runtime.py | AI 监控数据 |
| 39 | scanner_runs | 2 | R/W | alert_engine/scanners.py | 平台业务数据 |
| 40 | bundle_compliance_daily | 3 | R/W | routers/quality.py, services/bundle_compliance_service.py | 平台业务数据 |
| 41 | research_analytics_tasks | 3 | R/W | routers/research_analytics.py | 科研衍生数据 |
| 42 | rounding_report_versions | 6 | R/W | services/rounding_service.py | 平台业务数据 |
| 43 | voice_rounding_drafts | 3 | R/W | services/voice_rounding.py | 平台业务数据 |
| 44 | nutrition_detail_cache | 2 | R/W | services/nutrition_service.py | 缓存数据 |
| 45 | mobile_bundle_checks | 2 | R/W | routers/mobile.py | 平台业务数据 |
| 46 | mobile_review_reminders | 6 | R/W | routers/mobile.py | 平台业务数据 |
| 47 | omop_export_tasks | 3 | R/W | routers/research_support.py | 科研衍生数据 |
| 48 | handover_documents | 3 | R | services/handover/generation_service.py | 平台业务数据 |
| 49 | model_calibration_runs | 1 | W | services/model_calibration_runtime.py | AI 衍生数据 |
| 50 | adaptive_threshold_reviews | 1 | W | services/model_calibration_runtime.py | AI 衍生数据 |
| 51 | deviceOnline | 2 | R | alert_engine/base.py | 设备状态数据 |
| 52 | bloodSugar | 2 | R | services/nutrition_service.py | 临床源数据 |
| 53 | research_topic_suggestions | 2 | R/W | services/research_support_service.py | 科研衍生数据 |
| 54 | rounding_export_tasks | 2 | R/W | routers/rounding.py | 平台业务数据 |
| 55 | department | 2 | R | services/clinical_adoption_service.py | 配置数据 |
| 56 | configDrug | 1 | R | alert_engine/antibiotic_stewardship.py | 配置数据 |
| 57 | configParam | 2 | R | clinical_documents/context_builder.py | 配置数据 |
| 58 | drug | 1 | R | services/voice_rounding.py | 临床源数据 |
| 59 | lab | 1 | R | services/voice_rounding.py | 临床源数据 |
| 60 | KJ_DDDS | 3 | R | services/clinical_adoption_service.py | 临床源数据 |
| 61 | initSystemConfig | 1 | R | services/shift_service.py | 配置数据 |
| 62 | alert_feedback | 1 | W | alert_engine/alert_actionability.py | 平台业务数据 |
| 63 | audit_log | 2 | W | alert_engine/alert_actionability.py | 平台业务数据 |
| 64 | ai_generation_logs | 1 | R | services/agent_failure_library.py | AI 监控数据 |
| 65 | ai_prediction_feedback | 2 | R/W | routers/ai_modules/ops.py | AI 衍生数据 |
| 66 | mdt_workspace | 1 | R | services/pulse_service.py | AI 衍生数据 |
| 67 | mdt_order_release_logs | 1 | W | routers/ai_modules/workspace.py | AI 衍生数据 |
| 68 | whatif_query_log | 1 | W | routers/ai_modules/digital_twin.py | AI 衍生数据 |
| 69 | model_stats_access_audit | 1 | W | routers/admin.py | 平台业务数据 |
| 70 | treatment_policy_feedback | 1 | W | routers/treatment_policy.py | 平台业务数据 |
| 71 | mobile_sbar_handoffs | 1 | W | routers/mobile.py | 平台业务数据 |
| 72 | voice_rounding_logs | 1 | W | services/voice_rounding.py | 平台业务数据 |
| 73 | voice_rounding_records | 1 | W | services/voice_rounding.py | 平台业务数据 |
| 74 | nursing_task_executions | 1 | W | services/home_service.py | 平台业务数据 |
| 75 | respiratory_task_closures | 1 | W | services/respiratory_service.py | 平台业务数据 |
| 76 | handoff_record | 1 | W | services/home_service.py | 平台业务数据 |
| 77 | patient_narratives | 1 | R | services/patient_narrative_service.py | AI 衍生数据 |
| 78 | score_records | 1 | R | services/patient_digital_twin.py | AI 衍生数据 |
| 79 | research_export_tasks | 1 | R | services/research_export_service.py | 科研衍生数据 |

### B 级证据（配置或索引中出现，但无直接代码调用）

| # | 集合名 | 证据来源 | 数据所有权 |
|---|--------|---------|-----------|
| 80 | infusion | handover/context_service.py 引用 | 临床源数据 |
| 81 | medication_given | handover/context_service.py 引用 | 临床源数据 |
| 82 | nursing_record | handover/context_service.py 引用 | 临床源数据 |
| 83 | orders | handover/context_service.py 引用 | 临床源数据 |
| 84 | respiratory | handover/context_service.py 引用 | 临床源数据 |
| 85 | surgery | handover/context_service.py 引用 | 临床源数据 |
| 86 | ventilator | handover/context_service.py 引用 | 临床源数据 |
| 87 | nurseOrder | alert_engine/alert_reasoning_agent.py 引用 | 临床源数据 |
| 88 | nurseOrderExe | alert_engine/alert_reasoning_agent.py 引用 | 临床源数据 |

## 二、DataCenter 集合（HIS/LIS 只读）

| # | 集合名 | 调用数 | 读/写 | 主要使用文件 | 数据类型 |
|---|--------|--------|-------|-------------|---------|
| 1 | VI_ICU_EXAM_ITEM | 33 | R | alert_engine/base.py, alert_engine/lab_results_scanner.py 等 | 检验结果 |
| 2 | VI_ICU_ZYYZ | 7 | R | routers/patient_data.py, clinical_documents/context_builder.py | 住院医嘱 |
| 3 | VI_ICU_REPORT | 1 | R | alert_engine/imaging_report_analyzer.py | 影像报告 |
| 4 | VI_ICU_ICD | 1 | R | research_cohort_router.py | ICD 编码 |
| 5 | VI_ICU_HSZ_YYZXJL | 1 | R | routers/patient_data.py | 护士医嘱执行 |
| 6 | VI_ICU_report | 1 | R | services/ai_watching_service.py | 影像报告（小写变体） |

## 三、Redis 用途

| 用途 | 调用数 | Key 模式 | 说明 |
|------|--------|---------|------|
| 扫描任务队列 | ~5 | `icu:alert_engine:scan_queue` | Scanner Worker 消费 |
| PubSub 广播 | ~5 | `icu:alerts:broadcast` | WebSocket 中继 |
| 去重锁 | ~3 | `icu:alert_engine:scan_queue:dedupe:{scanner}` | 防止重复扫描 |
| 通用缓存 | ~1 | 通用 | 缓存 |

## 四、数据所有权分类

### A. 临床源数据（只读）

| 集合 | 来源系统 | 说明 |
|------|---------|------|
| patient | HIS/EMR | 患者主数据 |
| bedside | 监护设备 | 床旁实时数据 |
| deviceBind | 设备管理 | 设备绑定 |
| deviceCap | 监护设备 | 设备参数 |
| deviceOnline | 设备管理 | 设备在线状态 |
| deviceInfo | 设备管理 | 设备配置 |
| drugExe | HIS/EMR | 用药执行 |
| tubeExe | HIS/EMR | 管路/置管 |
| nurseRecords | 护理系统 | 护理记录 |
| bGATemp | LIS | 血气临时 |
| bloodSugar | LIS | 血糖 |
| score | 评分系统 | 临床评分 |
| drug | HIS/EMR | 药品目录 |
| lab | LIS | 检验 |
| KJ_DDDS | 抗菌药物 | 抗菌药物字典 |
| VI_ICU_EXAM_ITEM | LIS | 检验结果 |
| VI_ICU_ZYYZ | HIS | 住院医嘱 |
| VI_ICU_REPORT | PACS | 影像报告 |
| VI_ICU_ICD | HIS | ICD 编码 |
| VI_ICU_HSZ_YYZXJL | 护理 | 护士医嘱执行 |

### B. 平台业务数据（允许写入）

| 集合 | 说明 |
|------|------|
| alert_records | 告警记录 |
| alert_outcomes | 告警结局 |
| alert_adjudications | 告警裁决 |
| alert_feedback | 告警反馈 |
| alert_rules | 预警规则 |
| clinical_tasks | 临床任务 |
| nurse_reminders | 护理提醒 |
| bundle_compliance_daily | Bundle 合规 |
| runtime_configs | 运行时配置 |
| runtime_config_versions | 配置版本 |
| field_mapping | 字段映射 |
| scanner_runs | 扫描器运行日志 |
| pulse_events | 心跳事件 |
| followup_cases | 随访病例 |
| followup_tasks | 随访任务 |
| rehab_referrals | 康复转介 |
| airway_records | 气道记录 |
| airway_plans | 气道计划 |
| nutrition_tasks | 营养任务 |
| nutrition_detail_cache | 营养详情缓存 |
| handover_documents | 交接班文档 |
| rounding_report_versions | 查房报告版本 |
| voice_rounding_drafts | 语音查房草稿 |
| voice_rounding_logs | 语音查房日志 |
| voice_rounding_records | 语音查房记录 |
| mobile_bundle_checks | 移动端 Bundle 检查 |
| mobile_review_reminders | 移动端复核提醒 |
| mobile_sbar_handoffs | 移动端 SBAR 交接 |
| handoff_record | 交接记录 |
| nursing_task_executions | 护理任务执行 |
| respiratory_task_closures | 呼吸任务关闭 |
| account | 账号 |
| department | 科室 |
| initSystemConfig | 系统配置 |
| configDrug | 药品配置 |
| configParam | 参数配置 |
| model_stats_access_audit | 模型访问审计 |

### C. AI/科研衍生数据

| 集合 | 说明 |
|------|------|
| integrated_risk_reports | 综合风险报告 |
| kg_causal_candidates | 知识图谱因果候选 |
| kg_causal_approvals | 知识图谱因果审批 |
| ai_monitor_alerts | AI 监控告警 |
| ai_monitor_daily_stats | AI 每日统计 |
| ai_monitor_logs | AI 监控日志 |
| ai_generation_logs | AI 生成日志 |
| ai_prediction_feedback | AI 预测反馈 |
| llm_call_logs | LLM 调用日志 |
| model_calibration_runs | 模型校准运行 |
| adaptive_threshold_reviews | 自适应阈值复核 |
| mdt_workspace | MDT 工作区 |
| mdt_order_release_logs | MDT 医嘱发布日志 |
| whatif_query_log | 反事实查询日志 |
| patient_narratives | 患者叙事 |
| score_records | 评分记录（数字孪生） |
| clinical_trials | 临床试验 |
| clinical_trial_candidates | 临床试验候选 |
| research_cohorts | 科研队列 |
| research_projects | 科研项目 |
| research_topic_suggestions | 科研选题建议 |
| research_analytics_tasks | 科研分析任务 |
| research_export_tasks | 科研导出任务 |
| omop_export_tasks | OMOP 导出任务 |
| treatment_policy_feedback | 治疗策略反馈 |
