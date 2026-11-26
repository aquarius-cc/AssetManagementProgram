# 全项目深度审计报告（opencode · CodeGraph 增强版）

> 日期：2026-11-22 ｜ 模式：纯审计只读（不修复）｜ 索引：1,196 文件 / 20,628 节点 / 48,162 边，up to date
> 依据：根 AGENTS.md v3.7.8、`asset_management_backend/AGENTS.md` v9.3.3、`vue-assetmanagement/AGENTS.md` v9.9.2、`Rules_Fiels` 四份规范与重复代码活账本

## §一 项目上下文

- **技术栈**：Vue 3.5 + TS + Pinia + Element Plus + Vite（前端）/ Django 6 + DRF 3.16 + PostgreSQL 16 + JWT Cookie（后端）。
- **模块边界**：后端 5 app（assetmanagement / authusermanagement / usermanagement / notification / unregisteredasset）+ core + utils + config，遵循 Model→Selector→Service→Serializer→View 五层架构；前端 `views` / `components` / `stores` / `composables` / `api` / `types` 分层。
- **状态机双域**：资产 8 态 FSM（`state_machine/transitions.py` `VALID_TRANSITIONS`，`AssetFSM` 位于 `state_machine/core.py:31`）与合同 8 态链（`contract_fsm.py:31` `_CONTRACT_TRANSITIONS`、`:57` `ContractFSM`），均与 `backend-business-rules.md` §三逐条一致。
- **跨端契约**：响应根 `{code,data,message}`（`utils/response_utils.py:23` `success_response` 单一入口）、资产 8 态枚举（后端 `AssetState` ↔ 前端 `types/asset.ts:47-56`）、分页 `page/page_size`、ISO 8601 时间，均未发现破坏。
- **本次范围**：架构与跨文件调用链、深度逻辑与安全、代码质量与性能；只读，不修改业务代码。

## §二 问题台账

> 状态枚举：已确认 / 待修 / 不采纳（+理由）。本报告**不产生「已修复」**。

| ID | 级别 | 类型 | file:line | symbol | 描述 | 修复建议 | 回查命令 |
|---|---|---|---|---|---|---|---|
| L-01 | P1 | 安全/可观测性（OC-3/SC-1/A5） | `core/audit_service.py:70`；`apps/assetmanagement/audit.py:82`、`:106`；`apps/notification/consumer.py:124`、`:141`、`:191` | `GenericAuditService.log_operation` / `AuditContext.__exit__` / `AuditLogger._safe_log` / `NotificationConsumer.disconnect` / `NotificationConsumer._delayed_flush` | 5 处仍使用 `exc_info=True` 或 `logger.exception(...)`，与同仓明文口径冲突：`core/mixins.py:121-123`、`core/error_reporting.py`、`core/audit_failure.py:28-29` 均标注「去 exc_info 防业务值落盘，堆栈走 Sentry 唯一出口」。`core/json_formatter.py:55-59` 会把 `exc_info` 的完整 traceback 与 `{e}`/`{exc_val}` 原样序列化落盘，异常消息中可能携带 DB 连接串、SQL 参数等敏感值，构成 OC-3 日志泄露面 | 统一收敛为 `capture_exception_safe(e)` + `logger.error("...(exception_type=%s)", exception_type(e))`，删除 `{e}`/`{exc_val}` 插值与 `exc_info=True`；`logger.exception` 改为同型 `logger.error`。补一条断言测试：生产代码 `rg "exc_info\s*=\s*True\|logger\.exception"` 应为 0（tests/migrations/docs 除外） | `codegraph node GenericAuditService.log_operation`；`codegraph node AuditLogger._safe_log`；`codegraph node NotificationConsumer.disconnect` |
| L-02 | P3 | 性能（N+1） | `apps/assetmanagement/management/commands/check_data_consistency.py:37`、`:47`、`:57` | `Command.handle` | 循环内逐条 `.exists()`，形成 N+1 查询。仅管理命令、非请求路径，无线上放大风险 | 改为一次 `values_list("asset_recordcode", flat=True)` 取集合后在内存中比对 | `codegraph node Command.handle -f apps/assetmanagement/management/commands/check_data_consistency.py` |
| L-03 | P3 | 幂等/交互 | `vue-assetmanagement/src/stores/createEntityStore.ts:364` | `create` | `withRequestControl(requestCtx, \`create:${Date.now()}\`, ...)` 的 key 每次唯一，`pendingSet` 防重对重复提交实际无效；当前依赖表单按钮 `:loading` 兜底（如 `ContractForm.vue:211`） | 改用固定 key（如 `create:${storeId}`）使 `pendingSet` 真正生效；或在类型注释中显式声明「防重依赖 UI loading 守卫」 | `codegraph node create -f vue-assetmanagement/src/stores/createEntityStore.ts` |
| L-04 | — | 不采纳 | `vue-assetmanagement/src/composables/useDarkMode.ts:45-53` | 模块级 media query 监听 | 模块级单例只注册一次 `addEventListener`，无重复注册、无组件卸载后累积；SPA 全程存活 | 维持现状（单例语义，非缺陷） | `codegraph node useDarkMode` |

**统计**：P0 0 条；P1 1 条（L-01）；P2 0 条；P3 2 条（L-02、L-03）；不采纳 1 条（L-04）。

### 影响面说明

- **L-01**：影响全部审计/通知写入失败路径。触发条件是异常发生且日志通道启用 traceback 序列化，属「低频但高价值」泄露面；修复为局部替换，不改调用契约，风险低。
- **L-02**：仅 `manage.py check_data_consistency` 手工执行时生效，不影响 API 响应时间。
- **L-03**：仅影响前端重复提交的防御强度，已有 UI `:loading` 层兜底，故定为 P3。

## §三 分域结论与修复建议

### 3.1 结论矩阵

| 分域 | 结论 | 证据 |
|---|---|---|
| 资产状态机 CT-3 | **无旁路**。`asset_current_status` 直写全部位于 `state_machine` 包；`unregistered.py` 2 处、`out_recycle.py:74,109`、`scrapping.py:88,144` 均带前置状态守卫与审计留痕，属已声明例外（B5） | 源码逐条判读 |
| 合同状态机 | 与文档 §3.1 一致：8 态单向链、单出边、终态空集 | `codegraph node _CONTRACT_TRANSITIONS` |
| 响应契约 B1 | 唯一入口 `utils/response_utils.py::success_response`（178 callers），View 层未见手写 dict 响应旁路 | `codegraph node success_response` |
| 状态枚举键名 | 前端 `types/asset.ts:47-56` 8 键与后端 `AssetState` 完全一致；`types/outasset.ts:56` 以 `export { AssetCurrentStatus as OutAssetCurrentStatus }` 复用单源（DR-1） | 源码比对 |
| 分页参数 | 后端 `core/pagination.py` 使用 `page/page_size`，`max_page_size=MAX_PAGE_SIZE`（`core/constants.py:12`，上限 100）；前端 `pageSize` 仅为 UI prop，API 层转 `page_size` | `rg page_size` + 源码判读 |
| SC-1 密钥硬编码 | 未发现硬编码 AK/SK/Token；JWT `SIGNING_KEY` 刻意不在 base 物化（`base.py:218-222`） | `rg` 密钥模式扫描 |
| SC-3 SQL 注入 | `.raw()`/`.extra()`/`RawSQL` 零命中；仅 `core/health_probe.py:31-32` 常量 `SELECT 1` 与 `scripts/clear_database.py` 标识符拼接（已白名单处理）为合理例外 | `rg "\.raw\(\|\.extra\(\|RawSQL"` |
| SC-5/6 文件上传 | 后端无 FileField/ImageField 上传面；导入为前端 Excel 解析 + 批量 API | `codegraph query upload -k class` 零命中 |
| SC-7/SC-8 依赖 | 前端 `npm audit --audit-level=high --omit=dev` → **0 vulnerabilities**；`pip-audit` 本机未装，**以 CI `security-scan.yml` 为权威门禁**（含 twisted / braces 两条已登记豁免，失效日 2026-12-10） | 本地实测 + CI 工作流 |
| OC-6 健康端点 | `/health/`、`/ready/` 存在（`config/urls.py:114-115`），探测经 `core/health_probe.py` 收口 | 源码判读 |
| 并发与事务 | `select_for_update` 覆盖 repair/recycle/out_asset/employee/role/department/unregistered；`create_outasset`/`update_outasset`（`out_asset_service.py:44,225`）均 `@transaction.atomic`；`lock_row_or_409` 统一锁超时收敛 | `rg select_for_update apps` |
| 批量删除授权 B12/B14 | `asset_service.py:323-337` 逐项 `get_asset_by_code(user=user)` → `select_for_update` → `ensure_asset_visible`；`batch_delete_execute` 逐条 `atomic` 包裹 | 源码判读 |
| 公开扫码端点 | `public_scan_view.py:18-20` `AllowAny` + `AnonRateThrottle`/`UserRateThrottle`，`base.py:208-210` 已配 `anon:20/minute`、`user:100/minute`；仅返回 6 字段白名单；`test_public_scan_api.py` 覆盖成功/404/审计/IP | 源码 + 测试 |
| 异常处理 | 生产 `except Exception` 均有日志/指标收口；`mixins.py` 已去 exc_info 并走 `capture_exception_safe`；**残留 5 处见 L-01** | `rg -A2 "except Exception"` 逐条 |
| 堆栈暴露 | `production.py:10 DEBUG=False`，base 默认 False；异常经 `core/exception_handler.py` 收敛 | `rg DEBUG config/settings` |
| 前端资源管理 | `useDashboardPage.ts:208/212-213` 定时器成对清理；`useNotification.ts:184-198` + `useNotificationConnection` 心跳/重连清理；`useDelayedRoute.ts` 三钩子取消；`MainView.vue:85-89` 监听器成对移除；`useDarkMode` 为单例（L-04 不采纳） | 源码判读 |
| 前端 API 位置 F11 | 未发现组件内直接 axios 请求，仅错误处理分支引用 axios | `rg axios src` 判读 |
| 防重复提交 | 表单按钮普遍 `:loading` 守卫；store 层 `create` key 见 L-03 | 源码判读 |
| DR-5 / BR-4 规模 | 护栏双 PASS：文件 0 超限（最接近 `asset_lifecycle_mixin.py` 491/500）、函数 0 超限（LT-3 逻辑行口径） | `python scripts/check_file_length_guard.py --print`；`python scripts/check_function_length_guard.py` |
| FR-5/FR-6/FR-8 | 前端护栏 PASS：`.vue` 122、composables 57、stores 32，0 未登记 | `python scripts/check_frontend_invariants.py --print` |
| 测试覆盖 CT-2 | CI 门禁已固化：`ci.yml:242` 整体 `--cov-fail-under=80`、`:250-253` 四个 Service 各 ≥90；前端 `vitest.config.ts:34-47` 分层 thresholds（全局 80 / 业务 90）。按 CT-7 本地不重跑充当基线，权威数字以 CI run `$GITHUB_STEP_SUMMARY` 为准 | ci.yml / vitest.config.ts 源码 |

### 3.2 修复建议（按优先级）

1. **P1 · L-01（建议优先修复）**
   - 统一 5 处异常日志口径，复用现有 `capture_exception_safe` + `exception_type` 模式（参照 `core/mixins.py:121-123`）。
   - 验证方式：`rg -n "exc_info\s*=\s*True|logger\.exception" asset_management_backend --glob "!**/tests/**" --glob "!**/migrations/**"` 应为 0；补断言测试防回潮；跑 `pytest apps/assetmanagement/tests apps/notification/tests` 与 `ruff check`。
   - 影响面：审计写入失败、WS flush 失败路径；不改 API 契约、不改状态机。

2. **P3 · L-02**
   - 将 `check_data_consistency` 的三处循环 `.exists()` 改为一次性集合查询；验证方式：命令输出结果不变 + 查询计数下降。

3. **P3 · L-03**
   - 将 `create:${Date.now()}` 改为稳定 key，使 `pendingSet` 生效；或补注释声明依赖 UI 守卫。验证方式：连续点击提交只发一次请求。

### 3.3 未完成项（如实留痕）

- 未跑 `pytest --cov`（会写 `.coverage`/`__pycache__`），覆盖率仅以 CI 配置为权威门禁证据（CT-7）。
- `pip-audit` 本机未安装，Python 依赖漏洞未本地实测，以 `security-scan.yml` 为权威门禁。

## §评审结论（阶段 5 自审）

- 本报告结论均有命令输出或源码 file:line 支撑；未执行项已如实标注。
- 台账终态：L-01 **待修（P1）**；L-02 / L-03 **待修（P3）**；L-04 **不采纳（单例语义）**。
- 无 [HALT] 触发；本次会话未改动任何业务代码。

[审计票 - 必填项]
- 读取规范：已读 根/后端/前端 AGENTS & Rules
- CT-1[√] CT-3[√] CT-5[√] CT-7[√]
- DR-1[√] DR-5[√]
- SC-1[√] SC-3[√]
- 跨端契约：未破坏
- 红线触发：无
- 建议提交：是（仅新增审计报告文档）

[审计票 - 自检项]
- 测试：CT-2[√ 仅 CI 证据] CT-4[√] CT-6[√]
- DRY：DR-2[√] DR-3[√] DR-4[√] DR-6[√]
- 安全：SC-2[√] SC-4~SC-8[√]
- 可观测性：OC-1~OC-3[√] OC-4[~] OC-5[~] OC-6[√] OC-7[~]
- AI鲁棒性：AR-1~AR-5[√]
- AI行为：Fact-1[√]
- 写作风格：Style-1~Style-3[√]
- 覆盖率：未本地实跑（只读约束），以 CI 为权威
