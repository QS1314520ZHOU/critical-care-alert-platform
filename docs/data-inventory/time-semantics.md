# 时间语义

## 一、时间字段清单

| 集合 | 字段 | 语义 | 时区 | 格式 | 证据 |
|------|------|------|------|------|------|
| bedside | `time` | 生命体征采集时间 | 无时区（推测本地时间） | datetime | A |
| deviceCap | `time` | 设备参数采集时间 | 无时区 | datetime | A |
| deviceBind | `bindTime` | 设备绑定时间 | 无时区 | datetime | A |
| deviceBind | `unBindTime` | 设备解绑时间 | 无时区 | datetime | A |
| drugExe | `executeTime` / `exeTime` | 用药执行时间 | 无时区 | datetime | A |
| score | `calc_time` (新) | 评分计算时间 | 无时区 | datetime | A |
| score | `time` (旧) | 评分记录时间 | 无时区 | datetime | A |
| patient | `icuAdmissionTime` | ICU 入住时间 | 无时区 | datetime | A |
| patient | `admissionTime` / `admitTime` / `inTime` | 入院时间 | 无时区 | datetime | A |
| patient | `createTime` | 记录创建时间 | 无时区 | datetime | A |
| alert_records | `created_at` | 告警创建时间 | 无时区（使用 API_TZ） | datetime | A |
| alert_records | `viewed_at` | 告警查看时间 | 无时区 | datetime | A |
| alert_records | `acknowledged_at` | 告警签收时间 | 无时区 | datetime | A |
| nurseRecords | `recordTime` / `created_at` / `time` | 护理记录时间 | 无时区 | datetime | A |
| tubeExe | `stopTime` / `endTime` / `removeTime` | 管路操作时间 | 无时区 | datetime | A |
| VI_ICU_EXAM_ITEM | 时间字段 | 检验时间 | 无时区 | datetime | A |

## 二、时区处理现状

代码中定义了 `API_TZ`（来自 `app/utils/parse.py`），用于：
- 告警记录的 `created_at` 生成
- 时间比较和窗口计算

**问题**：
- 数据库中的时间字段大多不含时区信息
- 推测为本地时间（服务器时区）
- 未见 UTC 转换逻辑

## 三、新平台规则

1. **内部统一 UTC**：所有存储时间必须为 UTC
2. **接口保留原始时区**：Adapter 转换时保留原始时间值
3. **显示层转换**：前端根据院区配置转换为本地时间
4. **禁止误用**：`ingested_at` 不得当作 `observed_at`

## 四、时间字段优先级

当同一数据存在多个时间字段时：

| 数据类型 | 优先级 1 | 优先级 2 | 优先级 3 |
|---------|---------|---------|---------|
| 生命体征 | bedside.time | - | - |
| 检验结果 | specimen_collected_at | result_reported_at | result_verified_at |
| 用药执行 | drugExe.executeTime | drugExe.exeTime | - |
| 评分 | score.calc_time (新) | score.time (旧) | - |
| 设备参数 | deviceCap.time | - | - |
| 护理记录 | nurseRecords.recordTime | nurseRecords.created_at | nurseRecords.time |

## 五、数据质量问题

| 问题 | 影响 | 缓解措施 |
|------|------|---------|
| 无时区信息 | 跨时区部署时时间错误 | 假设为服务器本地时间，记录 assumption |
| 设备时钟漂移 | 采集时间不准确 | 标记 data_quality=implausible |
| 迟到数据 | 时间窗口计算错误 | 允许 ingestion_delay 标记 |
| 回补数据 | 重复或乱序 | 使用 source_timestamp 而非 ingested_at |
| 未来时间 | 数据错误 | 标记 data_quality=implausible |
