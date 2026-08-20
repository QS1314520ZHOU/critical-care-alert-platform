# CURRENT_SPRINT.md

**Created:** 2026-08-19
**Last Updated:** 2026-08-20
**Sprint:** Vue SPA 集成 — 前端完整部署

---

## 当前切片

### 目标
FastAPI 服务 Vue SPA 替代旧 HTML 页面, 确保用户访问首页时看到完整的 Vue 侧边栏 (36 个菜单项, 6 个分组)

### 修改内容
- `src/ccalert/api/app.py`: 移除 `/workbench` 和 `/patient-monitor` 旧 HTML 路由
- 新增 Vue SPA 服务逻辑: `/` 返回 `index.html`, `/assets` 挂载静态文件, `/{path:path}` catch-all
- 旧 HTML 页面保留但不再被路由引用

### 验证结果
- ruff check: 0 errors ✅
- pytest domain + API: 90 passed ✅
- npm run lint: 0 errors ✅
- npm run typecheck: passed ✅
- npm run build: passed ✅
- App routes: 47 registered ✅

### 下一步
- 启动 FastAPI 应用验证浏览器侧边栏显示 36 个菜单项
- 确认 SPA 路由导航正常
- 继续 AGENTS.md 剩余任务 (Alembic migration 执行, 性能基准, 安全扫描等)
