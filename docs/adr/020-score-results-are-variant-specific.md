# ADR-020: Score Results Are Variant-Specific

## 状态

已接受

## 背景

SOFA-1和SOFA-2的结果不能共享无版本的唯一键。如果两版结果混用同一键，会导致覆盖、趋势错误和审计困难。

## 决策

1. `score_variant` 必填，不能为空。
2. 结果唯一键包含：organization_id, facility_id, encounter_id, score_name, score_variant, evaluation_time, rulepack_content_hash。
3. 缓存键、去重键和持久化身份必须包含 score_variant。
4. 趋势分析必须按 score_variant 分组。
5. 跨版本切换时必须显示版本变更断点。
6. 不得把 SOFA-1 分值变化解释为 SOFA-2 趋势变化。
7. 结果 JSON 必须保留版本和规则来源。

## 后果

- 两版结果完全隔离。
- 趋势分析准确。
- 审计轨迹完整。
- 版本切换可追溯。
