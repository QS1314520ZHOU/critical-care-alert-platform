# 设备绑定分析

## 一、设备相关集合

| 集合 | 用途 | 关联字段 | 证据 |
|------|------|---------|------|
| deviceBind | 患者-设备绑定记录 | pid, deviceID, type, bindTime, unBindTime | A |
| deviceOnline | 设备在线状态 | deviceID, isConnected, curBed, lastBed, deptCode | A |
| deviceCap | 设备参数采集 | deviceID, code, time, fVal, intVal, strVal | A |
| deviceInfo | 设备配置信息 | _id, deviceName, defaultBed, deptCode | A |
| bedside | 床旁聚合数据（按患者） | pid, code, time, fVal, intVal, strVal | A |

## 二、设备绑定查询模式

### 模式 1：直接绑定查询

```python
# base.py _get_device_id()
query = {"pid": pid_str, "unBindTime": None}
doc = await db.col("deviceBind").find_one(query, sort=[("bindTime", -1)])
device_id = doc.get("deviceID")
```

**语义**：查询患者当前绑定的设备（unBindTime=None 表示未解绑）

### 模式 2：通过床位匹配设备

```python
# base.py _get_device_id_by_bed()
# 1. 查 deviceOnline 找在线设备
cursor = db.col("deviceOnline").find({"isConnected": True, "deptCode": dept_code})
# 2. 匹配 curBed 或 lastBed
# 3. 查 deviceInfo 获取设备名称
```

**语义**：当无直接绑定时，通过床位号匹配在线设备

### 模式 3：按设备类型过滤

```python
query = {"pid": pid_str, "unBindTime": None, "type": {"$in": ["vent"]}}
```

**设备类型值**：
- `vent`：呼吸机
- `monitor`：监护仪
- `crrt`：CRRT
- （其他待确认）

## 三、设备参数读取

### 从 bedside 读取（患者维度）

```python
query = {"pid": pid_str, "code": code, "time": {"$gte": since}}
cursor = db.col("bedside").find(query, {"time": 1, "strVal": 1, "intVal": 1, "fVal": 1})
```

### 从 deviceCap 读取（设备维度）

```python
query = {"deviceID": device_id, "code": code, "time": {"$gte": since}}
cursor = db.col("deviceCap").find(query, {"time": 1, "strVal": 1, "intVal": 1, "fVal": 1})
```

**优先级**：先查 bedside（患者维度），无数据时通过 deviceBind 获取 deviceID 再查 deviceCap。

## 四、数据质量问题

| 问题 | 现状 | 影响 | 缓解措施 |
|------|------|------|---------|
| 未解绑 | deviceBind.unBindTime=None 但患者已转出 | 数据关联到错误患者 | 检查 patient.status |
| 重复绑定 | 同一设备可能多次绑定同一患者 | 重复数据 | 使用 sort=[("bindTime", -1)] 取最新 |
| 患者转床 | 设备绑定未随转床更新 | 通过床位匹配的设备可能不准确 | 优先使用直接绑定 |
| 设备不在线 | deviceOnline.isConnected=False | 无法获取实时数据 | 标记 SOURCE_UNAVAILABLE |
| 床位匹配失败 | curBed/lastBed 与患者床位不匹配 | 无法关联设备 | 标记 PATIENT_BINDING_SUSPECTED |

## 五、DeviceBinding 标准映射

```python
class DeviceBinding(BaseModel):
    binding_id: str  # deviceBind._id
    patient_id: str  # deviceBind.pid
    device_type: str  # deviceBind.type
    device_id: str  # deviceBind.deviceID
    bind_time: datetime  # deviceBind.bindTime
    unbind_time: datetime | None  # deviceBind.unBindTime
    parameters: dict[str, Any]  # 从 deviceCap 聚合
    source_system: str = "smartcare"
    source_record_id: str  # deviceBind._id
```
