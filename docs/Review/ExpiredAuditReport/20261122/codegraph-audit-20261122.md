# 全项目深度审核报告（CodeGraph 增强，只读审计）

> 日期：2026-11-22 | 范围：asset_management_backend + vue-assetmanagement 全量
> 工具链：codegraph（结构事实）+ 人工源码核验（语义）+ 护栏脚本 + 覆盖率工具链
> 纪律：全程只读，零业务代码改动；所有问题均有 file:line 证据，置信度 ≥80 才入账。

---

## §一 项目上下文

- **技术栈**：Django 6.0.8 + DRF 3.18.3 + PostgreSQL（psycopg3）+ channels/daphne（WS）；Vue 3.5 + TS 6 + Pinia 3 + Element Plus 2.10 + Vite 8。
- **后端分层**：Model → Serializer → Service → Selector → View；状态机 `apps/assetmanagement/state_machine/`（AssetState 8 态 + VALID_TRANSITIONS + AssetFSM + 4 mixin）。
- **索引覆盖**：codegraph status 1,194 文件 / 20,615 节点 / 48,141 边，up to date。
- **典型调用链**（codegraph callers 回查）：
  1. `contract_view.perform_update`(:172) → `ContractService.update_settlement_status` → `ContractSelector.get_contract_for_update`（3 层标准链）
  2. `asset_view.mark_broken`(:446) → `AssetLifecycleMixin.mark_asset_broken` → `AssetFSM.mark_broken` + `AssetSelector.ensure_asset_visible`（含行级守卫）
  3. `unregisteredasset/views.py:278` approve → `UnregisteredAssetService.approve_and_handle` → `handlers._handle_s1_*` → FSM + AuditLogger
  4. `out_asset_view.get_queryset`(:88-101) → `OutAssetSelector`（读面，:107 为问题锚点）
- **深度结论**：全链 ≤3 层（BR-7 口径），无 View→Service→Service→Selector 4 层实例；Selector 不反依赖 permissions。

### 专项维度结论速览

| 维度 | 结论 |
|---|---|
| 状态机旁路（CT-3） | **无未声明旁路**。写 `asset_current_status` 全部落在 state_machine/ 包内；`ASSET_UPDATE_IMMUTABLE_FIELDS` 防御纵深成立；`queryset.update()`/`bulk_update()` 写该字段零命中。VALID_TRANSITIONS 与 Rules §三逐边一致 |
| 跨端契约 4 项（§3） | **全部合规**：① 响应根结构走 `utils/response_utils.py` 唯一入口（136 处）+ OS-8 全局信封兜底；② 分页 `page`/`page_size` 单源（core/pagination.py，DEFAULT=20/MAX=100）；③ ISO 8601 +08:00（未覆写 DATETIME_FORMAT）；④ 错误码 `data.error_code` 统一（custom_exception_handler） |
| 前端枚举一致性 | types/asset.ts 8 键与 §3 契约逐字一致；outasset.ts 别名 re-export（DR-1）；分页 API 参数全 `page_size`；日期解析对齐 |
| SC-1 密钥硬编码 | 符合（生产强制 env + 弱密钥拒绝；命中均为测试夹具/环境变量引用） |
| SC-3 SQL 注入 | 符合（`.raw()`/`.extra()` 零命中；唯一 cursor.execute 为常量 `SELECT 1`；动态表名走 sql.Identifier 白名单） |
| SC-5/6 上传安全 | 不适用（全仓零上传接收面；10MB 上限配置已预置） |
| SC-7/8 依赖漏洞 | 符合（CI security-scan.yml fail-closed + 双豁免登记 2026-12-10 到期；本地 `npm audit --omit=dev` 实测 **0 vulnerabilities**；pip-audit 本地未装，以 CI 为权威口径） |
| 敏感日志/堆栈 | 符合（无 password/phone/token 原值入日志；500 响应通用文案，堆栈仅走 Sentry） |
| 认证授权 | JWT HS256 + 旋转/黑名单；AllowAny 7 处全有限流；对象级权限 IsSystemAdminOrSelf 合规 |
| DR-5/BR-4 规模 | **PASS**（护栏口径）：文件最大 491 逻辑行 < 500；函数 0 超限 |
| 重复/前端护栏 | **PASS**：check_duplicate_invariants 全绿；FR-6 composable 57 文件 / FR-8 store 32 / FR-5 .vue 122 全部 0 超限 |

---

## §二 问题台账

> 状态标注：待修（建议修复）/ 不采纳（附理由）。本 skill 不产生「已修复」状态。
> 回查命令统一为 `codegraph node <symbol>` 或 `codegraph callers <symbol>`。

| ID | 级别 | 类型 | file:line | symbol | 描述 | 修复建议 | 影响面 | 回查命令 |
|---|---|---|---|---|---|---|---|---|
| R-01 | P1 | 性能 N+1 | apps/usermanagement/selectors.py:454-485 | `_build_tree_node` | 部门树递归逐节点 ≈3 查询（children 过滤 :465 + parent 惰性 FK :479 + get_employee_count COUNT :484），`GET /departments/tree/` 为 3N 查询热点 | 一次全量 `select_related("parent")` + `annotate(Count(...))` 后内存组树 | 部门树接口（全角色高频读） | `codegraph callers _build_tree_node` |
| FE-01 | P2 | 资源泄漏+正确性 | vue-assetmanagement/src/utils/Image.ts:21-46 | v-lazy 指令 | IntersectionObserver 无 `unmounted` disconnect（列表翻页即泄漏）；mounted 闭包捕获旧 src，入视口时会**写回覆盖新值** | 补 unmounted disconnect；src 变更先 unobserve 再重建 | 全站图片懒加载 | `codegraph node Image` |
| FE-02 | P2 | 重复提交/幂等 | AssetContentDetails.vue:118-125、BrokenAssetDetails.vue:50-56、useAssetLifecycleActions.ts:81-108 | `removeBatch` | 批量删除无 `:loading`/in-flight 早退，连点叠加确认框并对已删编码重复发 batch_delete，产生 fail_items 误报；Contract/Damaged/User/Department Details 同模式 | 按钮 `:loading` + handler 首行早退，守卫收敛进 useAssetLifecycleActions（DR-1） | 全部 Details 批量删除入口 | `codegraph callers removeBatch` |
| FE-03 | P2 | 双真源/契约分歧 | useAssetStatus.ts:35-41、ScrapAssetView.vue:89-97 | 报废前置白名单 | 报废前置状态白名单两处独立实现（DR-1 风险）；且均漏 `repairing`，与后端 FSM（Rules §三 repairing→damaged 共边）及 Scrap 自身注释三方口径矛盾——repairing 资产前端无报废入口 | 白名单收敛 useAssetStatusChecks 单源；**先拍板** repairing 的 to_damaged 入口去留 | 报废入口可用性 + 三文件同步 | `codegraph node useAssetStatus` |
| R-04 | P2 | 竞态(读改写) | apps/assetmanagement/services/contract_service.py:255-288,369-392 | `add_payment_record`/`delete_payment` | `_recalc_paid_amounts` + `contract.save` 无行锁（update/transition/approve_payment 均走 get_contract_for_update，此处漏锁），并发付款最后写者胜 | 重算前改 `ContractSelector.get_contract_for_update` | 合同付款金额一致性 | `codegraph callers _recalc_paid_amounts` |
| R-05 | P2 | 幂等缺口 | contract_service.py:57-65,261-270 | `add_payment_record(_batch)` | 付款条目 uuid 每次新生成、无幂等键；重放产生重复付款并抬高 amount_paid（对比：批量合同/批量出库均有重放防护，唯付款面裸奔） | 请求级幂等键或内容去重，重放返回原结果 | 合同付款写入 | `codegraph node add_payment_record` |
| A-01 | P2 | 分层/DR-3 | apps/assetmanagement/views/out_asset_view.py:107 | `OutAssetViewSet.get_queryset` | View 层手写 ORM 状态过滤，与同方法 :103「View 不再手写 ORM 过滤链」声明自相矛盾（关键词过滤已下沉、状态过滤旁路） | 状态过滤下沉 `OutAssetSelector.apply_status_filter` | 外借列表查询 | `codegraph callers OutAssetSelector.apply_keyword_filter` |
| A-02 | P2 | 分层/BR-1 | waste_asset_view.py:150-157,203-205；recycle_asset_view.py:117-119；damaged_asset_view.py:110；hard_disk_sn_view.py:133,144；asset_view.py:211,442 | 各 get_queryset/统计 action | 6 个 View 内联 `.filter()`/.count()（日期区间/approval_status/SN/recordcode），查询条件未收敛 Selector | 逐项下沉对应 Selector，View 仅留参数透传 | 6 个视图查询面 | `codegraph files --filter apps/assetmanagement/views` |
| A-03 | P2 | 分层倒置 | apps/usermanagement/models.py:106-109 | `Department.save` | Model.save() 反向调用 Service 私有方法（跨层摸私有成员，模块级 import 会环故延迟导入），Model→Service 方向倒置 | 祖先缓存失效抽至 signals 或 utils | 部门缓存一致性 | `codegraph callers DepartmentService._invalidate_ancestors_cache` |
| A-04 | P2 | 循环依赖（带病运行） | apps/assetmanagement/audit.py:33 ↔ services/__init__.py:30 ↔ asset_service.py:14 | `AuditLogger`/`AssetService` | audit→services 包→asset_service→audit 入口次序敏感环，现以延迟导入规避（handlers.py:126-135 自证冷直连即 ImportError），任何顶层 import 顺序变动可再引爆 | audit 抽离为不依赖 services 包 `__init__` 的独立模块 | 全域审计日志入口 | `codegraph impact AuditLogger -d 3` |
| R-02 | P2 | 性能 N+1 | serializers/base_model_serializers.py:308-309 + selectors/hard_disk_sn_selector.py:19-21 | `HardDiskSNSerializer` | 列表每行惰性查 `asset_recordcode`，queryset 无 select_related → 每页 N 条多 N 查询 | 补 `select_related("asset_recordcode")` | 硬盘 SN 列表 | `codegraph callers get_queryset_for_user` |
| R-03 | P2 | 性能 N+1 | serializers/base_model_serializers.py:62 + selectors/asset_selector.py:430-431 | `AssetTypeSerializer` | 类型列表每行惰性查 parent（source="parent.type_code"），`get_all_asset_types` 无 select_related("parent") | 补 `select_related("parent")` | 资产类型下拉 | `codegraph callers get_all_asset_types` |
| R-06 | P3 | 竞态 | apps/assetmanagement/services/waste_asset_service.py:429-433 | `cancel_waste_asset` | 无 select_for_update（对比 cancel_recycle :168 有锁），并发双请求双份审计+双软删 | 加行锁并锁内复检 is_deleted | 报废取消 | `codegraph node cancel_waste_asset` |
| R-07 | P3 | 竞态/TOCTOU | contract_service.py:418-451 | `delete_contract` | 删前读取(:427)与 `exists_by_contract`(:444) 均无锁，并发 assign_asset 可挂上资产再被删合同 | get_contract_for_update，删前锁内复检 | 合同删除 | `codegraph node delete_contract` |
| R-08 | P3 | 死代码+潜伏 N+1 | apps/usermanagement/department_serializers.py:107-133 | `DepartmentTreeSerializer.get_children` | 递归逐节点查询且全仓无实例化调用（视图走 selector 树），日后启用即复刻 R-01 | 删除或与 selector 组树收敛（DR-1） | 无（死代码） | `codegraph callers DepartmentTreeSerializer` |
| SEC-01 | P3 | 令牌存储（已登记） | vue-assetmanagement/src/stores/auth.ts:100-105、utils/tokenObfuscator.ts:7-14 | bearer 通道 | XOR+Base64 混淆存 localStorage，XSS 下可还原；refresh 7 天窗口较长。已登记残余风险（[M-35]），Cookie 通道为主路径 | 维持现状可接受；可选缩短 refresh 或设备绑定 | 移动端通道 | `codegraph node tokenObfuscator` |
| SEC-02 | P3 | 敏感暴露（已登记） | apps/usermanagement/employee_serializers.py:43-48,77-80 | `employee_phone` | 全部登录用户可见全员手机号明文。业务确认口径（M-03/BF-165 通讯录检索），非实现缺陷，隐私面客观存在 | 后续按角色/数据范围分级或脱敏展示（三处同步） | 员工列表/详情/全局搜索 | `codegraph node EmployeeSerializer` |
| FE-04 | P3 | 死代码 | vue-assetmanagement/src/utils/Format.ts:291-298、api/asset.ts:222 | assetUsingStatusMapping | 整块注释掉的映射残留（含 idle/out_of_service 等非契约枚举）；asset.ts:222 注释列出不存在的状态值 | 删除注释块；注释改列 8 态契约枚举 | 无 | `codegraph node Format` |
| FE-05 | P3 | 单源偏离 | vue-assetmanagement/src/composables/useExportableAssets.ts:23 | `pageSize` | `ref(10)` 硬编码，未走 utils/pagination 的 DEFAULT_PAGE_SIZE 单源 | 改引常量 | 导出分页 | `codegraph node useExportableAssets` |
| DEP-01 | P3 | 死依赖 | vue-assetmanagement/package.json:31 | exceljs | **零引用**（src 无任何 import；vite.config.ts:212 仅为防御性 chunk 规则），约 1MB+ 运行时依赖进不了 chunk 但白占依赖树与 audit 面 | 移除依赖与 chunk 规则 | 构建体积/依赖面 | rg exceljs（已取证零 import） |
| DEP-02 | P3 | 死依赖 | vue-assetmanagement/package.json:33 | normalize.css | 零引用（全仓无 import） | 移除 | 依赖面 | rg normalize.css（已取证零 import） |
| A-05 | P3 | 文档卫生 | apps/assetmanagement/urls.py:116-144 | ViewSet 扩展示例 | docstring 示例演示违规模式：裸 dict Response 旁路信封 + asset.save() 直写绕过 FSM/Service，易被复制 | 示例改走 success_response + Service，或删除 | 无（文档） | `codegraph node urls` |

**不采纳（附理由）**：

| 条目 | 不采纳理由 |
|---|---|
| lodash-es 单点使用（useDebouncedSearch.ts） | 已装依赖已使用（梯级 5），重写 debounce 反而新增自维护代码；使用面收敛后再评估 |
| 批量操作逐条独立事务 + 操作日志逐条写 | fail_items 逐条隔离为既定设计取舍（backend 测试锚点覆盖），非缺陷 |

---

## §三 分域结论与修复建议（按优先级排序）

### 批次 1 — 性能与数据一致性（优先）
1. **R-01 部门树 N+1**（P1）：全量拉取 + annotate 组树，一次收敛 3N→1 查询。验证：`pytest tests -k department` + 慢查询日志比对；接口响应结构不变（契约不破坏）。
2. **R-04/R-05 合同付款竞态 + 幂等**（P2，同域合并）：`add_payment_record`/`delete_payment` 改 `get_contract_for_update`；付款重放加幂等键。验证：并发双请求集成测试 + 重放测试（CT-4 回归用例）。
3. **R-02/R-03 select_related 补齐**（P2，同型一次清）：两处 Selector 各一行，验证用 `assertNumQueries` 测试。

### 批次 2 — 前端正确性
4. **FE-01 v-lazy 泄漏 + src 回写覆盖**（P2）：补 unmounted disconnect + 重建 observer；src 覆盖是实际 bug，建议优先。验证：组件卸载后 observer 断言 + src 变更单测。
5. **FE-02 批量删除防连点**（P2）：守卫收敛进 `useAssetLifecycleActions` 单点，覆盖全部 Details 入口（同型一次清，避免零敲碎打）。验证：连点双击测试。
6. **FE-03 报废白名单**（P2，**先拍板**）：`repairing` 是否有 to_damaged 入口属状态机口径问题，须先与产品/后端确认（对齐 Rules §三后改单源）。

### 批次 3 — 分层治理
7. **A-01/A-02 查询下沉 Selector**（P2）：7 处 View 内联过滤逐项下沉（BR-1/DR-3），行为不变，护栏 `check_duplicate_invariants.py` 复核。
8. **A-03/A-04 依赖环治理**（P2）：Department.save 去 Service 依赖（signals/utils 化）；audit 模块去 services 包环。
9. **DEP-01/DEP-02 死依赖清理 + FE-04/FE-05/R-08/A-05 卫生项**（P3 打包一个原子提交）。

### 建议验证命令汇总
```bash
# 后端
python scripts/check_duplicate_invariants.py && python scripts/check_file_length_guard.py && python scripts/check_function_length_guard.py
pytest --cov=. --cov-fail-under=80 -v
pytest --cov=apps.assetmanagement.services --cov-fail-under=90 -v
# 前端
npm run type-check && npm run lint:ci && npm run format:check && npm run test:coverage
```

---

## §四 门禁实测（本次会话）

| 项 | 结果 | 口径 |
|---|---|---|
| BR-4 函数长度 | PASS（0 超限） | scripts/check_function_length_guard.py，逻辑行（LT-1） |
| DR-5 文件长度 | PASS（最大 491 行 = asset_lifecycle_mixin.py < 500） | scripts/check_file_length_guard.py --print |
| 重复代码护栏 G-0~G-8 | PASS | scripts/check_duplicate_invariants.py |
| 前端规模护栏 | PASS（FR-6 57 / FR-8 32 / FR-5 122 文件 0 超限） | scripts/check_frontend_invariants.py |
| 前端覆盖率（分层复算） | ts 93.37% / stores 96.82% / .vue 45.07%（stmt），三层均超阈值 80/90/43.4 | coverage-final.json 复算 + vitest.config.ts thresholds |
| 前端 vitest 门禁退出码 | 见 §五 补记 | CT-5/CT-7 复核 |
| 后端整体覆盖率 | 见 §五 补记 | pytest --cov，本地实测为讨论中间量，CI run 为权威（CT-7/M-21） |

> CT-7 口径声明：前端「声明版本」= package.json 范围 + package-lock 解析版本；本机实测数字仅作讨论中间量，权威覆盖率以 CI run 的 $GITHUB_STEP_SUMMARY 为准。

## §五 补记（后台验证结果）

（待两项后台验证完成后回填：前端 vitest 真实退出码、后端 pytest --cov 数字。）
