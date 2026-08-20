# FRONTEND_ARCHITECTURE.md — 前端架构

**Created:** 2026-08-18

---

## 当前状态

### HTML 原型（30 个页面）
- 使用原生 HTML/CSS/JavaScript
- 静态 Mock 数据
- 通过 FastAPI 直接读文件返回
- 无组件化、无路由、无状态管理

### 静态资源
- `web/static/design-system.css` — 设计系统
- `web/static/clinical-ui.css` — 临床 UI 样式
- `web/static/clinical-api.js` — API 调用封装

---

## 目标架构（M2）

### 技术栈
- Vue 3 (Composition API + `<script setup>`)
- TypeScript
- Vite
- Vue Router
- Pinia (状态管理)
- OpenAPI 生成客户端
- Vitest (单元测试)
- Playwright (E2E)

### 组件体系
- AppShell (布局)
- Sidebar / Header / Breadcrumb
- PatientContextHeader
- RiskBadge / RiskLevelTag
- ClinicalTimeline
- TaskPanel / NotificationPanel
- EvidenceTable / MissingDataPanel
- DataQualityBanner
- PermissionGuard
- LoadingState / EmptyState / ErrorState
- ConflictDialog
- AuditTimeline
- 统一表格、筛选、分页
- 统一表单、Modal
- 统一图表组件

### 迁移策略
1. 逐模块迁移，每次迁移后保证新旧能力可验证
2. 旧 HTML 页面保留为视觉参考
3. 新前端通过 OpenAPI 客户端接入真实 API
4. 完成迁移后再删除对应旧页面

### 页面优先级
1. 工作台 (workbench)
2. 监控大屏 (monitoring-dashboard)
3. 患者床旁视图 (patient-monitor)
4. 临床任务中心 (clinical-task-center)
5. 通知中心 (notification-center)
6. 全院大屏 (big-screen)
7. 护士站大屏 (nurse-station)
8. 其他业务页面按里程碑顺序迁移

---

## 禁止事项
- 每个页面复制一套 Sidebar
- 使用固定数组冒充数据库
- 使用 Math.random() 冒充实时数据
- 使用 alert() 或 Toast 冒充业务完成
- 在前端写死操作者身份
- 只处理成功状态
- 只靠颜色表达风险状态
- 在前端绕过状态机
