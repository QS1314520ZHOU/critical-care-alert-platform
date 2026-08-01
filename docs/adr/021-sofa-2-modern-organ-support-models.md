# ADR-021: SOFA-2 Modern Organ Support Models

## 状态

已接受（模型标记为 PROVISIONAL）

## 背景

SOFA-2可能需要评估现代器官支持（高流量鼻导管、无创通气、ECMO、IABP、LVAD、CRRT等）。经典SOFA不包含这些条件。

## 决策

1. 建立最小领域模型：RespiratorySupport, MechanicalCirculatorySupport, RenalReplacementTherapy。
2. 模型仅定义数据结构，不实现数据源Adapter。
3. 所有模型 frozen、extra=forbid、timezone-aware。
4. support_type 枚举根据 SOFA-2 官方规则需要建立，不猜测扩展。
5. 经典SOFA计算器不使用这些模型。
6. SOFA-2计算器在规则包确认后使用这些模型。
7. 所有模型和枚举标记为 PROVISIONAL，未由官方评分表确认。
8. provisional 字段不得用于 SOFA-2 计算。

## 当前状态

- 所有三个模型标记为 `_provisional = True`
- support_type 枚举值（HFNC, NIV, IABP, LVAD, VA-ECMO, CRRT, IHD, PD）均为预设，未确认
- OrganSupportSource Protocol 标记为 PROVISIONAL
- 官方材料确认后升级为 confirmed

## 后果

- 领域模型为 SOFA-2 做好准备。
- 不提前实现可能不需要的支持类型。
- Adapter 实现推迟到规则确认后。
- provisional 模型不得参与评分计算。
