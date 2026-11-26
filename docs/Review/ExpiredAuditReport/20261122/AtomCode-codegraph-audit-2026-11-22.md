# 全项目深度审计报告（AtomCode · CodeGraph 增强版）

> 日期：2026-11-22 ｜ 模式：纯审计只读（不修复）｜ 索引：1,194 文件 / 20,615 节点 / 48,141 边，up to date
> 依据：根 AGENTS.md v3.7.8、前后端子引擎 AGENTS、Rules_Fiels 四份规范、重复代码活账本 v2.9.67

## §一 项目上下文

- **技术栈**：Vue 3.5 + TS + Pinia + Element Plus（前端）/ Django 6 + DRF 3.16 + PostgreSQL 16 + JWT（后端）。
- **模块边界**：后端 5 app（assetmanagement / authusermanagement / usermanagement / notification / unregisteredasset）+ core + utils + config；五层架构 Model→Serializer→Service→Selector→View。
- **状态机双域**：资产 8 态 FSM（`state_machine/transitions.py` VALID_TRANSITIONS）与合同 8 态单向链（`contract_fsm.py` _CONTRACT_TRANSITIONS），均与规则文档逐条一致（含 M-30 双入口共边、reject_to_original 多目标回退）。

## §二 问题台账

| ID | 级别 | 类型 | file:line | symbol | 描述 | 修复建议 | 回查命令 |
|---|---|---|---|---|---|---|---|
| F-1 | P3 | 前端交互 | vue-assetmanagement/src/utils/globalErrorHandlers.ts:23；frontendLogSink.ts:298-302；cspProbe.ts:21；tokenRefresh.ts:51 | 匿名监听器注册 | 4 处应用级单例 `addEventListener` 无对称移除入口。均为页面生命周期对象（SPA 全程存活），无实际泄漏，但缺 init/cleanup 对称 API，单测中反复初始化可能累积监听器 | 封装为返回 cleanup 函数的 init 模式（composable 惯例），供测试与未来热重载复用 | `codegraph node addEventListener`（或直接读源码） |
| F-2 | P3 | 可观测性 | asset_management_backend/config/settings/base.py:371 | LOGGING["loggers"]["rest_framework"] | DRF logger level=DEBUG 在全环境生效，生产环境产生低价值高频日志（认证细节走 file JSON 通道），有日志量与采样成本 | 生产 settings 覆写 rest_framework level=INFO（与 production.py console 单点覆写同批） | `codegraph node LOGGING -f config/settings/base.py` |

**P0/P1：0 条**；P2：0 条；P3：2 条。

### 影响面说明

两条 P3 影响面均为「无运行时行为影响、仅工程卫生」，级别即按影响面定级，无需 codegraph impact 进一步论证（台账无 P0/P1，阶段 3 impact/callers 深挖不适用，理由如实留痕）。

## §三 分域结论与专项检查证据

| 分域 | 结论 | 证据 |
|---|---|---|
| 资产状态机 CT-3 | **无旁路**。`asset_current_status` 直写全部位于 state_machine 包内 4 个 FSM 模块；unregistered.py 直写为规则文档已登记 S1 豁免（E-1） | `rg "asset_current_status\s*=" apps core` 全量逐条判读 |
| 合同状态机 | 与文档 §3.1 一致：8 态单向链、单出边、终态空集 | `codegraph node _CONTRACT_TRANSITIONS` |
| 响应契约 B1 | 唯一入口 `utils/response_utils.py::success_response`，176+ 调用点；6 端点信封豁免已在 MA-22 登记 | `codegraph node success_response` |
| 状态枚举键名 | 前端 `types/asset.ts` 8 键与后端 AssetState 完全一致（含 V2.8 注释） | 源码比对 |
| 分页参数 | API 层统一发送 `page/page_size`；`pageSize` 仅存在于前端内部状态命名，非契约混用 | `rg page_size src/api` + `rg pageSize src` 判读 |
| SC-1 密钥 | 零命中（排除测试/空串） | `rg "(secret\|password\|api_key\|token)\s*=\s*['\"]"` |
| SC-3 SQL 注入 | 仅 `core/health_probe.py:32` `cursor.execute("SELECT 1")`（常量、无拼接），参数化红线未触 | `rg "\.raw\(\|\.extra\(\|cursor\.execute"` |
| SC-5/6 上传 | 后端无 upload 类；前端批量导入走 ExcelJS 本地解析 | `codegraph query upload -k class` 零命中 |
| SC-7/SC-8 依赖 | 前端 `npm audit --audit-level=high --omit=dev` **0 vulnerabilities**；pip-audit 本机未装，**留痕以 CI `security-scan.yml` 为权威门禁**（含两条已登记豁免：twisted / braces，失效日 2026-12-10） | 本地实测 + CI 工作流 |
| OC-6 健康端点 | `/health/`、`/ready/` 存在，探测经 `core/health_probe.py` 唯一收口 | `config/urls.py:56,82` |
| 并发与事务 | `select_for_update` 覆盖 7 个服务/选择器域（repair/recycle/out/damaged/unregistered/employee/role）；damaged 域 TOCTOU 已由 A-22 收口 | `rg select_for_update apps` |
| 异常处理 | 17 处生产 `except Exception` 逐条判读：全部有日志/指标收口（AUDIT_WRITE_FAILED 计数、Sentry 唯一出口、去 exc_info 防连接串落盘），无静默吞没 | `rg -A2 "except Exception" apps core` 逐条 |
| 堆栈暴露 | `production.py DEBUG=False`、base 默认 False；异常面经 core/exception_handler 收敛（IntegrityError→400） | `rg DEBUG config/settings` |
| N+1 / 循环内查询 | 扫描命中均为批式 `code__in=[...]` 预载建 map，无逐行查询 | `rg "for .*in" apps -A3` 判读 |
| 前端资源管理 | WS 心跳/重连定时器成对清理（BF-095 防双心跳注释）；Dashboard timer clearInterval 配对；4 处单例监听器见 F-1 | 源码判读 |
| 防重复提交 | useBatchImport / useAssetOperationForm / useRecycleFormSubmit / useDebouncedSearch 存在提交守卫与防抖 | `rg submitting\|debounce src/composables` |
| DR-5 / BR-4 规模 | 护栏双 PASS：文件 0 超长（最大 491/500，asset_lifecycle_mixin.py）、函数 0 超长（LT-3 逻辑行口径） | `scripts/check_file_length_guard.py` / `check_function_length_guard.py` |
| 测试覆盖 CT-2 | CI 门禁已固化（ci.yml:242-253：整体 80 + 四 Service 各 90）；按 CT-7 本地不重跑充当基线，权威数字以 CI run `$GITHUB_STEP_SUMMARY` 为准 | ci.yml 源码 |

## §评审结论（阶段 5 自审）

- 本报告所有结论均有命令输出或源码 file:line 支撑；未执行项已如实标注（pip-audit 未装 → CI 留痕；覆盖率 → CT-7 不取本地数）。
- 台账终态：F-1 / F-2 均为**待修（P3，低优先级）**，修复可由 bug-surgical-fix / rigorous-dev 直接接手（去处已给 file:line）。
- 无 [HALT] 触发；本次会话未改动任何业务代码。
