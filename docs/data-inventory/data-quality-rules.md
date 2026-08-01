# 数据质量规则

## 一、质量状态枚举

```python
class DataQuality(str, Enum):
    VALID = "valid"  # 数据有效
    MISSING = "missing"  # 数据缺失
    STALE = "stale"  # 数据过期
    DUPLICATED = "duplicated"  # 重复数据
    IMPLAUSIBLE = "implausible"  # 数据不合理
    UNIT_UNKNOWN = "unit_unknown"  # 单位未知
    PATIENT_BINDING_SUSPECTED = "patient_binding_suspected"  # 患者关联可疑
    SOURCE_UNAVAILABLE = "source_unavailable"  # 数据源不可用
```

## 二、生命体征质量规则

| 检查项 | 规则 | 质量标记 | 代码位置 |
|--------|------|---------|---------|
| 值为空 | fVal/intVal/strVal 均为空 | MISSING | base.py `_cap_value()` |
| 值为 0 | 生命体征值为 0（除特殊参数） | IMPLAUSIBLE | 各扫描器 |
| 超出范围 | HR<20 或 >300, SBP<30 或 >300, SpO2<50 或 >100 | IMPLAUSIBLE | 各扫描器 |
| 数据过期 | 超过配置的时间窗口 | STALE | base.py `_get_latest_param_snapshot_*()` |
| 时间为空 | time 字段为空 | MISSING | base.py `_cap_time()` |

## 三、检验结果质量规则

| 检查项 | 规则 | 质量标记 | 代码位置 |
|--------|------|---------|---------|
| 结果为空 | 结果值字段为空 | MISSING | base.py `_get_lab_series()` |
| 单位未知 | 单位字段为空或不在已知列表 | UNIT_UNKNOWN | base.py `_convert_lab_value()` |
| 值不合理 | 超出生理范围 | IMPLAUSIBLE | 各扫描器 |

## 四、设备绑定质量规则

| 检查项 | 规则 | 质量标记 | 代码位置 |
|--------|------|---------|---------|
| 未绑定 | deviceBind 查询无结果 | MISSING | base.py `_get_device_id()` |
| 绑定过期 | unBindTime 不为空 | STALE | 查询过滤条件 |
| 设备不在线 | deviceOnline.isConnected=False | SOURCE_UNAVAILABLE | base.py `_get_device_id_by_bed()` |
| 患者关联可疑 | 通过床位匹配设备而非直接绑定 | PATIENT_BINDING_SUSPECTED | base.py fallback 逻辑 |

## 五、评分质量规则

| 检查项 | 规则 | 质量标记 | 代码位置 |
|--------|------|---------|---------|
| 评分为空 | score 查询无结果 | MISSING | base.py `_get_latest_assessment()` |
| 文本结果 | "无法评估"、"未完成" 等 | MISSING | base.py `_is_unassessable_text_result()` |
| 评分过期 | 超过配置的时间窗口 | STALE | 各扫描器 |

## 六、用药执行质量规则

| 检查项 | 规则 | 质量标记 | 代码位置 |
|--------|------|---------|---------|
| 执行记录为空 | drugExe 查询无结果 | MISSING | 各扫描器 |
| 药名为空 | drugName 字段为空 | MISSING | scanner_drug_safety.py |

## 七、现有代码中的质量处理

代码中已有部分质量处理逻辑：
- `_cap_value()`：过滤空值
- `_cap_time()`：过滤空时间
- `_parse_number()`：解析数值，失败返回 None
- `_is_unassessable_text_result()`：识别不可评估文本
- `_convert_lab_value()`：单位转换

**但这些处理分散在各处，没有统一的质量标记和报告机制。**
