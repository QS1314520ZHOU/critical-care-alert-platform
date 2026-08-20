# MASTER_PLAN.md — 全院危重症早期预警与处置平台

**Created:** 2026-08-18
**Last Updated:** 2026-08-18
**Status:** M1.5 COMPLETE，进入 M2/M3

---

## 1. 项目总体目标

建设一个完整、真实、可测试、可部署、可维护的全院危重症早期预警、临床协同、规则治理、数据治理与质量管理平台。

核心能力域：
- 全院风险监控与早期预警
- 临床协同（RRT/MET、会诊、ICU 转入）
- 通知与任务平台
- 数据接入和质量治理
- 规则和模型治理
- AI 决策支持
- 质量与运营分析
- 扩展模块（TDM、院感、科研）

---

## 2. 技术栈

| 层 | 技术 |
|---|------|
| 语言 | Python 3.12 |
| 框架 | FastAPI 0.141+, Pydantic v2 |
| 数据库 | PostgreSQL (asyncpg + SQLAlchemy 2.0) |
| 迁移 | Alembic |
| 前端 | Vue 3 / TypeScript / Vite / Pinia |
| 测试 | pytest + pytest-asyncio + Vitest |
| Lint | ruff + ESLint |
| 类型检查 | pyright (strict) + vue-tsc |
| CI | GitHub Actions |

---

## 3. 架构原则

```
Domain → Application → Infrastructure → API → Frontend
```

- Domain 不依赖 FastAPI、SQLAlchemy、具体数据库
- Repository 接口 (Protocol) 与实现分离
- 所有写操作通过 Application Service 或 Command Handler
- 同一业务状态只有一个权威状态机
- Event、Task、Notification、Audit 事务一致性
- 每个 Request / UoW 使用独立 AsyncSession
- 禁止全应用共享可变 AsyncSession
- FastAPI lifespan 管理 Engine、后台任务和资源关闭
- Memory 与 PostgreSQL 通过相同 Repository 契约测试

---

## 4. 业务域与模块依赖

### 基础层（M0-M1）
- M0: 审计与基线 ✅
- M1: 生产基础与安全边界 ✅ (M1.1-M1.5 完成)
  - PostgreSQL AsyncSession 生命周期 ✅
  - FastAPI lifespan ✅
  - 认证上下文 (CurrentActor) ✅
  - RBAC + 数据范围权限 ✅
  - 多租户隔离 ✅
  - 审计日志 ✅
  - API 安全迁移 ✅

### 前端工程化（M2）
- M2: Vue 3 + TypeScript + Vite + Pinia + OpenAPI 客户端 ✅ (基础完成)

### 核心业务（M3-M6）
- M3: 风险事件完整闭环 — 待统一 LifecycleService 与 WorkflowService
- M4: 通知与任务平台
- M5: RRT、会诊和 ICU 协同
- M6: 护理与专科场景

### 数据与治理（M7-M9）
- M7: 数据接入和质量治理
- M8: 规则和模型治理
- M9: AI 决策支持

### 运营与扩展（M10-M14）
- M10: 质量与运营分析
- M11: 科研与扩展模块
- M12-M14: 远期模块 + 生产化验收

### 依赖关系

```
M0 → M1 → M2 → M3 → M4 → M5 → M6
                    ↓
                  M7 → M8 → M9
                    ↓
                  M10 → M11 → M12 → M13 → M14
```

---

## 5. 技术债务清单

| # | 问题 | 影响 | 优先级 | 状态 |
|---|------|------|--------|------|
| 1 | ~~无 FastAPI lifespan 管理~~ | Engine/资源无法正确清理 | M1.1 | ✅ 已修复 |
| 2 | ~~AppState 共享所有服务和 Repository~~ | 无法实现请求级隔离 | M1.1 | ✅ 已修复 |
| 3 | ~~Demo 模式使用 Header 伪造身份~~ | 安全风险 | M1.2 | ✅ 已修复 |
| 4 | ~~LifecycleCommandRequest 含 actor_id/organization_id~~ | 客户端可伪造身份 | M1.5 | ✅ 已修复 |
| 5 | ~~PostgreSQL 模式创建长连接 Session~~ | 违反请求级隔离原则 | M1.1 | ✅ 已修复 |
| 6 | Memory UoW 使用 asyncio.Lock 模拟事务 | 不能反映真实并发行为 | M1.1 | 待修复 |
| 7 | LifecycleService 与 WorkflowService 两套写路径 | 状态转换不一致风险 | M3 | 待统一 |
| 8 | ~~无审计日志实现~~ | 合规风险 | M1.4 | ✅ 已修复 |
| 9 | ~~无 RBAC/Permission 模型~~ | 权限无法管理 | M1.3 | ✅ 已修复 |
| 10 | 30 个 HTML 原型未迁移前端框架 | 维护成本高 | M2 | 部分完成 |
| 11 | type: ignore 有 18 处 | 类型安全降低 | 渐进修复 | 进行中 |
| 12 | 部分 DTO 使用 StrEnum 但字段类型为 str | 类型不一致 | 渐进修复 | 进行中 |

---

## 6. 风险

| 风险 | 概率 | 影响 | 缓解 |
|------|------|------|------|
| 临床规则缺乏真实数据验证 | 高 | 高 | 标记为 EXPERIMENTAL，建立金标准流程 |
| 前端迁移范围大 | 高 | 中 | 分模块迁移，保持旧页面可用 |
| PostgreSQL 集成测试依赖数据库 | 中 | 中 | 保留 Memory 测试为 CI 默认 |
| 多租户边界漏洞 | 中 | 高 | 每个模块写隔离测试 ✅ |
| 状态机两套写路径 | 高 | 高 | M3 统一前保持测试覆盖 |

---

## 7. 验收标准

### 代码质量
- `ruff check .` 零错误 ✅
- `ruff format --check .` 零格式差异 ✅
- `pyright` 零错误（strict mode）✅
- `pytest -v --tb=short` 零失败 ✅

### 模块完成（TESTED）
- 业务用例 + 状态机 + Domain Model
- DTO + Repository Protocol + Memory + PostgreSQL
- Alembic Migration
- Application Service + API Router
- 认证 + 授权 + Tenant Scope + Audit
- 前端真实 API 接入
- Loading/Empty/Error 状态
- Domain/Application/Repository/Integration/API/Permission/Frontend 测试
- 关键流程 E2E
- 文档 + 全部 CI 通过

### 生产就绪（PRODUCTION_READY）
- 以上全部
- 性能验证 + 安全验证
- 监控 + 告警 + 部署文档 + 备份恢复
- 故障演练 + 用户验收 + 临床规则验证
- **Agent 不得自行标记为 PRODUCTION_READY**

---

## 8. 当前状态（M1.5 COMPLETE）

### 已完成
- M0: 审计与基线 ✅
- M1.1: FastAPI lifespan + Engine 生命周期 ✅
- M1.2: IdentityProvider + TenantContext ✅
- M1.3: RBAC + DataScope 模型 + Enforcement ✅
- M1.4: 审计日志 + AuditInterceptor ✅
- M1.5: API 安全迁移 — 所有端点使用 CurrentActor ✅
- M2 基础: Vue 3 + TypeScript + Vite + Pinia + 组件 + 路由 ✅
- 仓库结构完整（domain/application/infra/api/web/tests）
- 领域模型丰富（RiskEvent、ClinicalTask、Notification、ClinicalData 等）
- 评分引擎（SOFA、SOFA2、qSOFA、NEWS2、GCS、MEWS、AKI）
- 事件生成管道（Finding → Event）
- 工作流状态机（OPEN → ... → RESOLVED）
- Memory + PostgreSQL Repository 完整实现
- API Router 覆盖核心业务
- 30 个 HTML 原型
- 1446 测试通过、118 跳过
- 前端 8 个 Vue 视图 + AppShell + Pinia stores

### 安全边界
- 所有 API 端点使用 CurrentActor 从认证上下文获取身份
- 客户端不再能伪造 actor_id / organization_id
- RBAC 权限检查已就位
- 多租户隔离测试已就位
- 审计日志自动记录所有写操作

### 下一步
1. **M3**: 统一 LifecycleService 与 WorkflowService，完善风险事件闭环
2. **M2 续**: 逐模块将 HTML 原型迁移为 Vue 组件
3. **M4**: 通知与任务平台完善
