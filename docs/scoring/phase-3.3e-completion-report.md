# 阶段 3.3E 完成报告

## 一、文献标识纠正

### 正确 DOI

| 论文 | DOI | 状态 |
|------|-----|------|
| SOFA-2 开发与验证论文 | **10.1001/jama.2025.20516** | ✅ 已使用 |
| SOFA-2 方法学共识 | **10.1001/jamanetworkopen.2025.45040** | ✅ 已使用 |

### 旧错误 DOI

| 错误 DOI | 状态 | 说明 |
|----------|------|------|
| 10.1001/jama.2025.21244 | ❌ 已删除 | 非 SOFA-2 论文 |
| 10.1001/jamanetworkopen.2025.37588 | ❌ 已删除 | 非 SOFA-2 方法学论文 |

### 更新位置

- `src/ccalert/domain/scoring/rulepacks/sofa2_rulepack.py` - 模块文档和配置
- `docs/scoring/sofa-2-official-rule-extraction.md` - 完整重写
- `docs/scoring/sofa-version-comparison.md` - 完整重写

## 二、官方材料访问结果

| URL | 结果 | 日期 | 说明 |
|-----|------|------|------|
| https://jamanetwork.com/journals/jama/fullarticle/2840822 | ❌ 域名验证失败 | 2026-08-01 | WebFetch 无法验证域名安全性 |
| https://pubmed.ncbi.nlm.nih.gov/41159833/ | ❌ 域名验证失败 | 2026-08-01 | WebFetch 无法验证域名安全性 |
| https://doi.org/10.1001/jama.2025.20516 | ❌ 域名验证失败 | 2026-08-01 | WebFetch 无法验证域名安全性 |
| https://doi.org/10.1001/jamanetworkopen.2025.45040 | ❌ 域名验证失败 | 2026-08-01 | WebFetch 无法验证域名安全性 |
| https://jamanetwork.com/journals/jamanetworkopen/fullarticle/2840786 | ❌ 域名验证失败 | 2026-08-01 | WebFetch 无法验证域名安全性 |
| https://edhub.ama-assn.org/... | ❌ 域名验证失败 | 2026-08-01 | WebFetch 无法验证域名安全性 |

### 材料获取状态

- ❌ 修订后主论文：未获取
- ❌ 评分表：未获取
- ❌ 补充材料：未获取
- ❌ 修订说明：未检查

### 人工材料申请

已创建 `local-references/sofa-2/MATERIAL_REQUEST.md`，包含完整的下载指引。
`local-references/` 已加入 `.gitignore`。

## 三、SOFA-2 六器官核实状态

| 器官 | 状态 | 阈值 | 说明 |
|------|------|------|------|
| respiratory | ❌ unresolved | 空 | 官方评分表不可访问 |
| coagulation | ❌ unresolved | 空 | 官方评分表不可访问 |
| liver | ❌ unresolved | 空 | 官方评分表不可访问 |
| cardiovascular | ❌ unresolved | 空 | 官方评分表不可访问 |
| central_nervous_system | ❌ unresolved | 空 | 官方评分表不可访问 |
| renal | ❌ unresolved | 空 | 官方评分表不可访问 |

**未核实规则：全部 6 个器官系统。**

## 四、经典 SOFA 呼吸分项审计结果

### 原始论文规则（Vincent 1996, Table 1）

| 分值 | PaO2/FiO2 条件 | 呼吸支持条件 |
|------|----------------|-------------|
| 0 | ≥ 400 | 无 |
| 1 | < 400 | 无 |
| 2 | < 300 | 无 |
| 3 | < 200 | 需机械通气 |
| 4 | < 100 | 需机械通气 |

### 修正内容

1. **规则包文档**：添加了完整的呼吸支持条件说明
2. **计算器文档**：添加了分值 3 和 4 需要机械通气的说明
3. **边界测试**：添加了 0-4 分精确边界测试（包括 exact boundary values）
4. **配对测试**：添加了 30 分钟边界测试
5. **FiO2 测试**：添加了房间空气 (0.21) 测试
6. **缺失测试**：添加了 PaO2/FiO2 缺失测试

### 当前实现说明

当前计算器仅使用 PaO2/FiO2 比值，**不验证机械通气状态**。
这是因为经典 SOFA 计算器不访问器官支持数据。
临床使用时需注意：分值 3 和 4 在原始定义中需要机械通气条件。

## 五、经典 SOFA 肾脏两路径组合结果

### 规则

```
renal_score = max(creatinine_path_score, urine_path_score)
```

### 测试覆盖

| 尿量分值 | 肌酐分值 | 期望结果 | 测试状态 |
|----------|----------|----------|----------|
| 0 | 1 | 1 | ✅ |
| 0 | 2 | 2 | ✅ |
| 3 | 1 | 3 | ✅ |
| 3 | 4 | 4 | ✅ |
| 4 | 3 | 4 | ✅ |
| 0 | 0 | 0 | ✅ |
| 仅肌酐 | - | 肌酐分值 | ✅ |
| 仅尿量 | - | 尿量分值 | ✅ |
| 均缺失 | - | missing | ✅ |
| 0 (≥500mL) | 2 | 2 | ✅ 关键：尿量≥500不代表肾脏为0 |

## 六、Provisional 器官支持模型清单

| 模型 | 状态 | 未确认枚举 |
|------|------|-----------|
| RespiratorySupport | PROVISIONAL | support_type: HFNC, NIV, invasive, ECMO |
| MechanicalCirculatorySupport | PROVISIONAL | support_type: IABP, LVAD, VA-ECMO |
| RenalReplacementTherapy | PROVISIONAL | modality: CRRT, IHD, PD |
| OrganSupportSource Protocol | PROVISIONAL | 方法签名未确认 |

所有模型标记为 `_MODELS_ARE_PROVISIONAL = True`，不得用于 SOFA-2 计算。

## 七、SOFA-2 骨架完整度和可执行状态

| 字段 | 值 |
|------|-----|
| rulepack_completeness | 0.0 |
| executable | false |
| verification_status | blocked |
| blocked_reasons | 10 项（见下） |
| rulepack_version | sofa-2-2025.0-skeleton |

### 阻塞原因

1. official_scoring_table_unavailable
2. main_article_access_blocked
3. supplemental_content_unverified
4. revision_2026_01_29_not_checked
5. respiratory_thresholds_unverified
6. coagulation_thresholds_unverified
7. liver_thresholds_unverified
8. cardiovascular_thresholds_unverified
9. cns_thresholds_unverified
10. renal_thresholds_unverified

## 八、哈希信息

| 规则包 | SHA-256 | 说明 |
|--------|---------|------|
| classic-sofa-1996 | `994ac4ee79d4115d4d0839211cf2987730de99830d9b363c53b565e979bac345` | 正式规则包 |
| sofa-2-2025 (skeleton) | `4dcd9fa66ed29517a47df3a0cee65b2c04ee0d6537c954f416c46e77c9cc4009` | 骨架配置，非正式规则 |

两个哈希不同，骨架哈希不代表正式 SOFA-2 规则。
正式规则包填充后必须产生新哈希。

## 九、测试数量

| 测试类别 | 数量 |
|----------|------|
| 经典 SOFA 呼吸边界测试 | 18 |
| 经典 SOFA 尿量测试 | 8 |
| 经典 SOFA 肾脏组合测试 | 10 |
| SOFA-2 骨架测试 | 7 |
| SOFA-2 完整性门禁测试 | 6 |
| SOFA-2 DOI 测试 | 5 |
| SOFA-2 Provisional 测试 | 5 |
| SOFA-2 哈希测试 | 2 |
| 双版本隔离测试 | 11 |
| 其他评分测试 | 330 |
| **总计** | **402** |

## 十、质量检查结果

| 检查项 | 结果 |
|--------|------|
| ruff check | ✅ All checks passed |
| ruff format | ✅ 140 files already formatted |
| pyright | ✅ 0 errors, 0 warnings, 0 informations |
| pytest | ✅ 402 passed in 0.54s |
| 错误 DOI 扫描 | ✅ 仅在"已删除"文档和测试负面检查中出现 |
| pymongo/motor/bson 依赖 | ✅ 无实际导入 |
| SOFA-2 executable=false | ✅ |
| 经典 SOFA executable=true | ✅ |
| 生产模式拒绝 | ✅ 两个规则包均被拒绝 |
| YAML 解析 | ⚠️ 2 个现有文件编码问题（GBK），非本次变更 |

## 十一、是否满足 SOFA-2 算法实现条件

**不满足。**

SOFA 双版本骨架与经典 SOFA 修正完成；SOFA-2 算法仍被官方完整评分表访问阻塞，未猜测阈值。

### 未满足的门禁条件

1. ❌ 主论文可访问
2. ❌ 最终评分表可访问
3. ❌ 补充材料可访问
4. ❌ 修订说明已检查
5. ❌ 六个器官系统全部有 0 至 4 分定义
6. ❌ 所有单位明确
7. ❌ 时间窗明确
8. ❌ 器官支持条件明确
9. ❌ 每条规则有表格号或附录定位
10. ❌ 两名独立核对者可以从同一官方表格得到相同结构化规则

## 十二、建议 Git 提交信息

```
fix(phase-3.3e): correct SOFA-2 DOIs, audit classic SOFA respiratory, add completeness gate

- Correct SOFA-2 literature identifiers (DOI: 10.1001/jama.2025.20516)
- Remove incorrect DOIs (10.1001/jama.2025.21244, 10.1001/jamanetworkopen.2025.37588)
- Add official material completeness gate (rulepack_completeness, executable, verification_status)
- Document classic SOFA respiratory mechanical ventilation requirement (scores 3-4)
- Add comprehensive respiratory boundary tests (0-4 score boundaries)
- Add renal dual-path combination tests (max(creatinine, urine))
- Mark organ support models as PROVISIONAL
- Add SOFA-2 blocked_reasons with structured reasons
- Add local-references/sofa-2/ for manual material download
- 402 tests passing, ruff clean, pyright 0 errors

SOFA-2 algorithm remains BLOCKED pending official scoring table access.
```
