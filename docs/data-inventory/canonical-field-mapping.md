# 标准字段映射

> 每条映射证据等级：A=代码实际查询，B=配置/索引中出现，C=文档声明

## 一、Patient

| 源集合 | 源字段 | 源类型 | 目标字段 | 必填 | 转换规则 | 证据 |
|--------|--------|--------|----------|------|---------|------|
| patient | `_id` | ObjectId | patient_id | Y | str(oid) | A |
| patient | `hisPid` / `hisPID` | str | source_record_id | N | 原样 | A |
| patient | `name` / `hisName` | str | display_name | N | 原样 | A |
| patient | `sex` | str | sex | N | 原样 | A |
| patient | `age` | int | age | N | 原样 | A |
| patient | `status` | str | encounter_status | N | 映射: discharged→discharged, invalid→invalid | A |
| patient | `deptCode` / `departmentCode` | str | current_dept_code | N | 原样 | A |
| patient | `dept` / `hisDept` | str | current_dept_name | N | 原样 | A |
| patient | `hisBed` / `bed` / `bedNo` | str | current_bed_code | N | _normalize_bed() | A |
| patient | `bedDoctorId` | str | attending_doctor_id | N | 原样 | A |
| patient | `icuAdmissionTime` | datetime | icu_admission_time | N | _parse_dt() | A |
| patient | `admissionTime` / `admitTime` / `inTime` | datetime | admission_time | N | _parse_dt()，优先级递减 | A |
| patient | `clinicalDiagnosis` | str | primary_diagnosis | N | 原样 | A |
| patient | `admissionDiagnosis` | str | admission_diagnosis | N | 原样 | A |

## 二、Observation（生命体征 - bedside）

| 源集合 | 源字段 | 源类型 | 目标字段 | 必填 | 转换规则 | 证据 |
|--------|--------|--------|----------|------|---------|------|
| bedside | `pid` | str | patient_id | Y | 原样 | A |
| bedside | `code` | str | observation_code | Y | 原样，如 param_HR, param_spo2 | A |
| bedside | `time` | datetime | observed_at | Y | _cap_time() | A |
| bedside | `fVal` | float | value_number | N | 优先使用 | A |
| bedside | `intVal` | int | value_number | N | fVal 为空时使用 | A |
| bedside | `strVal` | str | value_text | N | 数值为空时使用 | A |
| bedside | `kw` | str | keyword | N | Bundle 合规匹配用 | A |

**本地代码映射（来自 config.yaml）：**

| 本地代码 | 标准概念 | 单位 | 来源 |
|---------|---------|------|------|
| param_HR | 心率 | bpm | 监护仪 |
| param_resp | 呼吸频率 | /min | 监护仪 |
| param_spo2 | 血氧饱和度 | % | 监护仪 |
| param_T | 体温 | °C | 监护仪 |
| param_nibp_s | 无创收缩压 | mmHg | 监护仪 |
| param_nibp_d | 无创舒张压 | mmHg | 监护仪 |
| param_nibp_m | 无创平均压 | mmHg | 监护仪 |
| param_ibp_s | 有创收缩压 | mmHg | 监护仪 |
| param_ibp_d | 有创舒张压 | mmHg | 监护仪 |
| param_ibp_m | 有创平均压 | mmHg | 监护仪 |

## 三、Observation（检验 - VI_ICU_EXAM_ITEM）

| 源集合 | 源字段 | 源类型 | 目标字段 | 必填 | 转换规则 | 证据 |
|--------|--------|--------|----------|------|---------|------|
| VI_ICU_EXAM_ITEM | `hisPid` | str | patient_id | Y | 关联 patient.hisPid | A |
| VI_ICU_EXAM_ITEM | 检验代码字段 | str | observation_code | Y | 待确认具体字段名 | A |
| VI_ICU_EXAM_ITEM | 结果值字段 | str/float | value_number / value_text | Y | _convert_lab_value() | A |
| VI_ICU_EXAM_ITEM | 单位字段 | str | unit | N | 原样 | A |
| VI_ICU_EXAM_ITEM | 时间字段 | datetime | observed_at | Y | _lab_time() | A |

**注意**：VI_ICU_EXAM_ITEM 的具体字段名需要查看实际 Schema 或代码中的投影字段。

## 四、Observation（评分 - score）

score 集合存在两种数据格式：

### 格式 A（新格式）

| 源字段 | 源类型 | 目标字段 | 证据 |
|--------|--------|----------|------|
| `patient_id` | str | patient_id | A |
| `score_type` | str | score_type（gcs, rass, pain, delirium, braden 等） | A |
| `score` / `value` / `score_value` | float | value_number | A |
| `calc_time` | datetime | observed_at | A |

### 格式 B（旧格式）

| 源字段 | 源类型 | 目标字段 | 证据 |
|--------|--------|----------|------|
| `pid` | str | patient_id | A |
| `scoreType` | str | score_type（gcsScore, rass, painScore 等） | A |
| `total` / `score` | float | value_number | A |
| `time` | datetime | observed_at | A |

**评分类型映射：**

| score_type (新) | scoreType (旧) | 标准概念 |
|----------------|----------------|---------|
| gcs | gcsScore | GCS 格拉斯哥昏迷评分 |
| rass | rass | RASS 镇静躁动评分 |
| pain | painScore / cpotScore | 疼痛评分 |
| cpot | cpotScore / CPOT | CPOT 疼痛评分 |
| bps | bpsScore / BPS | BPS 疼痛评分 |
| delirium | deliriumScore | 谵妄评分 |
| braden | bradenScore | Braden 压疮评分 |
| cam_icu | cam_icu / CAMICU | CAM-ICU 谵妄评估 |
| sofa | sofaScore | SOFA 评分 |
| qsofa | qsofaScore | qSOFA 评分 |
| apache | apacheScore | APACHE 评分 |

## 五、MedicationAdministration（用药执行 - drugExe）

| 源集合 | 源字段 | 源类型 | 目标字段 | 必填 | 转换规则 | 证据 |
|--------|--------|--------|----------|------|---------|------|
| drugExe | `pid` | str | patient_id | Y | 原样 | A |
| drugExe | `drugName` | str | drug_name | Y | 原样 | A |
| drugExe | `executeTime` / `exeTime` | datetime | execute_time | Y | _parse_dt() | A |
| drugExe | `dose` / `doseValue` | str/float | dose_given | N | 原样 | A |
| drugExe | `doseUnit` | str | dose_unit | N | 原样 | A |
| drugExe | `route` | str | route | N | 原样 | A |
| drugExe | `kw` | str | keyword | N | Bundle 匹配用 | A |

**注意**：drugExe 是执行记录，对应 MedicationAdministration。MedicationOrder 需要从 VI_ICU_ZYYZ 或 orders 集合获取。

## 六、DeviceBinding（设备绑定 - deviceBind）

| 源集合 | 源字段 | 源类型 | 目标字段 | 必填 | 转换规则 | 证据 |
|--------|--------|--------|----------|------|---------|------|
| deviceBind | `pid` | str | patient_id | Y | 原样 | A |
| deviceBind | `deviceID` | str | device_id | Y | 原样 | A |
| deviceBind | `type` | str | device_type | N | 原样（vent, monitor, crrt 等） | A |
| deviceBind | `bindTime` | datetime | bind_time | N | 原样 | A |
| deviceBind | `unBindTime` | datetime | unbind_time | N | None 表示当前绑定 | A |

## 七、DeviceObservation（设备参数 - deviceCap）

| 源集合 | 源字段 | 源类型 | 目标字段 | 必填 | 转换规则 | 证据 |
|--------|--------|--------|----------|------|---------|------|
| deviceCap | `deviceID` | str | device_id | Y | 关联 deviceBind | A |
| deviceCap | `code` | str | observation_code | Y | 如 param_HR, RR, TV 等 | A |
| deviceCap | `time` | datetime | observed_at | Y | _cap_time() | A |
| deviceCap | `fVal` / `intVal` / `strVal` | float/int/str | value | Y | _cap_value() | A |

## 八、ClinicalEvent（管路 - tubeExe）

| 源集合 | 源字段 | 源类型 | 目标字段 | 必填 | 转换规则 | 证据 |
|--------|--------|--------|----------|------|---------|------|
| tubeExe | `pid` | str | patient_id | Y | 原样 | A |
| tubeExe | 管路类型字段 | str | event_type | Y | 待确认 | A |
| tubeExe | `stopTime` / `endTime` / `removeTime` | datetime | end_time | N | 原样 | A |

## 九、ClinicalDocument（护理记录 - nurseRecords）

| 源集合 | 源字段 | 源类型 | 目标字段 | 必填 | 转换规则 | 证据 |
|--------|--------|--------|----------|------|---------|------|
| nurseRecords | `pid` | str | patient_id | Y | 原样 | A |
| nurseRecords | 记录内容字段 | str | content | Y | 待确认 | A |
| nurseRecords | `recordTime` / `created_at` / `time` | datetime | recorded_at | Y | 多个时间字段 | A |

## 十、LocationStay（位置时间线）

**当前数据不支持完整 LocationStay 重建。**

现有数据仅保存：
- patient.deptCode（当前科室）
- patient.hisBed / bed（当前床位）
- patient.icuAdmissionTime（ICU 入住时间）

缺失：
- 历史转科记录
- 转科时间
- 之前科室/床位

**需要接入 HIS 转科记录才能重建完整位置时间线。**
