# DEPLOYMENT.md — 部署文档

**Created:** 2026-08-18

---

## 当前状态

### 启动方式

```bash
# 开发模式（内存数据库）
CCALERT_DEMO_MODE=true python -m ccalert

# PostgreSQL 模式
CCALERT_DEMO_MODE=true \
CCALERT_STORAGE_BACKEND=postgresql \
CCALERT_DATABASE_URL=postgresql+asyncpg://ccalert_app:***@localhost:5432/ccalert \
python -m ccalert
```

### 启动脚本
- `start.bat` — Windows 启动脚本
- `start.ps1` — PowerShell 启动脚本

### 依赖
```bash
pip install -e ".[dev]"
```

---

## 待建

### 容器化
- Dockerfile
- Docker Compose (开发环境)
- PostgreSQL 服务

### 配置
- 环境变量模板 (.env.example)
- 配置校验

### 可观测性
- JSON 结构化日志
- Correlation ID
- Prometheus Metrics
- Health / Readiness / Liveness

### 安全
- 安全扫描
- SBOM
- Secret 扫描

### 运维
- 数据库备份恢复文档
- 发布和回滚文档
- 故障演练

---

## 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| CCALERT_DEMO_MODE | false | 启用 Demo 模式 |
| CCALERT_STORAGE_BACKEND | memory | 存储后端 (memory/postgresql) |
| CCALERT_DATABASE_URL | — | PostgreSQL 连接字符串 |
| HOST | 127.0.0.1 | 绑定地址 |
| PORT | 8000 | 绑定端口 |
| LOG_LEVEL | INFO | 日志级别 |
| CORS_ORIGINS | — | 允许的 CORS 来源 |
