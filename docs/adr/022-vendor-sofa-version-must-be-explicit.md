# ADR-022: Vendor SOFA Version Must Be Explicit

## 状态

已接受

## 背景

SmartCare score集合中的SOFA可能是经典SOFA或SOFA-2，版本未确认。直接将vendor score与平台计算的某一版本比较会导致错误结论。

## 决策

1. Vendor SOFA score 在版本未确认前标记为 `SOFA_UNKNOWN_VARIANT`。
2. 不与 classic-sofa-1996 直接比较。
3. 不与 sofa-2-2025 直接比较。
4. 不进入算法一致率统计。
5. 不得作为平台风险判断依据。
6. 影子运行应同时计算经典SOFA、SOFA-2和vendor score。
7. 比较结果必须按版本解释。

## 后果

- 避免版本混淆导致的错误比较。
- 影子运行结果可解释。
- 院方确认版本后可正确关联。
