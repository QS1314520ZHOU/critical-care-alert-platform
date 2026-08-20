# SECURITY_MODEL.md — 安全模型

**Created:** 2026-08-18

---

## 当前状态

### 已实现
- Demo 模式通过 `X-Demo-Actor-*` Header 伪造身份
- `CurrentActor` 模型（actor_id, organization_id, facility_id, roles）
- Non-demo 模式返回 401
- 风险事件查询按 organization_id 过滤
- 任务查询按 organization_id 过滤
- Cross-org 访问测试

### 待实现（M1）

#### 认证
- DevIdentityProvider（开发环境）
- Production IdentityProvider 接口
- Demo/Production 隔离
- 预留 OIDC/OAuth2/SSO 适配

#### 授权 (RBAC)
- Permission 模型
- Role 模型
- User-Role 关联
- Organization Scope
- Facility Scope
- Department Scope
- Ward Scope
- Self/Assigned Patient Scope

#### 审计
- AuditEvent 模型
- AuditRepository
- 写操作审计
- 查询和导出审计
- 敏感信息脱敏

#### 安全规则
1. 不信任普通业务请求体里的 actor_id
2. 不允许客户端自由决定 organization_id
3. 操作者和机构信息来自认证上下文
4. Repository 查询强制 Tenant Scope
5. 所有写操作记录审计
6. Demo Router 只在 Demo 模式下注册
7. 生产环境不得使用 Demo Header
8. 日志不得记录患者敏感信息、Token 和密码

---

## 环境隔离

| 环境 | CCALERT_DEMO_MODE | CCALERT_STORAGE_BACKEND | 认证 |
|------|-------------------|------------------------|------|
| 开发 | true | memory | Demo Header |
| 测试 | true (自动) | memory | Demo Header |
| 预生产 | false | postgresql | OIDC |
| 生产 | false | postgresql | OIDC/SSO |
