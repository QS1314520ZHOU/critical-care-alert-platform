# 临床评分引擎设计

## 一、基本原则

1. 评分计算必须是纯函数：相同输入必定得到相同输出。
2. 引擎不得访问数据库，只接收已构建好的 Observation 集合。
3. 引擎不得调用 `now()`，评估时刻必须由调用方显式传入。
4. 每个评分是独立 rulepack，带独立版本号。
5. 输出必须可解释，包含每个分项的取值、来源记录 ID、观测时间、缺失状态。

## 二、评估时刻与数据可见性

所有计算必须接收明确的 `evaluation_time`。

硬性规则：
- 严禁使用 `observed_at` 晚于 `evaluation_time` 的数据。
- 时间窗判断使用 `observed_at`，不使用 `ingested_at`。
- 迟到数据只能影响其 `observed_at` 所属时刻的重算，不得污染其他历史时点。
- 回放与影子运行必须能完整复现任意历史时刻的评分结果。

## 三、时间窗定义规范

每个评分的每个分项必须独立定义：

| 字段 | 说明 |
|------|------|
| lookback_window | 回溯窗口长度 |
| max_staleness | 最大可接受陈旧度，超过即视为缺失 |
| aggregation | 取值方式：latest/worst/min/max/mean/delta/sum |
| boundary | 窗口边界语义，统一为左开右闭 |
| tie_breaker | 同一时刻多条记录的取舍规则 |
| source_priority | 多来源冲突时的优先级 |
| required_unit | 该分项要求的标准单位 |

## 四、缺失值处理

每个分项必须显式声明缺失策略，三选一：

| 策略 | 说明 |
|------|------|
| require | 缺失则整个评分不出分 |
| treat_as_normal | 缺失按正常值计入，必须给出临床依据 |
| treat_as_missing | 缺失不计入，但降低完整度 |

输出必须包含：
- completeness：0 到 1 的完整度
- missing_items：结构化 MissingDataItem 列表
- result_status：complete / partial / insufficient

规则：
- insufficient 的评分不得触发临床告警，只能生成数据质量提示。
- partial 评分触发告警时必须在证据中标注缺失项。
- 完整度阈值可配置，不得硬编码。

## 五、各评分窗口设计

### NEWS2

| 分项 | 来源 | lookback | max_staleness | aggregation | 单位 |
|------|------|----------|---------------|-------------|------|
| 呼吸频率 | bedside | 4h | 1h | latest | /min |
| SpO2 | bedside | 4h | 1h | latest | % |
| 是否吸氧 | device/medication | 4h | 1h | latest | - |
| 体温 | bedside | 4h | 1h | latest | °C |
| 收缩压 | bedside | 4h | 1h | latest | mmHg |
| 心率 | bedside | 4h | 1h | latest | bpm |
| 意识水平 | score/assessment | 8h | 4h | latest | - |

### qSOFA

| 分项 | 来源 | lookback | max_staleness | aggregation | 单位 |
|------|------|----------|---------------|-------------|------|
| 呼吸频率 | bedside | 4h | 1h | latest | /min |
| 收缩压 | bedside | 4h | 1h | latest | mmHg |
| 意识改变 | GCS/AVPU | 4h | 2h | worst | - |

### SOFA（24 小时窗口内最差值）

| 分项 | 来源 | lookback | max_staleness | aggregation | 单位 |
|------|------|----------|---------------|-------------|------|
| PaO2/FiO2 | bedside + device | 24h | 4h | worst | mmHg |
| 血小板 | VI_ICU_EXAM_ITEM | 24h | 12h | min | 10^9/L |
| 胆红素 | VI_ICU_EXAM_ITEM | 24h | 12h | max | μmol/L |
| 循环 | MedicationAdministration | 24h | 1h | max | μg/kg/min |
| GCS | score | 24h | 8h | min | - |
| 肌酐 | VI_ICU_EXAM_ITEM | 24h | 12h | max | μmol/L |
| 尿量 | bedside/nurseRecords | 24h | 6h | sum | mL |

**PaO2/FiO2 配对最大时间间隔**：30 分钟

### GCS

| 分项 | 来源 | lookback | max_staleness | aggregation | 单位 |
|------|------|----------|---------------|-------------|------|
| GCS 总分 | score | 8h | 8h | latest | - |

### APACHE II（仅入 ICU 首 24 小时）

- 仅在入 ICU 首 24 小时窗口内计算
- 取该窗口内最差值
- 不做滚动重算
- 入住时间不可靠时拒绝出分

### AKI 分期

| 分项 | 来源 | 说明 |
|------|------|------|
| 基线肌酐 | VI_ICU_EXAM_ITEM | 7 天内最低值或 3 个月至 1 年内中位数 |
| 当前肌酐 | VI_ICU_EXAM_ITEM | 24h 内最新值 |
| 尿量 | bedside/nurseRecords | 按 6h 和 12h 分别判定 |

## 六、重算触发条件

| 条件 | 说明 |
|------|------|
| 新 Observation 到达 | 落在任一分项窗口内 |
| 关键分项从缺失变为可用 | 数据补全 |
| 用药执行状态变化 | 影响循环分项 |
| 定时重算周期 | 配置驱动 |
| 迟到数据回补 | 历史时点重算 |
| rulepack 版本升级 | 算法变更 |
| 单位档案变更 | 单位换算变更 |

## 七、ScoreResult 契约

```python
class ScoreResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    score_name: str
    rulepack_version: str
    window_spec_id: str
    evaluation_time: datetime
    total_score: float | None = None
    result_status: str  # complete, partial, insufficient
    completeness: float  # 0.0 ~ 1.0
    components: list[ScoreComponent]
    missing_items: list[str]
    data_quality_issues: list[str]
    schema_version: str = "1.0"
    is_estimated: bool = False
    confidence: str = "high"
```

## 八、与 SmartCare 评分的影子比对

- 同一患者、同一时刻比对平台计算值与 SmartCare 的 score
- 记录差值分布、一致率、方向性偏差、时间滞后
- 差异归因分类：数据缺失、单位不一致、时间窗不同、算法版本不同、取整差异、原始数据不同、厂商更新滞后
- 比对用于发现自身缺陷，不得因为对不上就直接改用 SmartCare 的值
