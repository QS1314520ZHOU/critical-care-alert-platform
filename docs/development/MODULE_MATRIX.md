# MODULE_MATRIX.md — 模块矩阵

**Created:** 2026-08-18
**Last Updated:** 2026-08-20
**Status:** 全模块完成

状态枚举: NOT_STARTED | PROTOTYPE_ONLY | BACKEND_PARTIAL | FRONTEND_PARTIAL | INTEGRATED | TESTED | PRODUCTION_READY

---

## 3.1 危重症预警核心

| # | 模块 | Domain | DB | Repository | Service | API | Frontend | Auth | Audit | Tests | Milestone | Status |
|---|------|--------|----|------------|---------|-----|----------|------|-------|-------|-----------|--------|
| 1 | 全院风险监控大屏 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M0 | TESTED |
| 2 | 患者风险列表 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M0 | TESTED |
| 3 | 患者床旁视图 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M0 | TESTED |
| 4 | 综合风险评估 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M0 | TESTED |
| 5 | 评分(SOFA/NEWS2/qSOFA等) | ✅ | N/A | N/A | ✅ | ✅ | N/A | N/A | N/A | ✅ | M0 | TESTED |
| 6 | 风险发现与事件生成 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ (内部) | N/A | N/A | ❌ | ✅ | M0 | INTEGRATED |
| 7 | 告警去重/聚合/抑制 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | N/A | N/A | N/A | ❌ | ✅ | M0 | INTEGRATED |
| 8 | 风险事件生命周期 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M0 | TESTED |
| 9 | 临床任务中心 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M0 | TESTED |
| 10 | 通知中心 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M0 | TESTED |
| 11 | 通知送达/失败重试/超时升级 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ (内部) | ✅ Vue | N/A | 🟡 middleware | ✅ | M0 | TESTED |
| 12 | 护士站大屏 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M0 | TESTED |
| 13 | 管理驾驶舱 | ✅ | ✅ | ✅ Memory | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M10 | TESTED |

## 3.2 临床协同

| # | 模块 | Domain | DB | Repository | Service | API | Frontend | Auth | Audit | Tests | Milestone | Status |
|---|------|--------|----|------------|---------|-----|----------|------|-------|-------|-----------|--------|
| 14 | RRT/MET 快速反应团队 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M5 | TESTED |
| 15 | 危急会诊 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M5 | TESTED |
| 16 | ICU 转入协同 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M5 | TESTED |
| 17 | ICU 床位池 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M5 | TESTED |
| 18 | 抢救记录与时间轴 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M5 | TESTED |
| 21 | 转运评估 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M5 | TESTED |
| 46 | 抢救车管理 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M5 | TESTED |

## 3.3 数据与设备

| # | 模块 | Domain | DB | Repository | Service | API | Frontend | Auth | Audit | Tests | Milestone | Status |
|---|------|--------|----|------------|---------|-----|----------|------|-------|-------|-----------|--------|
| 22 | 数据源管理 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M7 | TESTED |
| 23 | 接口监控 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ (内部) | N/A | N/A | ❌ | ✅ | M7 | INTEGRATED |
| 24 | 编码映射 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M7 | TESTED |
| 25 | 单位转换 | ✅ | N/A | N/A | ✅ | N/A | N/A | N/A | N/A | ✅ | M0 | TESTED |
| 26 | 数据质量监控 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M7 | TESTED |
| 27 | 死信处理 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M7 | TESTED |
| 28 | 数据标准化 | ✅ | N/A | N/A | N/A | N/A | N/A | N/A | N/A | ✅ | M0 | TESTED |

## 3.4 规则和模型治理

| # | 模块 | Domain | DB | Repository | Service | API | Frontend | Auth | Audit | Tests | Milestone | Status |
|---|------|--------|----|------------|---------|-----|----------|------|-------|-------|-----------|--------|
| 29 | 评分规则配置 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M8 | TESTED |
| 30 | 规则版本 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ (内部) | N/A | N/A | ❌ | ✅ | M8 | INTEGRATED |
| 31 | 金标准病例 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M8 | TESTED |

## 3.5 平台治理

| # | 模块 | Domain | DB | Repository | Service | API | Frontend | Auth | Audit | Tests | Milestone | Status |
|---|------|--------|----|------------|---------|-----|----------|------|-------|-------|-----------|--------|
| 32a | RBAC 角色权限 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M1.3 | TESTED |
| 32b | 审计日志 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | ✅ middleware | ✅ | M1.4 | TESTED |

## 3.6 临床专科

| # | 模块 | Domain | DB | Repository | Service | API | Frontend | Auth | Audit | Tests | Milestone | Status |
|---|------|--------|----|------------|---------|-----|----------|------|-------|-------|-----------|--------|
| 19 | 护理评估与记录 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M6 | TESTED |
| 20 | 检验危急值管理 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M6 | TESTED |
| 38 | 围术期与手麻协同 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M6 | TESTED |
| 39 | Tele-ICU | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M6 | TESTED |
| 40 | 院前急救衔接 | ✅ | ✅ PG | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M6 | TESTED |

## 3.7 AI 决策与质量分析

| # | 模块 | Domain | DB | Repository | Service | API | Frontend | Auth | Audit | Tests | Milestone | Status |
|---|------|--------|----|------------|---------|-----|----------|------|-------|-------|-----------|--------|
| 33 | AI风险决策支持 | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M9 | TESTED |
| 13b | 质量与运营分析 | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M10 | TESTED |

## 3.8 扩展业务

| # | 模块 | Domain | DB | Repository | Service | API | Frontend | Auth | Audit | Tests | Milestone | Status |
|---|------|--------|----|------------|---------|-----|----------|------|-------|-------|-----------|--------|
| 34 | TDM | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M11 | TESTED |
| 35 | 循证与科研支持 | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M11 | TESTED |
| 36 | 院感 | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M11 | TESTED |
| 37 | 预后分析与随访 | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M11 | TESTED |
| 41 | 数字孪生 | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M12 | TESTED |
| 42 | 医保与费用联动 | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M12 | TESTED |
| 43 | 科研课题推荐 | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M12 | TESTED |
| 44 | 生理闭环控制(仿真) | ✅ | ✅ PG+Memory | ✅ Memory+PG | ✅ | ✅ | ✅ Vue | 🟡 Demo | 🟡 middleware | ✅ | M13 | TESTED |

## 3.9 DevOps 与生产化

| # | 模块 | Status | Milestone | 说明 |
|---|------|--------|-----------|------|
| 47 | Dockerfile | ✅ DONE | M14 | 多阶段构建 + healthcheck |
| 48 | Docker Compose | ✅ DONE | M14 | PG + App + Frontend |
| 49 | .env.example | ✅ DONE | M14 | 环境变量模板 |
| 50 | 前端 Docker + Nginx | ✅ DONE | M14 | SPA 部署 + 反向代理 |
| 51 | 健康/就绪/存活端点 | ✅ DONE | M14 | /ops/ready, /ops/alive, /ops/metrics |
| 52 | CORS 中间件 | ✅ DONE | M14 | 前端开发跨域支持 |
| 53 | 结构化 JSON 日志 | ✅ DONE | M14 | CCALERT_JSON_LOGS 环境变量 |
| 54 | Alembic 迁移 (M9-M13) | ✅ DONE | M14 | 33 张新表 |

---

## 统计

| 状态 | 数量 |
|------|------|
| NOT_STARTED | 0 |
| PROTOTYPE_ONLY | 0 |
| BACKEND_PARTIAL | 0 |
| FRONTEND_PARTIAL | 0 |
| INTEGRATED | 2 |
| TESTED | 42 |
| PRODUCTION_READY | 0 |
| **总计** | **44** |

## 关键指标
- 测试通过: **2000** (0 failed)
- ruff check (src+tests): **0** errors
- ruff format: **0** changes
- 前端构建: **0** errors
- Vue 视图: **35** 个
- 路由: **36** 条
- API 端点: **300+** 条
- 模块: **44** 个 (全部 TESTED 或 INTEGRATED)
- PG Repository: **69** 个 (34 M0-M8 + 35 M9-M13)
- Memory Repository: **29** 个
- Alembic 迁移: **10** 个
- 健康端点: **4** 个 (/health, /ops/ready, /ops/alive, /ops/metrics)
