# Adapter 实施计划

## 一、分期接入范围

### 第一批：ICU 高价值数据（本期实现）

| 优先级 | 数据类型 | 源集合 | 目标对象 | 复杂度 |
|--------|---------|--------|----------|--------|
| P0 | 患者主数据 | patient | Patient | 低 |
| P0 | 生命体征 | bedside | Observation(vital_sign) | 低 |
| P0 | 设备参数 | deviceCap | Observation(device_parameter) | 低 |
| P0 | 设备绑定 | deviceBind | DeviceBinding | 低 |
| P0 | 检验结果 | VI_ICU_EXAM_ITEM | Observation(laboratory) | 中 |
| P0 | 血气 | bGATemp | Observation(laboratory) | 低 |
| P0 | 用药执行 | drugExe | MedicationAdministration | 中 |
| P0 | 临床评分 | score | Observation(clinical_score) | 中 |
| P0 | 管路/置管 | tubeExe | ClinicalEvent | 中 |
| P1 | 护理记录 | nurseRecords | ClinicalDocument | 中 |
| P1 | 设备在线 | deviceOnline | DeviceBinding(状态) | 低 |
| P1 | 设备信息 | deviceInfo | DeviceBinding(配置) | 低 |
| P1 | 告警历史 | alert_records | RiskEvent(只读) | 低 |
| P1 | 预警规则 | alert_rules | 规则配置(只读) | 低 |
| P2 | 住院医嘱 | VI_ICU_ZYYZ | MedicationOrder | 中 |
| P2 | 影像报告 | VI_ICU_REPORT | ClinicalDocument | 中 |

### 第二批：全院扩展

| 数据类型 | 源系统 | 目标对象 |
|---------|--------|---------|
| 急诊分诊 | 急诊系统 | Encounter + Observation |
| 普通病房护理 | 护理系统 | Observation + ClinicalDocument |
| 全院 LIS | LIS | Observation(laboratory) |
| HIS/EMR 医嘱 | HIS | MedicationOrder |
| 科室转移 | HIS | LocationStay |
| 手术和 PACU | 手麻系统 | ProcedureRecord + Encounter |
| 输血 | 输血系统 | ClinicalEvent |
| 感控 | 感控系统 | ClinicalEvent |
| 药学 | 药学系统 | MedicationOrder |

### 第三批：远期

| 数据类型 | 源系统 | 目标对象 |
|---------|--------|---------|
| 出院和转出 | HIS | Encounter + LocationStay |
| 随访 | 随访系统 | ClinicalEvent |
| 区域协同 | 集成平台 | Patient + Encounter |
| Tele-ICU | 远程监护 | Observation |
| 可穿戴设备 | 设备网关 | Observation |

## 二、Adapter 架构

```
SmartCareAdapter
├── PatientAdapter          → Patient
├── ObservationAdapter      → Observation (vital_sign, laboratory, device_parameter, clinical_score)
├── MedicationAdapter       → MedicationAdministration, MedicationOrder
├── DeviceBindingAdapter    → DeviceBinding
├── ClinicalEventAdapter    → ClinicalEvent
└── ClinicalDocumentAdapter → ClinicalDocument

DataCenterAdapter
├── LabResultAdapter        → Observation(laboratory)
├── OrderAdapter            → MedicationOrder
└── ImagingReportAdapter    → ClinicalDocument
```

## 三、实施顺序

| 周次 | 任务 | 交付物 |
|------|------|--------|
| W1 | SmartCare 连接层 + PatientAdapter | 能查询患者列表 |
| W2 | ObservationAdapter (bedside + deviceCap) | 能获取生命体征 |
| W3 | ObservationAdapter (VI_ICU_EXAM_ITEM + bGATemp) | 能获取检验结果 |
| W4 | DeviceBindingAdapter | 能获取设备绑定 |
| W5 | MedicationAdapter (drugExe) | 能获取用药执行 |
| W6 | ObservationAdapter (score) | 能获取评分 |
| W7 | PatientContext 构建器 | 能组装完整上下文 |
| W8 | 集成测试 + 历史回放 | 验证数据正确性 |

## 四、技术约束

1. **只读访问**：Adapter 默认只读源系统，不得修改 SmartCare 或 DataCenter 临床集合
2. **连接复用**：使用 PyMongo AsyncMongoClient，复用连接池
3. **错误处理**：源系统不可用时返回 DataQualityIssue，不阻塞整体流程
4. **超时控制**：每个查询设置合理超时（建议 5s）
5. **日志脱敏**：日志中不得出现患者姓名、证件号等敏感信息
