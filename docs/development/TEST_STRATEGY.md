# TEST_STRATEGY.md — 测试策略

**Created:** 2026-08-18

---

## 测试层级

### 1. Domain 单元测试
- 枚举完整性
- 状态机全转换
- 评分计算（Golden Dataset）
- 领域事件生成
- 单位转换
- 去重策略

### 2. Application 测试
- LifecycleService 状态转换
- EventGenerationService 事件创建
- WorkflowService 全链路
- TimelineReplayService 回放
- 任务同步

### 3. Repository 契约测试
- Memory 实现测试
- PostgreSQL 集成测试（需数据库）

### 4. API 测试
- HTTP 状态码
- DTO 字段验证
- 路由唯一性
- 认证/授权

### 5. 集成测试
- 跨组件流程
- 事务一致性

### 6. 前端测试（M2 后）
- 组件测试
- E2E (Playwright)

---

## 当前测试文件

| 目录 | 文件数 | 覆盖 |
|------|--------|------|
| tests/ (根) | 16 | Domain + 工厂 |
| tests/api/ | 15 | API + 路由 |
| tests/application/ | 5 | 服务层 |
| tests/contracts/ | 7 | Port 契约 |
| tests/domain/ | 8 | 领域事件 + 时间线 |
| tests/fixtures/ | 2 | 测试数据 |
| tests/postgresql/ | 5 | PG 集成 |
| tests/reference_cases/ | 7 | 评分 Golden Dataset |
| tests/scoring/ | 5 | 评分引擎 |
| tests/web/ | 4 | HTML 页面 |

---

## CI 命令

```bash
ruff check .
ruff format --check .
pyright
pytest -v --tb=short
```

---

## 待补充

- 并发乐观锁测试
- 并发幂等测试
- 事务回滚测试
- 跨组织隔离测试
- 数据范围权限测试
- 边界值测试
- OpenAPI Schema 测试
- 安全依赖扫描
- Secret 扫描
