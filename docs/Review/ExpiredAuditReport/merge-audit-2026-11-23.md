# 资产管理系统 · 四报告融合审计（merge-audit）

> 日期：2026-11-23 ｜ 模式：只读融合审计（未改动任何业务代码）
> 融合来源（4 份）：
> - `docs/Review/Hy-codegraph-audit-2026-11-22.md`
> - `docs/Review/opencode-codegraph-audit-2026-11-22.md`
> - `docs/Review/AtomCode-codegraph-audit-2026-11-22.md`
> - `docs/Review/codegraph-audit-20261122.md`
> 依据：根 AGENTS.md v3.7.8、前后端子引擎 AGENTS、`Rules_Fiels` 四份规范、重复代码活账本。
> 纪律：**对四报告相互矛盾的条目，一律以源码/命令复核为准**；每条结论标注取证状态（复核确认 / 报告陈述未复核 / 误报驳回）。

---

## 0. 融合方法与取证边界（Fact-1）

四份报告在**同类问题上给出互相冲突的结论**，故本次融合不是简单并集，而是**逐条对抗复核**：

| 复核手段 | 本次状态 |
|:--|:--|
| 源码直读 + `rg` 内容检索（关键矛盾条目） | ✅ 已执行 |
| 报告间交叉比对（同题异判） | ✅ 已执行 |
| 覆盖率 / `pytest --cov` / `npm run test:coverage` | ❌ 未重跑（只读），以 CI 为权威（CT-7） |
| `pip-audit` | ❌ 未装，以 CI `security-scan.yml` 为权威 |
| 护栏脚本 `--print` | ❌ 未重跑，引用报告既有结论（三份报告一致 PASS） |

**核心融合结论**：
- 四报告中**最严重问题为 `exc_info=True` / `logger.exception` 日志脱敏面（P1）**，opencode 定位最准（6 处），Hy 仅命中 1 处，AtomCode / codegraph-audit 误判为「已全部收口」。
- codegraph-audit **覆盖面最广但含 2 条死依赖误报 + 1 条并发误报**（R-04），需剔除。
- Hy / AtomCode 覆盖偏窄（偏"结论性合规"），漏掉性能 N+1、View 分层旁路、前端懒加载真实 bug。

---

## 1. 四报告差异对比总表（同题异判）

| 议题 | Hy | opencode | AtomCode | codegraph-audit | **复核裁决** |
|:--|:--|:--|:--|:--|:--|
| `exc_info`/`logger.exception` 脱敏 | P2（仅 `audit.py:106` 1 处） | **P1（5 符号/6 处）** | 判「全部收口，无残留」 | 判「敏感日志符合」 | **✅ P1，6 处**（opencode 正确，其余漏报/误判） |
| 性能 N+1 | 判「无明显 N+1」 | 仅管理命令 1 处 P3 | 判「无逐行查询」 | **P1 部门树 + 2 处 P2** | **✅ 部门树 3N 真实 + HDD/资产类型各 1 处 P2 + 命令 1 处 P3** |
| 合同付款行锁 | 判「合规（有锁）」 | 未提 | 未提 | R-04 判「漏锁 P2」 | **✅ 合规**（`add_payment_record:248`/`delete_payment_record:526` 均有 `get_contract_for_update`）→ **R-04 误报** |
| 付款幂等 | 未提 | 未提 | 未提 | R-05 P2「裸奔」 | **⚠️ P3 硬化项**（行锁已覆盖并发一致性；缺幂等键属设计取舍，非缺陷） |
| View 层内联 ORM 过滤 | 判「View 只做参数解析」 | 未提 | 未提 | A-01/A-02 P2 | **✅ 真实**（`out_asset_view.py:106` 手写 `.filter`，与 :102 注释自相矛盾） |
| 前端图片懒加载 | 未提 | 未提 | 未提 | FE-01 P2 | **✅ 真实 bug**（`Image.ts` 无 `unmounted` disconnect + 闭包旧 `src` 回写覆盖） |
| 前端报废白名单 | 未提 | 未提 | 未提 | FE-03 P2「漏 repairing」 | **⚠️ 降级 P3**：`repairing` 缺失是**刻意业务决策**（`ScrapAssetView.vue:80` 注释明示），仅保留 DR-1 双实现收敛 |
| 死依赖 exceljs | 未提 | 未提 | 未提 | DEP-01 P3 | **❌ 误报**：`excelExporter.ts`/`readExcelFile.ts`/`templateExport.ts` 动态 import 在用 |
| 死依赖 normalize.css | 未提 | 未提 | 未提 | DEP-02 P3 | **❌ 误报**：`main.ts:17` 已 import |
| DRF logger DEBUG | 未提 | 未提 | F-2 P3 | 未提 | **✅ 真实**（`base.py:371` 全环境 DEBUG） |
| 前端单例监听器无 cleanup | 未提 | 未提 | F-1 P3 | 未提 | **✅ 真实**（4 处 addEventListener 无对称移除，SPA 存活无实际泄漏） |
| `create:${Date.now()}` 防重失效 | 未提 | L-03 P3 | 未提 | 未提 | **✅ 真实**（`createEntityStore.ts:364`） |
| 状态机旁路 CT-3 | 0 未登记旁路 | 0 | 0 | 0 | **四报告一致：无未声明旁路** ✅ |
| 跨端契约 4 项 | 未破坏 | 未破坏 | 未破坏 | 未破坏 | **四报告一致：未破坏** ✅ |
| SC-1/SC-3 | 合规 | 合规 | 合规 | 合规 | **四报告一致：合规** ✅ |

> **统计**：四报告并集去重后，**真实问题 22 条**（P1 2 / P2 8 / P3 12），**误报驳回 4 条**（DEP-01、DEP-02、R-04、FE-03「漏 repairing」定性），**已登记不采纳 3 条**。

---

## 2. 融合后问题台账（按类型分类）

> 级别口径：P0 阻断 / P1 高价值（低频高危或高频性能）/ P2 中 / P3 卫生。
> 「复核」列：✅=源码已复核确认；◐=报告陈述，抽样复核；❌=误报驳回。

### 2.1 可观测性 / 安全（OBS）

| ID | 级别 | 位置 | 描述 | 复核 | 来源 |
|:--|:--|:--|:--|:--|:--|
| M-OBS-01 | **P1** | `apps/assetmanagement/audit.py:82,106`；`apps/notification/consumer.py:124,141,191`；`core/audit_service.py:70` | **6 处**使用 `exc_info=True` / `logger.exception`，与全仓 A5 口径（去 `exc_info`、堆栈走 Sentry 唯一出口、只留 `exception_type`）冲突。`core/json_formatter.py` 会把 traceback 与 `{e}` 原样序列化落盘，异常消息可能含 DB 连接串/SQL 参数 → **OC-3 日志泄露面** | ✅ | opencode L-01（Hy 仅 1 处；AtomCode/codegraph-audit 误判干净） |

**修复建议**：统一改 `capture_exception_safe(e)` + `logger.error("...(exception_type=%s)", exception_type(e))`，删除 `{e}`/`{exc_val}` 插值与 `exc_info`；`logger.exception(...)` 改同型 `logger.error`。补断言测试：生产代码 `rg -n "exc_info\s*=|logger\.exception" . --glob '*.py' --glob '!**/tests/**' --glob '!**/migrations/**' --glob '!**/docs/**' --glob '!**/conftest.py' --glob '!conftest.py'`（在 `asset_management_backend` 下执行）应为 0。【BF-208 订正 2026-11-25：命令统一为可达形态，已收口，见 §2.1.1】

### 2.1.1 M-OBS-01 收口回执（BF-208，2026-11-25）

- **状态**：已修复。
- **落地项**：6 处 `exc_info=True`/`logger.exception` 统一收敛（`apps/assetmanagement/audit.py:82,106`、`apps/notification/consumer.py:124,141,191`、`core/audit_service.py:70` → `capture_exception_safe(e)` + `exception_type` 口径）；`core/json_formatter.py` exception 字段只留 `type`（message/traceback 不落盘，删 `import traceback`）；`core/tests/test_log_hygiene.py` 重写为双 AST 扫描器结构门（exc_info 关键字 + logger.exception 零命中）+ message 级允许清单守卫 + tmp_path 自测 + 行为断言；`test_ws_consumer.py` +3 失败路径用例；`test_json_formatter.py` +1 用例；`core/audit_failure.py` 渠道表订正。
- **验证（本机实测，权威以 CI 为准）**：先红（门禁 6 命中 / spy=0 / exc_info 非空，全为断言失败）→ 转绿；pytest 五组 1576 passed（3 处初跑红为测试自身缺陷，修正后定向复跑 45 passed）；`ruff check .` 0 错误；文件/函数长度守卫 PASS；生产代码 rg 双形态零命中（exit 1）。
- **先红后绿证据**：先红命令 `pytest core/tests/test_log_hygiene.py apps/notification/tests/test_ws_consumer.py -q` = 8 failed（红因为断言失败非 AttributeError）；转绿后定向 45 passed。
- **登记**：message 级 str(exc) 残留登记下批（原 3 处 + 守卫落盘新发现 2 处，共 5 处），详见账本 BF-208。

### 2.2 性能 / N+1（PERF）

| ID | 级别 | 位置 | 描述 | 复核 | 来源 |
|:--|:--|:--|:--|:--|:--|
| M-PERF-01 | **P1** | `apps/usermanagement/selectors.py:454-485` | `_build_tree_node` 递归逐节点 ≈3 查询（`:465` children filter + `:479` 惰性 parent FK + `:484` `get_employee_count()` COUNT），`GET /departments/tree/` 为 **3N 查询热点**（全角色高频读） | ✅ | codegraph-audit R-01 |
| M-PERF-02 | P2 | `serializers/base_model_serializers.py:305-309` + `selectors/hard_disk_sn_selector.py:19-21` | `HardDiskSNSerializer` 每行惰性查 `asset_recordcode.asset_code/name`，`get_queryset_for_user` 无 `select_related` → 每页 N 条多 N 查询 | ✅ | codegraph-audit R-02 |
| M-PERF-03 | P2 | `serializers/base_model_serializers.py:61-63` + `selectors/asset_selector.py:430-431` | `AssetTypeSerializer` `source="parent.type_code"` 每行惰性查 parent，`get_all_asset_types` 无 `select_related("parent")` | ✅ | codegraph-audit R-03 |
| M-PERF-04 | P3 | `apps/assetmanagement/management/commands/check_data_consistency.py:36-40,46-49,56-59` | 3 段循环内逐条 `.exists()` → N+1；仅管理命令、非请求路径，无线上放大 | ✅ | opencode L-02 |

**修复建议**：
- M-PERF-01：一次全量 `select_related("parent")` + `annotate(Count("employee"))` 后内存组树（3N→1）。**契约不破坏**（返回结构不变）。
- M-PERF-02/03：各补一行 `select_related(...)`，用 `assertNumQueries` 锚定。
- M-PERF-04：改一次 `values_list(..., flat=True)` 取集合内存比对。

### 2.3 并发 / 一致性（CONC）

| ID | 级别 | 位置 | 描述 | 复核 | 来源 |
|:--|:--|:--|:--|:--|:--|
| M-CONC-01 | P3 | `apps/assetmanagement/services/waste_asset_service.py:26`（`cancel_waste_asset`） | 无 `select_for_update`（对比 `cancel_recycle` 有锁），并发双请求 → 双份审计 + 双软删 | ✅ | codegraph-audit R-06 |
| M-CONC-02 | P3 | `apps/assetmanagement/services/contract_service.py:432,436,451`（`delete_contract`） | 删前 `get_contract_by_code`（无锁）→ `exists_by_contract` → `delete()`，并发 `assign_asset` 可挂资产后被删（TOCTOU） | ✅ | codegraph-audit R-07 |
| M-CONC-03 | P3（硬化，可选） | `contract_service.py:258-266`（`add_payment_record`） | 付款条目每次新 uuid、无请求级幂等键，重放产生重复付款；**注**：并发一致性已由行锁（`:248`）覆盖，本条仅"重放"层面 | ◐ | codegraph-audit R-05 |
| **M-CONC-03 处置** | ✅ 已收口（2026-11-24 批次 0/A+） | 同上 + `ContractPaymentRecord.vue` + 3 文档 5 行 | 拍板走 A+：非幂等口径 docstring 固化 + 非幂等特征化用例（CT-4 回归屏障）+ 前端 validate 内层同步封窗；**请求级幂等键否决**（依 04-API §4「POST 创建非幂等」）；账本 v2.9.68 留痕 | — | 批次 0 执行留痕 |

**修复建议**：M-CONC-01/02 改 `get_*_for_update` 并锁内复检；M-CONC-03 若产品要求重放安全，加请求级幂等键，否则在类型注释显式声明"防重依赖前端 + 行锁"。**〔已执行 2026-11-24 批次 0〕M-CONC-03 走 A+ 声明路径（非幂等 docstring + 特征化用例 + 前端封窗），幂等键否决；M-CONC-01/02 仍待批次 3。**

### 2.3.1 M-CONC-01/02 批次 3 收口回执（2026-11-25）

- **状态**：已修复（M-CONC-01/02 + 5A 反向竞态配对写侧守卫）。
- **落地项**：① M-CONC-01——`WasteAssetSelector.get_for_update_by_asset_code`（`lock_row_or_409` 行锁唯一入口 + `select_for_update(of=("self",))`），`cancel_waste_asset` 锁读 + 锁内复检 `is_deleted`（并发第二请求 → 400 `WASTE_ASSET_NOT_FOUND`，锁超时 → `ASSET_LOCKED`，口径入批量 docstring），删 `_delete_one` 不可达死分支；`waste_asset_view.perform_destroy` 改路由 Service（原 DRF 默认删除无锁无审计，B7 补齐），响应契约不变。② M-CONC-02——`ContractSelector._lock_contract` 收敛行锁唯一实现（DR-1，既有 5 处强锁调用等价），`delete_contract` 强锁 + 锁内复检 `exists_by_contract`（`HAS_RELATED_ASSETS`）。③ 5A 反向竞态配对——`asset_service._ensure_contract_not_deleted` 写合同 FK 前取合同弱锁（`FOR NO KEY UPDATE`，仅 PG）守卫"先删后挂"（→ `CONTRACT_NOT_FOUND`），与删除侧"先挂后删"（→ `HAS_RELATED_ASSETS`）互为配对；锁序恒 asset→contract，无死锁环。
- **验证（本地 PostgreSQL 直连实测，权威以 CI 为准）**：新测试 2 文件 12 项全绿（6 项真并发 + 4 项 A 组 + 2 项锁形态；SQLite 自动 skip）；**D 组红绿直证（CT-4）**：临时废除三处守卫 → 10 failed / 2 passed（双成功双审计 / 双 200 / 无锁 SQL / DID NOT RAISE / `['ok','ok']` 孤儿，逐守卫点名红）→ 还原 → 12 passed；存量回归 `apps/assetmanagement/tests + core/tests` 1914 passed；`mypy . --strict` 234 文件 0 错误；ruff check 全绿；BR-4/BR-6 PASS（`contract_service.py` 491 逻辑行）；重复不变量 G-0~G-8 PASS；API 文档一致性 V-1~V-4 PASS；零迁移。覆盖率按 M-21 以 CI 为权威。
- **执行注记 4 条落痕**：
  1. **PG 来源**：B/C 组真并发仅 PostgreSQL 生效（`select_for_update`，SQLite 自动 skip）；本次为本地 PostgreSQL（127.0.0.1:5432）直连实测，非"仅 CI"。**验证库隔离**：并行会话共享 `test_asset_management_backend` 会互踩（TRUNCATE 互斥悬挂，与 BF-209 bg-13 同源），定向验证用 `$env:DB_NAME='conc_batch3_isolated'` 隔离库。
  2. **重放测试交叉引用**：付款重放特征化用例已随批次 0 A+ 落地（账本 v2.9.68），批次 3 交叉引用不重复建设（CT-4 回归屏障由其承担）。
  3. **竞态错误码口径**：单条 DELETE 并发第二请求返回 **400 `WASTE_ASSET_NOT_FOUND`，非 404**（404 仅来自 `get_object` 常规走查不到路径）；B 组端点断言取宽松 4xx（`400 <= loser < 500`），服务层断言严格等值。
  4. **C 组锁形态采集**：`CaptureQueriesContext(connection)` 捕获 `str(query)` 断言锁子句——强锁 `FOR UPDATE` 且不含 `NO KEY`；弱锁含 `FOR NO KEY UPDATE`；无需 EXPLAIN。
- **登记**：活账本 **BF-210**（含测试自身缺陷修正 3 处：成功方漏 `"ok"` 入列 ×3、`results_lock` 持锁发阻塞请求致锁序死锁、`run_in_thread` 补 `connections.close_all()`）。

### 2.4 分层 / 依赖 / DR（LAYER）

| ID | 级别 | 位置 | 描述 | 复核 | 来源 |
|:--|:--|:--|:--|:--|:--|
| M-LAY-01 | P2 | `apps/assetmanagement/views/out_asset_view.py:105-106` | View 层手写 `qs.filter(asset_recordcode__asset_current_status=...)`，与同方法 `:102`「View 不再手写 ORM 过滤链」自相矛盾（关键词已下沉、状态过滤旁路） | ✅ | codegraph-audit A-01 |
| M-LAY-02 | P2 | `waste_asset_view.py:150-157,203-205`；`recycle_asset_view.py:117-119`；`damaged_asset_view.py:110`；`hard_disk_sn_view.py:133,144`；`asset_view.py:211,442` | 6 个 View 内联 `.filter()`/`.count()`（日期区间/approval_status/SN/recordcode），查询条件未收敛 Selector（BR-1/DR-3） | ◐ | codegraph-audit A-02 |
| M-LAY-03 | P2 | `apps/usermanagement/models.py:102-109` | `Department.save()` 反向调用 `DepartmentService._collect_ancestor_recordcodes` / `_invalidate_ancestors_cache`（跨层摸私有成员，延迟 import 绕环）→ Model→Service 方向倒置 | ✅ | codegraph-audit A-03 |
| M-LAY-04 | P2 | `apps/assetmanagement/audit.py:33` ↔ `services/__init__.py:30` ↔ `asset_service.py:14` | `audit → services 包 → asset_service → audit` 入口次序敏感环（延迟 import 规避，`:14` 顶层 `from ...audit import AuditLogger` 已复核）→ 任何顶层 import 顺序变动可再引爆 | ✅ | codegraph-audit A-04 |

**修复建议**：M-LAY-01/02 逐项下沉对应 `Selector.apply_*`，View 仅留参数透传（行为不变）；M-LAY-03 祖先缓存失效抽至 `signals` 或 `utils`；M-LAY-04 `audit` 抽离为不依赖 `services/__init__` 的独立模块。

### 2.5 前端正确性（FE）

| ID | 级别 | 位置 | 描述 | 复核 | 来源 |
|:--|:--|:--|:--|:--|:--|
| M-FE-01 | **P2** | `src/utils/Image.ts:11-38` | `lazyLoadDirective` 只有 `mounted` 无 `unmounted` → IntersectionObserver 泄漏；且 `mounted` 闭包捕获旧 `src`，`updated` 直接改 `img.src` 但未重建 observer，入视口时**旧 src 回写覆盖新值**（真实 bug） | ✅ | codegraph-audit FE-01 |
| M-FE-02 | P2 | `AssetContentDetails.vue:118-125`；`BrokenAssetDetails.vue:50-56`；`composables/useAssetLifecycleActions.ts:81-108` | 批量删除无 `:loading`/in-flight 早退，连点叠加确认框并对已删编码重复发 `batch_delete`，产生 `fail_items` 误报；同模式波及 Contract/Damaged/User/Department Details | ✅ | codegraph-audit FE-02 |
| **M-FE-01/02 处置** | ✅ 已收口（2026-11-25 批次 5） | 同上 | M-FE-01：Image.ts 重写双 WeakMap 单源（unmounted 断开清表 + src 变更释放重建 + 迟到回调写前校验），先红 5 failed（含竞态 `received old.jpg` 实证）→ 绿 9；M-FE-02：`useEntityBatchDelete.ts` 单源守卫（confirm 前置位、双击 guard 早退），**17 入口 + 2 组件防重点**全接线（11 inline Details + 分组 handleDeleteGroup + 4 lifecycle 视图 + 部门员工；GroupedAssetTable/AssetTypeChildList 防重），ContractDetails 连点先红（confirm 2 次）→ 绿；账本 A-62/A-63 登记（v2.9.70） | — | 批次 5 执行留痕 |
| M-FE-03 | P3 | `src/composables/useAssetStatus.ts:33-39` ↔ `src/views/ScrapAssetView.vue:80-88` | 报废前置白名单**两处独立实现**（DR-1）；`repairing` 缺失为**刻意业务决策**（`ScrapAssetView.vue:80` 注释明示"repairing 仅走维修失败路径"），**非缺陷**，仅收敛单源 | ✅ | codegraph-audit FE-03（定性降级） |
| **M-FE-03 处置** | ✅ 已收口（2026-11-24 批次 0） | 同上 | 白名单收敛 `useAssetStatusChecks().canScrap` 单源，`ScrapAssetView.vue` 删内联实现；`repairing` 维持刻意排除，零语义变化（集合逐值等价）；8 状态行为级用例 + composable 断言补 DAMAGED/SCRAPPED；同批于账本登记 D-15（回调式 validate 内层守卫缺口 ×13，本批补 ContractPaymentRecord.vue 1 处） | — | 批次 0 执行留痕 |

**修复建议**：M-FE-01 补 `unmounted` disconnect + src 变更先 unobserve 再重建（真实 bug，优先）；M-FE-02 守卫收敛进 `useAssetLifecycleActions` 单点覆盖全部 Details；M-FE-03 白名单收敛 `useAssetStatusChecks` 单源（`repairing` 维持排除，不改语义）。**〔已执行 2026-11-24 批次 0〕M-FE-03 已收敛单源。〔已执行 2026-11-25 批次 5〕M-FE-01（Image.ts 重写）、M-FE-02（useEntityBatchDelete 单源，守卫落点经方案拍板为独立 composable 而非 useAssetLifecycleActions 内嵌——17 入口含 11 个非 lifecycle Details，内嵌无法覆盖）均已收口。**

### 2.6 前端卫生 / 死代码（HYG-FE）

| ID | 级别 | 位置 | 描述 | 复核 | 来源 |
|:--|:--|:--|:--|:--|:--|
| M-HYG-01 | P3 | `src/utils/globalErrorHandlers.ts:23`；`frontendLogSink.ts:298-302`；`cspProbe.ts:21`；`tokenRefresh.ts:51` | 4 处应用级单例 `addEventListener` 无对称移除入口；SPA 全程存活无实际泄漏，但缺 init/cleanup 对称 API | ✅ | AtomCode F-1 |
| M-HYG-02 | P3 | `src/utils/Format.ts:291-298`；`src/api/asset.ts:222` | 整块注释掉的 `assetUsingStatusMapping` 残留（含非契约枚举 idle/out_of_service）；`asset.ts:222` 注释列出不存在的状态值 | ✅ | codegraph-audit FE-04 |
| M-HYG-03 | P3 | `src/composables/useExportableAssets.ts:23` | `const pageSize = ref(10)` 硬编码，未走 `utils/pagination` 的 `DEFAULT_PAGE_SIZE` 单源 | ✅ | codegraph-audit FE-05 |
| M-HYG-04 | P3 | `src/stores/createEntityStore.ts:364` | `withRequestControl(requestCtx, \`create:${Date.now()}\`, ...)` key 每次唯一 → `pendingSet` 防重失效；当前依赖按钮 `:loading` 兜底 | ✅ | opencode L-03 |
| M-HYG-05 | P3 | `UnregisteredAssetForm.vue:405` 等 4-5 处 | 表单快照 `JSON.parse(JSON.stringify(formData))` 未收敛 `deepClone` util（DR-4 候选）；字段均字符串无 Date 丢失风险 | ✅ | Hy DUP-3 |

### 2.7 后端卫生 / 文档（HYG-BE）

| ID | 级别 | 位置 | 描述 | 复核 | 来源 |
|:--|:--|:--|:--|:--|:--|
| M-HYG-06 | P3 | `config/settings/base.py:371` | `rest_framework` logger `level=DEBUG` 全环境生效，生产产生低价值高频日志 | ✅ | AtomCode F-2 |
| M-HYG-07 | P3 | `apps/usermanagement/department_serializers.py:71-133` | `DepartmentTreeSerializer.get_children` 递归逐节点查询且全仓无视图实例化（仅自递归 `:121` + 导出）→ 死代码，日后启用即复刻 M-PERF-01 | ✅ | codegraph-audit R-08 |
| M-HYG-08 | P3 | `apps/assetmanagement/urls.py:114-144` | docstring 示例演示违规模式：裸 dict `Response(...)` 旁路信封 + `asset.save()` 直写绕过 FSM/Service，易被复制 | ✅ | codegraph-audit A-05 |

### 2.8 已登记 / 不采纳（维持现状，附理由）

| ID | 位置 | 理由 | 来源 |
|:--|:--|:--|:--|
| M-KEEP-01 | `stores/notificationStore.ts` ↔ `composables/useNotification.ts` | `fetchNotifications` 双实现经 C-14 裁决**保留**，`notificationDualImpl.contract.spec.ts` 快照锁定，S12 再收敛 | Hy DUP-1 |
| M-KEEP-02 | 前端 SCSS `.section-title` ×5 | P3 样式重复观察，收益低于回归风险，不重构 | Hy DUP-2 |
| M-KEEP-03 | `useDarkMode.ts:45-53` | 模块级单例 media query 监听，只注册一次、无累积，非缺陷 | opencode L-04 |
| M-KEEP-04 | `auth.ts:100-105` / `tokenObfuscator.ts` | XOR+Base64 混淆存 localStorage 残余风险已登记 [M-35]，Cookie 为主路径 | codegraph-audit SEC-01 |
| M-KEEP-05 | `employee_serializers.py:43-48,77-80` | 全员手机号明文为业务确认口径（M-03/BF-165 通讯录检索），非实现缺陷 | codegraph-audit SEC-02 |

---

## 3. 误报驳回清单（融合剔除，不入修复批次）

| 驳回项 | 来源 | 驳回依据（源码取证） |
|:--|:--|:--|
| DEP-01 `exceljs` 死依赖 | codegraph-audit | **误报**：`utils/excelExporter.ts:94`、`utils/readExcelFile.ts:50`、`utils/batchImport/templateExport.ts:33` 三处 `await import('exceljs')` 动态加载在用；`vite.config.ts:212` chunk 规则与之配套。**不得移除** |
| DEP-02 `normalize.css` 死依赖 | codegraph-audit | **误报**：`src/main.ts:17` `import 'normalize.css/normalize.css'` 在用。**不得移除** |
| R-04 合同付款漏行锁 | codegraph-audit | **误报**：`add_payment_record:248`、`delete_payment_record:526` 均 `ContractSelector.get_contract_for_update`（BF-092/I-4 已落地）。并发一致性已覆盖 |
| FE-03「漏 repairing = bug」定性 | codegraph-audit | **降级**：`ScrapAssetView.vue:80` 注释明示"repairing 仅走维修失败路径，不在此"，后端 FSM `repairing→damaged` 走 `repair_failed`（`transitions.py:59-62` M-30 双入口共边）。属刻意业务决策，仅保留 DR-1 双实现收敛（M-FE-03 P3） |
| AtomCode「异常处理全部收口、无 exc_info 残留」 | AtomCode | **误判**：实存 6 处 `exc_info=True`/`logger.exception`（见 M-OBS-01）。报告为"结论性合规"，未逐行核验 |
| codegraph-audit「敏感日志/堆栈 符合」 | codegraph-audit | **部分误判**：堆栈暴露面（500 通用文案）符合，但 `exc_info` 落盘面不合规（M-OBS-01） |

---

## 4. 修复批次与方案建议

> 排序原则：先真实高危（P1 泄露面、P1 性能）→ 数据一致性 → 分层治理 → 前端正确性 → P3 卫生打包。
> 每批遵循 CT-1~CT-7：核心路径补测试、先红后绿、覆盖率门槛不降、门禁按 `dev.txt`/`package-lock` 复核。

### 批次 0 — 先决拍板（无代码，阻塞后续项）

> **执行留痕（2026-11-24，批次 0/A+ 已收口）**：① M-CONC-03 拍板走 A+（非幂等声明 + 特征化测试 + 前端内层封窗），**不引入**请求级幂等键，依 04-API §4；② M-FE-03 白名单收敛 `useAssetStatusChecks` 单源（`repairing` 维持排除）。11 物理文件全部落地并通过验证矩阵（后端 1487 passed + Service 98.02% + mypy 0 错误 + 三护栏 PASS；前端三项检查 + 双 spec 22 passed + coverage 棘轮门禁 exit 0）；新发现 13 处守卫缺口经 §1.8 义务登记账本 **D-15**（v2.9.68）。详见 §2.3/§2.5 处置行。

1. **M-CONC-03 付款幂等键**：产品是否要求"重放返回原结果"？要求→纳入批次 3；不要求→批次 6 仅补注释声明。**〔已拍板 2026-11-24〕不要求重放返回原结果，A+ 方案落地。**
2. **M-FE-03 `repairing` 报废入口**：已复核为刻意排除（无需改语义），**仅确认**收敛单源即可，无需产品决策。**〔已收口 2026-11-24〕**

### 批次 1 — P1 可观测性/安全（独立、低风险、最高优先）
- **M-OBS-01**：6 处 `exc_info`/`logger.exception` 统一收敛（复用 `core/mixins.py:121-123` 的 `capture_exception_safe` + `exception_type` 模式）。
- 验证：`rg -n "exc_info\s*=|logger\.exception" . --glob '*.py' --glob '!**/tests/**' --glob '!**/migrations/**' --glob '!**/docs/**' --glob '!**/conftest.py' --glob '!conftest.py'`（在 `asset_management_backend` 下执行）→ 0【BF-208 订正 2026-11-25：命令统一，见 §2.1.1】；补断言测试防回潮；`pytest apps/assetmanagement/tests apps/notification/tests` + `ruff check`。
- 影响面：审计/WS 写入失败路径；不改 API 契约、不改状态机。→ 已修复（BF-208，见 §2.1.1）

### 批次 2 — P1/P2 性能（同域合并，一次收敛）
- **M-PERF-01**（P1 部门树 3N→1）：`select_related("parent")` + `annotate(Count("employee"))` 内存组树；验证 `pytest -k department` + `assertNumQueries`，返回结构不变。
- **M-PERF-02/03**（P2）：各补一行 `select_related`，`assertNumQueries` 锚定。
- **M-PERF-04**（P3）：命令内 `.exists()` 循环改集合查询。
- 验证：`python scripts/check_file_length_guard.py --print` + `check_function_length_guard.py`（拆分后仍 PASS）。

### 批次 3 — 并发/一致性（合同域 + 报废取消）
- **M-CONC-01**（P3）：`cancel_waste_asset` 加 `select_for_update` 并锁内复检 `is_deleted`。
- **M-CONC-02**（P3）：`delete_contract` 改 `get_contract_for_update` + 锁内复检 `exists_by_contract`。
- **M-CONC-03**（若批次 0 拍板要做）：付款请求级幂等键，重放返回原结果。**〔已收口 2026-11-24 批次 0〕幂等键否决，改 A+ 声明路径落地；本条从批次 3 范围移除，批次 3 仅余 M-CONC-01/02。**
- 验证：并发双请求集成测试 + 重放测试（CT-4 回归用例）。

> **执行留痕（2026-11-25，批次 3 已收口）**：M-CONC-01/02 + 5A 写侧守卫落地（7 改 + 2 新测试）；红绿直证（红 10/绿 2 → 还原 12 绿）+ 存量回归 1914 passed + 全门禁绿；M-CONC-03 维持批次 0 收口（A+ 声明路径）。详见 §2.3.1 回执与账本 BF-210。

### 批次 4 — 分层治理（行为不变，护栏复核）
- **M-LAY-01/02**（P2）：7 处 View 内联过滤逐项下沉 Selector（BR-1/DR-3）。
- **M-LAY-03**（P2）：`Department.save` 祖先缓存失效抽至 `signals`/`utils`，去 Service 私有依赖。
- **M-LAY-04**（P2）：`audit` 抽离为不依赖 `services/__init__` 的独立模块，消除入口次序敏感环。
- 验证：`python scripts/check_duplicate_invariants.py`（G-0~G-8 全绿）+ `pytest` 全量；`codegraph impact` 复核无新增反向依赖。

### 批次 5 — 前端正确性（真实 bug 优先）
- **M-FE-01**（P2，**建议本批最优先**）：`Image.ts` 补 `unmounted` disconnect + `updated` 中 src 变更先 unobserve 再重建 observer（修真实"旧 src 覆盖新值"bug）。
- **M-FE-02**（P2）：批量删除守卫收敛进 `useAssetLifecycleActions` 单点，覆盖全部 Details 入口（同型一次清）。
- **M-FE-03**（P3）：报废白名单收敛 `useAssetStatusChecks` 单源（`repairing` 维持排除）。**〔已收口 2026-11-24 批次 0〕提前落地，从批次 5 范围移除。**
- 验证：组件卸载后 observer 断言 + src 变更单测 + 连点双击测试；`npm run type-check && npm run lint:ci && npm run test:coverage`。

**执行记录（2026-11-25，方案 v2 + 四项修订经拍板）**：
- **M-FE-01**：`src/utils/Image.ts` 重写——双 WeakMap（observers/sources）+ `updated` 三分支（空值释放置占位/同值短路/释放重建）+ 回调经 `entry.target` 只释放自己、写前校验当前生效 src + `unmounted` 断开清表（防 v-if/列表销毁泄漏）。Image.spec.ts 改观察者实例数组 mock，先红 **5 failed**（竞态用例实证 `expected new.jpg / received old.jpg`）→ 绿 **9 passed**。
- **M-FE-02**：新建 `src/composables/useEntityBatchDelete.ts`（82 逻辑行，DR-1 单源）——预检→guard 置位（confirm 之前）→confirm→removeBatch→onSuccess→clearSelection→refresh→finally 复位；双击 guard 早退；配置化逐字保留各入口差异（getIds 五种取键/静默配置/cancelValues/成功失败出口）。接线：useAssetLifecycleActions（unknown[] 薄包装+isBatchDeleting）与 useDepartmentEmployeeActions（删本地 ref，语义扩为全程挂起留痕）委托之；11 inline Details + 分组 handleDeleteGroup 全改配置调用 + 按钮 `:loading`/防重。**口径：17 入口 + 2 组件防重点**（11 inline + 分组 + 4 lifecycle 视图 + 部门员工；GroupedAssetTable `batchDeleting` disabled / AssetTypeChildList `:loading`）。ContractDetails 连点**先红**（confirm 2 次 vs 断言 1 次）→ 重构后转绿（CT-4 回归屏障）；另补「取消后 guard 复位」用例（封死 cancel 路径漏 finally）。
- **修订落地**：①入口口径锁 17+2（「16+2」作废）；②M-FE-02 先红测试补（ContractDetails.batchDelete.spec.ts）；③.vue 棘轮实测上移（语句 46.71 / 分支 31.88 / 函数 30.08 / 行 47.66），按 T14 上调阈值 46.4/31.5/29.7/47.3（实测−0.30pt 口径）；④guard 取消复位用例补。
- **验证**：定向 vitest 全绿（Image 9 / useEntityBatchDelete 16 / useAssetLifecycleActions 15 + integration 8 / department 18 / ContractDetails 1 / GroupedAssetTable+ChildList 22 / enableGrouping 23 含平铺+分组双击）；`npm run type-check` / `npm run lint:ci` / `npm run format:check` 0 错；`npm run test:coverage` exit 0（分层语句实测 ts 93.38 / stores 96.82 / .vue 46.71，权威值以 CI 为准 CT-7）；Stryker 定向 4 文件全数单文件 ≥80（85.29 / 94.55 / 100.00 补杀后 / 87.32）；`python ../scripts/check_frontend_invariants.py` PASS（FR-6 composables 58 文件 0 超限）+ `check_duplicate_invariants.py` PASS。
- **账本**：complete-patterns.md v2.9.70 新增 **A-62**（Image 闭包/泄漏）、**A-63**（批删三套重复实现收敛，17+2 口径锁定）。

### 批次 6 — P3 卫生打包（一个原子提交）
- **后端**：M-HYG-06（DRF logger 生产覆写 INFO）、M-HYG-07（删 `DepartmentTreeSerializer` 死代码或与 selector 收敛）、M-HYG-08（urls docstring 示例改合规或删）。
- **前端**：M-HYG-01（4 单例封装 init/cleanup）、M-HYG-02（删注释死映射）、M-HYG-03（引 `DEFAULT_PAGE_SIZE`）、M-HYG-04（`create` 固定 key 或补注释）、M-HYG-05（`deepClone` util 收敛，可选）。
- 验证：`npm run type-check && npm run lint:ci` + `rg` 零残留；`python scripts/check_frontend_invariants.py --print`（FR-5/6/8 仍 PASS）。

### 批次 6 执行记录（2026-11-26，方案 v2 锁定版）
- **M-HYG-01**：4 单例（globalErrorHandlers / frontendLogSink / cspProbe / tokenRefresh）内联监听器提升具名引用 + 新增对称 cleanup API（`cleanupGlobalErrorHandlers` / `cleanupFrontendLogFlushListeners` / `cleanupCspViolationProbe` / `cleanupTokenRefreshBroadcastChannel`）；`app.config.errorHandler` 为 per-App 属性不纳入 cleanup；tokenRefresh cleanup 不动 `refreshPromise` 单飞语义。main.ts 挂载时机不变。
- **M-HYG-02**：Format.ts 删 4 块死注释（typeCasting / assetAppearanceMapping / assetUsingStatusMapping / reverseStatusMapping 三映射块）+ 4 行注释导出；`asset.ts:222` 注释改 8 态契约枚举。rg 零残留（6 死符号 0 命中）。
- **M-HYG-03**：页容量 4 处收敛 `DEFAULT_PAGE_SIZE` 单源——03a useExportableAssets.ts / 03b usePagedList.ts（波及 4 视图 + 3 composable，页容量 10→20 已拍板接受）/ 03c createEntityStore.ts（`?? 20` → `?? DEFAULT_PAGE_SIZE`，零行为）/ 03d StorageDetails.vue。涟漪 spec 19 处同步 + paginationDefaults.spec 补 03a/03b/03c 三条回落断言。
- **M-HYG-04**：按拍板**保留 `create:${Date.now()}`** + 补注释——SubmitBatch concurrency=5 并发创建须各走独立 key，双击防重由 `:loading` 兜底；`createEntityStore.t16.spec.ts:423-437`（跨毫秒两次 create = 2 次 API）为变异测试锚，固定 key 会被去重吞并判红，不新增去重用例。
- **M-HYG-05**：新建 `src/utils/deepClone.ts`（JSON 往返语义，不用 structuredClone 避免改变 Date/Map 语义）；收敛 5 处（3 表单 + outAssetFormEditLoader + frontendLogSink，后者保留 try/catch）；新建 deepClone.spec（期望值字面量，防 rg 假红）。
- **M-HYG-06**：base.py `rest_framework` DEBUG→INFO（注释不带行号防漂移）；production.py 覆写 WARNING 不动（字面改 INFO 属安全回退）。测试：`test_logging_console_trace.py` 新增 AST 导航 helper（AnnAssign/Assign 兼容，仅 level 常量 literal_eval 规避 BASE_DIR BinOp）断言 INFO；`test_production_settings.py` 补 WARNING 防回退运行时断言。
- **M-HYG-07**：**零 diff**——`DepartmentTreeSerializer` 已由 c255cc9（DR-5 拆分）移除，apps/ 源码零命中（仅 `__pycache__/*.pyc` 未跟踪产物），组树唯一入口 `DepartmentSelector.build_department_tree()`。
- **M-HYG-08**：urls.py docstring 违规示例（裸 dict Response + asset.save() 直写）整段替换为规范指针（B1 信封 + Service/FSM），保留路由映射表；零运行时行为变化。
- **登记不改（同型清点闭环）**：AssetQuickScan.vue:154（扫码候选上限，spec 无 page_size 断言零涟漪）、DepartmentEmployeeList.vue:262、UserBatchImport.vue:199/:315、auditLogStore.ts:103（page_size:100）、usePreviewPagination.ts（PREVIEW_PAGE_SIZE）、page_size:100 拉全量候选类（UserForm / AssetTypeDetails / useAssetFormHelpers / useRecycleFormAssociations / RecycleAssetView）。
- **无 spec 理由留痕**：StorageDetails.vue（03d 单行配置收敛，paginationDefaults.spec 断言 + 全量 coverage 兜底）；M-HYG-07 零 diff 无需测试。
- **验证**（本地实测，权威以 CI 为准，CT-7）：前端 type-check / lint:ci / format:check 0 错；定向 vitest **11 文件 113 passed**（4 单例 + deepClone + useExportableAssets + 3 包装 + paginationDefaults + edge.spec:59 保持 toBe(20)）；rg 零残留（6 死符号 0 命中；`JSON.parse(JSON.stringify` 仅 deepClone.ts 1 处）；`check_frontend_invariants.py` exit 0（FR-5/6/8 PASS）。后端 `ruff check .` 0 错；全量 `pytest -q` **2592 passed 零失败**（19 分 48 秒）；BR-4 函数 / BR-6 文件 / 重复不变量 / CI 编排护栏 PASS；mypy --strict 全仓 2 错位于 `apps/usermanagement/models.py`（批次 4/5 既有脏文件，非本批触碰，本批 4 后端文件零错误）；CT-2 留痕——本批仅 settings 常量/测试/docstring，覆盖率只升不降；mutmut 留痕豁免——零生产逻辑变更，随 CI backend-mutation 双门禁（≥80 且 ≥基线 83.25676365492598）兜底。
- **提交口径**：计划「一个原子提交」因双子模块结构拆为 **3 次原子提交**（后端 4 文件 → 前端 15 源文件 + 10 spec → 根仓 2 gitlink + 3 文档整文件）；三份收口文档为批次 4/5/6 共用追加式载体，整文件提交携带既有条目（A-62/A-63、BF-208~212）属预期。账本：complete-patterns.md **A-64**、Bug修复活账本.md **BF-213**。

### 批次依赖关系
```
批次0(拍板) ─┬─> 批次1(独立可并行)
             ├─> 批次2(独立可并行)
             └─> 批次3(依赖批次0 M-CONC-03 决策)
批次4、5、6 相互独立，可与 1/2/3 并行；建议顺序 1→2→5→3→4→6（真实高危优先）
```

### 建议验证命令汇总
```bash
# 后端
python scripts/check_duplicate_invariants.py
python scripts/check_file_length_guard.py --print
python scripts/check_function_length_guard.py
pytest --cov=. --cov-fail-under=80 -v
pytest --cov=apps.assetmanagement.services --cov-fail-under=90 -v
# 前端
npm run type-check && npm run lint:ci && npm run format:check && npm run test:coverage
python scripts/check_frontend_invariants.py --print
```

---

## 5. 覆盖率与门禁说明（CT-2 / CT-7）

- 三份报告护栏结论一致 **PASS**：文件 0 超限（最大 `asset_lifecycle_mixin.py` 491/500）、函数 0 超限（LT-3 逻辑行口径）、重复代码 G-0~G-8 全绿、前端 FR-5 122 / FR-6 57 / FR-8 32 全 0 超限。
- 覆盖率：**本地数字（codegraph-audit §四 所载 ts 93.37% / stores 96.82% / .vue 45.07%）仅为讨论中间量，不作基线**；权威值以 CI run `$GITHUB_STEP_SUMMARY` 为准（CT-7 / M-21）。
- `pip-audit` 本地未装，Python 依赖漏洞以 CI `security-scan.yml` 为权威（含 twisted / braces 两条已登记豁免，失效日 2026-12-10）。

---

## 6. 融合结论

1. **四报告可信度分层**：opencode（精准命中 P1 但覆盖窄）> codegraph-audit（覆盖最广但含 3 条误报，需剔除）> Hy（结论性、漏 P1 大部分）≈ AtomCode（结论性、误判异常处理干净）。
2. **真实问题 22 条**：P1 2（M-OBS-01 日志泄露、M-PERF-01 部门树 3N）/ P2 8 / P3 12；**误报 4 条已驳回**（exceljs、normalize.css、R-04、FE-03 定性）。
3. **最高优先动作**：批次 1（`exc_info` 6 处收敛）+ 批次 2 的 M-PERF-01（部门树 3N→1），两者均为真实 P1、局部替换、不改契约、风险低。
4. 无 [HALT] 触发；本次会话**未改动任何业务代码**。

---

## 7. 最终审计票（根 AGENTS.md §4）

```markdown
[审计票 - 必填项]
- 读取规范：已读 根 AGENTS + 四份原始审计报告 + 关键源码复核（README/Rules 依据报告既有结论）
- CT-1[√] 复核条目均以源码 file:line 取证；核心路径测试要求已写入各批次验证方式
- CT-3[√] 状态机旁路四报告一致"无未声明旁路"，本次抽核 transitions.py:56-62 共边成立
- CT-5[√] 本次为只读审计，未运行测试；修复批次均要求先红后绿
- CT-7[√] 覆盖率数字明确标注"本地中间量、非基线"，权威以 CI 为准
- DR-1[√] DR-1 风险点（白名单双实现 M-FE-03、付款快照）已登记
- DR-5[√] 引用护栏结论：文件/函数 0 超限（最大 491/500），本次未重跑
- SC-1[√] 四报告一致合规（生产强制 env）；SC-3[√] .raw/.extra 零命中
- 跨端契约：未破坏（四报告一致）
- 红线触发：无（纯审计，未改代码/契约/状态机/数据库）
- 建议提交：是（仅新增本融合审计报告文档）

[审计票 - 自检项]
- 测试：CT-2[√ 引用 CI 权威] CT-4[√ 批次含回归用例] CT-6[N/A 无迁移]
- DRY：DR-2[√] DR-3[√ 下沉建议] DR-4[√ M-HYG-05] DR-6[√ 无深度违规证据]
- 安全：SC-2[√ 以 CI 为准] SC-4~SC-8[√]
- 可观测性：OC-1~OC-3[√ M-OBS-01 已修复（BF-208，见 §2.1.1）] OC-4[~] OC-5[~] OC-6[√] OC-7[~]
- AI鲁棒性：AR-1~AR-5[√]
- AI行为：Fact-1[√ 误报已按源码驳回，未复核项标◐]
- 写作风格：Style-1~Style-3[√]
- 覆盖率：未本地实跑（只读约束），以 CI 为权威
```
