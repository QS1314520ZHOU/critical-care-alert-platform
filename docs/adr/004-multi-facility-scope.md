# ADR-004: Multi-Facility Scope

## 状态

已接受

## 背景

平台定位为全院级，需要支持多院区和多组织。现有系统以 ICU 为默认边界。

## 决策

1. `PatientContext` 和 `RiskEvent` 必须携带 `organization_id` 和 `facility_id`。
2. Repository 查询按 `organization_id` 隔离。
3. 同 `patient_id` 在不同 `organization_id` 中视为不同患者。
4. `deduplication_key` 在同一 `organization_id` 下唯一，不同组织间互不冲突。
5. `PatientContext` 中的 `location_id`、`dept_code`、`ward_code`、`bed_code` 允许为空（院前或转运中可能无固定位置）。

## 后果

- 数据天然支持多院区部署。
- 同一患者在不同组织中的事件完全隔离。
- 位置字段可选，支持院前急救和转运场景。
