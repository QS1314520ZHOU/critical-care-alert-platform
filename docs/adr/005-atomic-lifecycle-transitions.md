# ADR-005: Atomic Lifecycle Transitions

## 状态

已接受

## 背景

生命周期操作（签收、评估、处置、复核、解除、升级、重新打开）涉及多个持久化操作：更新 RiskEvent 快照、追加历史记录、记录命令幂等日志。这些操作必须原子完成，否则会出现数据不一致。

## 决策

1. 引入 `LifecycleUnitOfWork` 协议，封装 `RiskEventRepository`、`EventHistoryRepository`、`CommandLogRepository`。
2. 所有生命周期操作必须在 `LifecycleUnitOfWork` 上下文中执行。
3. 操作成功后调用 `commit()` 原子提交；异常时调用 `rollback()` 回滚。
4. RiskEvent 快照、追加式历史和命令幂等记录在同一 UnitOfWork 中提交或回滚。
5. 幂等命令通过 `command_id` 去重：相同 `command_id` 重复调用返回第一次结果。
6. 去重通过 `deduplication_key` 实现：同一 `organization_id` 下相同 key 不重复创建事件。
7. 乐观锁通过 `version` 字段实现：版本不匹配时抛出 `OptimisticLockError`。

## 后果

- 生命周期操作具有原子性保证。
- 幂等命令防止重复执行。
- 乐观锁防止并发冲突。
- 正式 AuditRepository 推迟到认证与基础设施阶段实现。
