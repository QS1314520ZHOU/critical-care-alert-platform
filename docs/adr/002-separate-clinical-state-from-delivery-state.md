# ADR-002: Separate Clinical State from Delivery State

## 状态

已接受

## 背景

现有系统将通知发送、升级和临床处置状态混在同一个告警记录中，导致状态语义不清。

## 决策

1. `RiskEventStatus` 仅反映临床处置进展：open → acknowledged → assessing → action_in_progress → pending_review → resolved。
2. 通知投递使用独立的 `DeliveryRecord`，状态变化不改变 `RiskEvent.status`。
3. 升级使用追加式 `EventEscalation` 记录，改变 `RiskEvent.priority` 但不改变 `RiskEvent.status`。升级只允许提高优先级（P3 < P2 < P1 < P0），P0 再次升级追加通知记录但不改变 priority。
4. `RESOLVED` 是关闭状态，**不是绝对终态**。允许通过明确的 `reopen` 命令重新开启为 `OPEN`，写入 `EventReopened` 记录。
5. `DISMISSED_FALSE_POSITIVE` 和 `CANCELLED_DATA_ERROR` 是**绝对终态**，不可转换到任何其他状态。
6. 所有状态转换必须经过 `AlertStateMachine` 校验，不得绕过。

## 后果

- 临床状态语义清晰，不被通知和升级逻辑污染。
- 追加式历史记录保留完整审计轨迹。
- 通知和升级可以独立演进。
- RESOLVED 与绝对终态有明确区分。
