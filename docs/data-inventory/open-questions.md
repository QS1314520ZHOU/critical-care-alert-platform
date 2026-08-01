# 开放问题

> 所有无法通过代码证明的内容均列入此文档。不得自行补成事实。

## 一、需要院方信息科确认

| # | 问题 | 影响范围 | 当前状态 |
|---|------|---------|---------|
| Q1 | patient._id 与 hisPid 的确切关系 | Patient 模型设计 | unknown |
| Q2 | patient 集合是否每次住院创建新记录 | Encounter 推断逻辑 | unknown |
| Q3 | 是否有全局 encounter_id | Encounter 模型设计 | unknown |
| Q4 | 转科记录存储在哪个系统/集合 | LocationStay 重建 | unknown |
| Q5 | bedside.pid 的确切语义（ObjectId 还是 hisPid） | 数据关联 | unverified |
| Q6 | score.pid 与 score.patient_id 是否等价 | 评分关联 | unverified |
| Q7 | SmartCare 数据库的时区设置 | 时间转换 | unknown |
| Q8 | patient 集合中哪些字段由 HIS 同步、哪些由 SmartCare 自行生成 | 数据所有权 | unknown |
| Q9 | alert_records 中 patient_id 历史格式不一致的原因和范围 | 告警关联 | unknown |
| Q10 | 是否有脱敏的测试数据库可供开发使用 | 开发环境 | unknown |

## 二、需要 HIS/LIS 厂商确认

| # | 问题 | 影响范围 | 当前状态 |
|---|------|---------|---------|
| Q11 | VI_ICU_EXAM_ITEM 的完整字段列表和含义 | 检验数据映射 | unknown |
| Q12 | VI_ICU_ZYYZ 的完整字段列表和含义 | 医嘱映射 | unknown |
| Q13 | VI_ICU_REPORT 的完整字段列表和含义 | 影像报告映射 | unknown |
| Q14 | VI_ICU_HSZ_YYZXJL 的完整字段列表和含义 | 护士执行记录 | unknown |
| Q15 | VI_ICU_ICD 的完整字段列表和含义 | 诊断编码映射 | unknown |
| Q16 | DataCenter 是否还有其他 ICU 相关集合 | 数据完整性 | unknown |
| Q17 | HIS 是否提供 HL7 v2 ADT/ORU 接口 | 接入方式选择 | unknown |
| Q18 | LIS 是否提供 HL7 v2 ORU 接口 | 接入方式选择 | unknown |
| Q19 | 检验结果的审核状态字段 | 数据质量判断 | unknown |
| Q20 | 医嘱的完整状态流转（开立→审核→执行→停止） | MedicationOrder 模型 | unknown |

## 三、需要查看数据库 Schema

| # | 问题 | 影响范围 | 当前状态 |
|---|------|---------|---------|
| Q21 | bedside 集合的完整字段列表 | Observation 映射 | 部分已知 |
| Q22 | deviceCap 集合的完整字段列表 | 设备参数映射 | 部分已知 |
| Q23 | drugExe 集合的完整字段列表 | 用药映射 | 部分已知 |
| Q24 | score 集合的完整字段列表 | 评分映射 | 部分已知 |
| Q25 | nurseRecords 集合的完整字段列表 | 护理记录映射 | 部分已知 |
| Q26 | tubeExe 集合的完整字段列表 | 管路映射 | 部分已知 |
| Q27 | deviceBind 集合的完整字段列表 | 设备绑定映射 | 部分已知 |
| Q28 | patient 集合的完整字段列表 | 患者映射 | 部分已知 |

## 四、需要脱敏样本验证

| # | 问题 | 影响范围 | 当前状态 |
|---|------|---------|---------|
| Q29 | bedside 集合中 code 字段的实际值列表 | 参数代码映射 | 需要样本 |
| Q30 | score 集合中 scoreType 的实际值列表 | 评分类型映射 | 部分已知 |
| Q31 | drugExe 集合中 drugName 的实际格式 | 药名匹配 | 需要样本 |
| Q32 | deviceBind 集合中 type 的实际值列表 | 设备类型映射 | 部分已知 |
| Q33 | alert_records 中 severity 的实际值列表 | 严重度映射 | 部分已知 |

## 五、需要临床专家确认

| # | 问题 | 影响范围 | 当前状态 |
|---|------|---------|---------|
| Q34 | 各评分（GCS/RASS/SOFA 等）的临床有效时间窗 | 评分新鲜度判断 | unknown |
| Q35 | 生命体征的临床合理范围（用于异常检测） | 数据质量规则 | 部分已知 |
| Q36 | 检验结果的临床危急值范围 | 危急值告警 | unknown |
| Q37 | 用药执行记录的完整性（是否所有给药都有记录） | 数据质量判断 | unknown |

## 六、需要设备厂商确认

| # | 问题 | 影响范围 | 当前状态 |
|---|------|---------|---------|
| Q38 | bedside 和 deviceCap 集合的数据来源和更新频率 | 数据时效性 | unknown |
| Q39 | 设备时钟同步机制 | 时间准确性 | unknown |
| Q40 | 设备参数代码（code）的标准化程度 | 参数映射 | unknown |
