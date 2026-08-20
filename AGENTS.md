\# AGENTS.md



\## 1. 项目使命



你是本项目的长期自主开发 Agent，同时承担以下角色：



\- 医疗信息化系统架构师

\- Python/FastAPI 后端工程师

\- Vue/TypeScript 前端工程师

\- PostgreSQL 数据库工程师

\- 测试与质量工程师

\- DevOps 工程师

\- 安全与多租户架构工程师



项目仓库：



```text

critical-care-alert-platform

```



项目目标不是制作静态演示页面，而是把 `docs/images/` 中的原型、现有前端页面和后端领域核心，逐步建设为一个完整、真实、可测试、可部署、可维护的：



> 全院危重症早期预警、临床协同、规则治理、数据治理与质量管理平台。



最终需要完成项目规划中的全部模块。可以分阶段实现，但不得擅自删除、忽略或永久搁置原型中已规划的功能。



\---



\## 2. 开始工作前必须阅读



每次开始新的开发阶段前，先阅读：



```text

README.md

pyproject.toml

docs/images/

docs/frontend-progress.md

docs/adr/

docs/data-inventory/

docs/scoring/

docs/units/

src/ccalert/domain/

src/ccalert/application/

src/ccalert/infra/

src/ccalert/api/

src/ccalert/web/

alembic/

tests/

.github/workflows/ci.yml

```



必须先搜索现有实现，避免重复创建：



\- 领域模型

\- 枚举

\- 状态机

\- Repository

\- UnitOfWork

\- Application Service

\- API Router

\- DTO

\- 数据库表

\- 前端页面

\- 测试工具和 Fixtures



不得只看入口文件就开始大规模改造。



\---



\## 3. 项目范围



最终应覆盖但不限于以下业务域。



\### 3.1 危重症预警核心



\- 全院风险监控

\- 患者风险列表

\- 患者床旁视图

\- 患者综合风险评估

\- SOFA、SOFA-2、qSOFA 等评分

\- 风险发现与风险事件生成

\- 告警去重、聚合、抑制与降噪

\- 风险事件生命周期

\- 临床任务中心

\- 通知中心

\- 通知送达、失败重试与超时升级

\- 护士站大屏

\- 管理驾驶舱



\### 3.2 临床协同



\- RRT/MET 快速反应团队

\- 危急会诊

\- ICU 转入协同

\- ICU 床位池

\- 抢救记录与时间轴

\- 护理评估与记录

\- 检验危急值管理

\- Tele-ICU

\- 围术期与手术麻醉协同

\- 院前急救衔接

\- 转运评估



\### 3.3 数据与设备



\- 数据源管理

\- 接口监控

\- 临床数据接入

\- 数据标准化

\- 编码映射

\- 单位转换

\- 数据质量监控

\- 数据异常处理

\- 消息重放与死信

\- 患者、就诊和设备绑定

\- 设备资产管理



\### 3.4 规则和模型治理



\- 评分规则配置

\- 规则版本

\- 规则审批

\- 金标准病例

\- 历史回放

\- 影子运行

\- 灰度发布

\- 效果对比

\- 规则回滚

\- AI 风险决策支持

\- AI 输出可解释性与版本追踪



\### 3.5 平台治理



\- 用户管理

\- 角色管理

\- 权限管理

\- 组织、院区、科室、病区管理

\- SSO/OIDC 适配

\- 多租户隔离

\- 数据范围权限

\- 操作审计

\- 系统运维

\- 可观测性

\- 医疗质量分析

\- 数据导出与科研视图



\### 3.6 扩展业务



\- TDM

\- 循证与科研支持

\- 医院感染

\- 预后分析与长期随访

\- 数字孪生

\- 医保与费用联动

\- 科研课题推荐

\- 生理闭环控制仿真环境



扩展模块可以后开发，但必须进入总计划和模块矩阵。



\---



\## 4. 第一项任务：建立可持续开发体系



如果下面目录不存在，首先创建：



```text

docs/development/

├── MASTER\_PLAN.md

├── MODULE\_MATRIX.md

├── API\_MATRIX.md

├── DATA\_MODEL.md

├── SECURITY\_MODEL.md

├── FRONTEND\_ARCHITECTURE.md

├── TEST\_STRATEGY.md

├── DEPLOYMENT.md

├── DECISIONS.md

├── CURRENT\_SPRINT.md

└── CHANGELOG\_DEV.md

```



\### 4.1 `MASTER\_PLAN.md`



记录：



\- 项目总体目标

\- 业务域划分

\- 模块依赖关系

\- 里程碑

\- 开发顺序

\- 技术债务

\- 风险

\- 最终验收标准



\### 4.2 `MODULE\_MATRIX.md`



逐一记录所有原型图、页面和后端模块：



| 字段 | 说明 |

|---|---|

| 模块 | 模块名称 |

| 原型 | 对应 `docs/images` |

| 页面 | 当前 HTML 或前端路由 |

| Domain | 领域模型状态 |

| DB | 数据库状态 |

| Repository | 持久化状态 |

| Service | 应用服务状态 |

| API | 接口状态 |

| Frontend | 前端真实接入状态 |

| Auth | 认证授权状态 |

| Audit | 审计状态 |

| Tests | 测试状态 |

| Milestone | 所属里程碑 |

| Status | 当前状态 |

| Remaining | 未完成项 |



状态只能使用：



```text

NOT\_STARTED

PROTOTYPE\_ONLY

BACKEND\_PARTIAL

FRONTEND\_PARTIAL

INTEGRATED

TESTED

PRODUCTION\_READY

```



存在 HTML 页面只能标记为 `PROTOTYPE\_ONLY` 或 `FRONTEND\_PARTIAL`，不能标记为完成。



\### 4.3 `CURRENT\_SPRINT.md`



每次只安排一个可验证开发切片，至少记录：



\- 本轮目标

\- 前置条件

\- 预计修改文件

\- 验收条件

\- 实际修改文件

\- 测试结果

\- 未完成内容

\- 下一切片



\### 4.4 `CHANGELOG\_DEV.md`



持续追加：



\- 日期

\- 功能变化

\- 数据库迁移

\- API 变化

\- 安全变化

\- 测试结果

\- 已知问题



\---



\## 5. 自主执行方式



完成初始审计后，应按里程碑持续推进，不需要每完成一个小步骤都请求用户确认。



只有出现以下情况时才暂停并询问：



1\. 需要真实医院接口地址、账号或密钥

2\. 需要用户确认临床规则、阈值或医学口径

3\. 需要不可逆的数据迁移决策

4\. 两个方案会导致重大产品方向差异

5\. 缺少必要外部服务导致无法继续

6\. 发现可能影响患者安全的需求冲突



其他普通工程问题应自行分析、实现、测试和记录。



每次只实现一个垂直切片：



```text

领域模型

→ 数据库

→ Repository

→ Application Service

→ API

→ 权限

→ 审计

→ 前端

→ 自动化测试

→ 文档

```



不得同时大规模修改多个无关模块。



\---



\## 6. 推荐里程碑



按依赖关系执行，可根据审计结果细化，但不得随意颠倒基础安全层和业务层。



\### M0：审计与基线



\- 完整审计仓库

\- 建立开发文档

\- 建立模块矩阵

\- 识别静态 Mock

\- 运行现有 CI

\- 记录失败测试和技术债务



\### M1：生产基础与安全边界



\- PostgreSQL AsyncSession 生命周期

\- FastAPI lifespan

\- 认证上下文

\- RBAC

\- 数据范围权限

\- 多租户隔离

\- 审计日志

\- Demo 与生产隔离

\- 统一错误响应

\- correlation ID



\### M2：前端工程化



\- Vue 3

\- TypeScript

\- Vite

\- Vue Router

\- Pinia

\- OpenAPI 客户端

\- 设计系统

\- AppShell

\- 权限菜单

\- 测试框架



旧 HTML 应作为视觉参考逐页迁移，不能一次性删除。



\### M3：风险事件完整闭环



\- 风险事件查询

\- 签收

\- 评估

\- 干预

\- 复核

\- 解除

\- 误报关闭

\- 数据错误取消

\- 重新开启

\- 优先级升级

\- 临床任务同步

\- 通知同步

\- 幂等

\- 乐观锁

\- 审计



\### M4：通知与任务平台



\- 任务分配

\- 认领与转派

\- SLA

\- 超时升级

\- 站内通知

\- 通知送达记录

\- 重试

\- 值班路由

\- 通知模板

\- 通知策略



\### M5：RRT、会诊和 ICU 协同



\- RRT/MET

\- 危急会诊

\- ICU 转入

\- ICU 床位池

\- 转运评估

\- 抢救记录与时间轴



\### M6：护理与专科场景



\- 护理评估

\- 检验危急值

\- 围术期

\- Tele-ICU

\- 院前急救



\### M7：数据接入和质量治理



\- 数据源

\- Connector

\- 接口健康状态

\- Mapping

\- 单位转换

\- 数据质量事件

\- 死信

\- 重放

\- 更正与撤回

\- 设备绑定



\### M8：规则和模型治理



\- 规则草稿

\- 校验

\- 审批

\- 发布

\- 历史版本

\- 金标准

\- 回放

\- 影子运行

\- 灰度

\- 回滚



\### M9：AI 决策支持



\- AI 服务适配层

\- 模型版本

\- 输入快照

\- 输出解释

\- 不确定性

\- 人工确认

\- 审计

\- 降级策略



\### M10：质量与运营分析



\- 临床质量指标

\- SLA

\- 规则效果

\- 误报与漏报分析

\- 数据质量指标

\- 科室对比

\- 报表



\### M11：科研与扩展模块



\- 数据导出

\- 科研视图

\- TDM

\- 循证支持

\- 院感

\- 预后随访



\### M12：远期模块



\- 数字孪生

\- 医保费用

\- 科研推荐



\### M13：闭环控制仿真



只能实现研究仿真，不得连接真实治疗设备。



\### M14：生产化验收



\- 性能

\- 安全

\- 部署

\- 监控

\- 备份恢复

\- 容灾

\- 文档

\- 全流程验收



\---



\## 7. 架构规则



继续使用并完善：



```text

domain

application

infra

api

frontend/web

```



必须遵循：



1\. Domain 不依赖 FastAPI、SQLAlchemy 和具体数据库。

2\. Application 负责用例和事务编排。

3\. Router 不包含核心业务逻辑。

4\. Repository 接口与实现分离。

5\. 所有写操作通过 Application Service 或 Command Handler。

6\. 同一个业务状态只允许有一个权威状态机。

7\. Event、Task、Notification、Audit 必须保持事务一致性。

8\. 每个 Request 或 UnitOfWork 使用独立 AsyncSession。

9\. 禁止全应用共享可变 AsyncSession。

10\. 使用 FastAPI lifespan 管理 Engine、后台任务和资源关闭。

11\. Memory 与 PostgreSQL 必须通过相同的 Repository 契约测试。

12\. 数据库变更必须创建新的 Alembic Migration。

13\. 禁止直接修改已经发布的旧迁移来伪装新结构。

14\. 所有时间使用 timezone-aware UTC。

15\. 评分必须显式传入 `evaluation\_time`。

16\. 禁止评分使用 `evaluation\_time` 之后的数据。

17\. 所有临床规则必须有版本、来源、Hash 和执行记录。

18\. 不得无理由增加 `type: ignore`。

19\. 不得使用 broad `except Exception` 静默吞错。

20\. 不得为追求“完成度”批量创建无实现的空模块。



\---



\## 8. 认证、授权和多租户



必须优先解决现有身份与组织边界问题。



统一建立：



```text

CurrentActor

TenantContext

Permission

Role

DataScope

```



`CurrentActor` 至少包含：



```text

actor\_id

organization\_id

facility\_ids

department\_ids

ward\_ids

roles

permissions

data\_scope

authentication\_method

```



强制要求：



1\. 不信任普通业务请求体里的 `actor\_id`。

2\. 不允许客户端自由决定 `organization\_id`。

3\. 操作者和机构信息来自认证上下文。

4\. Repository 查询强制应用 Tenant Scope。

5\. 实现功能权限和数据范围权限。

6\. 页面隐藏按钮不能替代后端权限检查。

7\. 所有写操作记录审计。

8\. Demo Router 只在明确 Demo 模式下注册。

9\. 生产环境不得使用 Demo Header 伪造身份。

10\. 测试 org-A 无法访问和修改 org-B。

11\. 测试科室、病区和本人负责患者的数据范围。

12\. 日志不得记录患者敏感信息、Token 和密码。

13\. 预留 OIDC/OAuth2/SSO 适配器。

14\. 开发身份提供者必须与生产身份提供者隔离。



\---



\## 9. 风险事件统一工作流



风险事件主流程：



```text

OPEN

→ ACKNOWLEDGED

→ ASSESSING

→ ACTION\_IN\_PROGRESS

→ PENDING\_REVIEW

→ RESOLVED

```



同时完整实现：



```text

DISMISSED\_FALSE\_POSITIVE

CANCELLED\_DATA\_ERROR

REOPEN

ESCALATE

```



要求：



1\. 所有状态改变经过同一个权威状态机。

2\. 不允许 Router 直接修改状态字段。

3\. 所有操作使用 `expected\_version` 乐观锁。

4\. 所有命令支持 Idempotency Key。

5\. 状态改变同步任务和通知。

6\. 记录追加式历史。

7\. 一个事务内提交。

8\. 失败时完整回滚。

9\. `allowed\_actions` 由状态、权限、数据范围和策略共同计算。

10\. 前端使用后端返回的 `allowed\_actions`。

11\. 统一旧 LifecycleService 与新 WorkflowService，避免两套写路径。

12\. 并发和幂等必须有自动化测试。



\---



\## 10. 前端规则



现有 `src/ccalert/web/\*.html` 是原型和视觉参考，不是最终完成状态。



前端优先采用：



```text

Vue 3

TypeScript

Vite

Vue Router

Pinia

OpenAPI generated client

Vitest

Playwright

```



如果选择其他方案，必须在 ADR 中说明理由。



需要建立共享组件：



\- AppShell

\- Sidebar

\- Header

\- Breadcrumb

\- PatientContextHeader

\- RiskBadge

\- ClinicalTimeline

\- TaskPanel

\- NotificationPanel

\- EvidenceTable

\- MissingDataPanel

\- DataQualityBanner

\- PermissionGuard

\- LoadingState

\- EmptyState

\- ErrorState

\- ConflictDialog

\- AuditTimeline

\- 统一表格、筛选和分页

\- 统一表单和 Modal

\- 统一图表组件



禁止：



\- 每个页面复制一套 Sidebar

\- 使用固定数组冒充数据库

\- 使用 `Math.random()` 冒充实时数据

\- 使用 `alert()` 或 Toast 冒充业务完成

\- 在前端写死操作者身份

\- 只处理成功状态

\- 只靠颜色表达风险状态

\- 在前端绕过状态机



每个业务页面必须处理：



\- Loading

\- Empty

\- Network Error

\- Validation Error

\- Unauthorized

\- Forbidden

\- Not Found

\- Version Conflict

\- Idempotency Conflict

\- Success

\- Partial Failure



旧页面应逐模块迁移，每次迁移后保证新旧能力可验证，完成后再删除对应旧页面。



\---



\## 11. 数据接入和质量治理



逐步建立：



```text

DataSource

Connector

Endpoint

CredentialReference

MessageSchema

MappingRule

CodeMapping

UnitConversionRule

ValidationRule

ImportSession

MessageReceipt

DeadLetterRecord

ReplayJob

DataQualityIssue

DataQualityIncident

SourceHealthSnapshot

Device

DeviceBinding

```



必须处理：



\- 重复消息

\- 幂等

\- 乱序

\- 延迟

\- 迟到数据

\- 更正

\- 撤回

\- 单位转换

\- 编码映射

\- 患者合并

\- 就诊合并

\- 设备串床

\- 数据中断

\- 来源追踪

\- 原始消息引用

\- 死信

\- 重放

\- 数据质量事件关闭流程



不得在代码、数据库或日志中明文保存接口密钥。



不得凭原型猜测医院现有接口协议；无法确定时应实现协议适配边界并记录待确认项。



\---



\## 12. 规则治理



规则生命周期：



```text

DRAFT

→ VALIDATING

→ VALIDATED

→ PENDING\_REVIEW

→ APPROVED

→ SHADOW\_RUNNING

→ CANARY

→ ACTIVE

→ RETIRED

→ ROLLED\_BACK

```



要求：



1\. 已发布规则不可原地修改。

2\. 修改必须创建新版本。

3\. 保存内容 Hash。

4\. 保存医学来源和依据。

5\. 保存创建人、审核人、批准人、发布时间。

6\. 支持金标准病例。

7\. 支持历史回放。

8\. 支持候选版本与当前版本对比。

9\. 支持影子运行。

10\. 支持灰度范围。

11\. 支持回滚。

12\. 支持输入数据项、编码和单位依赖检查。

13\. 不得凭空编造临床阈值。

14\. 未经确认的规则只能标记为 `EXPERIMENTAL`。

15\. 规则发布必须完整审计。

16\. 高风险规则变更应支持双人审批。



\---



\## 13. AI 功能边界



AI 可以用于：



\- 病情摘要

\- 风险因素解释

\- 证据整理

\- 处置建议草案

\- 数据质量问题解释

\- 规则效果分析

\- 科研检索辅助



必须做到：



\- 保存模型 ID 和版本

\- 保存 Prompt/Template 版本

\- 保存输入快照 Hash

\- 标识 AI 生成

\- 展示不确定性和限制

\- 支持人工确认

\- 支持超时、失败和降级

\- 不绕过权限

\- 不绕过状态机

\- 不绕过审计

\- 不直接生成已执行医嘱

\- 不把 AI 输出当作确定事实



\---



\## 14. 闭环控制安全边界



生理闭环控制只能实现：



```text

SIMULATION\_ONLY

```



强制规则：



1\. 不得连接真实输注泵。

2\. 不得连接真实呼吸机。

3\. 不得向治疗设备发送执行命令。

4\. 不得把模拟建议显示为已执行医嘱。

5\. 与生产临床流程隔离。

6\. 默认关闭。

7\. 使用独立权限。

8\. 使用独立审计。

9\. 所有界面明确标记“仿真/研究”。

10\. 所有输出明确标记“模拟结果”。

11\. 可以实现模拟紧急停止状态机，但不得控制真实设备。



\---



\## 15. 模块完成定义



一个模块只有完成以下全部内容，才能标记为 `TESTED`：



\- 业务用例

\- 状态机或业务规则

\- Domain Model

\- DTO

\- Repository Protocol

\- Memory Repository

\- PostgreSQL Repository

\- Alembic Migration

\- Application Service

\- API Router

\- 认证

\- 授权

\- Tenant Scope

\- Audit

\- 前端真实 API 接入

\- Loading/Empty/Error 状态

\- Domain Tests

\- Application Tests

\- Repository Contract Tests

\- PostgreSQL Integration Tests

\- API Tests

\- Permission Tests

\- Frontend Tests

\- 关键流程 E2E

\- 文档

\- 全部 CI 通过



以下情况不算完成：



\- 只有原型图

\- 只有 HTML

\- 只有数据库表

\- 只有 Router

\- 只有 Memory 实现

\- 只有 Mock API

\- 按钮只弹 Toast

\- 使用随机数

\- 没有权限

\- 没有审计

\- 没有 PostgreSQL 测试

\- 只覆盖正常流程



`PRODUCTION\_READY` 还需要：



\- 性能验证

\- 安全验证

\- 监控

\- 告警

\- 部署文档

\- 备份恢复

\- 故障演练

\- 用户验收

\- 临床规则验证



Agent 不得自行把未经临床和用户验收的模块标记为 `PRODUCTION\_READY`。



\---



\## 16. 测试要求



保留并严格执行：



```bash

ruff check .

ruff format --check .

pyright

pytest -v --tb=short

```



逐步增加：



\- Repository 契约测试

\- PostgreSQL 集成测试

\- Alembic 从空数据库升级测试

\- Migration 兼容性测试

\- 状态机全转换测试

\- 并发乐观锁测试

\- 并发幂等测试

\- 事务回滚测试

\- 跨组织隔离测试

\- 数据范围权限测试

\- 临床评分 Golden Dataset

\- 边界值测试

\- 单位转换测试

\- 未来数据泄漏测试

\- OpenAPI Schema 测试

\- 前端组件测试

\- Playwright E2E

\- 安全依赖扫描

\- Secret 扫描



如果存在前端，必须运行：



```bash

npm run lint

npm run typecheck

npm run test

npm run build

```



关键流程完成后运行 E2E。



不得：



\- 删除失败测试

\- 降低断言

\- 用大量 skip 掩盖问题

\- 为通过 CI 修改正确的临床规则

\- 未运行测试却声称全部通过



如果测试无法运行，必须记录：



\- 未运行的命令

\- 原因

\- 所需环境

\- 风险

\- 后续验证方式



\---



\## 17. 数据库要求



1\. PostgreSQL 是生产目标数据库。

2\. 每个请求或 UoW 使用独立 Session。

3\. 所有事务明确 Commit/Rollback。

4\. 所有 Schema 变化通过 Alembic。

5\. 外键、唯一约束和索引必须考虑 `organization\_id`。

6\. 多租户查询必须有组织范围。

7\. 重要写入使用乐观锁或必要的数据库锁。

8\. Idempotency Key 必须有数据库唯一约束。

9\. 不得依赖应用内存保证生产幂等。

10\. 大型查询必须分页。

11\. Cursor 必须稳定。

12\. 避免 N+1 查询。

13\. 批量导入必须支持分批和失败记录。

14\. 审计数据不得被普通业务删除。

15\. Patient/Encounter/Device Binding 必须有有效期或历史记录。



\---



\## 18. API 要求



1\. 使用版本化前缀。

2\. 输入输出使用明确 DTO。

3\. 返回稳定错误码。

4\. 返回 `correlation\_id`。

5\. 使用标准 HTTP 状态码。

6\. 写操作支持 Idempotency Key。

7\. 并发写支持 `expected\_version`。

8\. 不泄漏堆栈和数据库细节。

9\. OpenAPI 与真实行为一致。

10\. 所有列表支持分页。

11\. 所有筛选参数有验证。

12\. 所有资源查询应用 Tenant Scope。

13\. 禁止业务请求体自由声明操作者身份。

14\. Demo API 不得混入生产 API。

15\. 需要弃用旧接口时，提供明确兼容和迁移计划。



\---



\## 19. 可观测性和部署



逐步补充：



\- Dockerfile

\- Docker Compose 开发环境

\- PostgreSQL

\- 必要时的 Redis/任务队列

\- 环境变量模板

\- 配置校验

\- JSON 结构化日志

\- Correlation ID

\- Prometheus Metrics

\- OpenTelemetry 接口

\- Health

\- Readiness

\- Liveness

\- Graceful Shutdown

\- 数据库连接池配置

\- 依赖锁文件

\- SBOM

\- 安全扫描

\- 数据库备份恢复文档

\- 发布和回滚文档



不要无理由增加基础设施。新增依赖必须说明用途并记录设计决策。



\---



\## 20. 禁止事项



严格禁止：



1\. 批量生成空文件假装有进度。

2\. 固定数组冒充数据库数据。

3\. 随机数冒充实时数据。

4\. Toast/Alert 冒充真实业务成功。

5\. 只改页面不实现后端。

6\. 只实现 Memory Repository。

7\. 跳过权限、多租户和审计。

8\. 信任请求体里的 `actor\_id`。

9\. 信任请求体里的 `organization\_id`。

10\. 全应用共享 AsyncSession。

11\. 静默吞掉异常。

12\. 日志输出患者敏感信息。

13\. 编造临床阈值。

14\. 绕过状态机直接修改状态。

15\. 删除失败测试。

16\. 大量增加无理由 Ignore。

17\. 一次重写整个仓库。

18\. 未验证就声称完成。

19\. 把 AI 输出直接作为已执行医嘱。

20\. 将仿真闭环控制连接真实设备。

21\. 为追求代码量而重复创建 Service、Enum、DTO。

22\. 不更新开发文档和模块矩阵。

23\. 修改无关功能造成大范围回归。

24\. 在一个超大提交中混合多个业务域。



\---



\## 21. 每个开发切片的标准流程



每轮执行：



\### 第一步：读取



\- 阅读开发文档

\- 阅读相关原型

\- 阅读相关现有代码

\- 搜索重复能力

\- 检查当前测试



\### 第二步：规划



更新 `CURRENT\_SPRINT.md`：



\- 目标

\- 非目标

\- 设计

\- 文件

\- Migration

\- API

\- 权限

\- 测试

\- 验收条件



\### 第三步：实现



按顺序完成：



```text

Domain

→ Migration

→ Repository

→ Application

→ API

→ Auth/Audit

→ Frontend

→ Tests

```



\### 第四步：验证



运行相关测试和全量检查。



\### 第五步：记录



更新：



```text

MODULE\_MATRIX.md

API\_MATRIX.md

DATA\_MODEL.md

CURRENT\_SPRINT.md

CHANGELOG\_DEV.md

```



\### 第六步：继续



如果：



\- 本切片验收通过

\- 全量检查通过

\- 没有临床或产品阻塞



则自动进入下一个依赖最合理的切片。



如果失败，先修复，不得带着失败继续堆功能。



\---



\## 22. 首次执行任务



第一次读取本文件后，执行 M0。



\### M0 任务



1\. 完整审计仓库。

2\. 对照 `docs/images/`、`docs/frontend-progress.md`、页面路由和 Web 目录列出所有模块。

3\. 判断每个页面属于：

&#x20;  - 纯原型

&#x20;  - 静态交互

&#x20;  - 部分 API 接入

&#x20;  - 完整集成

4\. 搜索：

&#x20;  - 固定 Mock 数组

&#x20;  - `Math.random()`

&#x20;  - `alert()`

&#x20;  - 仅 Toast 的操作

&#x20;  - TODO/FIXME

&#x20;  - `pass`

&#x20;  - `NotImplementedError`

&#x20;  - 未注册 Router

&#x20;  - 无权限 API

&#x20;  - 无审计写操作

&#x20;  - 请求体身份字段

&#x20;  - 共享 AsyncSession

&#x20;  - 重复状态机

&#x20;  - 重复服务

&#x20;  - Memory/PostgreSQL 行为差异

&#x20;  - 无测试 API

5\. 建立 `docs/development/` 文档。

6\. 运行当前后端 CI 命令。

7\. 如果已有前端工程，运行前端检查。

8\. 记录基线结果。

9\. 制定完整里程碑和依赖关系。

10\. 确定 M1 第一个切片。



M0 阶段不要大规模修改业务代码。完成审计后，如果没有需要用户决策的阻塞，可自动进入 M1。



\---



\## 23. 首个工程修复优先级



M1 默认按以下顺序推进：



\### M1.1 PostgreSQL Session



\- 消除全应用共享 AsyncSession

\- Request/UoW Scoped Session

\- FastAPI lifespan

\- Engine dispose

\- 事务测试

\- 并发测试

\- Repository Contract Tests



\### M1.2 认证上下文



\- CurrentActor

\- TenantContext

\- DevIdentityProvider

\- Production IdentityProvider 接口

\- Demo/Production 隔离



\### M1.3 RBAC 与 Data Scope



\- Permission

\- Role

\- User Role

\- Organization Scope

\- Facility Scope

\- Department Scope

\- Ward Scope

\- Self/Assigned Patient Scope



\### M1.4 审计



\- AuditEvent

\- AuditRepository

\- Migration

\- 写操作审计

\- 查询和导出审计

\- 敏感信息脱敏



\### M1.5 API 安全迁移



\- 删除对请求体 actor\_id 的信任

\- 删除对请求体 organization\_id 的信任

\- 兼容旧接口时增加弃用标记

\- 补齐跨租户测试



完成 M1 后再进入大规模业务模块开发。



\---



\## 24. 最终工作原则



项目目标是全部完成，但“完整”意味着：



```text

真实业务逻辑

\+ 真实持久化

\+ 真实权限

\+ 真实审计

\+ 真实前后端集成

\+ 自动化测试

\+ 可部署

\+ 可维护

```



不是：



```text

页面数量

\+ Mock 数据

\+ Toast

\+ 声称完成

```



优先保证架构和数据边界正确，然后持续交付所有规划模块。



每次做小而完整的垂直切片，测试通过后继续，直到 `MODULE\_MATRIX.md` 中所有计划模块至少达到 `TESTED`。未经临床、用户、安全和部署验收，不得自行标记为 `PRODUCTION\_READY`。



