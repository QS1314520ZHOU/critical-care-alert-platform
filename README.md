# Critical Care Alert Platform

全院危重症早期预警与处置平台 — 领域核心。

## 定位

从 `icu-alert-system` 中拆分出的生产级核心平台，负责：

- 全院数据接入和标准化
- 风险规则和预测模型
- 告警分类、聚合、降噪和优先级
- 责任人路由、多通道通知和超时升级
- 签收、评估、处置、复核、解除和再开启
- 告警质量、临床质控和审计

## 技术栈

- Python 3.11+
- Pydantic v2（领域契约）
- pytest（测试）
- ruff（lint）
- pyright（类型检查）

## 项目结构

```
src/ccalert/
├── domain/          # 领域模型、枚举、状态机、Repository 协议
│   ├── events/      # 领域事件
│   └── policies/    # 响应策略
├── application/     # 应用服务（LifecycleService, UnitOfWork）
└── infra/           # 基础设施实现（内存 Repository）
```

## 开发

```bash
pip install -e ".[dev]"
ruff check .
pyright
pytest -v
```

## 架构决策

见 `docs/adr/` 目录。
