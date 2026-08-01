# ADR-007: Adapter Ports and Read-Only Sources

## 状态

已接受

## 背景

新平台需要从多个源系统（SmartCare、DataCenter、HIS、LIS）读取临床数据。直接在业务代码中使用 pymongo 会导致领域层与基础设施耦合。

## 决策

1. 定义只读 `Protocol` 端口（`ports/` 目录），领域层和应用层只依赖端口，不依赖具体实现。
2. 端口不得出现 pymongo、motor、bson、Mongo 等任何基础设施类型。
3. 端口不得出现 SmartCare 或 DataCenter 的专有字段名。
4. 返回值只能是已验收的领域对象（PatientContext、Observation、MedicationOrder 等）。
5. 所有查询方法必须携带 `organization_id` 和 `facility_id`。
6. 所有时间参数必须 timezone-aware。
7. 必须定义明确的数量上限或分页机制，禁止无界查询。
8. 时间窗边界语义统一为左开右闭 `(since, until]`。
9. Adapter 默认只读源系统，不得修改 SmartCare 或 DataCenter 临床源集合。
10. 异常统一使用 `ports/errors.py` 中定义的类型，不得包含患者可识别信息。

## 后果

- 领域层与基础设施完全解耦。
- 可以用假实现（Fake）进行契约测试。
- 未来替换数据源（如从 MongoDB 迁移到 HL7/FHIR）只需更换 Adapter 实现。
- 多院区部署时每个院区可以有不同的 Adapter 实现。
