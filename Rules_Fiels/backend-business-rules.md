
---

### 📄 文档 4：后端业务规范 `/Rules_Fiels/backend-business-rules.md` (v1.46)

# 后端业务规范与设计思路 (Backend Business Rules)
> 版本：v1.46 | 最后更新：2026-12-31
> 适用范围：Django 6.0 + DRF 3.16 + PostgreSQL 16

## 一、设计思路（防腐与一致性）

| 原则 | 说明 |
|:---|:---|
| **防腐层隔离** | Service 层作为业务核心，隔离 Model 变更对 API 的影响，确保前端无感知数据库结构调整。 |
| **事务边界清晰** | 所有涉及多表写操作或状态流转的方法，强制使用 `@transaction.atomic`，防止数据不一致。 |
| **审计驱动** | 资产状态变更必须记录日志（ActionLog），满足企业合规追溯要求，不可跳过。 |
| **状态机约束** | 资产流转路径预定义（见第三节），非法跃迁必须在代码层面抛出 `ValidationError`。 |

> **测试联动**：本章节所有 B1-B10 规范均有对应的测试用例要求，详见 `backend-testing-rules.md` T1-T8。

## 二、硬性业务规范（B1-B10）

| ID | 规范项 | 约束内容 | 违规补救 |
|:---|:---|:---|:---|
| B1 | **API 响应格式** | 统一为 `{"code": 0, "data": {}, "message": "<展示文案>"}`，**禁止**直接返回 Model 实例。`message` 为面向用户的展示文案、**值不固定**（`success_response` 默认「操作成功」，各 View 可传「查询成功/创建成功/更新成功/删除成功」等）；成功与否一律以 `code` 判定，前端不得按 `message` 字面值分支。 | 使用统一响应包装器 |
| B2 | **URL 命名** | 资源名使用**复数 snake_case**（如 `/api/assets/`），**禁止**单数或驼峰 | 重构路由 |
| B3 | **HTTP 方法语义** | GET(查询)、POST(创建)、PUT/PATCH(更新)、DELETE(软删，需二次确认) | 修正方法映射 |
| B4 | **分页与过滤** | 列表接口必须集成 `django-filter`，统一使用 `page` 与 `page_size` 参数。**豁免**：非分页列表的聚合/截断类 action 不适用本条——如仪表盘 `limit`（top-N，`dashboard_view.py`，运行时上限 100）与 `days`（时间窗，上限 365），保留自定义参数（M-28 方案 A 豁免，2026-10-24） | 添加 FilterSet |
| B5 | **状态流转** | 状态变更**必须**调用 Service 层专门方法（如 `checkout()`），**禁止**在 View/Serializer 中直接修改状态字段 | 抽取到 Service |
| B6 | **事务原子性** | 涉及状态变更、多表写操作的方法**必须**添加 `@transaction.atomic`。通知推送**必须**使用 `send_notification_on_commit()` 确保事务提交后执行，**禁止**在事务内直接调用 `notify_dept_managers()` | 添加装饰器；通知改用 on_commit |
| B7 | **审计日志** | 所有状态变更**必须**调用 `audit_log` 记录操作人、时间、变更前后状态 | 补上审计调用 |
| B8 | **模型标准字段** | 所有模型**必须**包含 `created_at`(auto_now_add)、`updated_at`(auto_now)、`is_deleted`(软删) | 继承抽象基类 |
| B9 | **枚举约束** | 状态字段**必须**使用 `models.TextChoices`，**禁止**使用整型或字符串硬编码 | 重构为 TextChoices |
| B10 | **外键约束** | 外键**必须**显式指定 `on_delete`，多对多关系**必须**指定 `db_table` | 补充声明 |

#### B1 信封豁免登记（【MA-22】，2026-11-18 用户批准）

以下根级端点**豁免信封包装**，各自响应形态为对外契约、不得单方变更：

| 端点 | 形态 | 消费方 | 理由 |
|:--|:--|:--|:--|
| `/`（api_root） | 裸 JsonResponse | 人工探视 / AI 根路径探视 | API 信息页，非业务数据接口 |
| `/health/`、`/ready/` | 裸 JsonResponse | docker healthcheck / 冒烟脚本 | §5.2 已登记对外契约 |
| `/metrics/` | Prometheus 文本协议 | Prometheus 抓取 | 文本协议物理上无法套信封 |
| `/api/v1/frontend-logs/` | 204/信封混合 | 前端 sendBeacon | MA-15 上报端点，失败静默 204 |
| `/_csp-violation-report/` | 204 | 浏览器 CSP 上报 | 浏览器原生上报不带信封 |
| `/api/v1/assets/*/export/` 等 15 个导出端点 | xlsx 流（FileResponse） | 前端下载 | 二进制流物理上无法套 JSON 信封；operationId 名单单源 `core/envelope_schema.py NON_ENVELOPE_OPERATIONS`（BF-259 补登，2026-12-26） |
| `/api/v1/assets/assets/{recordcode}/qr-code-image/` | image/png | 资产二维码打印/扫码 | 二进制图片；`NON_ENVELOPE_OPERATIONS` 含 `v1_assets_assets_qr_code_image_retrieve`（BF-259 补登，2026-12-26） |

## 三、资产状态机（业务流转路径）

```text
                          ┌─────────────────────────────────────┐
                          │                                     │
in_store ──outasset──→ in_use ──recycle──→ recycled_pending     │
    │                    │    ↑               │                  │
    │ mark_broken        │    │               │ mark_broken      │
    │ mark_lost          │    │               │ mark_lost        │
    ▼                    ▼    │               ▼                  │
 broken/lost         broken/lost          broken/lost           │
    │                    │    │               │                  │
    │ repair             │    │               │                  │
    ▼                    │    │               │                  │
repairing ──repair_done──┘    │               │                  │
    │                         │               │                  │
    │ repair_failed           │               │                  │
    └─────────────────────────┘               │                  │
              │                              │                  │
              ▼                              │                  │
           damaged ──approve──→ scrapped     │                  │
              │                              │                  │
              └──reject──→ broken/lost ──────┘──────────────────┘
                   │         (原状态为broken/lost时)
                   │
                   └──reject──→ in_use          (原状态为in_use时，字段保留)
                   │
                   └──reject──→ recycled_pending (原状态为recycled_pending时，清空申请人/保管人/使用地点)
                   │
                   └──cancel──→ 按original_status回退 (用户取消，与reject同目标，缺失/非法兜底recycled_pending)

遗失的资产找回: lost ──found_and_return──→ recycled_pending (重新进入发放池)
```
**状态转换规则**：

| 当前状态 | 允许的目标状态 | 触发操作 |
|---------|---------------|---------|
| `in_store` | `in_use` | 出库（领用/外借） |
| `in_store` | `broken` | 标记损坏 |
| `in_store` | `lost` | 标记遗失 |
| `in_use` | `recycled_pending` | 回收（正常） |
| `in_use` | `broken` | 回收（is_broken=True） |
| `in_use` | `lost` | 回收（is_lost=True） |
| `recycled_pending` | `in_use` | 再次出库 |
| `recycled_pending` | `broken` | 标记损坏 |
| `recycled_pending` | `lost` | 标记遗失 |
| `recycled_pending` | `damaged` | 申请报废（待发放状态） |
| `broken` | `repairing` | 送修（必须创建维修记录） |
| `broken` | `damaged` | 申请报废（损坏状态） |
| `repairing` | `recycled_pending` | 维修完成（更新physical_grade，重新进入发放池） |
| `repairing` | `damaged` | 双入口共边：维修失败确认（`repair_failed`）与报废申请（`to_damaged`）同落此迁移（transitions.py M-30 注释） |
| `lost` | `recycled_pending` | 找回（重新进入发放池） |
| `lost` | `damaged` | 申请报废 |
| `damaged` | `scrapped` | 审批通过 |
| `damaged` | `broken` | 审批拒绝（原状态为broken） |
| `damaged` | `lost` | 审批拒绝（原状态为lost） |
| `damaged` | `in_use` | 审批拒绝（原状态为in_use） |
| `damaged` | `recycled_pending` | 审批拒绝（原状态为recycled_pending） |
| `damaged` | `repairing` | 审批拒绝（原状态为repairing） |
| `damaged` | `broken`/`lost`/`in_use`/`recycled_pending`/`repairing` | 取消报废（按original_status回退，与reject同目标；缺失/非法兜底recycled_pending） |
| `scrapped` | *无* | 终态，不可转出 |

> **V2.8 业务决策**：`in_use` 状态不可直接申请报废（`in_use → damaged` 已移除）。在用资产须先回收至 `recycled_pending`，再从 `recycled_pending` 申请报废。正确路径：`in_use → recycled_pending → damaged`。

**特殊回退操作**：

| 操作 | 方法 | 说明 |
|------|------|------|
| 取消出库 | `cancel_outasset(previous_status)` | 根据出库前状态回退 |
| 取消回收 | `cancel_recycle()` | 恢复到在用 |
| 取消报废 | `cancel_damaged(original_status)` | **根据申请前状态回退（与 reject 一致）**，original_status 为空/非法时兜底 recycled_pending |
| 强制回收 | `force_recycle_from_any()` | 管理员特殊操作，跳过常规校验 |
| S1-创建即回收 | `_handle_s1_create_and_recycle()` | 未登记资产 S1：裸 `Asset.objects.create`（初始态由 OP-18/例外 E-1 显式注入，非依赖模型默认值）+ 回收直写 `in_store→recycled_pending`，不经 FSM `recycle()`；create + state_change 双审计补痕（OP-10） |
| S1-创建即报废 | `_handle_s1_create_and_damaged()` | 未登记资产 S1：同上 + 报废直写 `in_store→damaged`，不经 FSM `to_damaged` |
| demo-seed 注入 | `seed_grouped_assets.py`（command） | demo 数据注入：`Asset.objects.create` 绕过 `create_asset`（业务约束 7 唯一入口），初始态以 `Asset.AssetStatus.IN_STORE` 枚举显式注入（非字符串、非依赖模型默认值）。**残留写实**：① 未走 `create_asset`（其 kw-only user / `pop("asset_code")` / 按 `asset_purchase_number` 拆条三契约与 seed 固定 `DEMO-A###` 编码及 `--reset` 幂等冲突，且 command 无请求用户）；② 编码/幂等依赖 `DEMO-A###` 固定形态，改走统一入口将破坏 `--reset` 精确性。**创建审计已补**：实际新建时经 `transaction.on_commit` 以系统标识 `SYSTEM-SEED` 写 `AuditLog`（`seed_action=demo_inject`），demo 数据进追溯链。经 §4.2 审批（2026-11-09）确认豁免。 |

**业务约束**：

1. 仅允许沿规则表中定义的方向流转，逆向或跳跃流转必须抛出 `InvalidTransitionError`。
2. 涉及 `damaged` 状态的变更，必须附加审批记录。
3. 进入 `repairing` 状态必须同时创建 `RepairAsset` 维修记录。
4. 维修完成时 `physical_grade_after` **有值必验、缺值可略**（M-38 拍板，2026-11-10）：有值须先按 `Asset.PhysicalGrade` 校验枚举合法性（非法值在状态流转前置拦截，`INVALID_PHYSICAL_GRADE`），并同步更新 `Asset.physical_grade` 与 `RepairAsset.physical_grade_after`；调用方未传或传空值时保留资产原成色，维修记录该字段落 `None` 留痕（兼容历史数据 / 无评级场景）。现行实现 `repair_asset_service.py` 即本口径，契约用例见 `test_repair_service_gaps.py`。
5. 审批拒绝报废时，资产必须回退到申请前的状态（由 `original_status` 字段决定），而非一律回到 `recycled_pending`。即使原员工已离职或调岗，也应先回退到 `in_use`，然后再通过正常回收流程处理。
6. 用户取消报废申请时，资产同样必须回退到申请前的状态（由 `original_status` 字段决定），与审批拒绝行为保持一致。`original_status` 缺失或非法时兜底回退 `recycled_pending`。
7. 资产创建时初始状态**必须**为 `in_store`，且**必须**由 `AssetService.create_asset` 统一注入（引用 `Asset.AssetStatus.IN_STORE` 枚举，非字符串）。创建类 Serializer（如 `AssetCreateSerializer`）**禁止**暴露 `asset_current_status` 写字段(P0-1 回归约束，防止客户端绕过 FSM 直接创建终态资产)。**例外 E-1**：未登记资产 S1 裸 create 绕过 `create_asset`，由 `unregisteredasset/handlers._create_unregistered_asset` 显式注入 `Asset.AssetStatus.IN_STORE` 枚举（见「特殊回退操作」S1 两行）；M-01 落地后重评 S1 是否改走 `create_asset`。
8. **审计写入失败语义（提交后补偿）**：经 `transaction.on_commit(..., robust=True)` 的审计写入发生在主事务提交之后，"失败即回滚"物理不可行——主事务**不回滚**，审计至少一次补偿（结构化日志 + `AUDIT_WRITE_FAILED` 分渠道计数；渠道唯一事实源 = `core/audit_failure.py` 模块 docstring 渠道表：`asset_operation_log`=AuditLogger._safe_log 写失败、`generic_audit_log`=GenericAuditService on_commit 写库失败、`unregistered_adapter`=内层适配器自吞点、`unregistered_safe_call`=外层调度失败点、`asset_audit_decorator`=装饰器调度失败（批次 2/M-01，与 asset_operation_log 互斥）、`generic_audit_dispatch`=safe_audit_call 调度层失败（批次 2/M-02，auth+usermanagement 共用，与 generic_audit_log 互斥——写库异常在 `_write_audit` 内已吞并计数，外层仅接闭包外参数构造/服务自身/`on_commit` 注册失败，测试禁止用 mock DB 写失败打外层），单次失败只计一处）。资产域回滚口径以 `AuditLogger._safe_log(strict=True)` 为准。死信/重放（阶段 B）另立批次，启用时触发 CT-6 与 §1.3 [HALT]。
9. **付款累计金额上限约束（BF-235 发现 3-1 收口，2026-12-20）**：`add_payment_record` 与创建入口期初已付必须满足「累计已付 ≤ 付款上限」。上限口径（单一实现 `services/payment_record.py::get_payment_ceiling`，DR-1）：结算三态（`settlement_done`/`final_check`/`project_finished`）且已录入结算价时取 `settlemented_price`，否则取 `contract_amount`；两者均未录入（None）时**不设上限**（跳过校验，残余语义登记如下）。超限抛 `AppValidationError(error_code="PAYMENT_EXCEEDS_CEILING")`——错误码经 v1.34 双出口口径透传（出口①批量 `fail_items[].error_code`、出口②单条 `data.error_code`），信封根 `code` 不变（G-4「无需注册」结论不变）。**豁免路径（刻意不校验，登记）**：`update_settlement_status` / `recalculate_amounts_for_update` / 编辑直写 `contract_amount`——结算价或合同金额下调至低于已付属合法场景（调减/退款），此时 `amount_unpaid` 转负为合法残余，不拦截。**残余语义登记**：① `contract_amount=None` 时付款不受上限约束，`amount_unpaid` 可为负（数据质量指引：应尽快录入合同金额；若产品收紧为「无金额禁付」须另批业务确认）；② 结算价/合同金额下调致 `amount_unpaid` 转负同上。**量化口径**：付款金额入口统一 `utils/payment_record.py::quantize_amount`（ROUND_HALF_UP 2 位，BF-235 发现 3-2 纵深防御；HTTP 面已由序列化器 `DecimalField(12,2)` 拦截，服务层量化保护程序化调用路径）。**批量回填**：逐条隔离，超限条进 `fail_items` 携带 `PAYMENT_EXCEEDS_CEILING`，前几条不回滚（`core/batch_mixins.py` 既有语义）。契约用例 `test_contract_payment_ceiling.py` 12 例锁定（含单条端点双出口契约锁）。

### 3.1 合同状态机（业务流转路径）

合同域独立于资产状态机，由 `state_machine/contract_fsm.py` 管理（单一事实来源 `_CONTRACT_TRANSITIONS`，DR-1）。

**8 态单向链**（每态单出边，终态 `project_finished` 为空集）：

| 当前状态 | 允许的目标状态 | 转换 |
|---------|---------------|------|
| `purchasing` | `purchase_finished` | purchase_finished |
| `purchase_finished` | `receive_check` | receive_check |
| `receive_check` | `initial_check` | initial_check |
| `initial_check` | `project_settlement` | project_settlement |
| `project_settlement` | `settlement_done` | settlement_done |
| `settlement_done` | `final_check` | final_check |
| `final_check` | `project_finished` | project_finished |
| `project_finished` | *无* | 终态，不可转出 |

**与资产状态机三点差异**：
1. **单向链、无回退**：不存在回滚/撤销边（资产状态机存在取消出库/取消回收/取消报废等旁路，见上文「特殊回退操作」）；
2. **单出边**：每个非终态恰有一个合法下一状态（资产状态机为多出边，如 `in_store` 三分支）；
3. **非法态收敛（AUD-15）**：非法状态值与非法迁移均收敛为 `ContractInvalidTransitionError`（不裸抛 500）；读路径 `allowed_next_states` 对脏数据防御性返回 `[]`（前端据此禁用状态下拉）。

**同步约束**：状态迁移表变更必须三处同步：`_CONTRACT_TRANSITIONS`（事实源）+ `test_contract_fsm.py`（回归锚）+ 本小节（文档）。

## 四、RBAC 权限与行级数据隔离（B11-B14）

> 本节对应 P1-4 / P2-11 修复，基于 `01-需求规格说明书.md` §2.2 RBAC 权限矩阵。

### 4.1 角色定义（Employee.role 枚举）

| 角色 | 枚举值 | 说明 |
|:---|:---|:---|
| 系统管理员 | `system_admin` | 拥有全部权限，`is_superuser` 绕过所有检查 |
| 部门经理 | `dept_manager` | 本部门+下级部门的资产操作+审批权限 |
| 资产管理员 | `asset_admin` | 本部门的资产操作权限（无审批权） |
| 普通用户 | `regular_user` | 本部门资产只读 |
| 审计员 | `auditor` | 全部数据只读（审计日志+资产历史） |

### 4.2 功能权限矩阵

| 模块 | 操作 | system_admin | dept_manager | asset_admin | regular_user | auditor |
|:---|:---|:---:|:---:|:---:|:---:|:---:|
| 资产管理 | 列表/详情 | ✅ 全部 | ✅ 本部门+下级 | ✅ 本部门 | ✅ 本部门 | ✅ 全部 |
| 资产管理 | **采购单价字段级**（`asset_purchase_price` / `price_display` / `total_value` / `estimated_value`【BF-251：未登记资产预估价值，为 `asset_purchase_price` 审批前同义字段，`unregisteredasset/handlers.py:83` S1 审批直接写入】） | ✅ 唯一可见 | ❌ | ❌ | ❌ | ❌ |
| 资产管理 | 新增/编辑/删除 | ✅ | ✅ 本部门+下级 | ✅ 本部门 | ❌ | ❌ |
| 资产管理 | 批量删除 | ✅ 逐条校验 | ✅ 本部门+下级 逐条 | ✅ 本部门 逐条 | ❌ | ❌ |
| 出库/回收 | 操作 | ✅ | ✅ 本部门+下级 | ✅ 本部门 | ❌ | ❌ |
| 损坏/遗失 | 登记/找回/送修 | ✅ | ✅ 本部门+下级 | ✅ 本部门 | ❌ | ❌ |
| 报废审批 | 申请（单条 create）/审批通过/拒绝/批量删除 | ✅ | ✅ 本部门+下级 | ❌ | ❌ | ❌ |
| 未登记资产 | 处理审批 | ✅ | ✅ 本部门+下级 | ❌ | ❌ | ❌ |
| 系统配置 | 类型/仓库/合同/员工/部门/用户 | ✅（「用户」写操作含自助例外：本人经 `IsSystemAdminOrSelf` 可 update/partial_update/destroy 自己的账号，MA-11） | ❌ | ❌ | ❌ | ❌ |
| 审计日志 | 查看 | ✅ | ❌ | ❌ | ❌ | ✅ |
| 操作日志 | 查看 | ✅ | ✅ 本部门 | ✅ 本部门 | ✅ 本部门 | ✅ 全部 |
| 仪表盘 | 查看 | ✅ | ✅ 本部门+下级 | ✅ 本部门 | ✅ 本部门 | ✅ 全部 |
| 导出 | Excel | ✅ | ✅ 本部门+下级 | ✅ 本部门 | ❌ | ✅ 全部 |
| 扫码查看 | 公开查询 | ✅ | ✅ | ✅ | ✅ | ✅ |

> **公开扫码约束（R4-04）**：匿名扫码响应受 §4.6 最小暴露白名单约束（仅 6 字段），敏感字段一律不返回；✅ 表示"仅白名单内信息可见"，非全量可见。

### 4.2.1 读面豁免登记（P3-9，2026-11-05）

P3-9 读面收口后，`RoleViewSet`（list/retrieve）与 `PermissionViewSet`（list/retrieve）为 `IsSystemAdmin`（防角色/权限配置枚举泄露）。**读面默认规则：仅系统管理员**；需对一般登录用户保持可读的读端点必须登记下表豁免——**未登记即越权面**（发现即按新 P3 级授权问题处理）。

| # | 端点 | 消费方 | 理由 |
|:--|:--|:--|:--|
| 1 | `GET /api/v1/users/departments/tree/`（部门树） | 员工/资产/未登记资产表单部门选择器 | 组织元数据、无 PII（2026-12-09 用户确认）；一般登录用户填单需选择部门。（订正：原「部门数据范围已由行级隔离保证」与 `build_department_tree()` 全量查询不符） |
| 2 | `GET /api/v1/asset-types/`（资产类型列表） | 资产表单/未登记资产表单类型选择器 | 字典数据、无 PII，一般登录用户填单必需 |
| 3 | `GET /api/v1/storages/`（仓库列表） | 资产表单/出库表单仓库选择器 | 字典数据、无 PII，一般登录用户填单必需 |
| 4 | `GET /api/v1/users/departments/`（部门列表） | 部门管理/通讯录/表单选择器 | 组织元数据、无 PII（2026-12-09 用户确认） |
| 5 | `GET /api/v1/users/departments/{department_code}/`（部门详情） | 部门管理/通讯录/表单选择器 | 同上 |
| 6 | `GET /api/v1/users/departments/{department_code}/children/`（直接子部门） | 部门管理/通讯录/表单选择器 | 同上 |
| 7 | `GET /api/v1/users/departments/{department_code}/path/`（面包屑路径） | 部门管理/通讯录/表单选择器 | 同上 |
| 8 | `GET /api/v1/users/departments/{department_code}/descendants/`（全部后代） | 部门管理/通讯录/表单选择器 | 同上 |
| 9 | `GET /api/v1/users/departments/{department_code}/parent/`（父部门） | 部门管理/通讯录/表单选择器 | 同上 |
| 10 | `GET /api/v1/storages/{recordcode}/`（仓库详情） | 仓库编辑表单回显（`StorageForm.vue:147`）/ 回收资产详情仓库卡片（`RecycleAssetBasicDetails.vue:181`）/ 待报废资产表单仓库名查询（`DamagedAssetForm.vue:371`），三处均经 `storageStore.getById` | 字典数据、无 PII：`StorageSerializer` 仅 7 字段（recordcode/storage_code/storage_name/storage_address/storage_type/storage_description/is_active），未序列化 storage_manager（Employee FK）/storage_capacity/storage_location/sort_order/version（2026-12-14 D-11 裁决登记；`AssetForm.vue:114` / `UnregisteredAssetForm.vue:233` 经 composable 仅走 list，不重复登记） |
| 11 | `GET /api/v1/storages/statistics/`（仓库统计） | 前端零消费（`api/storage.ts` 无 statistics 函数） | **storage 专属**——合同 statistics 已由 BF-127（后端子模块 d48b283，2026-10-21）收至 system_admin，本行不涉合同；聚合值（总数＋类型分布）可由开放 list 全量派生，保留开放无保密损失（2026-12-14 D-11 裁决登记，对齐本节前言「未登记即越权面」） |

> **接受面明示（2026-12-09 用户拍板 B）**：一般登录用户可枚举完整组织架构——`tree`/list/retrieve/children/path/descendants/parent 响应均为**全量返回**，含 `employee_count` 部门规模字段；**仅 `employees` action 有行级隔离**（`department_view.py:131` 的 `is_department_visible`，越权 404），其余只读端点无行级过滤。此全量返回即本次登记豁免之理由。

### 4.3 行级数据隔离

| 角色 | 数据范围 | Selector 过滤方式 |
|:---|:---|:---|
| system_admin | 全部 | 无过滤 |
| auditor | 全部 | 无过滤 |
| dept_manager | 本部门+所有下级部门 | `department_code__in = dept_codes`（含子孙） |
| asset_admin | 本部门 | `department_code = user_dept_code` |
| regular_user | 本部门 | `department_code = user_dept_code` |

### 4.4 资产部门归属（动态解析，无冗余字段）

资产归属部门通过运行时动态解析，不存储冗余字段。回退链：

1. `asset_manager_recordcode.employee_department` — 保管人/使用人部门
2. `asset_entry_person_recordcode.employee_department` — 入库人部门
3. `asset_storage_recordcode.storage_manager.employee_department` — 仓库管理员部门
4. `None` — 仅 system_admin 和 auditor 可见

| ID | 规范项 | 约束内容 | 违规补救 |
|:---|:---|:---|:---|
| B11 | **RBAC 权限检查** | 所有写操作（create/update/destroy）**必须**通过权限类校验角色，**禁止**仅用 `IsAdminUser` 作为唯一写权限控制；「用户」域写操作已归一至具名权限类 `IsSystemAdminOrSelf`（system_admin 任意 / 本人 `auth_id` 自助），自助为 §4.2 矩阵「用户」行**有登记例外**，非 IsAdminUser 单控 | 补充角色权限类 |
| B12 | **行级数据隔离** | Selector 层**必须**实现 `get_queryset_for_user(user)` 方法，根据用户角色和部门范围过滤查询结果 | 补充 Selector 方法 |
| B13 | **部门归属动态解析** | 资产的部门归属**禁止**使用冗余字段存储，**必须**通过 `resolve_asset_department_codes()` 动态解析 | 删除冗余字段，改用动态解析 |
| B14 | **批量操作逐条校验** | 批量删除/批量更新**必须**逐条校验权限，无权限的条目跳过并返回错误，**禁止**整体校验。**签名纪律**：service 层 `batch_delete_*` 的 `user` 必须为 kw-only 且无默认值（形态 `..., *, user: Any`），禁止位置参数或 `user=None` 可选形态；`*` 一律置于 `operator_name` 之后，前置参数（含 `operator_jobcode`、`delete_service_method` 及各域首参）保持原有位置形态，不得挤成 kw-only。豁免名单 = `G6_G7_EXEMPT`（system_admin-only 域）。CI 由 G-9 断言。 | 改为逐条校验 + 签名改 kw-only 必填 |
| B15 | **用户上下文失败关闭** | 行级隔离的 `user` 上下文**禁止** fail-open：① **签名纪律**——`apps/assetmanagement/**` 与 `apps/unregisteredasset/**` 下 `services/`、`selectors/`（含 `services.py`/`selectors.py` 单文件形态，排除 tests/、migrations/）中接收 `user` 的方法，`user` 必须必填且无默认值（写路径形态 `*, user: Any`），禁止 `user=None`/`user: Any \| None = None` 可选形态；② **守卫禁令**——禁止 `if user:` / `if user is not None:` 等条件包裹作用域单源（`ensure_asset_visible`/`get_asset_linked_queryset_for_user`/`apply_user_scope`/`_visible_asset_of`），须无条件调用，失败关闭由机制层保证（`get_department_codes_for_user(None)` → `[]`、`get_employee_for_user(None)` → `None`，AUD-21 最严兜底同口径）；③ **孤儿 FK 受控**——可空 FK 为 NULL 的生命周期记录删除/更新须抛受控业务错误（`ASSET_NOT_FOUND`），禁止跳过校验后在审计日志取空指针属性致 500。CI 由 G-12 断言。 | 签名改必填 + 删守卫改无条件调用 + 孤儿 FK 受控错误 |

### 4.5 未登记资产细则（增补，4.2 矩阵原文不改）

> 本节为未登记资产（UnregisteredAsset）权限语义的细则澄清，**不修改** 4.2 功能权限矩阵原文。落地背景：P1-1 修复（Selector 接线与行级隔离），对应需求 AC-49/AC-50。

**【列解读】** 4.2 矩阵"未登记资产处理"列 = 审批动作；`asset_admin` 的 ❌ 指无审批权，不排除提交与维护。

**【UI 口径对齐】**（BF-251，2026-12-24 拍板方案 A）：前端入口按角色×动作**并集**开放——查看（list/retrieve）与维护（create/update/destroy/batch_delete）开放至 `asset_admin`+（对齐本表「提交发现/查看/编辑删除/批量删除」行），**审批动作仍限 `dept_manager`+**（对齐「审批」行）。前端三 computed 单源（`usePermission.ts`）：`canViewUnregistered`（isAssetAdminOrAbove，菜单/路由）、`canMaintainUnregistered`（isAdmin ∪ asset_admin，写动作按钮）、`canHandleUnregistered`（isDeptManagerOrAbove，审批按钮专用）。路由前缀白名单（`guards.ts`）开放至 asset_admin，审批语义由按钮级门控承载，前缀不单独承载审批。需求文档 07/08 的「部门经理+」表述按本段拆分订正（「发现/维护」与「审批」分列）。

**【角色×动作】**

| 动作 | system_admin | dept_manager | asset_admin | regular_user | auditor |
|:---|:---:|:---:|:---:|:---:|:---:|
| 提交发现（create/batch_create） | ✅ 可代录 | ❌ | ✅（本人） | ❌ | ❌ |
| 查看（list/retrieve） | ✅ 全量 | ✅ 本部门+下级 | ✅ 本部门+本人提交 | ❌ | ❌ |
| 编辑/删除（仅待审批） | ✅ 全量 | ❌ 只读 | ✅ 本部门+本人提交 | ❌ | ❌ |
| 审批（approve） | ✅ | ✅ 本部门+下级 | ❌ | ❌ | ❌ |
| 批量删除（batch_delete） | ✅ 全量（B14 逐条） | ❌ | ✅ 本部门（B14 逐条） | ❌ | ❌ |
| 导出（export_excel） | ✅ | ✅ | ✅ | ❌ | ❌（BF-236 局部收窄） |

**【行级隔离】**

1. **角色白名单优先**：仅 `system_admin`（含 is_superuser）的 `dept_codes=None` 解释为全量；`dept_manager`/`asset_admin` 的 `None`/空列表一律收敛为空集（防 data_scope 配置错误绕过）。
2. **部门过滤**：`discovery_person.employee_department.department_code ∈ dept_codes`。
3. **本人提交例外**：`discovery_person = 当前用户` 的记录恒可见（兜底无部门员工与边界场景）。
4. **审计员**：未登记资产接口不可见（矩阵 ❌）；其操作日志可见属审计日志矩阵授权，不视为矛盾。

**【接口语义】**

1. 提交权包含待审批草稿的自维护（编辑/删除）。
2. `discovery_person`：默认 = 当前操作人（AC-49"资产管理员发现"语义）；仅 `system_admin` 可代录（传其他有效工号）。
3. `approve` 的 `approver` 强制 = 当前审批人（后端覆盖传入值，防代签）。
4. 越权访问一律返回 404（不泄露存在性）。
5. 审计日志 `operator` = 当前操作人，与业务字段 `discovery_person` 解耦。
6. 审批产出资产的归属（`asset_manager_recordcode`）属资产模块独立议题，不在本细则范围。

### 4.6 公开扫码细则（R4-04 最小暴露收敛）

> 本节约束匿名扫码接口 `GET /api/v1/assets/public/scan/{recordcode}/`（`public_scan_view`）。

**【响应白名单】** 仅返回 6 字段：`asset_code`、`asset_name`、`asset_specification`、`asset_brand`、`asset_current_status`、`physical_grade`。测试以 `set(data.keys()) == 白名单` 严格断言，回归新增字段即失败。

**【禁暴露清单】** 价格（`asset_purchase_price`）、仓库、分类、保管人姓名/电话、使用地点、入库日期——匿名响应中禁止出现，`mask_phone_number` 遮罩方案已废弃（遮罩仍属暴露，直接不返回）。

**【审计】** 成功查询记录 `public_scan` 操作日志（`AssetOperationLog.OperationType.PUBLIC_SCAN`），仅记客户端 IP（`get_current_ip()`），无操作人；404 不记审计（防匿名刷日志，由 anon 限流兜底）。

**【限流】** 视图级显式声明 `[AnonRateThrottle, UserRateThrottle]`：匿名 20/minute、登录用户 100/minute（均取自 `base.py` `DEFAULT_THROTTLE_RATES`）；前端已不再为登录用户调用此接口，登录限流为纵深防御。Selector 免 JOIN（无 `select_related`）。

**【登录态分流】** 已登录用户扫码由前端直接走认证详情接口获取全量信息；公开接口仅服务未登录场景。

### 4.7 员工域细则（增补，4.2 矩阵原文不改）

> 本节为员工（Employee）域权限语义的细则澄清，**不修改** 4.2 功能权限矩阵原文。落地背景：BF-048 修复——B12「Selector 层必须实现 `get_queryset_for_user(user)`」此前在员工域**从未落地**（`EmployeeViewSet` 直接用 `queryset` 属性，全量返回），导致 `dept_manager` 持 `CanExportExcel` 即可导出全公司员工档案。

**【三态数据范围】** 委托 `core.department_scope.get_department_codes_for_user(user)`，与操作日志侧（`OperationLogSelector._scope_by_user`）**完全同语义**，禁止另立规则：

| 返回值 | 适用角色 | 员工域效果 |
|:--|:--|:--|
| `None` | is_superuser；或有 Employee 且角色为 system_admin / auditor（全局角色） | 不限部门 |
| 空列表 | **无 Employee 记录（非 superuser，AUD-21 反转）**；或部门级角色但未挂部门（最严兜底） | 零行，且写类/导出类权限一并降级（`get_user_role` 降为 `None`） |
| 部门列表 | dept_manager | 本部门 + 全部下级部门 |
| 部门列表 | asset_admin / regular_user | 仅本部门 |

> **AUD-21 订正记录（v1.19）**：上表旧版把「无 Employee 记录」并入 `None`（不限部门）行——那是修复前语义。自注册账号天然无 Employee 绑定，叠加 AllowAny 注册端点即构成「自注册→全量可见」授权缺口（融合审计 M-01/AUD-21）。现 `core/department_scope.py:56-57` 对无 Employee 反转为 `[]`（superuser 分支在其前 `:50-51`，不受影响；全局角色分支 `:62-63` 语义不变），与 `unregisteredasset/selectors.py` 既有拒绝语义对齐（DR-1）。登记 BF-125。

**【收窄入口唯一】** 必须覆写 `EmployeeViewSet.get_queryset()`（委托 `EmployeeSelector.get_queryset_for_user`），**禁止**以下三种写法：① 只在某个 action 里 `filter`；② 改 `self.queryset` 类属性；③ 用 `self.queryset` 绕过 `get_queryset()`。因 DRF `get_object()` 内部即 `filter_queryset(get_queryset())`，覆写 `get_queryset()` 可一次覆盖 list / retrieve / search / statistics / export 五条路径。

**【已收窄端点（8 个）】**

| 端点 | 收窄方式 |
|:--|:--|
| `GET /employees/`（list）· `/search/` · `/export/` · `/statistics/` · `GET /employees/{jobcode}/`（retrieve） | 经 `get_queryset()` 自动覆盖 |
| `GET /employees/active_employees/` | 原裸 `get_active_employees()`，显式经 `get_employee_scoped_queryset_for_user` |
| `GET /employees/by-auth-user/{auth_id}/` | 原裸 `Employee.objects.get`，改走 `get_queryset()`；且 `auth_id` 非法值返回 404（原为 500） |
| `GET /employees/employees/{jobcode}/` | 原用未收窄的 `self.queryset`，改走 `get_queryset()` |

**【聚合端点】** `statistics` 的口径 **恒等于** 当前可见行范围（此前固定全量聚合，导致已声明的 `employee_status` / `department_code` 形同虚设）。改动的只是数值范围，**响应结构不变**。

**【越权响应】** 越权访问一律 **404**（不泄露存在性），与 §4.5 接口语义第 4 条一致。

**【回归屏障】** `apps/usermanagement/tests/test_employee_rbac_scope.py` 锁定上述全部语义（14 用例）；新增员工域端点或旁路时**必须**同步扩展该文件。

**【不在本细则范围】** `get_department_by_jobcode` 返回部门而非员工档案，跨部门部门可见性未评估。

### 4.8 OpenAPI 契约声明细则（增补，不改其他节原文）

> 本节为「文档必须与运行时一致」的落地纪律，**不修改** B1-B10、§4.2 矩阵与第五节 BR 条文。落地背景：BF-049 / BF-050——两处端点文档失真在 **1595 个用例全绿**的情况下长期存在，因为既有测试只断言 HTTP 行为，**没有任何一处断言文档**。

**【机制一：响应形态决定筛选参数发现】** drf-spectacular 0.29 的 `AutoSchema.get_filter_backends()` 受 `_is_list_view()` 门控：响应非 list（聚合字典、xlsx 二进制）时**整体关闭** FilterSet / Search / Ordering 参数的自动发现。故非 list 端点若运行期确实消费筛选参数，**必须显式补回**。

| 反面 | 现象 |
|:--|:--|
| 漏声明 | 端点支持筛选但文档没有（BF-049 导出端点） |
| 连锁 | 修对 `responses`（改成分页数组 → 聚合字典）会**静默翻转**该门控，把原有筛选参数全部抹掉（BF-050 修第 ① 项时触发） |

**【机制二：手工声明只替换、不校正】** `@extend_schema(parameters=…)` / `responses=…` 与自动注入是「同名覆盖」而非「互补合并」，写错不会被 spectacular 纠正，直接进基线（BF-050 修第 ②③ 项、BF-047 回归均由是）。

**【补回方式：显式 opt-in，禁止改全局】** 使用 `core.schema.ForceFilterDiscoverySchema` + ViewSet 类属性 `force_filter_discovery_actions`（`frozenset`）。

| ID | 规范项 | 约束内容 |
| :--- | :--- | :--- |
| OS-1 | **显式 opt-in** | 禁止覆写 `_is_list_view()` 或全局 `AutoSchema`。只有**运行期确实消费筛选参数**的 action 才可列入名单；未列入的端点行为完全不变 |
| OS-2 | **名单取 action 方法名** | `view.action` 取自 DRF `action_map`，其值是**方法名**（`export_excel`）而非 `url_path`（`export`）。写错不报错、**静默不生效**，是本机制最易复发的坑 |
| OS-3 | **能自动产出的一律不手写** | FilterSet / 分页器 / 认证类已能产出的声明禁止手工重写（会削平 `enum` / `title` / 选项说明）。手工声明只用于自动注入**确实无法表达**的语义（如 `keyword`） |
| OS-4 | **重声明同一 action 必须复用共享片段** | 子类重声明 Mixin 的 action 时，`summary` / `responses` / 分页参数一律从共享字典取（如 `EXPORT_ACTION_SCHEMA`），且只 `super()` 委托、不复制实现体（DR-1） |
| OS-5 | **双向红线** | 「文档超前于运行时」同样是失真：禁止为迁就文档去改运行时口径，也禁止给不消费参数的端点硬加参数声明 |
| OS-6 | **校对义务** | 任何改动 `@extend_schema` / 新增端点的 PR，必须重导出 `api-schema-baseline.json` 并 diff，确认变更**只落在预期端点**；无消费方的失真同样要修（它坑未来接入方与生成客户端） |
| OS-7 | **契约类端点必须有 schema 护栏** | 仅 HTTP 行为测试无法发现文档失真。涉及 OpenAPI 声明的端点须有用例**对照运行时事实**断言（响应结构 / 参数集 / enum），且**必须包含反向护栏**（OS-5）；断言值取自权威源（如 `TextChoices`），禁止硬编码字面量。**非 JSON 2xx 端点须有反向集合等值锁（BF-271 R1）**：schema 实测「含非 application/json 2xx 媒体」的 operationId 集合须与 `NON_ENVELOPE_OPERATIONS` 名单**完全相等**（双向：漏登——新非 JSON 端点未入名单失去防呆、多登——名单端点媒体已变 JSON 均判红），与既有名单→schema 单向护栏（`test_non_json_operations_untouched`）互为反向合拢双向面 |
| OS-8 | **信封全包后处理器（OP-09）** | 2xx JSON 响应统一经 `core/envelope_schema.py::envelope_postprocessor`（`POSTPROCESSING_HOOKS` 单点接线）补 `{code,message,data}` 信封；真实 DELETE 一律 200 信封（204 无 body 声明禁用）；名单端点（`NON_ENVELOPE_OPERATIONS` 16 条非 JSON 媒体 / `ENVELOPE_NO_BODY_OPERATIONS` 2 条无 body 待运行时直证，v1.39 随 D-17 收口移出 `v1_notifications_retrieve` 21→20；v1.42 随 BF-264 移出三条 notifications 操作 `read-all`/`unread-count`/`read` 20→17；v1.45 随 BF-265 移出 `department_employees_list` 17→16；v1.46 随 BF-275 首批移出 auth 5 + department 6 + role 2 + repair 1 共 14 条 16→2——余 `v1_assets_public_scan_retrieve` / `v1_auth_token_verify_create` 留 BF-27x 二批（public-scan 白名单上提单源 + token-verify B1 跳过名单），NON_ENVELOPE「15 条」系 BF-259 纳入 `v1_assets_assets_qr_code_image_retrieve` 后未同步的历史漂移，订正为 16）整体跳过，禁止包入名单端点；基线重导必须 `--validate` 双跑一致。**名单与 schema 实测须双向等值（BF-271 R1 + BF-275）**：`test_non_json_2xx_operations_match_registered_list` 锁「schema 含非 JSON 2xx 媒体集合 == `NON_ENVELOPE_OPERATIONS`」名单 16 条维持；`test_no_body_2xx_operations_match_registered_list` 锁「schema 实测 2xx 无 content 集合 == `ENVELOPE_NO_BODY_OPERATIONS`」名单 2 条（集合相等非仅长度，漏登/多登均判红，BF-275 上提首批）（口径详见 OS-7 反向护栏行） |
| OS-9 | **自定义查询 action 的参数声明以共享白名单为权威源** | 手工读 `request.query_params` 的查询 action（不跑 `filter_queryset`）须 `filters=False` + 显式 `parameters` 声明，参数集从解析模块的共享白名单常量单源生成（DR-1，如 `selectors/combine_search_params.py`），禁在 View 内联第二份字面量；per-action `responses` 须匹配运行时实际序列化器投影（列表 vs 详情，错投影 = 另一种失真）；分页参数由 `many=True` 自动注入不手写；信封由分页 schema 自带不手写（BF-245 落地，镜像 `test_asset_openapi_contract.py` 护栏）。**per-action 参数描述覆盖必须与运行时语义匹配（BF-271 R3）**：同名参数在不同 action 语义不同时须分别如实声明（`search_available.asset_contract_code` 运行时 icontains 模糊 vs `combine_search.asset_contract_code` 精确 recordcode 转换——覆盖表 `_SEARCH_AVAILABLE_PARAM_OVERRIDES` 单源 + `_query_param(description=...)` 显式入参优先，描述回归锁 `test_search_available_contract_code_description_fuzzy` / `test_combine_search_contract_code_description_exact` 双向锁定，禁回落共享表致单端点失真） |

**【聚合响应结构】** 响应体即 payload，`code` / `message` 属响应包装、**不入 schema**。无写入/校验需求的聚合端点用 `inline_serializer` 显式声明字段；不得为「文档需要」新增一个存在误导的 Serializer（会让读者误以为存在写入路径）。

**【信封全包（OP-09 批次 8）】** 2xx JSON 响应统一由 `POSTPROCESSING_HOOKS` 后处理器补 `{code,message,data}` 信封（schema 侧单点收敛，与 `utils.response_utils.success_response` 运行时形态互为镜像）；各 View 不再在全量端点上重复手写响应形态声明。跳过名单集中维护于 `core/envelope_schema.py` 常量；真实 DELETE 统一信封 200（运行时 mixins.destroy 全部如此），幽灵 CRUD 路由（GET-only 只读 ViewSet 上被 DRF 默认补出的写方法）必须以 `http_method_names` 过滤或移除 ResponseWrapperMixin 收场，不得留 500 死路。

## 五、后端代码复用与量化规范（DRY 落地）
本细则对应宪法级规则 DR-1、DR-3、DR-5、DR-6，所有后端代码必须遵守。

| ID	| 规范项	| 约束内容	| 违规补救 |
| :--- | :--- | :--- | :--- |
| BR-1	| **查询收敛至 Selector** |	所有带过滤条件的资产查询（如 Asset.objects.filter(status='in_store', is_deleted=False)），必须封装为 Selector 类的方法（如 AssetSelector.available_assets()）。禁止在多个 Service 中重复拼写过滤链。|	重构，将查询逻辑下沉至 Selector |
| BR-2	| **业务逻辑抽取至 Service 基类** |	当两个及以上 Service 出现相同业务操作（如"变更资产状态并记录日志"）时，必须抽取到公共 Service 基类或 Mixin 中，禁止复制方法体。|	抽取公共父类或 Mixin |
| BR-3	| **常量与枚举集中定义** |	资产状态、资产类型等枚举值必须定义在 apps/<app>/constants.py 或 models.py 的 TextChoices 中，禁止在函数内硬编码字符串值。Service 层比较/赋值必须使用 `Model.Field.VALUE` 形式（如 `Asset.AssetStatus.IN_USE`、`DamagedAsset.ApprovalStatus.PENDING`）。|	迁移至全局常量定义区 |
| BR-4	| **函数长度红线** |	单个函数/方法（含 Service 方法、工具函数）不得超过 50 行（不含空行和注释）。超过时，必须拆分为多个私有方法（_helper）。|	拆分并分层调用 |
| BR-5	| **圈复杂度管控** |	单个函数的圈复杂度（McCabe）不得超过 10。使用 ruff check --select C90 检查。超过时，必须简化条件分支或使用策略模式。|	重构分支逻辑 |
| BR-6	| **文件行数限制** |	单个 .py 文件不得超过 500 **逻辑行**。口径：物理跨度行数 − 空行 − 纯 `#` 注释行 − 本文件模块 docstring（唯一实现见 `scripts/line_metrics.py`，BR-4/BR-6 共用）。**不纳入**测试文件（文件名含 `test`/`conftest` 或路径含 `tests/`、`test/` 段）与 `migrations/`。⚠️ 禁止用 PowerShell `Measure-Object -Line` 数行——它跳过空行，可低估约 12%。超过时按职责拆分（如 services.py → services/checkout.py + services/recycle.py）。护栏 `scripts/check_file_length_guard.py`，台账 `Rules_Fiels/BR6_file_length_ledger.md`。|	拆分为模块包 |
| BR-7	| **调用链验证** |	视图（View）→ 服务（Service）→ 选择器（Selector）的纵深不得超过 3 层（View→Service→Selector 为标准深度）。若出现 View→Service→Service→Selector 等 4 层+，必须扁平化或使用事件驱动解耦。**归层口径：core/ 框架 Mixin、`process_fn` 回调、闭包与同类私有方法按其定义所属架构层归并计数（符号跳数不作为 BR-7 口径）；`batch_delete_invoke` 等框架文档化模板方法钩子不构成跨层。**|	合并中间层或引入事件 |

### 5.1 日志通道口径豁免登记（M-23 / OC-2）

| 通道 | formatter | trace_id | OC-2 定位 |
|:--|:--|:--|:--|
| `file`（全环境） | `json` | `TraceIDFilter` | **权威结构化载体**：time/level/trace_id/message/module 恒存在 |
| `console`（development / test） | `simple`（含 `[{trace_id}]`） | `TraceIDFilter` | **人读通道豁免**（D4-A′ 拍板，2026-11-10）：为本地排障可读性保留文本形态，不作 OC-2 权威载体；字段由 filter 注入，无请求上下文填 `-` |
| `console`（production） | `json`（`production.py` 单点覆写） | base 统一提供 | 生产 stdout 容器采集链，同为权威载体 |

豁免仅限 dev/test console 的**输出形态**，不得扩展至 file handler 或 production console。
`simple` formatter 现含 `{trace_id}` 占位符，任何使用它的 handler **必须同时挂 `TraceIDFilter`**，否则日志格式化会因 record 缺该字段而失败（消费点唯一性回归护栏：`core/tests/test_logging_console_trace.py`）。

### 5.2 健康探测与审计失败口径登记（批次 2 / M-01~M-04，2026-11-12 用户批准）

| 项 | 口径 | 依据 |
|:--|:--|:--|
| 端点契约 | `/health/`、`/ready/`（OC-6）；响应体、状态码、checks 枚举值为对外契约，不得单方变更 | `config/urls.py` |
| 审计渠道 | 新增 `asset_audit_decorator` / `generic_audit_dispatch` 两个**调度层**渠道，与写失败渠道 `asset_operation_log` / `generic_audit_log` 互斥；**单次失败只计一处**不变（§3 约束 8） | `core/metrics.py` / `core/audit_failure.py` |
| 调度层可达性 | 写库异常在 `_write_audit`（GenericAuditService）与 `_safe_log`（AuditLogger）内已吞并计数、`robust=True` 不外抛；外层仅接闭包外参数构造 / 服务自身 / `on_commit` 注册失败。测试禁止用 mock DB 写失败打外层 | `audit_service.py:48-72` / `audit.py:93-108` |
| `asset_audit_decorator` | [推测] 静态可达性推断（未运行时采样）：装饰器零调用点且即使启用该 except 近乎不可达 ⇒ 生产近似恒 0；**禁止按渠道名挂告警**，只订阅聚合式 `increase(asset_mgmt_audit_write_failed_total[5m]) > 0` | 活账本 D-12 |
| 失败日志级别 | 健康探测 `WARNING`（与现 ready_check 一致）；审计失败 `ERROR`（与既有适配器一致）；**禁 INFO/DEBUG** —— `health` / `audit.failure` 未声明于 `LOGGING["loggers"]`，effective level = root `WARNING`（`base.py:360`），低级别被静默丢弃 | `base.py:355-360` |
| 脱敏 | 仅固定文案 + `dependency`/`context` + `type(exc).__name__`；禁 `str(exc)` / `exc_info` / `logger.exception` / 截断 / 正则脱敏；成功路径不记日志 | OC-3 / SC-1 |
| 审计快照脱敏边界 | 业务审计快照（`AssetOperationLog`/`AuditLog` 的 before/after_data）中**采购单价不入** `AUDIT_SENSITIVE_FIELD_MASKERS` 登记表（登记表维持仅 `employee_phone`）：写侧明文落库供 system_admin 审计真实前后价格，读侧由 `AssetOperationLogSerializer.to_representation` + `strip_purchase_price_from_snapshot` 按角色剔除（BF-237 口径①）。机制依据：masker 仅对非空 str 生效，而 `mask_sensitive_snapshot` 跑在 `_to_json_safe`（Decimal→str）之前且不递归 list——价格字段入表亦不能正确脱敏。`ip_address` 走独立列 + 序列化器按角色剔除（BF-182/M-22）。契约锁 `test_audit_snapshot_masking.py::TestPurchasePriceNotInMaskerRegistry`；滞留指针拦截护栏 G-11 | OC-3 / BF-243 / BF-254 |
| 结构化字段 | 五字段由 `RequestContextMiddleware` → `TraceIDFilter`（恒填 `... or "-"`）→ `StructuredJSONFormatter` 提供；**禁新增 `LOGGING["loggers"]["health"]`**（§5.1 豁免登记 + AST 快照锁定；`propagate=False` 漏挂 filter 会丢 trace_id），**禁手写 `extra`**（formatter 不序列化；`module` 为内建字段，覆盖抛 KeyError）。**白名单例外（BF-261/BF-267，2026-12-29）**：`_EXTRA_WHITELIST` 登记的 `stack_frames` 为受控结构化例外——仅三键 `file`/`line`/`function`（`file` 为相对路径或 `<external>/<basename>`，无绝对路径/源码行/局部变量），`LOG_STACK_FRAMES` 门控 default-deny（AR-4），`_sanitize_stack_frames` 形状守卫违规丢弃不抛异常；**仍禁 `exc_info`/`str(exc)`/`logger.exception`**（A5/OC-3 硬防线不变），单源 `core/error_reporting.stack_frames_extra` | `json_formatter.py` / `logging_filters.py` / `test_logging_console_trace.py` / `error_reporting.py` |
| 超时/重试来源 | `HEALTH_REDIS_SOCKET_TIMEOUT_SECONDS` / `HEALTH_REDIS_MAX_RETRIES`（`config/settings/base.py`），调用点禁硬编码（AR-4） | AR-4 |
| AR-3 重试策略 | 探针自身默认不重试（`MAX_RETRIES=0`，行为与修复前一致）；重试判定由编排层承担：`asset_management_backend/docker-compose.yml:53-58` 的 `retries: 3 / interval: 30s / timeout: 10s`，生产按 `asset_management_backend/docker-compose.prod.yml:4-5` 与 base 合用继承该探针；`Project_Requirements/03-安全与运维/10-监控告警SOP.md:29`「/health 连续 3 次失败」即其告警面 | 豁免登记（人工批准） |
| 重试预算 | `socket_timeout × (n+1) + DB 探测耗时 < 10s` ⇒ **0 ≤ n ≤ 1**；`n<0` 由 `max(0, n)` 运行时兜底（至少 1 次探测 + 1 条 WARNING，防 `range(0)` 静默恒红），类型/越界由 CI 静态护栏断言 `isinstance(n, int) and 0 <= n <= 1` 阻断（B8 内 H1）；运行时不抛异常（防配置错误放大为 500） | compose `timeout: 10s` |
| 重试异常面 | 统一 `except Exception`，不依赖 `redis-py 6.2.0` 异常层次（其 `redis.exceptions.*` 不继承内建 `ConnectionError`）；仅末次尝试记 1 条日志 | AR-1 / Fact-1 |
| `REDIS_URL` | 探针 `os.environ.get` 与 `production.py:111` 的 `os.getenv` 为**同源环境变量读取、非重复实现**（注入点 `docker-compose.prod.yml:37`）；真实 dev/test 未注入时空串使探针恒 unhealthy 属**存量行为，本批不收口**（`production.py:117` fail-closed 与响应体均不动；测试经 `sys.modules` 注入假模块不受影响） | DR-1 / D-13 |
| 端点日志范围 | 豁免仅限健康探测端点的 SDK 级重试与日志级别；不扩展至其他外部调用。DB 探测语句超时、编排侧 `urlopen()` 无 timeout 另挂 D-13。**DB 探针 statement_timeout 作用域约束（BF-233 收口）**：`set_config('statement_timeout', ..., true)` 的 is_local 语义仅当前事务有效，必须与 `SELECT 1` 纳入同一 `transaction.atomic()` 块方可生效——autocommit 下逐语句独立事务致设置立即失效（`health_probe.py:38-43` 已包裹）。**ATOMIC_REQUESTS 重评义务**：若将来开启 `ATOMIC_REQUESTS`，本 atomic 退化为 savepoint、is_local 作用域扩至外层事务，开启前须重评本约束并补回归测试。 | D-13 / BF-233 |

## 六、变更日志
- v1.46 (2026-12-31): **[PATCH-BE] BF-275 BF-264 §五首批 14 条 ENVELOPE_NO_BODY 端点声明面收口——auth 5 + department 6 + role 2 + repair 1 逐个 @extend_schema 补 data 载荷声明 + 名单 16→2 + 双向等值锁/悬空 $ref 扫描上提（零运行时行为变更/零迁移/零跨端契约变更/前端零改动，经用户 2026-12-31 结构化拍板：B1 方案 + 两批拆分）**——根因：BF-264 §五（:13453）登记 17 条 ENVELOPE_NO_BODY_OPERATIONS 端点经 BF-265 移出 department_employees_list 后实余 16 条，其中 15 条为纯声明失真（运行时 success_response 已返信封，基线却写 "No response body"），1 条为运行时真非信封（v1_auth_token_verify_create 走 SimpleJWT TokenVerifyView 返回裸 {}）。**首批 14 条收口**（声明面，零运行时改动）：① auth 5——auth_login/auth_register 补 response=AuthTokenData（{user, access, refresh}）、auth_logout 补 response=OpenApiTypes.OBJECT（空载荷）、v1_auth_token_refresh_create 新增整块 responses={200: OpenApiResponse(response=TokenRefreshData)}（{access, refresh}，services.py:219-235 两分支均含 refresh 直证）、my_permissions 补 response=MY_PERMISSIONS_DATA_SCHEMA（内联 oneOf 双对象字面量零 $ref，权威源 core/department_scope.py:139-156 两态）；② department 6——department_tree 递归组件 DepartmentTreeNode（11 键对齐 selectors.py:_build_tree_node:532-544，APPEND_COMPONENTS 显式注册避 list 序列化器触发 _is_list_view() 分页包裹）+ children/descendants/path/batch_sort 各 inline_serializer Data 组件 + move 直引 DepartmentSerializer；③ role 2——栈叠装饰器重构（基块只留 operation_id/summary/description/tags/request，GET/POST 两条 methods= 装饰器各自完整挂 description + OpenApiExample + response= + 共享 400/404 常量单源双侧展开，drf_spectacular get_response_serializers 命中 is_in_scope 整体返回不回落基类——utils.py:479-482 实证）；④ repair 1——batch_delete 既有 @extend_schema_view 补 response=RepairBatchDeleteData（5 键）。**护栏升级**：双向等值锁 test_no_body_2xx_operations_match_registered_list（schema 实测 2xx 无 content 集合 == ENVELOPE_NO_BODY_OPERATIONS，集合相等非仅长度，首批即上）+ 悬空 $ref 扫描 test_baseline_no_dangling_refs 上提 core/tests（复用 BF-265 同源正则，防 oasdiff 加载基线即败 exit 102 前移）+ 4 分域契约文件（auth/department/role/repair 共 21 例，正向 data 键集==常量单源、空载荷严格 type=object 无 nullable、AST 双侧锚覆盖 selectors.py + department_view.py 列表推导式形态、operationId 稳定）。**验证（CT-4 先红后绿 + 两点破坏性复验，本地实跑，权威以 CI 为准 CT-7）**：32 例契约测试全绿（core 11 + 分域 21）；五面结构化 diff——顶层键零漂移/路径集零增删/operation 266→266 零增删/补 body 恰 13×200 + 1×201（auth_register 成功码 201 直证 views.py:245）/组件只增 9（AuthToken/TokenRefreshResponse/DepartmentTree*/DepartmentChildren/DepartmentDescendants/DepartmentPath/DepartmentBatchSort/RolePermissions/RepairBatchDelete）零删零改/400/401/403/404 错误键集零漂移；CI 同款七环境变量 spectacular --validate 双跑字节一致（1285110 == 1285110）；oasdiff breaking 预期 0（本地无 oasdiff 二进制，五面结构化 diff 等效直证 + 声明以 CI api-schema-check job 复核，沿 BF-264 先例）。**二批 BF-27x 预留**：public-scan（PUBLIC_SCAN_FIELDS 从 test_public_scan_api.py:15 上提生产单源 + PublicScanData）+ token verify B1（NON_ENVELOPE_JSON_EMPTY_OPERATIONS 跳过名单 + RBACTokenVerifyView 子类覆声明 + focused test 三断言直证裸 {}），名单 2→0。**OS-8 行同步**：ENVELOPE_NO_BODY_OPERATIONS 16→2（移出首批 14 条，注释含历史轨迹 21→17→16→2）；NON_ENVELOPE_OPERATIONS 16 条不动。**已知边界登记**：auth_login 运行时缺 X-Requested-With 返 403（views.py:299-301）而基线 responses 无 403 键，按「不动 responses 键集」纪律本批不补，防收口口径被后续审查判为过度声称。**不做项**：operation_id 显式钉住（FBV/action 自动生成稳定）、404 声明（运行时 error_response 分支不在 spectacular 推断面）、前端任何改动。**版本三点同步**：BBR :4 标题 / :7 版本行 / 本日志顶至 v1.46；AGENTS v3.10.2；complete-patterns v2.9.113。**§5.4 不触发沙盒期**——名单数字同步与声明面收口非红线收紧（沿 BF-264/265 先例）。登记：BF-275。
- v1.45 (2026-12-30): **[MINOR-BE] BF-265 部门员工分页跨端改造——employees 端点 ①A 增量分页 8 键 data 载荷 + 后端子树单查询聚合 + 前端真分页与排序守恒门控（§1.3 响应结构变更，经用户 2026-12-30 两轮结构化拍板 + 5 项执行裁决 + 2 处文档订正）**——20261221 审查 6-7 残余（BF-260 上限兜底治标不治本）跨端收口：① **后端真分页（①A+②(i)）**——新建 `apps/usermanagement/pagination.py`：`DEPARTMENT_EMPLOYEE_DATA_KEYS` 8 键单源（基类 7 键改名 count→employees_count/results→employees + 追加 department，改名非追加总数 8——订正②钉死防「断言 9 运行时 8」先红）+ `DepartmentEmployeePagination(CustomPageNumberPagination)` 覆写 `paginate_queryset`（view.department_context 缺失即抛错 fail-closed，@action detail=True 不走 ListModelMixin.list 故视图显式 `paginate_queryset(qs, request, view=self)`）/`get_paginated_response`（super 响应为底改名+追加，禁二次 get_object）/`get_paginated_response_schema`（super 后处理，$ref 经 `AutoSchema().get_serializer_name` 公开命名单源派生禁字面量——`OpenApiSerializerField` 在 spectacular 0.29 公开命名空间不存在，实施期实测改道）；`department_view.py` employees action 删 `MAX_DEPARTMENT_EMPLOYEES=500` 与 400 `DEPARTMENT_EMPLOYEES_EXCEEDED`（④退役，501 员工正常返回第 1 页）、新增 `include_descendants` BOOLEAN 解析（缺省 false，true/false 大小写不敏感，其余 400 沿 status 校验路径）、类属性 `department_context` 注入通道、D′ 显式 schema 单源（`@extend_schema` 200 引 `department_employees_response_schema()`，不手写信封字面量，`_schema_is_envelope` 认顶层 code+message 判信封后 postprocessor 跳过防 OS-8 双重包裹）；② **Selector 单源扩展（③(a)+B-47）**——`get_employees_by_department_instance` 新增 `*, user`（kw-only 必填无默认值禁 if user 包裹，G-12 `check_user_context.py` 护栏）+ `include_descendants`（`path__startswith` 物化路径子树单查询含本部门，空 path 仅自身防 `startswith("/")` 全域命中）+ 行级隔离挂 `get_employee_scoped_queryset_for_user`（「可见子树」fail-closed：asset_admin/regular_user 仅本部门自然收窄，dept_manager 本部门+下级）+ 确定性排序 `order_by("sort_order", "employee_jobcode")`（sort_order 非空 IntegerField(default=0) 直证，分页跨页稳定前提）+ 预加载保留（N+1 锚恒 2 查询）；③ **契约收口**——`department_employees_list` 移出 `ENVELOPE_NO_BODY_OPERATIONS` 17→16（envelope_schema.py 注释 + `test_openapi_envelope_contract.py:194` 断言 + 本表 OS-8 行三点同步）；基线重导 CI 同款七环境变量 `--validate` 双跑字节一致，结构化 diff 直证唯一变更恰 `/users/departments/{department_code}/employees/` GET（200 补 application/json body + 参数集 {status, include_descendants, page, page_size} + 路径参数 department_code 合法注入，components 零漂移零 operation 增删仍 266）；④ **前端真分页与排序守恒**——`DepartmentEmployeeListResponse` 8 键信封类型 + 编译期契约锁（BF-263 范式）、store 删客户端二次 sort（排序单源归后端）、组件 slice 假分页删除改服务端分页（DEFAULT_PAGE_SIZE=20 单源、翻页/改页/筛选清空 selectedRows 防跨页批删误删、total_pages 夹取防末页空页、employees_count 单源头部计数）、根部门单次 `include_descendants=true`（departmentTree prop/watch 依赖删除消树加载时序竞态）、**排序守恒三条件门控**（非根部门 + 无状态筛选 + employeesCount≤100——无状态筛选挡「筛选子集下标回写覆盖离职/退休员工旧 sort_order」第二损坏路径；进入排序 page_size=100 不带 status 预载全量、退出恢复原 pageSize 重载均受 loadSeq 守卫；toggleSortMode/cancelSortMode 异步化先关态再 await 防 UI 卡排序态；originalList 本地快照删除改服务端重拉）；⑤ **死代码裁决**——`mapWithConcurrency`+`DEFAULT_CONCURRENCY` 删除（唯一消费方随 ③(a) 消除，concurrency.ts 头注记与 spec 用例同步，runBatches/settleWithConcurrency 保留 SubmitBatch 消费；登记留痕 complete-patterns A-67 补注——A-66 系 sumSubtreeEmployees 无关条目勿复用编号）。**验证（CT-4 先红后绿，本地实跑，权威以 CI 为准 CT-7）**：后端定向 30 passed（8 键信封/分页切片/子树聚合/空 path 防御/可见子树 fail-closed/400 边界/跨页稳定/契约锁四方等值）+ 受影响回归 50 passed（RBAC 旧响应形态/信封护栏/通知护栏）+ ruff/mypy --strict 全绿（cast 收敛 no-any-return 零新增 ignore）+ 9 护栏脚本全过（selectors.py 501→500 内收口）+ 基线双跑一致 + `generate_api_field_reference.py --check`/`check_api_doc_consistency.py` 全绿；前端 type-check/lint:ci/format:check 全绿 + 7 spec 106 passed（load spec 并发 describe 整体重写信封 mock + 门控 100/101 双边界 + pageSize 恢复断言归组件级——deps 注入面无 pageSize 断言分层）+ test:coverage 棘轮不降。**§5.4 适用性判定**：响应结构变更为 §1.3 红线已拍板放行（①A 增量分页保留三旧键加法语义，employees_count 口径不变）；名单 17→16 为移出非收紧。**版本**：根 AGENTS.md v3.9.9→v3.10.0（minor 进位）；本表三点同步（:4 标题 / :7 版本行 / 本日志顶）。**已知失准登记**：本日志顶插入致 v1.44 条目顺移，依「历史条目不回溯改写」先例不回写。**[HALT] 审批依据**：2026-12-30 用户结构化拍板四组（①A/②(i)/③(a)/④受控限定）+ 5 项执行裁决（D′ 显式 schema 单源/并发两符号删除/departmentTree prop 移除/9 个无关改动不纳入提交/版本 v3.10.0）+ 2 处文档订正（8 键非 9/A-67 留痕勿复用 A-66）+ 4 项实现期注意点（department_context 注入通道/显式 paginate_queryset 传 view/断言分层/cancelSortMode 先关态）。登记：BF-265（活账本翻牌【已关闭·已修复】）；根级 AGENTS.md v3.10.0；complete-patterns.md A-67 补注。
- v1.44 (2026-12-29): **[PATCH-BE] BF-261/BF-266/BF-267 第 7 类日志与断点分析零 Bug 收口——R1~R11 残余泄露与不可查缺口全部修复 + 两笔待决策翻牌已关闭（零迁移/零跨端契约变更/零前端，经用户 2026-12-29 拍板）**——① **R1 栈帧路径归一**——`_extract_stack_frames` 下沉 `core/error_reporting.py` 单源，normcase/normpath 跨平台比对 BASE_DIR，根内帧输出 `/` 分隔相对路径、根外帧统一 `<external>/<basename>`（stdlib 帧 `<stdlib>/<basename>`），杜绝绝对路径/盘符/家目录泄露；`exception_handler.py` 显式别名再导出（mypy --strict 兼容 + 既有 CT-4 锚 `test_exception_handler.py:224,248`）；② **R2 formatter 形状守卫**——`json_formatter.py` 新增 `_sanitize_stack_frames`（仅 list/≤20 帧/三键恰为 `file`/`line`/`function`/file 非绝对路径/line 为 int 或 None/function 为 str，违规丢弃不抛异常），`_EXTRA_WHITELIST` 的 `stack_frames` 键过守卫；③ **R3 mixins 同口径**——`_handle_service_error` 接 `stack_frames_extra(exc)` 单源门控（与全局 handler 同口径，Sentry 不可达时 500 路径仍可查）；④ **R4 生产 fail-closed**——`production.py` 显式 `LOG_STACK_FRAMES` + Sentry DSN/帧开关耦合校验（双缺拒绝启动，形态对齐 :144-155 METRICS_TOKEN 先例）；新建 `core/management/commands/check_error_reporting.py`（只读核验 + `--smoke` 无 PII 测试事件，C901 拆分三子方法）；配置透传四处：`docker-compose.prod.yml`/`.env.example`）；配置透传四处：`docker-compose.prod.yml`/`docker-compose.yml` base/`.env.example`）；配置透传四处：`docker-compose.prod.yml`/`docker-compose.yml` base/`.env.example`/`ci.yml` api-schema-check env（仿 METRICS_TOKEN 先例）；⑤ **R5~R9 日志面收口**——`core/pii.py` 新增 `mask_ip`（IPv4 前两段/IPv6 前两组/zone ID 与非法输入 `[REDACTED]`）+ `_mask_phone_with_prefix`（+86 前缀/空格/连字符分隔手机号识别，保留原形态掩码）+ `mask_email` doctest 订正 9 星；`throttles.py` `:35` 改 `exception_type(exc)`、`:121,155` 加 `mask_ip(ip)`、`:139` 删 fail_key 改固定文案；R8 四处日志面（`audit.py:87,94`/`operation_log_service.py:94`/`repair_asset_service.py:68`/`notification_service.py:138,145`）jobcode 过 `mask_login_identifier`、`str(e)` 改 `exception_type(e)`（M-25 置首字面量保留）；`test_log_hygiene.py` allowlist 收敛为仅 `{"docker/feishu-webhook/app.py": 1}`（`:165-171` 三重断言通过）；⑥ **R10 读侧角色脱敏（BF-266）**——新建 `core/audit_read_masker.py`（112 行独立小模块，避 `audit_log_views.py` 现 479 行触 BR-6 红线）：`include_audit_pii(request)` 角色判定单源 + `mask_audit_log_for_viewer` 读侧脱敏单源（authuser 域 `record_code`/`operator_jobcode` 掩码 + `before_data`/`after_data` 递归 dict+list 只掩 `auth_username`/`email` 键值不删键 + 拷贝语义不改原对象）；`audit_log_views.py` `include_ip`→`include_pii` 改名（全仓仅 :56/:79 两处、无外部引用已核实）+ `_serialize` 末尾过 masker + `AuditLogExportView.get` 非 admin 传 `row_transform`（列表/导出/详情同口径，防「列表脱敏、导出泄露」）；`core/excel_export/workbook.py`+`streaming.py` `get_nested_value` 增 Mapping 兜底（getattr 优先，None 且 Mapping 时回落 `.get`）+ `write_export_workbook`/`build_excel_export_response` 增可选 `row_transform=None`（默认零影响，`bounded.count()` 与流式分块语义不变）；⑦ **R11 文档同步**——本条 :393 补 `stack_frames` 白名单例外说明；活账本 BF-261 源指针订正（`exception_handler.py:102-105`→`:131-141`、`config("SENTRY_DSN")`→`os.getenv`）+ BF-266/267 翻牌【已关闭】回填实施记录与测试证据；审查报告 `:202-203,207-208` 处置行补最终指向（不删原发现文本）。**验证（CT-4 先红后绿，本地实跑，权威以 CI 为准 CT-7）**：定向 15 文件 299 passed（exception_handler/json_formatter/pii_masking/log_pii_masking/log_hygiene/login_lockout_throttle/login_throttle_keys/check_error_reporting/production_settings/audit_log_api/audit_log_export/excel_export/response_wrapper_mixin/notification）+ 既有回归全绿（metrics_auth/logging_console_trace）；ruff lint/format/C901/mypy --strict 全绿（262 文件 0 errors）；仓根六护栏全绿（check_file_length_guard/deploy_invariants/duplicate_invariants/ledger_consistency/stale_pending/ci_orchestration）；`makemigrations --check` 零迁移 + `manage.py check` 无 issues。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.44。**§5.4 不触发沙盒期**——生产 fail-closed 为层间缺口收口（沿 METRICS_TOKEN 先例，非新增红线）+ 读侧脱敏为 BF-182/M-22 先例延伸（库值/关联键不变）+ 文档订正，不收紧 CI 阻断行为。登记：BF-266/BF-267（活账本翻牌【已关闭】）；根级 AGENTS.md v3.9.6。
- v1.43 (2026-12-28): **[PATCH-BE] 审查报告第 5 类残余收口——信封名单反向集合等值锁 + dashboard 参数常量单源 + 同名参数异语义描述纠偏 + 前端编译期契约锁（BF-271，零运行时行为变更/零迁移/零跨端契约结构变更/前端仅声明面，经用户结构化拍板）**——20261221 审查第 5 类 5-7/5-8/5-9 与 1-2 残余漂移及护栏缺口收口（R1–R5）：① **R1 反向集合等值锁**——`core/tests/test_openapi_envelope_contract.py` 新增 `test_non_json_2xx_operations_match_registered_list`：schema 实测「含非 application/json 2xx 媒体」operationId 集合与 `NON_ENVELOPE_OPERATIONS`（16 条维持）完全相等（set 等值，漏登/多登差集双向输出），与既有 `test_non_json_operations_untouched`（名单→schema 单向）合拢双向面；`core/envelope_schema.py:29` 注释「15 条」历史漂移同步为 16（BF-259 纳入 qr-code-image 后未同步）；② **R2 dashboard 参数单源**——`views/dashboard_view.py` 新增 `DAYS_WINDOW_DEFAULT=30`/`DAYS_WINDOW_UPPER=365`/`LIMIT_DEFAULT=10`/`LIMIT_UPPER=100` 四常量，`_limit_parameter`/`_days_parameter`/`_trend_date_parameters` days 参数与四处 `_parse_int_param` 调用点全部改引常量（f-string 产出文本与现状逐字一致，基线零漂移直证）；`MAX_TREND_SPAN_DAYS=366` 保持 selector 导入；`docs/api_field_annotations.json` trend start/end note「跨度 ≤365 天」→「≤366 天」（对齐运行时钳位，注释层参考值订正）；③ **R3 同名参数异语义描述纠偏**——`schemas/asset_action_schemas.py` `_query_param` 增可选 `description` 入参（显式优先，回落共享表）+ 覆盖表 `_SEARCH_AVAILABLE_PARAM_OVERRIDES`（asset_code 同文本显式化防表演进漂移 / asset_contract_code 精确→模糊），`build_search_available_schema` 接入；`selectors/asset_selector.py` `get_available_assets` docstring「精确匹配」→「模糊匹配」（运行时 :240-242 icontains 直证）；combine_search 精确匹配描述不变；基线重导 `--validate` 双跑字节一致，唯一 hunk = `v1_assets_assets_search_available_list` 的 asset_contract_code description 一行；④ **R4/R5 前端编译期契约锁**——`vue-assetmanagement/src/types/asset.ts` `SearchAvailableAssetsParams`/`AssetQueryParams` 显式键双向 extends + `_IsAny` 锁（`SearchAvailableAssetsParamsContractCheck`/`AssetQueryParamsContractCheck`，沿 BF-263 `MarkReadResponseContractCheck` 先例，type-check 红 TS2344 与消费无关）；`api/dashboard.ts` 导出 `AssetTrendParams`（含 days 键）与 `getAssetTrend` 共源、`stores/dashboard.ts` 共源导入；`api/asset.ts` 两处 JSDoc（6 键 icontains 补注 + asset_contract 精确→模糊）。**OS-7/OS-8/OS-9 三行同步增补**（反向等值锁口径 / 名单 16 条维持 + 等值锁说明 / per-action 描述覆盖与运行时语义匹配）。**验证（CT-4 先红后绿，本地实跑，权威以 CI 为准 CT-7）**：后端定向三文件 75 passed + 三点破坏性复验（移除 qr-code-image 名单条目→反向锁红 / 删 asset_contract_code 显式字段→TS2344 / 覆盖描述改回精确匹配→描述锁红，恢复均转绿）；前端 type-check/lint:ci/format:check 全绿 + 定向 vitest 74 passed + test:coverage 3292/3293（唯一失败 `requestSequenceSingleSource.spec.ts` 断言 b 系 C-21 全量 AST 扫描 5s 超时环境波动——本批零 seq 代码触碰，单文件复跑 3 passed 1668ms 直证）；`generate_api_field_reference.py --check` 绿（文档无 trend/expiring region，注释层订正不参与渲染，`API详细文档0608.md` 零改动）。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.43。**已知失准登记**：本日志顶插入致 v1.42 条目顺移，依「历史条目不回溯改写」先例不回写。**§5.4 不触发沙盒期**——纯声明面收口 + 测试补强 + 文档订正，不收紧阈值、不改 CI 阻断行为（沿 v1.37 OS-9 先例）。登记：BF-271（活账本，编号顺延——BF-270 已被 CI timeout 立案占用 :13619，拍板改 BF-271）；根级 AGENTS.md v3.9.4；complete-patterns.md v2.9.111。
- v1.42 (2026-12-27): **[PATCH-BE] D-17 残留收口——三条 notifications 操作 schema 化 + OS-8 名单数字订正（BF-264，零运行时行为变更/零迁移/零跨端契约变更/前端零改动，经用户 §5.2 拍板 + 开工门禁三项直证）**——BF-253（v1.39）残留边界的三条操作（`read-all` / `unread-count` / `read`）收口：① `apps/notification/schemas.py` 新增 data 载荷键名单源 `UNREAD_COUNT_DATA_KEY = "count"` / `MARK_ALL_READ_DATA_KEY = "marked_count"` + 两 `inline_serializer` 组件 `NotificationUnreadCountData` / `NotificationMarkAllReadData`（fields 键为常量计算键，AST 双侧锚识别）；② `views.py` 三 FBV 于 `@api_view` 之上加 `@extend_schema(responses={200: OpenApiResponse(...)})`——unread-count/read-all 声明 data 组件、mark_read 声明 `OpenApiTypes.OBJECT`（运行时 `success_response` 缺省 data → `{}` 非 null，`utils/response_utils.py` 直证）；运行期字典键改引常量（禁字面量）；不传 operation_id/不加 filters/tags（防 oasdiff breaking）；③ 名单 `ENVELOPE_NO_BODY_OPERATIONS` 20→17（移出三 ID，注释同步）+ 本表 OS-8 行「`ENVELOPE_NO_BODY_OPERATIONS` 20 条」→「17 条」，并订正「`NON_ENVELOPE_OPERATIONS` 15 条」历史漂移为 16（BF-259 纳入 `v1_assets_assets_qr_code_image_image_retrieve` 后未同步，`core/tests/test_openapi_envelope_contract.py` 断言早已为 16）；④ 双向护栏扩测 `apps/notification/tests/test_notification_openapi_contract.py`（12→19 例，CT-4 先红后绿：补丁前 5 failed——3 正向 data 载荷 + 名单交集 + AST 双侧锚；三正向 data 键集==常量单源且 integer / mark_read data 精确 `{"type": "object", "additionalProperties": {}}` 无 nullable 无字段声明 / read-all+unread-count 参数精确空集（`.get("parameters", [])` 归一无键形态）/ mark_read 参数恰 1 path 参数 / 三 operationId 与名单交集为空 / AST 双侧锚 views.py 与 schemas.py 字典键均须 `ast.Name` 常量引用）；两点破坏性复验——临时撤 unread-count body 声明 → 1 failed、临时改运行期键为字面量 → AST 锚 1 failed，恢复即 27 passed；⑤ 基线重导 `--validate` 双跑字节一致 + 五面结构化 diff 直证（0 operation 增删仍 266 / 唯一变更恰三条且仅 `responses.200` 补 body、responses 键集前后均 `{"200"}` 无新增 404 / parameters 零变化 / 组件只增 2 / 路径与顶层键零漂移）。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.42。**已知失准登记**：本日志顶插入致 v1.41 条目顺移，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。**§5.4 不触发沙盒期**——纯声明面收口 + 测试补强，OS-8 名单数字为既有口径同步与历史漂移订正非红线收紧，不改 CI 阻断行为（沿 v1.39 D-17 先例）。**[HALT] 审批依据**：2026-12-26/27 用户结构化拍板——范围仅三条操作 + 名单 20→17 / mark_read data `{}` 前端漂移仅立案不改前端 / OS-8 15→16 一并订正 / 编号 BF-264（BF-262 已被导出筛选批占用）+ 前端立案 BF-263 / 版本 v3.9.1。**残留边界**：其余 17 条 no-body 名单端点（auth 五案 / department 七条 / role 两条 / public-scan / repair batch_delete / my_permissions）仍留 P1/P2 批次；前端 `MarkReadResponse = null` 漂移另案 **BF-263**（双文件证据：`src/types/notification.ts` 类型声明 + `src/api/notification.ts` 注释）。登记：BF-264（活账本）；根级 AGENTS.md v3.9.1；complete-patterns.md v2.9.105 D-17 残留收口追记。
- v1.41 (2026-12-25): **[PATCH-BE] §四 B14 表后新增 B15「用户上下文失败关闭」条款 + 复发护栏 G-12（B-47 后续批次，零迁移/零跨端契约变更/schema 零漂移，经用户 §5.2 结构化拍板）**——B-47 后续批次将 35 个 service/selector 方法的 `user` 形参收口为 kw-only 必填、删除 25 处 `if user ...` 行级守卫（机制层失败关闭由 `get_department_codes_for_user(None)`→`[]`、`get_employee_for_user(None)`→`None` 保证，AUD-21 最严兜底同口径）。B15 三款：① 签名纪律——两应用域 services/、selectors/（含单文件形态，排除 tests/、migrations/）中接收 `user` 的方法 `user` 必填无默认值（写路径 `*, user: Any`）；② 守卫禁令——禁止条件包裹作用域单源（`ensure_asset_visible`/`get_asset_linked_queryset_for_user`/`apply_user_scope`/`_visible_asset_of`），须无条件调用；③ 孤儿 FK 受控——可空 FK 为 NULL 的生命周期记录删除/更新抛 `ASSET_NOT_FOUND`，禁止跳过校验后审计日志取空指针致 500。配套：复发护栏 **G-12**（`scripts/check_user_context.py` 独立模块——主脚本当前 457 逻辑行，增 G-12 后将逼近 500 上限，沿 G-11 抽离先例；双判红谓词=签名默认值回潮 + fail-open 守卫回潮，范围两应用域，AST 遍历复用主脚本 `_iter_ast_trees`、豁免名单复用 `G6_G7_EXEMPT`，经 `set_scan_context` 注入，main 单一入口、ci.yml 调用方式不变）+ `scripts/tests/test_duplicate_invariants.py` 红绿夹具 +8 用例 + 变异敏感性直证 + `ci.yml` 护栏自测注释枚举同步。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.41。**已知失准登记**：本日志顶插入致 v1.40 条目顺移，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。**§5.4 不触发沙盒期**——落地前实测真仓 0 违规（35 签名已收口、25 守卫已删），属护栏覆盖面扩展而非红线收紧（沿 v3.8.0 G-9 / v1.32 B14 签名纪律先例）。登记：B-47 后续批次；根级 AGENTS.md §1.8 枚举同步；complete-patterns.md B-47 收口段。
- v1.40 (2026-12-25): **[PATCH-BE] §5.2 新增「审计快照脱敏边界」行（BF-254，纯口径登记，零生产代码/零迁移/零跨端契约变更，经用户 §5.2 书面拍板 2026-12-24）**——采购单价**不入** `AUDIT_SENSITIVE_FIELD_MASKERS` 登记表（登记表维持仅 `employee_phone`）：写侧审计快照明文落库供 system_admin 审计真实前后价格，读侧由 `AssetOperationLogSerializer.to_representation` + `strip_purchase_price_from_snapshot` 按角色剔除（BF-237 口径①在日志快照面的延伸，BF-238 落地）。机制依据：masker 仅对非空 str 生效，而 `mask_sensitive_snapshot` 跑在 `_to_json_safe`（Decimal→str）之前且不递归 list——价格字段入表亦不能正确脱敏。`ip_address` 走独立列 + 序列化器按角色剔除（BF-182/M-22，BF-238 已盘点）。配套：威胁模型 §3.1 `asset_purchase_price` 行同步订正（V1.3，旧「写侧 [REDACTED]」口径废弃）+ 生产注释订正 2 处（`core/field_visibility.py` / `asset_crud_serializers.py`）+ `core/audit_sanitizer.py` 盘点注 + CT-4 契约锁 `test_audit_snapshot_masking.py::TestPurchasePriceNotInMaskerRegistry`（先红后绿：临时入表→6 failed→恢复 61 passed）+ 复发护栏 G-11（滞留「待拍板/待确认」指针拦截）。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.40。**已知失准登记**：本日志顶插入致 v1.39 条目顺移，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。**§5.4 不触发沙盒期**——纯口径登记补录 + 文档/注释订正 + 测试补强，不收紧阈值、不改 CI 阻断行为（沿 v1.31~v1.34 先例）。登记：BF-254；根级 AGENTS.md v3.8.8；complete-patterns.md v2.9.103。
- v1.39 (2026-12-24): **[PATCH-BE] D-17 notifications 列表端点 OpenAPI 声明失真收口（BF-253，零运行时行为变更，经用户三点拍板放行）**——`GET /api/v1/notifications/` 基线声明零 query 参数 + 200 "No response body"，与运行时（消费 4+2 参数、返回 7 键分页信封）双向失真（OS-5 文档落后于运行时面；D-17 登记 2026-12-20，重开条件=用户新指令已满足）。收口：① 新建 `apps/notification/schemas.py` 文档侧单源（operationId 钉住 `v1_notifications_retrieve` 防 oasdiff breaking；参数名/类型/required 从 `NotificationQuerySerializer().fields` 派生；enum 从 `Notification.NotificationType.values` / `Notification.Priority.values` TextChoices 派生，沿 asset_action_schemas.py:85 先例——enum 钉值域文档、运行时保持宽松「未知值返回空集不 400」零变更）。② `views.py` FBV→`NotificationListView(APIView)`：显式 `pagination_class = CustomPageNumberPagination` 触发 spectacular 经 `get_paginated_response_schema`（core/pagination.py:85-109 覆写）生成 Paginated* 组件（信封单源不手写，防 OS-8 双重包裹）；`@extend_schema(filters=False)` 抑制全局 DEFAULT_FILTER_BACKENDS 幽灵参数；`get()` 体逐行沿用原 FBV（分页实例换 `self.pagination_class()`），零迁移零跨端契约变更。③ 名单 `ENVELOPE_NO_BODY_OPERATIONS` 21→20（移出 `v1_notifications_retrieve`，:65 删条目 + 注释同步）+ OS-8 本表「21 条」→「20 条」。④ 双向护栏 `apps/notification/tests/test_notification_openapi_contract.py`（12 例，CT-4 先红后绿：补丁前 9 failed 即原失真形态；参数集精确相等/enum 对 TextChoices sorted/200 有 JSON schema/Paginated* 动态 $ref 不硬编码/data 键集对分页单源/results 投影对 NotificationSerializer/幽灵参数 limit+search+ordering 缺席/无二次信封/operationId+security 稳定）。⑤ 基线重导 `--validate` 双跑，diff 只落列表端点 parameters + 200.content 及新增组件（OS-6）。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.39。**已知失准登记**：本日志顶插入致 v1.38 条目顺移，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。**§5.4 不触发沙盒期**：纯文档面收口 + 测试补强（12 例护栏），OS-8 名单数字为既有口径同步非红线收紧，不改 CI 阻断行为（沿 v1.37/v1.38 先例）。**[HALT] 审批依据**：2026-12-24 用户结构化拍板三点——enum 取 TextChoices 单源 / C-2 改动先行单独提交 / 本文档与 complete-patterns.md 双升版。**残留边界**：其余三条 notifications 操作（read-all/unread-count/read）仍 No response body 留 P2 批次（名单 20→17 需另行批准）。登记：BF-253；根级 AGENTS.md v3.8.7；complete-patterns.md v2.9.101。
- v1.38 (2026-12-24): **[PATCH-BE] BF-251 未登记资产 estimated_value 纳入口径① + §4.5 UI 口径对齐方案 A（20261221 审查第 10 条发现 3/6 收口，经用户拍板放行）**——① §4.2 :179 采购单价字段级行显式纳入 `estimated_value`（未登记资产预估价值，为 `asset_purchase_price` 审批前同义字段，`unregisteredasset/handlers.py:83` S1 审批直接写入）；剔除面单源 `core/field_visibility.py PURCHASE_PRICE_FIELDS` 扩展，`UnregisteredAssetDetailSerializer.__init__` 接 `strip_purchase_price_fields`，`batch_create` 补 `context={"request": request}`（不传则非管理员批量响应明文回吐，BF-237 §五-3 同类）。② schema 仅 `UnregisteredAssetDetail` 共享组件随 retrieve 收缩（基线唯一 $ref 实证），Create/Update 响应组件登记为 BF-237 同向静态过声明，不补 `@extend_schema`（拍板「仅 Detail 收缩」）。③ §4.5 增【UI 口径对齐】段（锚 :245【列解读】）：前端查看/维护开放至 asset_admin+，审批仍限 dept_manager+；前端三 computed 单源（canViewUnregistered / canMaintainUnregistered / canHandleUnregistered）。④ 测试 `core/tests/test_unregistered_estimated_value_visibility.py`（30 例，CT-4 先红后绿：retrieve 三角色 + 2×403 / create/update/batch 双角色 / auditor 快照剔除 / 实例隔离 / schema 唯一删除断言）。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.38。**已知失准登记**：本日志顶插入致 v1.37 条目 :398→:399 顺移，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。**§5.4 不触发沙盒期**：口径①扩展（响应字段收缩属预期非破坏）+ 前端门控对齐，不收紧 CI 阈值、不改阻断行为（沿 v1.31~v1.37 先例）。登记：BF-251（活账本）；审查报告 :20/:32/:241 回填。
- v1.37 (2026-12-22): **新增 §4.8 OS-9（自定义查询 action 参数声明共享白名单单源，BF-245 落地，经用户拍板放行）**——三查询 action（combine_search/search/search_available）手工读 `request.query_params` 不跑 `filter_queryset`，原零参数声明 + 单对象 AssetDetail 响应双向失真（20261221 审查发现 5-4）。收口：① 新建 `selectors/combine_search_params.py` 共享白名单常量（BF-244 单源，View 与 schema 声明共用）；② 新建 `apps/assetmanagement/schemas/asset_action_schemas.py` per-action `@extend_schema`（`filters=False` + 显式 parameters 从白名单生成 + responses 匹配运行时序列化器投影：combine_search→AssetList、search/search_available→AssetDetail）；③ 拆 `views/_asset_search_mixin.py`（DR-5 行数红线 497/500 留余量，asset_view 逻辑行 482→435）；④ OS-7 护栏 `core/tests/test_asset_openapi_contract.py`（13 passed，正反双向：参数集==白名单∪{page,page_size}、幽灵参数缺席、响应 per-action $ref + results items 投影）。基线重导 `--validate`，diff 只落三端点（OS-6，组件变更 0、无顶层键漂移）。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.37。**已知失准登记**：本日志顶插入致 v1.36 条目 :396→:397 顺移，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。**§5.4 不触发沙盒期**：纯声明面订正 + 测试补强（13 例护栏）+ mixin 拆分（行为逐字等价，路由零回归 68 passed），不收紧阈值、不改 CI 阻断行为（沿 v1.31~v1.36 先例）。登记：BF-245（活账本）；complete-patterns.md A-77 暴露面补登（BF-243）。实测口径留痕见账本 BF-245「实测口径留痕」段（Paginated 组件顶层 $ref 无 x-envelope / enum 字母排序 / filters=False 只抑制 filter_backends 系）。
- v1.36 (2026-12-20): **[PATCH-BE] §4.5 角色×动作表补「导出」行 + BF-236 未登记资产导出权限局部收窄（发现 1-2 收口，零跨端契约变更）**——① §4.5 表 :255 后新增「导出（export_excel）」行：system_admin/dept_manager/asset_admin ✅、regular_user ❌、auditor ❌（BF-236 局部收窄），与 list/retrieve 同门槛（IsAssetAdminOrAbove 三角色）。② 后端子模块 `apps/unregisteredasset/views.py:141` get_permissions 头部加 export_excel 局部分支返回 `IsAssetAdminOrAbove()`，对齐 contract_view.py:86-87 OP-04 先例（同型「公共 resolve 短路致导出绕过」局部覆写）。公共 `resolve_viewset_permissions`（core/permissions.py:256-257 export_excel 短路优先于 action_overrides）优先级不动——改公共波及全仓 11 个导出端点，收益低于回归风险，仅局部收口本端点（范围外记录，不修）。③ 测试补强：`test_p2_04_export.py` 新增 2 例——test_export_auditor_403（手动组装请求绕开 _export_first_column 内嵌 200 断言）+ test_export_asset_admin_200_with_rows（部门过滤保证可见，防过度收窄）。先红后绿：补丁前 auditor 200（红）→ 补丁后 403（绿）；asset_admin 补丁前后均绿（回归护栏）。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.36。**已知失准登记**：本日志顶插入致 v1.35 条目 :393→:394 顺移，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。**§5.4 不触发沙盒期**：纯权限收口（权限声明面与 §4.5 矩阵对齐）+ 后端子模块测试补强（2 例，CT-4 先红后绿），不收紧阈值、不改 CI 阻断行为（沿 v1.31~v1.35 先例）。登记：BF-236；根级 AGENTS.md v3.8.4；complete-patterns.md A-76。
- v1.35 (2026-12-20): **[PATCH-BE] §3 业务约束新增第 9 条「付款累计金额上限约束」（BF-235 发现 3-1/3-2 收口）**——① 上限口径单一实现 `get_payment_ceiling`（结算三态取 `settlemented_price`，否则 `contract_amount`，None 不设上限）；② 超限抛 `PAYMENT_EXCEEDS_CEILING`（v1.34 双出口口径透传，信封根 code 不变）；③ 豁免路径登记（结算调减/合同额变更非付款行为）；④ 残余语义登记（None 放行、下调转负合法）；⑤ 量化口径 `quantize_amount` ROUND_HALF_UP（HTTP 面已封闭，服务层纵深防御）；⑥ 批量逐条隔离语义。**版本三点同步**（:4 标题 / :7 版本行 / 本日志顶）至 v1.35。**已知失准登记**：本日志顶插入致 v1.34 条目 :392→:393 顺移，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。**§5.4 不触发沙盒期**：业务约束成文 + 后端子模块测试补强（`test_contract_payment_ceiling.py` 12 例，CT-4 先红后绿），不收紧阈值、不改 CI 阻断行为（沿 v1.31~v1.34 先例）。登记：BF-235；根级 AGENTS.md v3.8.3；complete-patterns.md 待同步。
- v1.34 (2026-12-20): **[PATCH-BE] v1.7 ④「error_code 不进入单条错误响应体、前端不消费」追认订正为双出口口径（BF-234 收口，零跨端契约变更）**——§5.2 人工拍板选 A「以实现为准订正规范与账本，不收敛实现」。① **准确时点**：v1.7 ④ 成文时（2026-08-17 修正）属实——彼时服务层 `error_code` 确实仅用于批量 `fail_items` 日志；BF-030 #41（发现 2026-09-17、关闭 2026-09-21）落地 `core/exception_handler.py:64-71` 单条 `data.error_code` 透传后，该半句失效。本条为**追认订正**，v1.7 原文不回溯改写（:417 行尾追加指针）。② **现行双出口口径**：服务层 `error_code` 独立于 `BusinessCode`、不进入响应根 `code` 字段（G-4「无需注册」结论不变，≠ 不响应）——出口①批量 `fail_items[].error_code`；出口②单条异常经 `exception_handler.py:64-71` 透传至 `data.error_code`，为跨端活跃消费面（前端 `assetUpdateMerge.ts:92` 判别 `VERSION_CONFLICT` → `AssetForm.vue:457` 乐观锁合并弹窗），**禁止以「前端零消费」为由删除透传**。③ 版本三点同步（:4 标题 / :7 版本行 / 本日志顶）至 v1.34。**已知失准登记**：本日志顶插入致 v1.7 条目 :417→:418 顺移，依「历史条目不回溯改写 / 加法口径不回写」先例（v1.32/v1.33 条目内同范式）不回写，登记于此。**§5.4 不触发沙盒期**：纯口径登记订正 + 后端子模块测试补强（`test_exception_handler.py` 契约锁用例，CT-4 先红后绿），不收紧阈值、不改 CI 阻断行为（沿 v1.31/v1.32/v1.33 先例）。登记：BF-234；根级 AGENTS.md v3.8.2；complete-patterns.md v2.9.94。
- v1.33 (2026-12-19): **[PATCH-BE] §5.2 DB 探针 statement_timeout 作用域约束登记（BF-233 D-13① 缺口收口，零跨端契约变更）**——:389「端点日志范围」行整行替换（不增删行、行号零漂移）：追加 is_local + atomic 同事务约束（autocommit 下逐语句独立事务致 `set_config(..., true)` 立即失效，`health_probe.py:38-43` 已包裹 `transaction.atomic()`）+ ATOMIC_REQUESTS 未来开启须重评义务。**已知失准登记**：本日志顶插入致 v1.32 条目 :392→:393 顺移，依「历史条目不回溯改写 / 加法口径不回写」先例（v1.32 条目内 :392 漂移登记同范式）不回写，登记于此。**§5.4 不触发沙盒期**：纯口径登记补录，不收紧阈值、不改 CI 阻断行为（沿 v1.31/v1.32 先例）。登记：BF-233 / complete-patterns.md D-13 功能性缺口追记。
- v1.32 (2026-12-19): **[PATCH-BE] B14 补入批删 service 签名纪律（B-47 规范缺口收口，零业务代码）**——依 §5.2 人工拍板，B14 约束内容整行替换：运行时「逐条校验」原文保留，追加签名纪律——service 层 `batch_delete_*` 的 `user` 必须 kw-only 且无默认值，`*` 置于 `operator_name` 之后且前置参数形态不变，豁免名单 = `G6_G7_EXEMPT`（system_admin-only 域），CI 由 G-9 断言。该纪律此前仅存于账本实践（A-52 必填无跳过 + A-73 recycle + B-47 四处收口 + G-9 护栏），补入后成为成文既有规范。版本三处同步（:4 标题 / :7 版本行 / 本日志顶）至 v1.32。行号安全性：B14 为表内整行替换、不增删行，:237 行号不漂移，红测文件头注与账本行号引用无需同步。**已知失准登记**：`Rules_Fiels/Duplicate_Codes/complete-patterns.md` v2.9.81 条目（:1648）内「backend-business-rules.md :208/:209/:392」之 `:392` 引用随本日志顶插入顺移至 :393（v1.31 条目现锚），:392 变更为本 v1.32 条目，依「历史条目不回溯改写 / 加法口径不回写」先例（`docs/Review/遗留问题清单20261217.md:20`）不回写，登记于此。**§5.4 不触发沙盒期**：既有实践登记补录（依 v3.7.7 先例，G-9 已 CI 阻断、真仓 13 个 `batch_delete_*` = 8 合规/5 豁免/0 红、不新增阈值、不改 CI 阻断行为）。登记：B-47 / BF-232；根级 AGENTS.md v3.8.1。
- v1.31 (2026-12-14): **[PATCH-BE] §4.2.1 新增 #10/#11 storage retrieve/statistics 豁免登记 + 文档头部版本三点同步（D-11/W-2 裁决收口，零代码）**——2026-12-14 产品拍板 D-11「维持现状」：不加 scope，仓储读面保持开放＋登记豁免；合同侧读面已由 BF-127（后端子模块 d48b283，2026-10-21）收至 system_admin，无需登记。① §4.2.1 新增 #10 `GET /api/v1/storages/{recordcode}/`（消费方 3 处直证，StorageSerializer 7 字段无 PII 无金额）与 #11 `GET /api/v1/storages/statistics/`（storage 专属、前端零消费、聚合可由开放 list 派生），不重排 #1~#9；② 版本标记三处（:4 标题 / :7 版本行 / 本日志顶）同步至 v1.31——对齐 v1.24「版本字段三处漂移收敛（:4/:7/日志顶）」先例，防 :4 单独漂移；③ 裁决全文、四条理由与 O-7 归属见 `Rules_Fiels/Duplicate_Codes/complete-patterns.md` D-11 条（v2.9.81）。**§5.4 不适用**：纯登记/翻牌，不收紧阈值、不改变 CI 阻断行为。登记：D-11/W-2 裁决收口批（W-2 翻牌 `docs/Review/遗留需修复问题20261212.md` :28/:140/:164）。
- v1.30 (2026-12-09): **[PATCH-BE] §4.2.1 读面豁免登记（批次 3/M3，零代码）**——用户拍板方案 B：组织元数据无 PII、可公开，部门只读端点不收口而是正式登记豁免。① 订正原 #1 端点的失真路径 `/api/v1/departments/tree/` → `/api/v1/users/departments/tree/`（真实路由 `config/urls.py:124` + `usermanagement/urls.py:23`）；② 订正原 #1 理由「部门数据范围已由行级隔离保证」——`build_department_tree()` 实际全量查询，与表述不符，改为「组织元数据、无 PII」；③ 新增 #4~#9 六行，覆盖 department 的 list/retrieve/children/path/descendants/parent；④ `employees` 动作保持既有行级隔离，不登记；⑤ 明示接受面：一般登录用户可枚举含 `employee_count` 的完整组织架构。同步修正文档头部 v1.27/v1.29 双处漂移至 v1.30。**§5.4 不适用**：纯登记补录与失实订正，不收紧阈值、不改 CI 阻断行为。登记：BF-219。
- v1.29 (2026-11-18): **[MA-22] B1 信封豁免登记**——根级 6 端点（`/`、`/health/`、`/ready/`、`/metrics/`、`/api/v1/frontend-logs/`、`/_csp-violation-report/`）豁免信封包装，各自响应形态为对外契约不得单方变更（消费方：healthcheck/Prometheus/浏览器原生上报/前端 sendBeacon）；api_root 删除 `"admin"` 键（H10 注释改写为「根路径不重定向」，/admin/ 挂载事实不变）。**§1.3 不触发**：未改信封端点响应体。登记：BF-198（批次 D 收口）。
- v1.28 (2026-11-17): **[PATCH-BE] MA-11 AuthUser 写权限例外登记**——§4.2「系统配置…用户」行与 B11 条文补注 self-service 例外（本人经具名权限类 `IsSystemAdminOrSelf` 自助改/删自己账号；system_admin 任意操作），措辞为「写操作经具名权限类校验，自助为 §4.2/B11 有登记例外」。代码落点 `core/permissions.py` + `apps/authusermanagement/views.py`（提交 `d0bd300`）；矩阵 :172 原无此例外登记（实测订正）。**§5.4 不适用**：仅登记补注，不收紧阈值、不改变 CI 阻断行为。登记：BF-197（批次 C 收口）。
- v1.27 (2026-11-12): **[PATCH-BE] 批次 2 一次审批包**（M-01~M-04）——① §3 业务约束 8 渠道清单扩充两个调度层渠道（`asset_audit_decorator` / `generic_audit_dispatch`），沿用「单次失败只计一处」，渠道唯一事实源收敛至 `core/audit_failure.py` docstring；② 新增 §5.2 健康探测与审计失败口径登记（编排层重试豁免、10s 预算、WARNING 级别、脱敏、五字段来源、REDIS_URL 存量声明）。**§5.4 不适用**：均为口径/登记订正，不收紧阈值、不改变 CI 阻断行为，零跨端契约变更。登记：BF-189。
- v1.26 (2026-11-10): **[PATCH-BE] 批次 6 一次审批包**（M-22/M-38/M-23 三处合并共用一次 §4.2 人工审批与一次版本升级，参照 v1.24 先例）——① B1 订正（M-22）：`message` 改为展示文案口径（值不固定、成功与否以 `code` 判定、前端不得按字面值分支；跨端契约 §3 的 `message: "str"` 一字不改）；② 业务约束第 4 条拍板「有值必验、缺值可略」（M-38）：`repair_asset_service.py` 现行实现升格为规范口径，零代码变更，配套契约用例 `test_repair_done_grade_optional_but_validated_when_present` / `test_repair_done_grade_omitted_keeps_asset_grade`（`test_repair_service_gaps.py`）；③ 新增 §5.1 日志通道口径豁免登记（M-23，D4-A′）：dev/test console 为人读通道豁免（OC-2 权威载体 = file handler），production console 单点覆写 JSON 为环境分流、非重复实现；`simple` formatter 含 `{trace_id}` 占位符，消费 handler 必须挂 `TraceIDFilter`。**§5.4 不适用**：三条均为口径/登记订正，不收紧任何阈值、不改变 CI 阻断行为。登记：BF-187（原登记号 BF-186 已被批次 4b 占用，顺延）。
- v1.25 (2026-11-09): **demo-seed 豁免行转正 + 旁路消除（§4.2 审批通过）**——① §3「特殊回退操作」demo-seed 行 [待确认] → 经 §4.2 审批（2026-11-09）确认豁免；② 残留③（无创建审计）消除：`seed_grouped_assets` 实际新建 Asset 时经 `transaction.on_commit` 以系统标识 `SYSTEM-SEED` 补 `AuditLog`（`seed_action=demo_inject`），残留收敛为两条（未走 `create_asset` / `DEMO-A###` 固定编码与 `--reset` 幂等耦合）；③ 同批收口 M-05②：合同支付审计四载荷 `operator_jobcode` 改 kw-only 必填（TypeError 契约用例，防无操作人审计行，对齐 M-07 形态）。登记：批次 3 收尾。
- v1.24 (2026-11-09): **[PATCH-BE] 一次审批包**（三处规范变更合并共用一次 §4.2 人工审批与一次版本升级，刻意例外）——① §3「特殊回退操作」增 demo-seed 豁免行（初始态 `IN_STORE` 枚举注入；三条残留写实；[待确认]，M-28）；② §3 业务约束新增第 8 条「审计写入失败语义（提交后补偿）」：on_commit(robust=True) 后主事务不回滚、`AUDIT_WRITE_FAILED` 分渠道单次计数（M-08 阶段 A，阶段 B 死信另批）；③ BR-7 追加归层口径（Mixin/process_fn/闭包按定义所属层归并，符号跳数不作口径，M-03/X′）；④ 版本字段三处漂移收敛（:4 v1.23 / :7 v1.20 / 日志顶）。登记：批次 3。
- v1.23 (2026-11-05): **P3-9 读面收口 + §4.2.1 豁免登记**——RoleViewSet / PermissionViewSet 读 action 由 `IsAuthenticated` 收紧为 `IsSystemAdmin`（防角色/权限配置枚举泄露）；新增 §4.2.1 读面豁免登记（departments tree / asset-types / storages 三行，列消费方与理由；未登记即越权面）。登记：BF-181。——① 「特殊回退操作」增 S1 两行（未登记资产 S1 创建即回收/创建即报废旁路，初始态由 E-1 显式注入非依赖模型默认值）；② `repairing→damaged` 改标双入口共边（维修失败确认 `repair_failed` / 报废申请 `to_damaged`，transitions.py M-30 注释同边）；③ 新增 §3.1 合同状态机小节（8 态单向链 / 单出边 / `ContractInvalidTransitionError`（AUD-15）/ `allowed_next_states` 脏数据返 `[]`；与资产状态机三点差异；同步约束三处 `_CONTRACT_TRANSITIONS` + `test_contract_fsm.py` + 小节）。约束 7 追加例外 E-1（S1 裸 create 显式注入 `IN_STORE` 枚举，`handlers._create_unregistered_asset`，M-01 落地后重评）。登记：BF-181；merge-audit P3-2/3/4/6/7。
- v1.21 (2026-11-04): **新增 §4.8 OS-8（信封全包后处理器，OP-09 / 批次 8 落地）**——基线 265 operation 直证（op9 机械分类）：裸 JSON 信封包装 0 残留、信封内嵌 0、非 JSON 0 违约、no-body 0 违约 + 真实 DELETE 19/19 修正为信封 200（204 无 body 全退场）+ 幽灵 CRUD 8 条（dashboard×5 经去 ResponseWrapperMixin 运行时 404 / permissions×3 经 `http_method_names` 过滤运行时 405）退场；`core/envelope_schema.py`（ENVELOPE_EXT_NAME `x-envelope` 单点）经 base.py `POSTPROCESSING_HOOKS` 接线；qr-code-image `(200, image/png)` 精确媒体声明；G-1 security 注释 7 处 / 3 文件 267→265 同步；`api_schema` fixture 上提根 conftest（DR-1，跨域共享）。基线重导 `--validate` 双跑一致；8 条护栏（core/tests/test_openapi_envelope_contract.py）全绿。登记：BF-178；融合报告 OP-09 批次 8 收口。
- v1.20 (2026-10-24): **B4 豁免条款落地（M-28 方案 A，[PATCH-BE] 经用户拍板放行）**——① B4 约束内容追加「非分页列表豁免」：仪表盘 `limit`（top-N，运行时上限 100）与 `days`（时间窗，上限 365）为聚合/截断类 action 参数，不适用 `page`/`page_size` 分页契约；② 配套代码去重：`dashboard_view.py` 两处 `limit` 解析与两处 `days` 同形 `try/except`（各 4 行 ×4 处）收敛为唯一 helper `_parse_int_param(query_params, key, default, upper)`（DR-1），行为逐字等价（缺省/空值/非法回退 default，超上限钳位）；③ 新增测试 10 例（`TestParseIntParam` 8 例单元 + 2 例端点集成，落在 `test_dashboard_view_api.py`）。回归：全量 pytest + cov / `mypy --strict` / ruff check+C90+format / 五护栏 / `makemigrations --dry-run` / OpenAPI 基线零漂移（门禁数字见 BF-140 登记）。登记：BF-140，融合报告 M-28 已修复。
- v1.19 (2026-10-21): **§4.7 三态表条文订正（AUD-21 授权可见性缺口 / 融合审计 M-01，[PATCH-BE] 经用户「执行，并同步相关文档」放行）**——① 「无 Employee 记录」从 `None` 行移入「空列表」行：`core/department_scope.py:56-57` 修复为最严兜底 `[]`（`if not employee: return []`），superuser 分支（`:50-51`）与 system_admin/auditor 全局角色分支（`:62-63`）语义不变；② 配套注册开关 `AUTH_SELF_REGISTRATION_ENABLED`：`base.py:248` 缺省 True（dev/test 存量行为），`production.py:69` fail-closed 缺省 False（未显式置 true 即关闭），注册双入口 `views.py:116-117`（AuthUserViewSet.create）与 `:237-238`（RegisterAPIView.post）非 system_admin 一律 403，`extend_schema` 同步声明 403；③ 新增只读核查命令 `python manage.py audit_orphan_accounts`（Exists 子查询、`--json`/`--active-only`，只读）。回归：全量 2029 passed / cov 88.93%（≥80）/ Service 98%（≥90）/ `mypy --strict` 0 errors（228 files）/ ruff check+C90+format 绿 / 四护栏 PASS / `makemigrations --dry-run` 无变更 / mutmut 83.2925% ≥ 基线 83.25676365492598（T7 双门禁 PASS）/ OpenAPI 基线 `--lang en` 重导 diff 精确（2×403 + 1×description）。残留：dev/test 开关下 `AuthUserViewSet.create` 匿名建号存量保留（拍板①，单列后续项）；生产注册入口暴露 `[待确认]` 不变。登记：BF-125，融合报告 M-01 已修复。
- v1.18 (2026-09-29): **BR-6 条文实质修订**——「500 行」补齐口径定义（原条文只写「不含迁移文件」，未定义行数口径，是 D3 连续两次误判的根因）。① 口径统一为**逻辑行**＝物理跨度 − 空行 − 纯 `#` 注释行 − 模块 docstring，唯一实现 `scripts/line_metrics.py`，**BR-4/BR-6 共用**（DR-1 消重）；② **测试文件不再纳入** BR-6（与 BR-4 护栏既有 `is_test()` 排除对齐，用户 2026-09-29 拍板）；③ 新增护栏 `scripts/check_file_length_guard.py` + 台账 `Rules_Fiels/BR6_file_length_ledger.md` + CI `backend-lint` job 内 step，**零存量债，上线即阻断**，不适用 §5.4 沙盒期；④ 明令禁用 PowerShell `Measure-Object -Line`（跳空行，`operation_log_service.py` 真实 508 会被报成 447，低估约 12%）。**连带影响**：BR-4 口径同步剔除 docstring（原为「docstring 计入代码行」），因其台账当时为空表且 0 违规，实测无行为变化，已回归验证。误判纠正记录：D3 先按 `wc -l` 误判 `operation_log_service.py`(508) 违规、继而误判 `contract_service.py`(489) 为唯一目标，两次均系口径未定义所致；按逻辑行口径二者实为 432 / 399，**均不违规，故取消全部拆分动作**，交付物转为「护栏 + 口径定义」。另修复护栏 `read_text` 的 BOM 假绿缺陷：原 `utf-8` 解码遇 BOM 产生 U+FEFF 致 `ast.parse` 失败、文件被静默跳过，超限文件可蒙混过关；改为 `utf-8-sig` 打头（由负向测试发现）。
- v1.17 (2026-09-26): 新增 §4.8 OpenAPI 契约声明细则（增补）——BF-049 / BF-050 落地。① 记录两条实测机制：`AutoSchema.get_filter_backends()` 的 `_is_list_view()` 门控（非 list 响应静默关闭筛选参数发现，且改 `responses` 会连锁翻转）、`@extend_schema` 手工声明「只替换不校正」；② OS-1~OS-7：显式 opt-in（`ForceFilterDiscoverySchema` + `frozenset`，禁改全局启发式）、名单取 action **方法名**（OS-2，附"写错静默不生效"坑点记录）、自动可产出的不手写、重声明复用共享片段、**文档超前于运行时同属失真**、PR 须 diff 基线、契约端点必须有对照运行时事实的 schema 护栏；③ 明确聚合响应用 `inline_serializer` 且不新增误导性 Serializer。附带订正：v1.16 只更新了变更日志、未升头部版本号（两处均为 v1.15），本次同步至 v1.17。本节属细则增补，不修改 B1-B10、§4.2 矩阵与 BR 条文。
- v1.16 (2026-09-26): 新增 §4.7 员工域细则（增补，4.2 矩阵原文不改）——B12 行级隔离在员工域首次落地（BF-048）：`EmployeeViewSet` 此前直接用 `queryset` 类属性全量返回，`dept_manager` 持 `CanExportExcel` 可导出全公司员工档案。① 收窄口径完全委托既有 `get_department_codes_for_user`（三态语义与操作日志侧同源，零新业务规则）；② 收窄入口唯一化为覆写 `get_queryset()`，一次覆盖 list/retrieve/search/statistics/export，并显式收窄 `active_employees` / `by-auth-user` / `employees/{jobcode}` 三个旁路；③ 附带修正 `by-auth-user` 畸形 ID 返回 500（`ValueError`）为 404；④ `statistics` 聚合口径改随权限收窄（数值范围变化，响应结构不变）；⑤ 越权一律 404；⑥ 回归屏障 `test_employee_rbac_scope.py` 14 用例。本节属细则增补与既有规则的落地记录，不修改 4.2 矩阵原文。
- v1.15 (2026-09-23): `[PATCH-BE]` 权限矩阵 :142「报废审批」行修订——操作列从「审批通过/拒绝」扩展为「申请（单条 create）/审批通过/拒绝/批量删除」，与实现对齐（`DamagedAssetViewSet.admin_actions` 纳入 `create`，走 `IsDeptManagerOrAbove`；方案 A：asset_admin 对单条 create ❌）。同步 `test_damaged_asset_view_api.py::TestDamagedCreateRBAC` 三角色测试同批落地（BF-037）。
- v1.14 (2026-09-21): BR-4 函数长度红线实施方式固化（门禁先行，对应审查报告 #21）——① 新增 `scripts/check_function_length_guard.py`：以 AST 语义节点扫描 `apps/`（不含迁移/tests），BR-4 逻辑行口径 = 物理跨度行 − 空行 − `#` 注释行（docstring 计入代码行），>50 行即超限；台账 `Rules_Fiels/BR4_function_length_ledger.md` 为唯一豁免源，guard 断言"超限未登记即红、已拆分未移除即红"；② `pyproject.toml` `lint.ignore` 显式加入 `PLR0915`（ruff 无函数行数规则，此防御性关闭防未来启用 PLR 被存量淹没）；③ 计数口径说明：BR-4 语义口径下生产超长函数 19 处（物理行口径参考 38 处，差异源于空行/注释行占比较高）；④ 本变更属实施方式固化，非规则文本修改，`[PATCH-BE]` 留痕；⑤ CI 接入 `function-length-guard` job。
- v1.13 (2026-09-17): 新增业务约束第 7 条——资产创建初始状态必须为 `in_store` 且由 `AssetService.create_asset` 统一注入（枚举引用），创建类 Serializer 禁止暴露 `asset_current_status` 写字段（P0-1 FSM 绕过修复的文档同步，含回归确认：`serializers/asset_crud_serializers.py` 移除写字段、`service` 注入枚举、schema baseline 重导出、测试 655 passed）。
- v1.12 (2026-09-12): 公开扫码最小暴露收敛（R4-04）——匿名扫码响应从 12+ 字段（含价格/仓库/分类/保管人姓名/电话/入库日期，价格仅电话遮罩）收敛为 6 字段白名单；新增 `public_scan` 审计日志（成功查询记 IP，404 不记）；Selector 免 JOIN；新增 §4.6 公开扫码细则；同步 schema baseline 与前端（登录态直达全量详情、未登录公开 6 字段 + 登录引导）。
- v1.11 (2026-09-12): 取消报废回退语义修正——`cancel_damaged` 从"一律回 recycled_pending"改为"按 `DamagedAsset.original_status` 回退申请前状态"，与审批拒绝（`reject_to_original`，v1.5）保持一致；缺失/非法兜底 recycled_pending。同步实现（`scrapping.py` 签名+回退逻辑、`damaged_asset_service.py` 传参（保留行锁）、批量取消经委托自动继承）与文档（状态机规则表/特殊回退操作表/ASCII 图/业务约束新增第 6 条）与技术设计文档 `03-业务规则与状态机.md` 旧约定修正。业务约束第 6 条为新增产品决策。
- v1.10 (2026-08-15): 通知事务安全补全（B6 审计落地）——① `damaged_asset_service` 的 `approve_asset_recordcode`/`reject_asset_recordcode` 事务内直调 `notify_dept_managers()` 统一改用 `send_notification_on_commit()`，并删除无效的 `try/except Exception: pass` 空包（修正 v1.6 声称"所有事务内通知已统一改用"但 damaged 未迁移的遗漏）；② `send_notification_on_commit` 加固：非事务块调用抛 `TransactionManagementError`（阻止通知过早发送）、回调体 `try/except` + 结构化日志（含 asset_code/notification_type）、`transaction.on_commit(..., robust=True)`（回调异常不传播为 500、不连锁丢弃同事务其余回调）；③ 测试补全：`send_notification_on_commit` 3 个单测（注册+提交后发送/异常吞没并记日志/非 atomic 抛错）+ approve/reject/complete/fail 四路径 on_commit 行为断言（提交前不发送、提交后发送、参数正确）+ 异常路径红→绿回归护栏（stash 回退旧实现实测护栏由红转绿）。
- v1.9 (2026-08-12): 维修/找回目标状态修正——`repairing → recycled_pending`（维修完成）、`lost → recycled_pending`（找回）：已使用过的资产修好/找回后统一重新进入发放池，仅首次入库新资产为 `in_store`。同步实现（`core.py` `_TRANSITIONS`）与测试。
- v1.8 (2026-08-12): 新增 4.5 节"未登记资产细则"——角色×动作矩阵、行级隔离（角色白名单优先+本人提交例外）、接口语义（discovery_person 默认本人/approver 强制当前人/越权 404/审计解耦）。不修改 4.2 矩阵原文，仅澄清"处理"列=审批动作的解读。
- v1.7 (2026-07-21 → 修正 2026-08-17): 错误码体系清理——原声称 D-015 重构（`BizCode` 类 + `ERROR_CODE_TO_BIZ` 映射 + `EXCEPTION_TO_ERROR_TYPE` 语义化映射 + `exception_handler.py` 三级兜底 + `code` 字段改为业务码）**均未实际落地**，属虚构变更日志。修正后实际方案：① 删除 `core/constants.py` 中从未引用的 `ERROR_CODES` 字典；② `response_utils.py` 中 `BusinessCode` 仅保留 `SUCCESS=0`，删除 6 个 HTTP 映射码（与 `status.HTTP_*` 恒等）和 5 个从未使用的业务码（`INVALID_TRANSITION`/`RESOURCE_CONFLICT`/`ASSET_NOT_FOUND`/`PERMISSION_DENIED`/`BUSINESS_LOGIC_ERROR`）；③ `error_response` 删除 `business_code` 参数（无调用方传此参数），`code` 字段直接使用 `status_code`；④ 服务层 `error_code` 字符串（如 `ASSET_NOT_FOUND`/`ILLEGAL_OUTASSET` 等 80+ 处）保持现状——仅用于批量操作 `fail_items` 日志，不进入单条错误响应体，前端不消费。View 层 4 处 `business_code=fail_item.get("error_code")` 类型违规（string→int）已修复为 `errors={"error_code": ...}`。——【2026-12-20 BF-234 订正：本条 ④「不进入单条错误响应体，前端不消费」半句成文时（2026-08-17）属实，BF-030 #41（2026-09-17）落地单条 `data.error_code` 透传后失效；现行双出口口径见 §六 v1.34，原文为时点记录不回写】
- v1.6 (2026-07-21): 审计修复落地——① B9 枚举约束强化：`damaged_asset_service`/`waste_asset_service`/`recycle_asset_service`/`out_asset_service`/`repair_asset_service`/`asset_lifecycle_mixin` 共 6 个 Service 文件的硬编码字符串已替换为 `Asset.AssetStatus.*` 和 `DamagedAsset.ApprovalStatus.*` 枚举引用；② 通知事务安全：所有 `@transaction.atomic` 内的通知调用统一改用 `send_notification_on_commit()`，确保事务提交后才发送 WebSocket 推送；③ DRY 权限检查：`DamagedAssetService` 新增 `_check_approval_permission()` 私有方法，`approve_asset_recordcode` 和 `reject_asset_recordcode` 的重复权限校验块（~40 行）已合并；④ 批量操作优化：`hard_disk_sn_service.batch_save` 从逐条 `save()`/`create()` 改为 `bulk_create`+`bulk_update`，减少 N 次 DB 写入为 1-2 次；⑤ Selector 性能：`get_assets_by_status`/`get_assets_by_type`/`get_assets_by_storage`/`combine_search` 补充 `select_related` 预加载 3 个 FK 关联。
- v1.5 (2026-07-21): 报废审批拒绝回退语义修正——将 `damaged → recycled_pending`（原状态为其他）拆分为 `damaged → in_use`（原状态为in_use）和 `damaged → recycled_pending`（原状态为recycled_pending），新增业务约束第5条：审批拒绝必须回退到申请前的状态。
- v1.4 (2026-07-14): 新增第四节 RBAC 权限与行级数据隔离（B11-B14），包含 5 角色定义、功能权限矩阵、行级隔离策略、资产部门动态解析规则。
- v1.3 (2026-07-08): 新增 `repairing`（维修中）状态，更新状态机图，添加 `broken→repairing→in_store/damaged` 转换路径，同步设计文档 V2.1。

- v1.2 (2026-07-07): 增加对根级安全/可观测性契约的引用（已在设计思路中体现），无实质条款变更。

- v1.1 (2026-07-07): 新增第四节"后端代码复用与量化规范"（BR-1~BR-7）。

- v1.0 (2026-07-07): 初始版本，基于项目 README 建立 B1-B10 与状态机。
