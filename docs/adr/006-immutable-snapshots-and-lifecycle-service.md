# ADR-006: Immutable Snapshots and Lifecycle Service

## 状态

已接受

## 背景

RiskEvent 需要在并发环境中安全共享。如果 Repository 返回可变引用，调用方可能意外修改内部状态。如果 LifecycleService 直接修改事件字段，可能导致数据不一致。Pydantic v2 的 `model_copy(update=...)` 默认不重新执行验证。

## 决策

1. `RiskEvent` 采用不可变快照模式：`ConfigDict(frozen=True, extra="forbid")`。
2. `LifecycleService` 是 `RiskEvent` 状态的唯一修改入口，通过 `model_dump() → merge → RiskEvent.model_validate()` 创建新快照，确保 Pydantic 验证完整执行。
3. `LifecycleUnitOfWork` 使用 `asyncio.Lock` 实现并发隔离。在进入上下文时获取锁并做快照，commit/rollback 在锁内完成，`__aexit__` 保证释放锁（即使发生异常或取消）。同一 UnitOfWork 不能重复进入，commit 后不能再次写入。
4. Repository 的 `save()` 接受 `expected_version` 参数，内部做乐观锁检查。`find_by_id()` 返回深拷贝，不泄露可变内部引用。
5. 幂等命令通过 `LifecycleCommand` Pydantic 模型规范化后生成指纹（`model_dump(mode="json")` → `json.dumps(sort_keys=True, separators=(",",":"))` → SHA-256）。相同 `command_id` 且相同指纹返回缓存的原始结果快照，不同指纹抛出 `IdempotencyConflictError`。重放不增加 version、不追加历史、不重新执行状态转换。
6. 去重键 `deduplication_key` 由结构化字段（`organization_id` + `facility_id` + `encounter_id` + `rule_id` + `episode_key`）通过 `make_deduplication_key()` 规范化生成。`create_risk_event()` 工厂函数统一创建 RiskEvent 并自动生成去重键。
7. 升级只允许提高优先级（P3 < P2 < P1 < P0），P0 再次升级追加通知记录但不改变 priority。
8. 使用 `Clock` 协议统一时间源，LifecycleService 单次命令使用同一个时间戳。测试使用 `FixedClock`。

## 后果

- 不可变快照 + model_validate 消除并发修改和验证绕过风险。
- UnitOfWork 的 asyncio.Lock 保证并发隔离，乐观锁保证最多一个基于相同旧 version 的更新成功。
- 规范化指纹消除字典顺序、序列化差异导致的误判。
- 结构化去重键消除伪造不一致 deduplication_key 的风险。
- 幂等结果快照保证重放返回原始结果而非当前状态。
- Clock 协议使测试不依赖系统时间。
