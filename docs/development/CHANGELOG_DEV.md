# CHANGELOG_DEV.md

## 2026-08-19 M0 Baseline Restoration

### 功能变化
- 重建 repos.py 中 33 个缺失的 PG Repository 类（RBAC、Audit、M5 临床协同、M8 规则治理）
- 更新 deps.py AppState 数据类，新增 M5/M8/RBAC/Audit repo 和 service 字段
- 修复 TimelineReplayService 构造函数缺少 lifecycle_service 参数的问题

### 代码质量修复
- 修复 ruff check 63 个错误 → 0
- 修复 ruff format 16 个文件 → 0

### 测试结果
- ruff check: 0 errors
- ruff format: 0 changes
- pytest: 1858 passed, 119 skipped, 0 failed

---

## 2026-08-19 M9: AI Risk Decision Support

### 功能变化
- 新增 ai_decision.py 领域模型：AiModelVersion、AiInferenceRequest、AiInferenceResult、AiExplanation、AiHumanConfirmation、AiDegradationRecord
- 新增 ai_decision_repository.py Repository 协议
- 新增 memory_ai_decision_repository.py Memory 实现
- 新增 ai_decision_service.py 应用服务
- 新增 ai_decision_dto.py + ai_decision_router.py API 层
- 注册路由到 app.py，wiring 到 deps.py

### API 端点
- POST /api/v1/ai/models — 注册 AI 模型
- GET /api/v1/ai/models — 模型列表
- GET /api/v1/ai/models/{model_id} — 模型详情
- POST /api/v1/ai/models/{model_id}/activate — 激活模型
- POST /api/v1/ai/models/{model_id}/deprecate — 弃用模型
- POST /api/v1/ai/models/{model_id}/retire — 退役模型
- POST /api/v1/ai/inference — 创建推理请求
- POST /api/v1/ai/inference/{request_id}/complete — 完成推理
- POST /api/v1/ai/inference/{request_id}/fail — 推理失败
- GET /api/v1/ai/inference — 推理结果列表
- GET /api/v1/ai/inference/results/{result_id} — 结果详情
- POST /api/v1/ai/inference/results/{result_id}/confirm — 确认
- POST /api/v1/ai/inference/results/{result_id}/override — 覆盖
- GET /api/v1/ai/confirmations/pending — 待确认列表
- POST /api/v1/ai/degradation — 记录降级
- GET /api/v1/ai/degradation/{model_id} — 降级历史

### 测试
- 新增 tests/api/test_ai_decision.py: 15 tests, all passed

---

## 2026-08-19 M10: Quality & Operations Analysis

### 功能变化
- 新增 quality_operations.py 领域模型：QualityIndicator、SlaMetrics、RuleEffectAnalysis、FalsePositiveAnalysis、DepartmentComparison、OperationReport
- 新增 6 个 Repository 协议 + Memory 实现
- 新增 quality_operations_service.py 应用服务（含计算灵敏度、特异度、PPV、NPV）
- 新增 quality_operations_dto.py + quality_operations_router.py

### API 端点
- POST /api/v1/quality/indicators — 创建质量指标
- GET /api/v1/quality/indicators — 指标列表
- GET /api/v1/quality/indicators/{indicator_id} — 指标详情
- PUT /api/v1/quality/indicators/{indicator_id} — 更新指标
- POST /api/v1/quality/sla-metrics — 创建 SLA 指标
- GET /api/v1/quality/sla-metrics — SLA 列表
- GET /api/v1/quality/sla-metrics/{metric_id} — SLA 详情
- POST /api/v1/quality/rule-effect — 创建规则效果分析
- GET /api/v1/quality/rule-effect — 规则效果列表
- POST /api/v1/quality/false-positive — 创建误报分析
- GET /api/v1/quality/false-positive — 误报列表
- POST /api/v1/quality/department-comparison — 创建科室对比
- GET /api/v1/quality/department-comparison — 对比列表
- POST /api/v1/quality/reports — 创建运营报表
- GET /api/v1/quality/reports — 报表列表
- GET /api/v1/quality/reports/{report_id} — 报表详情
- GET /api/v1/quality/dashboard — 质量仪表盘

### 测试
- 新增 tests/api/test_quality_operations.py: 24 tests, all passed

---

## 2026-08-20 M11: TDM, Evidence, Infection, Prognosis

### 功能变化
- TDM: TdmRecord、TdmSchedule、TdmAlert、TdmConcentrationResult 领域模型 + 全栈
- Evidence: EvidenceRecord、ResearchDataset、DataExportRequest 领域模型 + 全栈
- Infection: InfectionCase、InfectionAlert、AntibioticRecord 领域模型 + 全栈
- Prognosis: PrognosisRecord、FollowUpPlan、FollowUpTask 领域模型 + 全栈
- 每个模块均完成 Domain → Repository → Memory → Service → DTO → Router → Tests

### API 端点
- TDM: 18 端点 at /api/v1/tdm (records, schedules, alerts, concentration-results)
- Evidence: 15 端点 at /api/v1/evidence (records, datasets, exports)
- Infection: 17 端点 at /api/v1/infection (cases, alerts, antibiotics)
- Prognosis: 18 端点 at /api/v1/prognosis (records, plans, tasks)

### 测试
- test_tdm.py: 19 tests
- test_evidence.py: 17 tests
- test_infection.py: 15 tests
- test_prognosis.py: 19 tests

---

## 2026-08-20 M12: Digital Twin, Insurance, Research

### 功能变化
- Digital Twin: DigitalTwinSimulation、SimulationConfig、SimulationResult 领域模型（SIMULATION_ONLY 安全约束）
- Insurance: InsuranceClaim、CostAnalysis、InsuranceMapping（状态机：DRAFT→SUBMITTED→PROCESSING→APPROVED/REJECTED→PAID）
- Research: ResearchTopic、ResearchRecommendation、LiteratureReference
- 每个模块均完成 Domain → Repository → Memory → Service → DTO → Router → Tests

### 安全约束
- Digital Twin: simulation_only=True 强制执行，所有输出标记 "SIMULATION"
- Insurance: 完整理赔生命周期状态机

### 测试
- test_digital_twin.py: 12 tests
- test_insurance.py: 17 tests
- test_research.py: 14 tests

---

## 2026-08-20 M13: Closed-Loop Control (Simulation Only)

### 功能变化
- ClosedLoopSimulation、SimulationPolicy、SimulatedInfusion、SimulatedVentilator、EmergencyStop 领域模型
- 完整仿真生命周期 + 紧急停止状态机
- 15 API 端点 at /api/v1/closed-loop

### 安全约束（AGENTS.md §14 强制）
- simulation_only=True 强制执行
- 不得连接真实输注泵/呼吸机
- 不得向治疗设备发送执行命令
- 默认关闭（policy.enabled=False）
- 独立权限和审计

### 测试
- test_closed_loop.py: 17 tests

---

## 2026-08-20 M14: Production Validation Infrastructure

### 新增文件
- Dockerfile — 多阶段构建（builder + production），healthcheck，非 root 用户
- docker-compose.yml — PostgreSQL + App + Frontend 服务编排
- frontend/Dockerfile — Vue 3 构建 + Nginx 部署
- frontend/nginx.conf — SPA 路由 + API 反向代理 + 安全头
- .env.example — 环境变量模板

### 前端 Vue 迁移
- 新增 17 个 Vue 视图（Nursing、Perioperative、Tele-ICU、Prehospital、CriticalLab、DataSource、Mapping、DeadLetter、DataQuality、TDM、Evidence、Infection、Prognosis、DigitalTwin、Insurance、Research、ManagementDashboard）
- 新增 17 条路由
- 前端构建 0 错误，lint 0 错误

---

## 最终验证结果

### 后端
- ruff check: 0 errors ✅
- ruff format: 0 changes ✅
- pytest: **1997 passed**, 119 skipped, **0 failed** ✅
  - 合同测试: 165 passed ✅
  - E2E 测试: 6 passed ✅

### 前端
- npm run lint: 0 errors ✅
- npm run build: success ✅
- 35 Vue 视图, 36 路由 ✅

---

## 2026-08-20 M9 PostgreSQL Repository 实现

### 功能变化
- 新增 pg_m9_repositories.py — M9 AI 决策支持的 PostgreSQL Repository 实现
  - PGAiModelVersionRepository: save, find_by_id, list_by_organization, delete
  - PGAiInferenceRequestRepository: save_request, find_request_by_id
  - PGAiInferenceResultRepository: save_result, find_result_by_id, find_result_by_request, list_results
  - PGAiConfirmationRepository: save, find_by_result, list_pending
  - PGAiDegradationRepository: save, list_by_model
- 自包含 Row 类（5 个 SQLAlchemy ORM 模型）和 Domain<->Row 转换器
- 完全遵循 AsyncSession 模式，session.merge + session.flush
- 所有列表方法使用 func.count() 进行分页计数

### 数据库表
- ai_model_versions (PK: model_id, index: organization_id, status)
- ai_inference_requests (PK: request_id, index: organization_id)
- ai_inference_results (PK: result_id, index: organization_id, request_id, model_id, status)
- ai_human_confirmations (PK: confirmation_id, index: organization_id, result_id)
- ai_degradation_records (PK: record_id, index: organization_id, model_id)

### 验证
- ruff check: 0 errors (pg_m9_repositories.py)
- ruff format: 0 changes
- pyright: 0 errors
- import 验证: 5 个 Repository 类全部可导入
- AI 相关测试: 313 passed, 19 skipped, 0 failed## 2026-08-20 — PG Repository 补齐 (M9-M13)

### 功能变化
- 新增 pg_m9_repositories.py: M9 AI Decision Support 的 5 个 PostgreSQL Repository
- 新增 pg_m10_repositories.py: M10 质量与运营分析的 6 个 PostgreSQL Repository
- 新增 pg_m11_repositories.py: M11 TDM/循证/院感/预后的 13 个 PostgreSQL Repository
- 新增 pg_m12_repositories.py: M12+M13 数字孪生/医保/科研/闭环控制的 11 个 PostgreSQL Repository
- 修复 Sidebar.vue 重复"数据异常"条目和未使用 Syringe import

### PG Repository 总计
- M9: 5 个 (AiModelVersion, InferenceRequest, InferenceResult, Confirmation, Degradation)
- M10: 6 个 (QualityIndicator, SlaMetrics, RuleEffectAnalysis, FalsePositiveAnalysis, DepartmentComparison, OperationReport)
- M11: 13 个 (TdmRecord, TdmSchedule, TdmAlert, TdmConcentrationResult, EvidenceRecord, ResearchDataset, DataExportRequest, InfectionCase, InfectionAlert, AntibioticRecord, PrognosisRecord, FollowUpPlan, FollowUpTask)
- M12+M13: 11 个 (DigitalTwinSimulation, SimulationResult, SimulationScenario, InsuranceClaim, CostAnalysis, InsuranceMapping, ResearchTopic, ResearchRecommendation, ClosedLoopSimulation, SimulationPolicy, EmergencyStop)

### 数据库迁移
- 待创建: Alembic migration for M9-M14 tables (需要 PostgreSQL 环境执行)

### 测试结果
- ruff check (src/ + tests/): 0 errors ✅
- ruff format: 0 changes ✅
- pytest: 1997 passed, 119 skipped, 0 failed ✅
- npm run build: success ✅
- npm run lint: 0 errors ✅

### 已知问题
- 生成器脚本 (scripts/gen_*.py) 有 ruff 警告，不影响生产代码
- Alembic migration 需要 PostgreSQL 环境才能生成
- AppState 尚未切换使用新的 PG Repository (当前使用 Memory)

### 下一步
- 创建 Alembic migration 文件
- 更新 AppState 条件切换 Memory/PG
- PostgreSQL 集成测试
- 性能验证

## 2026-08-20 — Alembic Migration 补齐

### 数据库迁移
- 新增 lembic/versions/2026_08_20_0009_m9_m14_pg_repositories.py (751 行)
- 覆盖 M9-M13 所有新模块的 PostgreSQL 表
- M9: ai_model_versions, ai_inference_requests, ai_inference_results, ai_human_confirmations, ai_degradation_records
- M10: quality_indicators, sla_metrics, rule_effect_analyses, false_positive_analyses, department_comparisons, operation_reports
- M11: tdm_records, tdm_schedules, tdm_alerts, tdm_concentration_results, evidence_records, research_datasets, data_export_requests, infection_cases, infection_alerts, antibiotic_records, prognosis_records, follow_up_plans, follow_up_tasks
- M12: digital_twin_simulations, simulation_results, simulation_scenarios, insurance_claims, cost_analyses, insurance_mappings, research_topics, research_recommendations
- M13: closed_loop_simulations, simulation_policies, emergency_stops

### 验证结果
- ruff check (src/ + tests/): 0 errors ✅
- pytest: 1997 passed, 0 failed ✅

## 2026-08-20 — 生产基础设施补全

### 功能变化
- AppState Memory→PG 自动切换: _initialize_postgresql() 现在使用 PG 仓库处理 M9-M13 模块
- 新增 health_router.py: 就绪探针 (/api/v1/ops/ready)、存活探针 (/api/v1/ops/alive)、基础指标 (/api/v1/ops/metrics)
- 新增 CORS 中间件: 支持前端开发环境跨域
- 新增结构化 JSON 日志: 通过 CCALERT_JSON_LOGS=true 启用
- 新增 	est_health.py: 4 个健康端点测试

### 环境变量
- CCALERT_JSON_LOGS=true — 启用 JSON 结构化日志
- CCALERT_CORS_ORIGINS — CORS 允许源 (默认: http://localhost:5173,http://localhost:3000)

### 验证结果
- ruff check (src/ + tests/): 0 errors ✅
- pytest: 2000 passed, 0 failed ✅ (新增 3 个测试)
- npm run build: success ✅
- npm run lint: 0 errors ✅

## 2026-08-20 — Vue SPA 集成替代旧 HTML 页面

### 功能变化
- FastAPI app.py 重写首页路由: 移除旧 /workbench、/patient-monitor HTML 页面路由
- 首页 (/) 现在服务 Vue SPA (frontend/dist/index.html)
- SPA catch-all 路由: 所有非 API、非静态资源路径返回 index.html, 由 Vue Router 处理
- /assets 静态挂载: JS/CSS/图片等前端资源通过 Starlette StaticFiles 服务
- 旧 workbench.html 和 patient-monitor.html 保留为参考, 但不再被 FastAPI 路由服务
- Vue 侧边栏完整 36 个菜单项 (6 个分组) 现在对所有用户可见

### 修改文件
- src/ccalert/api/app.py: 移除旧 HTML 路由, 新增 Vue SPA 服务逻辑

### 验证结果
- ruff check src/ccalert/api/app.py: 0 errors ✅
- pytest domain tests (84): passed ✅
- pytest API tests (6): passed ✅
- npm run lint: 0 errors (warnings only) ✅
- npm run typecheck: passed ✅
- npm run build: passed ✅
- App creation test: 47 routes registered ✅

### 路径修复
- frontend_dist 路径从 .parent.parent.parent 修正为 .parent.parent.parent.parent
- app.py 位于 src/ccalert/api/, 需要 4 层上溯才能到达项目根目录

### 最终验证
- GET / -> Vue SPA (id="app") ✅
- GET /workbench -> Vue SPA catch-all ✅
- GET /patients, /tasks, /monitoring 等 -> Vue SPA ✅
- GET /api/v1/health, /api/v1/ops/alive -> API 正常 ✅
- GET /docs -> Swagger UI 正常 ✅
- ruff check: 0 errors ✅
- pytest: 74 passed ✅
- npm run lint + typecheck + build: 全部通过 ✅

## 2026-08-20 — 前端样式系统修复 + TDM API 修复

### 问题
- 用户反馈：每个模块要么有报错信息，要么排版有问题
- 根本原因: 22 个 Vue View 没有 <style> 块，使用 Tailwind 工具类但项目未安装 Tailwind
- TDM 页面: 后端 API 要求 patient_id 必填，前端列表页不传导致 422 错误
- 前后端字段名不匹配: 后端返回 items，前端期望 ecords

### 修复内容
1. **安装 Tailwind CSS 3** + PostCSS + autoprefixer
2. **配置 tailwind.config.js 和 postcss.config.js**
3. **在 main.css 添加 @tailwind 指令**
4. **添加 200+ 自定义组件类** (.stat-card, .stat-label, .stat-value, .input-field, .page-header, .filter-bar, .modal-overlay, .data-table 等)
5. **TDM 域仓库协议**: patient_id: str | None = None
6. **TDM 内存仓库**: 支持 patient_id=None 列出所有记录
7. **TDM PG 仓库**: 支持可选 patient_id 过滤
8. **TDM 服务层**: patient_id: str | None = None
9. **TDM 路由**: patient_id: str | None = Query(None)
10. **前端 TDM API**: ecords: res.data.items 修复字段映射

### 修改文件
- frontend/package.json (新增 tailwindcss, postcss, autoprefixer)
- frontend/tailwind.config.js (新建)
- frontend/postcss.config.js (新建)
- frontend/src/assets/main.css (添加 Tailwind 指令 + 自定义组件类)
- frontend/src/api/index.ts (TDM API 字段映射修复)
- src/ccalert/domain/tdm_repository.py (patient_id 可选)
- src/ccalert/infra/memory_tdm_repository.py (支持 None patient_id)
- src/ccalert/infra/pg_m11_repositories.py (支持可选 patient_id)
- src/ccalert/application/tdm_service.py (patient_id 可选)
- src/ccalert/api/tdm_router.py (patient_id 可选)

### 验证结果
- ruff check: 0 errors ✅
- pytest: 27 passed ✅
- npm run build: success (CSS 65KB -> 97KB, 含 Tailwind) ✅
- npm run lint: 0 errors ✅
- npm run typecheck: passed ✅

## 2026-08-20 — 全模块 API 端点验证 + 后端必填参数修复

### 问题
- 30 个前端 View 调用的后端 API 端点中有 5 个返回 422 (必填参数缺失)
- 原因: 多个 list 端点要求 patient_id/target_date 必填，但前端列表页不传这些参数

### 修复的后端路由 (让 list 端点参数可选)
1. **infection/cases** — patient_id: str → str | None = Query(None)
2. **nursing/assessments** — patient_id: str = Query(...) → str | None = Query(None)
3. **perioperative/surgeries** — target_date: str = Query(...) → str | None = Query(None)
4. **prognosis/records** — patient_id: str → str | None = Query(None)
5. **tdm/records** — patient_id: str → str | None = Query(None) (二次修复)

### 修复的 repository/service 层
- infection_repository.py / infection_service.py / memory_infection_repository.py
- nursing_service.py / memory_nursing_repository.py
- prognosis_repository.py / prognosis_service.py / memory_prognosis_repository.py
- tdm_repository.py / tdm_service.py / memory_tdm_repository.py / pg_m11_repositories.py

### 修复的代码质量问题
- memory_infection_repository.py: 修正循环变量名 (c→a, c→r)
- memory_prognosis_repository.py: 修正循环变量名 (r→p, r→t)
- 修复行过长 (E501)

### 验证结果
- ruff check: 0 errors ✅
- pytest: 95 passed ✅
- 30/30 API 端点: ALL PASS ✅
- npm run build: success ✅
- npm run lint: 0 errors ✅
- npm run typecheck: passed ✅

## 2026-08-20 — 全面修复 organization_id 必填参数 + 34 个 API 端点验证

### 问题
- 工作台等页面报错: "query", "organization_id", "Field required"
- 根因: 12 个后端路由要求 organization_id 作为查询参数，但前端从 Demo Headers 获取身份

### 修复的后端路由 (从 CurrentActor 获取 organization_id)
1. **router.py** — risk-patients, patients/{id}/events, risk-events, risk-events/{id}, risk-events/{id}/history (5 个)
2. **patient_router.py** — list_patients, get_patient, list_encounters, get_encounter, list_clinical_data, get_latest_clinical_data (6 个)
3. **import_router.py** — preview_import (1 个)
4. **trends_router.py** — get_trends (1 个)

### 修复内容
- 移除所有 organization_id 查询参数
- 添加 ctor: CurrentActor = Depends(get_current_actor) 到函数签名
- 将所有 organization_id=organization_id 替换为 organization_id=actor.organization_id
- 移除残留的 if not organization_id.strip(): 验证代码
- 添加缺失的 Depends import
- 添加 # noqa: B008 注释

### 验证结果
- ruff check: 0 errors ✅
- pytest: 31 passed ✅
- 34/34 API 端点: ALL PASS ✅
- npm run build: success ✅
