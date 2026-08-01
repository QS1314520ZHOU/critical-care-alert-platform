# 患者身份与就诊关联交叉表

> 证据来源：代码中的查询字段和关联逻辑

## 一、身份标识清单

| 标识 | 集合 | 字段名 | 语义 | 证据等级 |
|------|------|--------|------|---------|
| MongoDB ObjectId | patient | `_id` | 患者主键，SmartCare 内部 ID | A |
| HIS 患者 ID | patient | `hisPid` / `hisPID` | HIS 系统患者唯一标识 | A |
| 患者 ID（别名） | patient | `pid` | 部分集合使用的别名 | A |
| 姓名 | patient | `name` / `hisName` | 患者姓名 | A |
| 床号 | patient | `hisBed` / `bed` / `bedNo` | 当前床位 | A |
| 科室代码 | patient | `deptCode` / `departmentCode` | 当前科室 | A |
| 科室名称 | patient | `dept` / `hisDept` / `department` / `deptName` | 当前科室名称 | A |
| 责任医生 | patient | `bedDoctorId` | 床位医生 | A |
| 状态 | patient | `status` | 在院状态 | A |
| 入院时间 | patient | `icuAdmissionTime` / `admissionTime` / `admitTime` / `inTime` / `createTime` | 入院/入科时间 | A |
| 临床诊断 | patient | `clinicalDiagnosis` / `admissionDiagnosis` | 诊断信息 | A |

## 二、关联关系分析

### patient → bedside

- **关联字段**：`patient._id` / `patient.hisPid` → `bedside.pid`
- **证据**：`base.py` 中 `_get_param_series_by_pid()` 使用 `pid` 查询 bedside
- **语义**：bedside.pid 是患者在 SmartCare 内的 ID（可能是 ObjectId 字符串）
- **置信度**：高

### patient → deviceBind

- **关联字段**：`patient._id` / `patient.hisPid` → `deviceBind.pid`
- **证据**：`base.py` 中 `_get_device_id()` 使用 `pid` 查询 deviceBind
- **语义**：deviceBind.pid 是患者 ID
- **置信度**：高

### patient → drugExe

- **关联字段**：`patient._id` / `patient.hisPid` → `drugExe.pid`
- **证据**：多个扫描器使用 `pid` 查询 drugExe
- **语义**：drugExe.pid 是患者 ID
- **置信度**：高

### patient → score

- **关联字段**：`patient._id` / `patient.hisPid` → `score.pid` 或 `score.patient_id`
- **证据**：`base.py` 中两种查询模式并存
- **语义**：score 集合存在两种关联字段（pid 和 patient_id），可能对应不同来源的评分
- **注意**：需要确认 pid 和 patient_id 是否等价
- **置信度**：中

### patient → alert_records

- **关联字段**：`patient._id` / `patient.hisPid` → `alert_records.patient_id`
- **证据**：`home_service.py` 中 `_patient_alert_keys()` 同时使用 `_id`, `str(oid)`, `hisPid`
- **语义**：alert_records.patient_id 可能是 ObjectId 或字符串
- **注意**：代码中使用多个候选 key 查询，说明历史数据中 patient_id 格式不一致
- **置信度**：中

### patient → nurseRecords

- **关联字段**：`patient._id` / `patient.hisPid` → `nurseRecords.pid`
- **证据**：`alert_reasoning_agent.py` 使用 `pid` 查询
- **置信度**：高

### patient → tubeExe

- **关联字段**：`patient._id` / `patient.hisPid` → `tubeExe.pid`
- **证据**：`routers/patient_data.py` 使用 `pid` 查询
- **置信度**：高

### patient → bedside → deviceCap

- **关联链**：patient → bedside.pid → bedside 收集的参数 → deviceCap.deviceID
- **证据**：`base.py` 中 `_get_param_series_by_pid()` 先查 bedside，无数据时通过 deviceBind 获取 deviceID 再查 deviceCap
- **语义**：bedside 是患者维度的聚合，deviceCap 是设备维度的原始数据
- **置信度**：高

## 三、身份层级映射

```
Patient（人的长期身份）
  └── patient._id / patient.hisPid
  │
  ├── Encounter（一次就诊/住院）
  │     └── 待确认：当前代码中无显式 encounter_id
  │         patient 集合可能每次住院创建新记录
  │         需要通过 hisPid + admissionTime 推断
  │
  ├── LocationStay（一次科室/床位停留）
  │     └── patient.deptCode + patient.hisBed
  │         仅保存当前位置，无历史转科记录
  │         需要接入 HIS 转科记录
  │
  └── DeviceBinding（一次设备绑定）
        └── deviceBind.pid + deviceBind.deviceID + deviceBind.bindTime/unBindTime
```

## 四、待确认问题

| # | 问题 | 影响 | 需要确认方 |
|---|------|------|-----------|
| 1 | patient._id 与 hisPid 的关系 | 是否每个 hisPid 对应唯一 _id | 院方信息科 |
| 2 | patient 集合是否每次住院创建新记录 | 决定 encounter 推断逻辑 | 院方信息科 |
| 3 | score.pid 与 score.patient_id 是否等价 | 决定评分关联逻辑 | 院方信息科 |
| 4 | alert_records.patient_id 的历史格式不一致 | 影响告警关联准确性 | 院方信息科 |
| 5 | bedside.pid 的具体语义（ObjectId 还是 hisPid） | 影响数据关联 | 查看实际数据 |
| 6 | 是否有全局 encounter_id | 决定就诊模型设计 | HIS 厂商 |
| 7 | 转科记录是否在 SmartCare 中 | 决定 LocationStay 重建 | 院方信息科 |
