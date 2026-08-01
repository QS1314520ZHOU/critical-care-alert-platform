# ADR-003: Pydantic Contracts and Schema Versioning

## 状态

已接受

## 背景

领域契约需要严格的验证和序列化支持。现有系统使用普通 dataclass，缺乏运行时验证。

## 决策

1. 领域契约使用 Pydantic v2 `BaseModel`。
2. 值对象使用 `frozen=True` 和 `extra="forbid"`。
3. 所有 `datetime` 字段必须验证为 timezone-aware（UTC）。
4. 概率和置信度验证范围为 0 到 1。
5. ID 字段不能为空字符串。
6. `version` 字段必须 >= 1。
7. 每条 `RiskFinding` 和 `RiskEvent` 携带 `schema_version`，支持后续契约演进。
8. 确定性阈值规则不得伪造概率或置信度（`probability` 和 `confidence` 为可选字段）。

## 后果

- 运行时自动拒绝非法数据。
- JSON 序列化/反序列化可往返。
- schema_version 支持未来契约演进而不破坏兼容性。
