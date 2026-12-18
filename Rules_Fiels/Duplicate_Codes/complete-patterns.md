# 重复代码模式活账本（Living Ledger）
> **版本**：v2.9.90 | **最后更新**：2026-12-18 | **性质**：动态账本，取代 v1.0 静态清单
>
> 本账本为"重复代码/重复实现"问题的唯一事实来源。凡新增/关闭/降级条目，必须在此登记并附证据与验证命令。
>
> 四区导航：[已关闭](#a--已关闭closed) • [待修复](#b--待修复to-fix) • [降级/待决策](#c--降级downgraded待决策) • [待核查](#d--待核查to-verify)

---

## A — 已关闭（Closed）

> 关闭标准：原文涉及的重复实现已不存在，或已收敛为单一实现，并附"证据"与"验证命令"。

### A-1. 原 A-1~A-3（AssetStateValidator / RecyclePathSanitizer / AssetStatusValidator）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-13
- **证据**：原引用文件 `services/asset_management/state.py`、`models.py:validate_recycling_path/validate_status_transition` 均不存在；资产状态流转已收敛为单一实现 `apps/assetmanagement/state_machine/core.py::AssetFSM`。
- **验证命令**：`rg -n "validate_asset_status|validate_recycling_path|check_recycling_chain|validate_status_transition" asset_management_backend --glob "*.py"`（预期无命中）。
- **回滚风险**：若后续新增校验函数，须先索引 `state_machine/core.py`。

### A-2. 原 B-1/B-4（AssetSelector vs AssetQueryManager / filter_assets）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-13
- **证据**：`asset_query_managers.py`、`selectors.py`（聚合文件）已不存在；查询逻辑收敛至 `apps/assetmanagement/selectors/` 包（asset_selector / out_asset_selector / operation_log_selector / base_selector 等按模型拆分的独立模块；原聚合再导出壳 `outasset_selector.py` 已于 2026-10-30 删除，包外调用方统一经 `selectors/__init__.py` 入口）。
- **验证命令**：`rg -n "def filter_assets|class AssetQueryManager" asset_management_backend --glob "*.py"`（预期无命中）。

### A-3. 原 B-2/B-3（asset_get_by_id / user_get_by_id）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-13
- **证据**：`asset_management_service.py`、`user_management_service.py`、`users_selectors.py` 均不存在；改由 `services/` 包 + `selectors/` 包承接。

### A-4. 原 C-1/C-2（View 层重复业务逻辑）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-13
- **证据**：View 层已按五层架构仅做参数解析+调用 Service+返回 Response；领用/创建等业务逻辑仅在 Service 层单一实现。
- **验证命令**：抽查任一 view，业务逻辑均通过 `services.` 或 Selector 委托。

### A-5. 原 D-1（ValidationError 多次手动抛出）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-13
- **证据**：同类错误统一走 `AppValidationError`/`BusinessError` 体系；多个 `raise` 点属正常防御式编程，非重复实现。

### A-6. 原 F-1（asset-table-create-dialog 巨型组件）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-13
- **证据**：`components/AssetTable/CreateDialog.vue` 不存在。
- **后续约束**：DR-5 文件规模红线（≤500 行）对新组件继续生效。

### A-7. 操作日志查询三处实现（本次修复）
- **状态**：✅ 已关闭（本次已修复） | 关闭日期：2026-08-13
- **修复内容**：
  - `services/operation_log_service.py::OperationLogQueryService` 全部 8 个查询方法改为委托 `OperationLogSelector`（唯一实现），View→Service→Selector 三层调用链。
  - `models/operation_log.py` 删除 `AssetOperationLogManager` 4 个无调用方方法及类，`objects` 还原为标准 `models.Manager()`。
- **证据**：`rg -n "AssetOperationLogManager" asset_management_backend --glob "*.py"` 仅剩 `models.py:1414` 注释行。
- **验证命令**：`pytest apps/assetmanagement/tests/test_operation_log_service.py apps/assetmanagement/tests/test_operation_log.py -q`（44 passed）；`ruff check apps/assetmanagement/services/operation_log_service.py apps/assetmanagement/models/operation_log.py`（通过）。

### A-8. 前端资产状态映射字面量重复（本次修复）
- **状态**：✅ 已关闭（本次已修复） | 关闭日期：2026-08-13
- **修复内容**：`src/utils/Format.ts::assetCurrentStatusMapping` 由字面量表改为从 `statusMapping.ts::ASSET_STATUS_MAP` 派生（`Object.fromEntries(Object.entries(ASSET_STATUS_MAP).map(...))`），标签值完全等价，消除 8 个重复字面量。`getAssetStatusText` 保留可空包装（返回 `'未知'`）。
- **已知行为差异**：派生映射继承 `ASSET_STATUS_MAP` 的键序（`在库/在用/已回收待发放/...`），与旧字面量顺序相比 `在用` 与 `已回收待发放` 互换，影响 `useAssetListConfig.ts` 过滤下拉的选项顺序（纯外观，非契约）。
- **验证命令**：`npm run type-check`、`npx vitest run src/utils/__tests__/Format.spec.ts`（75 passed）、`npx eslint src/utils/Format.ts`。

### A-9. 前端资产状态回退行为统一（C-1 决策落地，本次修复）
- **状态**：✅ 已关闭（本次已修复） | 关闭日期：2026-08-13
- **决策（用户批准）**：未知状态回退**原始值**；空值（null/undefined/''）统一回退 `'未知'`。
- **修复内容**：
  - `Format.ts::getAssetStatusText` 回退由 `'未知'` 改为原始值，并委托 `statusMapping.getAssetStatusText`（DR-1 收敛为单一实现，消除函数体重复）。
  - `BasicAssetDetails.vue` 删除本地第三处实现（原回退 `'未知状态'`），改为委托 `Format.getAssetStatusText`；原 null 回退 `'未知状态'` 统一为 `'未知'`。
  - `Format.spec.ts` 同步断言（CT-4）。
- **验证命令**：`npx vitest run src/utils/__tests__/Format.spec.ts`、`npm run type-check`。

### A-10. Selector 死方法簇×7 + 专属测试（F-6）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-24 | commit b5091d5
- **修复内容**：删除 `out_asset_selector.py` 5 个死方法 + `recycle_asset_selector.py` 2 个死方法 + 对应 5 个专属测试方法。净减 102 行。
- **验证命令**：`ruff check apps/assetmanagement/selectors/` + `pytest apps/assetmanagement/tests/ -q`

### A-11. dashboard STATUS_LABELS 硬编码字典（F-3）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-24 | commit 9b15833
- **修复内容**：`dashboard_selector.py` 中 `STATUS_LABELS` 硬编码 dict 替换为 `Asset.ASSET_STATUS_CHOICES`（验证 14 项完全匹配，零填充语义保持）。净减 10 行。
- **验证命令**：`ruff check apps/assetmanagement/selectors/dashboard_selector.py`

### A-12. 审计适配器 exc_info 漂移（F-2 附带）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-24 | commit a7fb4ca
- **修复内容**：department adapter 3 处 + role adapter 3 处 `exc_info=True` 漂移修复（原 exc_info 条件分支在 `except Exception` 之后，永远不会执行）。合并入 F-2 safe_audit_log 提交。
- **验证命令**：`ruff check apps/usermanagement/audit_adapter.py apps/usermanagement/role_audit_adapter.py`

### A-13. 手写批量创建循环×3 → batch_execute（F-1）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-24 | commit 7439ed7
- **修复内容**：`storage_service.batch_create_storage`、`contract_service.batch_create_contract`、`asset_type_service.batch_create_asset_type` 三处手写循环收敛至 `BatchOperationMixin.batch_execute`。净减 81 行。
- **行为等价**：deepcopy 保留在闭包内，error_code BATCH_SIZE_EXCEEDED 不变，新增 `_normalize_input_data` 防御（B-8）。
- **例外**：F-5（unregisteredasset batch_create）因 7 处行为差异暂不收敛，已登记 D-1。
- **验证命令**：`pytest apps/assetmanagement/tests/ -q`

### A-14. exception_handler IntegrityError + View try/except 清理（F-7）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-24 | commit 0aa99f9
- **修复内容**：
  - `core/exception_handler.py` 新增 `IntegrityError → 400` 映射（unique/foreign_key/not_null/check），消除 IntegrityError 暴露为 500。
  - `views.py` 删除 3 处冗余 `try/except AppValidationError`（DRF handler 已转为 400）+ 1 处残留 debug `print`。
  - 保留 13 处有 `except Exception` fallback 的块（删除会变 500）+ 19 处 DoesNotExist/ValueError 块。
- **净变化**：+13 行（exception_handler）-17 行（views.py）
- **验证命令**：`mypy . --config-file pyproject.toml` + `ruff check core/exception_handler.py apps/assetmanagement/views.py`

### A-16. Python 依赖清单双份维护（pyproject.toml vs requirements/base.txt）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-26 | 来源：H-1 上线七维审查整改
- **判定**：同一组运行时依赖在两处声明且版本漂移 6 处（Django 6.0.5 vs 5.2.17-LTS、pillow 11.3.0 vs 12.3.0、requests 2.32.5 vs 2.33.0、PyJWT 2.10.1 vs 2.13.0、drf-spectacular 0.28 vs 0.29、sidecar 2025.1.24 vs 2026.4.14），另缺失 channels/daphne/channels-redis/redis/prometheus-client/sentry-sdk/urllib3/chardet 共 8 包。
- **修复内容**：删除 pyproject.toml `[project] dependencies` 整块（原位注明唯一事实源为 requirements/base.txt）；classifiers 由 `Framework :: Django :: 6.0` 修正为 `:: 5.2`。requirements/base.txt 成为唯一事实源（DR-1）。
- **证据**：Dockerfile 与全部 CI workflow 均从 requirements/*.txt 安装，全仓无 `pip install -e .` 使用方。
- **验证命令**：`python -c "import tomllib; tomllib.load(open('pyproject.toml','rb'))"`（解析通过）；`pip install -e . --dry-run`（仅安装项目自身元数据）；`python -m ruff check .`（通过）。
- **回滚风险**：若未来恢复 pip install -e . 用法，须先恢复 dependencies 并与 base.txt 逐项核对版本。
- **A-16 变更 (2026-09-13)**：根级决策将 base.txt 的 Django 钉版由 5.2.17-LTS **升至 6.0.5**，对齐方向为"锁文件匹配实际运行环境"而非降级环境。依据：本地 `.venv` 长期运行 Django 6.0.5（assetmanagement 迁移 0021/0022 于 2026-09-12 由其生成）；根 README、CheckReport.md、backend-business-rules 均标注 Django 6.0/6.0.5；dev.txt 钉 django-stubs==6.1.0（Django 6.x 时代 stub），升版后 mypy 门禁与镜像自洽。本变更**推翻**此条目原 5.2.17 判定（原判定语境为 pyproject.toml vs base.txt 的双份清单新旧之争），现明确 base.txt 仍为唯一事实源（DR-1），仅版本值更新。注意：6.0 为功能版本非 LTS，如需 LTS 支持应待 6.2 LTS 发布后另行评估。决策留痕，防止再次回退。
- **A-16 变更 (2026-09-30，BF-067 §三-6)**：钉版方向**不变**（仍为"锁文件匹配实际运行环境"），本次仅在安全修复线内推进版本值，与 BF-067 无关的依赖一律不动。后端升 Django 6.0.5→**6.0.8**、DRF 3.16.0→**3.17.2**、PyJWT 2.14.0→**2.15.1**、urllib3→**2.8.0**；前端 `package.json` axios `^1.11.0`→**`^1.20.0`**（lockfile 解析版本 1.19.0→1.20.0），vitest 三件套 → 4.1.11、`overrides.qs` → `^6.16.0`。**两次踩坑留痕**：① 误钉 `Django==6.0.9`——docs.djangoproject.com 6.0 发布索引页列有该版本，但 PyPI 无此发行版（`/pypi/Django/6.0.9/json` 返回 404），导致 CI 四个 job 安装步骤全红；查版本存在性**一律以 PyPI 为准，勿以文档索引页为据**。② 误钉"当时最新"的 `PyJWT==2.14.0`——latest 不等于修复线终点，升版后 pip-audit 仍报高危（GHSA-ffc3-869f-jxw9 crit 等），须升到 advisory 声明的修复版本为止（本次为 2.15.1）。**钉版前先读 advisory 的修复版本号，再取 PyPI 上不低于该修复线的最新补丁**。另：axios 的 7 条高危 advisory（范围 1.0.0-1.19.0）是在同一 lockfile 已通过 node-audit 之后才进入 npm advisory DB 的，属 DB 时序问题而非回归，判定须以"重新跑 audit"为准。证据见 `docs/BugFixed/Bug修复活账本.md` BF-067 §三-6。

### A-15. BatchDeleteValidationMixin 收敛 validate_ids×11（F-4）
- **状态**：✅ 已关闭 | 关闭日期：2026-08-24 | commit 2022814 | **②b 框架代谢见下（v2.9.41）**
- **修复内容**：新增 `core/batch_mixins.py::BatchDeleteValidationMixin`，替换 11 个 BatchDeleteSerializer 中完全相同的 `validate_ids`。净减 47 行。
- **迭代补充（②b 批次，v2.9.41）**：11 个存量子类的逐类 `ids` 声明 + 逐类 `MAX_BATCH_SIZE = DEFAULT_MAX_BATCH_SIZE` 行继续构成同类重复 → 新增 `core/batch_mixins.py::BaseBatchDeleteSerializer`（`BatchDeleteValidationMixin` + 通用 `ids` 字段 + 常量类属性，类行 `# type: ignore[type-arg]` 上移至基类一次）作为删除序列化器唯一基类；11 存量（Contract/Storage/AssetType/Broken(新建)/Damaged/Recycle/Out/Department/Employee → batch_serializers 中 Contract/Storage/AssetType/Broken/Lost/Found + damaged/recycle/out/department/employee）改为继承并**仅保留各自带 help_text 的 `ids` 行**（OpenAPI 描述零回归），逐类 MAX 行与 `type: ignore[type-arg]` 全部删除（外部零引用，`rg "type: ignore\[type-arg\]" apps | rg batch_delete` = 0）。骨架同时接管生命周期三视图集 `batch_delete` 入参校验（弃手写 `if not ids` 400，空列表与全仓其余端点一致返回 200 0/0，新增重复项/超限校验）。净减 14 行（12 类 MAX 行 + 删除序列化器类签名冗余）。
- **validate_items 不收敛**：每个模块唯一性字段不同（contract_code/storage_code/type_code/asset_code/employee_jobcode/department_code），不适合统一 mixin。
- **验证命令**：`mypy . --config-file pyproject.toml` + `pytest apps/ -q`

### A-17. 前端批量导入模板导出收敛 handleExportTemplate×8 → downloadExcelTemplate（审计第 7 项）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-09 | 本次修复
- **修复内容**：
  - 8 个批导入组件（Asset/AssetType/Contract/OutAsset/Storage/Unregistered/Damaged/Department）的模板导出统一收敛至 `src/utils/batchImport/templateExport.ts::downloadExcelTemplate`，删除各组件的内联 ExcelJS 实现（各 ~30-40 行 → ~10 行数据声明）。
  - 删除重复工具 `src/utils/exportImportTemplate.ts`（与 templateExport.ts 近同构的第二个实现，DR-1 内部双实现违规），Storage 由 exportImportTemplate 迁移至 downloadExcelTemplate。
  - 相关组件清理孤儿 `import ExcelJS from 'exceljs'` 与 `InfoFilled` 未使用引用。
- **证据**：`rg -n "new ExcelJS.Workbook" src/components/componentsdetails/detils --glob "*.vue"`（批导入组件 0 命中；UserBatchImport 除外，见 B-9）。
- **验证命令**：`npm run type-check` + `npm run lint` + `npm run format:check`（通过）；`npx vitest run src/utils/__tests__/batchImportHelpers.spec.ts`（通过）。
- **回滚风险**：若新增批导入组件，模板导出必须复用 `downloadExcelTemplate`。

### A-18. 前端分页 page-sizes 字面量收敛 → PAGE_SIZE_OPTIONS（审计第 9 项）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-09 | 本次修复
- **修复内容**：`[10, 20, 50]` 字面量在 5 个文件（ContactsView/AuthUserManage/RoleManage/NotificationList/DepartmentEmployeeList）重复，新建 `src/utils/pagination.ts::PAGE_SIZE_OPTIONS` 单一来源，全部改引用。
- **范围说明**：CommonList 默认 `[20,50,100,200,500]` 是另一组分档，**不属于**本收敛目标，保持不变。
- **验证命令**：`rg -n "page-sizes" src`（无 `[10, 20, 50]` 字面量）；`npx vitest run src/utils/__tests__/pagination.spec.ts`（3 passed）。

### A-19. 残留裸查询治理（B12 收尾，本次修复）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-18 | 本次修复
- **修复内容**：
  1. **三处删除守卫收敛**：`storage_service.py:96` / `contract_service.py:206-209` / `asset_type_service.py:135` 的 `Asset.objects.filter(..., is_deleted=False).exists()` 裸查询全部收敛至 `AssetSelector.exists_by_storage / exists_by_contract / exists_by_asset_type`（新增 3 个 staticmethod，docstring 豁免清单 #7/8/9，与 `exists_by_code` 同类的全局主数据删除守卫豁免）。同时清理孤儿 import（storage/asset_type 顶层去 `Asset`，contract 删除函数内局部 `import Asset`）。
  2. **死方法删除**：`waste_asset_selector.py` / `damaged_asset_selector.py` 各删 `get_asset_recordcode_by_asset_code`（A-10 同型死方法）+ 对应 4 个测试方法。净删 ~40 行。
- **行为等价**：替换谓词逐字节一致（同一 FK 字段 + is_deleted=False），HAS_RELATED_ASSETS 错误码与文案未变。
- **验证命令**：`rg -n "get_asset_recordcode_by_asset_code" asset_management_backend --glob "*.py"`（预期 0 命中）；`pytest apps/assetmanagement/tests/ -q` 全量 1155 passed；Service 覆盖率 93.06%（≥90）；整体覆盖率 81.61%（≥80）。

### A-20. AC-61 审计断链：回收二次 FSM 转换裸奔（用户审计项"B7"）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-18 | 本次修复
- **编号说明**：用户审计项编号"B7"与既有闸板条目 **B-7（throttles 登录名三重复制）** 重号，为保持活账本 ID 唯一，本项目登记为 A-20，原文案引以「用户审计项 B7」。约：非重复代码复制问题，属 AC-61 全链路审计缺口（可观测性违规）。
- **诊断**：`apps/assetmanagement/services/recycle_asset_service.py` `create_recycle_asset` 的 broken/lost 分支先 `_do_recycle_asset_update`（内含第一次转换 recycle→recycled_pending + `log_asset_recycle` 审计），随后 `AssetFSM.mark_broken/mark_lost`（recycled_pending→broken/lost）与 `asset.save()` 之间**无任何 log_state_change**，仅创建 BrokenAsset/LostAsset 收尾——二次状态跳变（伴随 broken_reason/lost_reason）不可追溯。同域先例：`cancel_recycle`（:296）、repair（:93/:209/:253）、damaged（4 处）、asset_service（:378）、out_asset_service（:294）均每转换一记。
- **修复内容**：broken/lost 分支 `asset.save(update_fields=["asset_current_status"])` 之后、子记录创建之前，各插入 `AuditLogger.log_state_change(asset=asset, from_state=RECYCLED_PENDING, to_state=BROKEN/LOST, trigger="recycle_mark_broken"/"recycle_mark_lost", operator_jobcode=operator_jobcode or fallback_jobcode, operator_name=operator_name or "")`；operator 回退逻辑与 `_do_recycle_asset_update` 完全一致（存量先例复用）；normal 分支不动。零新增 import；枚举成员名与 `mark_broken/mark_lost` 内部写入值一致（AssetState.BROKEN/LOST.value）。
- **CT-1 补全**：该路径此前**零测试覆盖**（全 tests 目录 grep `is_broken|is_lost` = 无命中），本次新增 `test_recycle_asset_service.py::TestRecycleWithBrokenLostMarks` 3 条用例（broken 审计 / lost 审计 / normal 反向回归护栏：断言 normal 路径不得泄漏 broken/lost 触发日志）。
- **验证命令**：`pytest apps/assetmanagement/tests/test_recycle_asset_service.py -q`（19 passed +3）；rec交叉向 32 passed；全量 1165 passed、整体覆盖率 81.73%（≥80）；app 级 mypy strict 26 条存量不变、recycle_asset_service 零新增；ruff 改动 2 文件 0 错误。

### A-21. asset_service 单条/批量删除守卫重复 + 批量删除框架手写（审查报告 #9）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-20 | 本次修复
- **判定**：克隆。`delete_asset` 与 `batch_delete_asset` 逐条重复「状态非在库 / 出库记录 / 待报废记录 / 审计+软删除」4 步；且 `batch_delete_asset` 手写 BATCH_SIZE 前置校验 + 循环 + AppValidationError 收集 + 兜底 INTERNAL_ERROR + 结果 dict 组装，与 `core/batch_mixins.py::batch_delete_execute` 重复——B-5 已收敛其余 6 服务（asset_type/contract/storage/out_asset/recycle），唯独漏了 asset。
- **位置**：`apps/assetmanagement/services/asset_service.py`（修复前 `delete_asset:217-242` / `batch_delete_asset:273-347`；审查报告原述 `IN_USE vs ASSET_IN_USE` 有误，真实分叉为 `ASSET_HAS_OUTASSET` vs `HAS_OUTASSET_RECORDS`）。
- **修复内容**：新增 `_delete_guarded`（守卫 + 审计 + `asset.delete()` 的唯一实现，DR-1）；`delete_asset` 复用之；`batch_delete_asset` 收敛至 `BatchOperationMixin.batch_delete_execute`（闭包 `_delete_one` 保留 B12 NOT_FOUND 映射，守卫调用置于 try 之外防误映射）；错误码分叉 `HAS_OUTASSET_RECORDS` 统一为 `ASSET_HAS_OUTASSET`。净减约 50 行。
- **行为等价**：响应结构（total/success_count/fail_count/success_ids/fail_items）与守卫顺序不变；BATCH_SIZE_EXCEEDED 同码同文案；唯一对外值变化为批量出库 fail_items 的 error_code 与 error_message（前端不消费 error_code，G-4 无需注册）。
- **CT-4 护栏**：新增 3 用例（批量出库失败码统一 / 混合逐条独立 / TOCTOU 锁内不可见归入 NOT_FOUND）。
- **验证命令**：`pytest apps --cov=apps --cov-fail-under=80 -q`（972 passed，整体 84.16%）；`rg -n "HAS_OUTASSET_RECORDS" apps core --glob "*.py"`（预期 0）；`python scripts/check_duplicate_invariants.py`（PASS）；Service 层覆盖率 95.00%。

### A-22. damaged_asset_service 三处手写「过滤+判空+加锁」绕过 Selector（审查报告 #10）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-20 | 本次修复
- **判定**：克隆 + 孤儿抽象。approve/reject/cancel 三处逐字重复「`filter(asset_recordcode__recordcode=…, is_deleted=False).first()` → 判空抛 `DAMAGED_ASSET_NOT_FOUND` → `select_for_update().get(pk=…)` 重取加锁」；仓库已有的 `DamagedAssetSelector.get_asset_recordcode_for_update` 全仓 0 调用方（含测试）。
- **位置**：`apps/assetmanagement/services/damaged_asset_service.py`（修复前 `:138-147 / :213-221 / :277-285`）；被绕过的抽象在 `apps/assetmanagement/selectors/damaged_asset_selector.py`。
- **前置缺陷（本次一并修复）**：该 Selector 自身不可用——`DamagedAsset.objects.with_asset_details().select_for_update()` 中 `with_asset_details()` 对可空 `asset_recordcode`（OneToOneField null=True）与 `approver` 生成 LEFT OUTER JOIN，PostgreSQL 抛 `NotSupportedError: FOR UPDATE ... nullable side of an outer join`。因从未被调用故此前未暴露。
- **修复内容**：Selector 去掉 `with_asset_details()`（单查询仅锁主表），并加注释禁止叠加 `select_related`；三处调用点改为 `try: damaged_asset = DamagedAssetSelector.get_asset_recordcode_for_update(...) except DamagedAsset.DoesNotExist: raise AppValidationError(..., "DAMAGED_ASSET_NOT_FOUND") from None`。
- **行为等价**：错误码/detail/响应结构/方法签名全保留；原「检查→加锁」两步间的 TOCTOU 窗口被消除（更严）。
- **CT-4 护栏**：复用既有 `TestDamagedAssetSelector` 新增 3 用例（命中加锁实例 / 缺失 `DoesNotExist` / 软删等同不存在）。
- **验证命令**：`pytest apps --cov=apps --cov-fail-under=80 -q`（975 passed，整体 84.17%）；`rg -n "asset_recordcode__recordcode=" apps/assetmanagement/services --glob "*.py"`（预期 0）；先红证据：修复前 3 failed（`NotSupportedError`）。

### A-23. usermanagement 同名模块 `services.py` 以包遮蔽成为影子死代码（审查报告 #11）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-20 | 本次修复
- **判定**：死代码 + 克隆（DR-1，B-11 应用级同型）。`apps/usermanagement/services.py`（277 行）与同名 `services/` 包并存，各实现一套 `EmployeeService`/`DepartmentService`；实测 `FileFinder.find_spec('services')` → 包 `__init__.py`、`is_package=True`，包优先解析，`.py` 版永不参与生产导入（`__pycache__/services.cpython-313.pyc` 为历史编译残留）。
- **靶点修正**：影子**可正常导入**——`core/exceptions.py:72` 定义 `BusinessLogicError`，`:119` 定义 `ValidationError = AppValidationError` 别名，故死因纯系包优先解析，而非引用缺失异常类；另 `services.py:527/182/391-418` 等旧行号属更老 527 行版本快照，早已失效。
- **位置**：`apps/usermanagement/services.py` + `__pycache__/services.cpython-313.pyc`（均已删除）；权威实现为 `apps/usermanagement/services/` 包内 4 文件。
- **修复内容**：删除影子 `services.py` 与其编译产物；包内 4 个 service 及既有未提交改动不动。方法清单 diff 留证：影子 EmployeeService={create_employee, change_employee_status}、DepartmentService={create_department, move_department, _update_children_level, _get_max_child_depth, batch_update_sort_order} 均为包版子集，零独有逻辑；`_update_children_level` 包版以 `_update_children_paths_and_levels`（含 path 维护）增强替代。
- **行为等价**：10 个 import 落点（5 生产：employee_view/employee_auth_mixin/department_view/role_view/my_permissions_view + 5 测试）全落包，删前删后导入解析一致（皆为包），删除仅移除不可达代码，契约零变化。
- **验证命令**：`pytest apps/usermanagement -q`（99 passed，基线 99）；`ruff check apps/usermanagement`（0→0 `All checks passed!`）；`mypy apps/usermanagement --strict`（仅存量 `models.py:122`，零新增）；`python manage.py check`（no issues）。

### A-24. 【关闭 2026-09-21】mark_asset_broken / mark_asset_lost 状态流转双胞胎（原 B-23，C10 统一）
- **判定**：克隆（DR-1 风险面）。`asset_lifecycle_mixin.py` 标记损坏与标记遗失两方法逐段同构：`select_for_update` 取资产 + `ensure_asset_visible`（BEQ-02 行级隔离）+ 终态幂等分支（已有记录返回/补建）+ FSM 转换（`InvalidTransitionError`→`INVALID_STATE_TRANSITION`）+ `save(update_fields=...)` + 子记录 create + `refresh_from_db()`（DateField 序列化修正）+ `AssetOperationLog` + 文案/返回值。
- **位置**：`apps/assetmanagement/services/asset_lifecycle_mixin.py:26`（`mark_asset_broken`，60 行）vs `:89`（`mark_asset_lost`，63 行，BR-4 B3 台账第 4 行，52 逻辑行）。
- **六处差异**：① 目标状态枚举 `BROKEN`/`LOST`；② 子记录模型 `BrokenAsset`/`LostAsset`；③ FSM 方法 `AssetFSM.mark_broken`/`mark_lost`；④ `AssetOperationLog.OperationType.BROKEN/LOST`；⑤ 文案前缀「已损坏」/「已遗失」；⑥ lost 独有可选参数 `last_known_location` + `lost_description`（broken 为 `broken_reason` + `broken_description`）。
- **关闭手段（C10，2026-09-21 落地）**：抽模块级 `_run_lifecycle_transition`（:22-77，47 逻辑行）收敛幂等分支/FSM/子记录/审计全流程，`mark_asset_broken`（21 行）与 `mark_asset_lost`（26 行）降为差异化参数薄封装（六处差异经 `target_status`/`fsm_method`/`record_model`/`record_kwargs`/`operation_type`/`audit_description` 注入）；保留 `AssetOperationLog.objects.create` 原调用（不走 AuditLogger，行为不变）；闭包注解 :316/:340 修正 `-> BrokenAsset`/`-> LostAsset`；mypy 26→24 目标达成（新增 no-any-return 经 `cast` 消除）。
- **状态**：✅ 已关闭（2026-09-21，C10）。
- **验证命令**：`pytest apps/assetmanagement/tests/test_asset_lifecycle.py apps/assetmanagement/tests/test_state_machine.py -q`（78 passed，lost 幂等 :99 锚 + FSM :130 锚原样通过）；`python scripts/check_function_length_guard.py`（PASS 0/0，台账 B3 同提交移除）。

### A-25. 【关闭 2026-09-21】unregisteredasset 审计留痕 try/except×4（原 B-22，C10 收尾①收敛）
- **判定**：同构重复（DR-1 风险面）。未登记资产业务四类写操作（create/update/approve/delete）各自包裹逐字同构的「审计留痕块」：延迟导入 `UnregisteredAssetAuditAdapter` + `try/except Exception` + `logger.warning(f"审计日志记录失败(<op>): {e}", exc_info=True)` + `【P2-10 修复】` 注释。
- **位置**：`apps/unregisteredasset/services.py` —— `_log_create_audit`(:88-100)、`_log_update_audit`(:112-132)、`_log_approve_audit`(:184-204)、`delete_unregistered` 内联(:442-451)。
- **收敛进展（2026-09-21，C4）**：create/update/approve 三处已提升为模块级 `_log_*_audit` helper（重复面由"散落业务方法内"缩小为"独立 helper 间"）；`delete_unregistered` 内联块未处理，仍逐字同构。三 helper 主体仍互为镜像（仅 audit 方法名 + 文案前缀不同）。
- **关闭手段（2026-09-21，C10 收尾①）**：新增模块级 `_safe_call_audit(operation, *args, **kwargs)`（:89，唯一 try/except + `getattr(UnregisteredAssetAuditAdapter, f"log_{operation}")` 分派 + 唯一 `审计日志记录失败` 文案）；三既有 helper 改为薄委托，`delete_unregistered` 内联块替换为直接调用 `_safe_call_audit("delete", ...)`。行为等价：延迟导入/异常吞并/文案逐字（operation 前缀相同）。
- **状态**：✅ 已关闭（2026-09-21）。
- **验证命令**（收敛后）：`rg -n "审计日志记录失败" apps/unregisteredasset/services.py`（仅 :96 `_safe_call_audit` 内 1 处）；`pytest apps/unregisteredasset -q --create-db`（86 passed 零回归）；`python scripts/check_function_length_guard.py`（PASS 0/0）；`ruff check` clean；`mypy` 目标文件 0 新增。

### A-26. 前端 10 处 XxxBatchCreateResult 接口骨架复制（审查报告 #24，DR-1/DR-4）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-21 | 本次修复
- **判定**：克隆（DR-1）+ 工具函数散落（DR-4）。10 处 `XxxBatchCreateResult` 接口（api/7 处内联 + types/3 处）逐字重复相同骨架（total/success_count/fail_count/success_items: T[]/fail_items: Array<{index/error_code/error_message/input_data: F/row_number?}>），仅 success_items 元素类型与 input_data 类型不同。
- **位置**：
  - api/asset.ts:44 `AssetBatchCreateResult`（AssetDetail, AssetCreateForm）
  - api/assetType.ts:29 `AssetTypeBatchCreateResult`（AssetType, AssetTypeCreateForm）
  - api/contract.ts:31 `ContractBatchCreateResult`（Contract, ContractCreateForm）
  - api/department.ts:36 `DepartmentBatchCreateResult`（Department, DepartmentCreateForm）
  - api/outAsset.ts:32 `OutAssetBatchCreateResult`（OutAssetDetail, OutAssetCreateForm）
  - api/storage.ts:30 `StorageBatchCreateResult`（Storage, StorageCreateForm）
  - api/user.ts:34 `EmployeeBatchCreateResult`（EmployeeExtended, EmployeeCreateForm）
  - types/brokenasset.ts:76 `BrokenAssetBatchCreateResult`（BrokenAssetExtended, Record<string, unknown>）
  - types/lostasset.ts:167 `LostAssetBatchCreateResult`（LostAssetExtended, LostAssetBatchItem）
  - types/recycleasset.ts:180 `RecycleAssetBatchCreateResult`（RecycleAssetExtended, RecycleAssetBatchItem）
- **收敛先例**：`BatchDeleteResult` 已由各 api 文件统一从 `@/stores/createEntityStore` 引入（单一定义）。
- **修复内容**：`src/types/common.ts` 新增 `BatchCreateFailItem<F = unknown>` + `BatchCreateResult<T, F = unknown>` 泛型基类型；10 处 interface 改为 type 别名（`export type XxxBatchCreateResult = BatchCreateResult<T, F>`）；7 个 api 文件新增 `import type { BatchCreateResult } from '@/types/common'`；3 个 types 文件追加 BatchCreateResult 到已有 common 导入。
- **行为等价**：零运行时变更（纯类型层）；消费方零改动（同名导出）；契约无变化。
- **验证命令**：`npm run type-check`（0 错误）；`npx vitest run src/stores/__tests__ src/api/__tests__`（59 文件 774 测试通过）；`npm run lint`（通过）；`rg -c "export interface.*BatchCreateResult" src/api src/types --glob "*.ts" --glob "!*.d.ts"`（预期仅 common.ts 1 处）。

### A-27. 前端双分页响应类型并存（`ListResponse` vs `PaginatedResponse`，审查报告 #25，DR-1）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-21 | 本次修复
- **判定**：克隆（DR-1）。`stores/entityStoreTypes.ts` 的 `ListResponse<T>`（count/results/total_pages?/page?/page_size?）与 `types/common.ts` 的 `PaginatedResponse<T>`（DRF 契约全字段：count/next/previous/results/total_pages/page/page_size）各自独立定义分页形状，且 18 个 store 在 `getList` 中手工把 `response.next`/`response.previous` 逐字段搬进映射对象，形成第二套「事实上的分页形状」。
- **位置**：
  - `src/stores/entityStoreTypes.ts:63` `ListResponse<T>`（旧为独立 interface，现为派生别名）
  - `src/types/assettype.ts:98` `AssetTypeListResponse`
  - `src/types/contract.ts:217` `ContractListResponse`（另含死类型 `ContractListResponseOld`）
  - `src/types/department.ts:113` `DepartmentListResponse`（另含注释版 `DepartmentListResponseOld`）
  - `src/types/user.ts:155` `EmployeeListResponse`（另含注释版 `EmployeeListResponseOld`）
  - `src/types/storage.ts:136` `StorageResponse`
  - 18 个 `src/stores/*Store.ts` 的 `getList` 映射（authUser/assetType/damagedAsset/brokenAsset/department/contract/harddiskSn/lostAsset/foundAsset/operationLog/outAsset/storage/role/waste/user/recycle/repair/unregistered）
- **修复内容**：① `entityStoreTypes.ts` 的 `ListResponse<T>` 改为 `PaginatedResponse<T>` 派生别名 —— `Pick<PaginatedResponse<T>, 'count' | 'results'> & Partial<Pick<PaginatedResponse<T>, 'next' | 'previous' | 'total_pages' | 'page' | 'page_size'>>`（`count`/`results` 必填，其余可选以兼容旧消费方），新增 `import type { PaginatedResponse } from '@/types/common'`；② 5 处领域手写接口改为 `export type Xxx = PaginatedResponse<T>` 别名（保留原导出名，消费方零改动）；③ 删除 18 个 store 中冗余的 `next: response.next,` / `previous: response.previous,`（各 2 行，共 36 行）；④ 删除旧兼容死类型 `ContractListResponseOld` 与注释版 `EmployeeListResponseOld`/`DepartmentListResponseOld`。
- **行为等价**：零运行时变更（纯类型层 + 删除无读取方的死键）。`createEntityStore` 工厂仅消费 `count`/`results`/`total_pages`/`page`/`page_size`；全仓无任何代码读取该映射对象的 `next`/`previous`（`rg` 仅命中 `Map.keys().next()`，非分页语义）。
- **测试豁免说明**：`vue-assetmanagement/tsconfig.app.json` 的 `exclude` 含 `src/**/__tests__/*`，spec fixture 缺 `total_pages`/`page`/`page_size` 不参与 `type-check`（既有项目设计，vitest 走 esbuild 不做类型检查），故严格化后的领域类型未对测试 mock 产生编译期约束。
- **验证命令**：`npm run type-check`（0 错误）；`npx vitest run src/stores/__tests__`（32 文件 495 测试通过）；全量 `npm test`（135 文件 1912 测试通过）；`npm run lint` / `npm run format:check`（通过）；`rg "next: response\.next|previous: response\.previous" vue-assetmanagement/src/stores`（预期 0 命中）；`rg "ContractListResponseOld|EmployeeListResponseOld|DepartmentListResponseOld" vue-assetmanagement/src --glob "!__tests__"`（预期 0 命中）。
- **回滚风险**：`PaginatedResponse` 若未来放宽 `next`/`previous` 必填性，需同步复核 5 处领域别名与 `ListResponse` 的 `Partial` 集；`count`/`results` 为唯一强契约字段，不得移除。

### A-28. 前端 Excel 导出流程三归一并（`useExcelExport` / `useOperationLogExcelExport` / `useUserExcelExport`，审查报告 #26，DR-1/FR-2）
- **状态**：✅ 已关闭 | 关闭日期：2026-09-21 | 本次修复
- **判定**：克隆（DR-1）+ 未复用既有抽象（FR-2）。三份实现均含「导出范围选择弹窗 > 当前页/全量分支 > >1000 条大数据确认 > fetch 全量 > exportToExcel 收口」完整流程：
  - `composables/useExcelExport.ts`（154 行）：通用版，`ExportOptions<T>` 参数化，8+ 详情页在用；
  - `composables/useOperationLogExcelExport.ts`（112 行）：自建 `ElMessageBox.confirm` 范围弹窗 + 自建分支；
  - `composables/useUserExcelExport.ts`（168 行）：自建 h() 弹窗 + 自建分支 + 自建部门映射。
- **位置**：`vue-assetmanagement/src/composables/useOperationLogExcelExport.ts`、`vue-assetmanagement/src/composables/useUserExcelExport.ts`（收敛前）；收敛后仅剩通用 `useExcelExport.ts` 一处流程实现。
- **事实纠偏（对抗审核）**：方案初稿「User 版实际在用 additionalData」不成立——`ExcelExportConfig.additionalData` 声明于 `excelExporter.ts:39` 但 `exportToExcel` 函数体（:47-129）从不读取；User 版部门映射靠列 formatter **闭包**（`useUserExcelExport.ts:64`）生效，`additionalData: { departmentMapping }` 为死透传。故不新增 additionalData 透传，并移除 User 版传递与 spec 断言。
- **修复内容**：两专用 composable 重写为「列配置 + 参数组装」薄壳（`useOperationLogExcelExport` 46 逻辑行 / `useUserExcelExport` 62 逻辑行，guard `--print` 权威计数），只保留列配置（9 列/8 列含 formatter 闭包）+ 组装 `ExportOptions`（`entityName`/`columns`/`currentData=store.list`/`totalCount=pagination.total`/`fetchAllData=() => store.getList({page:1,page_size:total})`/`sheetName`）+ 委托通用 `exportList`；签名与导出不变，消费方（OperationLogDetails/UserDetails）零改动；删除去往 `ElMessage/ElMessageBox/exportToExcel/h/showErrorMessage` 的 import。
- **行为差异清单（用户 2026-09-21 拍板统一）**：a) User 当前页文件名去 `pagination.page`；b) 全量失败 `showErrorMessage` → 通用版 `console.error + ElMessage.error`；c) 范围弹窗未知异常「吞掉」→ 通用版「重抛向上传播」；d) 文案统一（`正在准备全部XX数据，请稍候...`、大数据确认、范围弹窗 OpLog 简版升级为通用 h() 消息体）。
- **验证命令**：`npx vitest run src/composables/__tests__/useOperationLogExcelExport.spec.ts src/composables/__tests__/useUserExcelExport.spec.ts`（17 passed，先红 11 failed）；`npx vitest run src/composables/__tests__/useExcelExport.spec.ts`（8 passed）；全量 `npm test`（135 文件 1912 passed）；`npm run type-check`/`lint`/`format:check`（0 错/0/全绿）；`python scripts/check_duplicate_invariants.py` PASS；`python scripts/check_frontend_invariants.py` PASS（FR-6 composables 50 文件 / 4 孤儿已登记）；`rg -n "ElMessageBox\.confirm\(" src/composables`（预期仅 `useExcelExport.ts:90` 一处）。
- **回滚风险**：若通用版 `exportList` 某日调整范围弹窗交互，两薄壳同步受益（无实体逻辑）；`showErrorMessage` 语义已离场，需在 utils/errorHandler 登记归档。

### A-29. 【关闭 2026-09-22】Service 层 5 处裸查询下沉 Selector + 批量旧错误码 HTML 同步（DR-1/DR-3，§1.8 新发现义务登记）
- **编号冲突规避**：按 §1.8 新发现义务命名时撞号 A-23（已被 #11 影子 services.py 占用），沿用 v2.9.23 先例顺延命名。
- **状态**：✅ 已关闭 | 关闭日期：2026-09-22 | 本批修复
- **判定**：DR-3 违规（Service 层 5 处裸 `OutAsset/DamagedAsset.objects.filter/exists` 直查，未走 Selector 统一入口）+ §1.8 未登记。
- **靶点修正（归属核对）**：`asset_service.py:215/:219` 实为 A-21 收编时残留的裸守卫，`recycle_asset_service.py:319-321` 无人点名（扫描新发现）；原指该批属「审查报告 #10」系张冠李戴（#10=A-22 damaged approve/reject/cancel，已于 2026-09-20 关闭；其循 A-21 先例检出 3 处 `select_for_update().filter` 手写，与本批不重合）。
- **修复内容（5 处下沉，逐字保留查询形态，零行为变化）**：
  1. `OutAssetSelector.has_active_outasset`（`.filter(asset_recordcode=asset, is_deleted=False).exists()`）← `asset_service.py:215`；
  2. `DamagedAssetSelector.has_active_record`（同型 exists）← `asset_service.py:219`（asset_service 孤儿 import `OutAsset/DamagedAsset` 移除，selectors import 补 `DamagedAssetSelector/OutAssetSelector`）；
  3. `OutAssetSelector.get_active_outasset(recordcode)`（轻量 `.filter(recordcode, is_deleted=False).first()`）← `recycle_asset_service.py:319-321`；
  4. `OutAssetSelector.get_outasset_for_update(recordcode)`（`select_for_update().filter(recordcode, is_deleted=False).first()`）← `out_asset_service.py:276`（`_delete_one` 锁内）；
  5. `DamagedAssetSelector.get_for_update(recordcode)`（`select_for_update().filter(recordcode).first()`）← `damaged_asset_service.py:108`。
  不复用缘由：③ 不复用 `get_outasset_by_record_code`（其 `with_asset_details()` 有 select_related 开销，破坏轻量语义）；④ 不复用 ③（二者同族但 ④ 需锁，若让 ③ 加锁会扩锁=行为变化）。
- **观察项收口（2026-09-22 用户复核，三条已记录取舍）**：
  1. **不含 `is_deleted`**：`get_for_update` 保留既有查询形态（行为等价红线，不得擅自加过滤），与 #4 的 `is_deleted=False` 判定不一致处留待加固独立批次，不属本批射程。
  2. **未预取关联（已记录取舍，复核确认非问题）**：`get_for_update`（damaged_asset_selector.py:61）仅锁主表单行，唯一调用方 `update_damaged_asset`（damaged_asset_service.py:108）只改 3 个白名单自身字段 + :126 审计惰性读 FK 一次，无预取收益；锁场景叠 `with_asset_details()` 会触发 PostgreSQL 对可空 outer join 侧加锁的 NotSupportedError（A-22 :157 已实证）。`select_for_update(of=("self",))` 可绕过该坑并恢复预取——登记为**可选优化增强，未排期**（收益场景=approve/reject 高并发 + 列表热路径，当前未出现）。表述更正：原注引 `:172` Asset 行锁属 approve 家族（走 `get_asset_recordcode_for_update`），非本方法调用方。
  3. **行级隔离（已记录取舍，复核确认方向 + 修正一处越权面）**：`get_for_update`/`has_active_record` 不加 `user` 参数属既有设计（A-22 #10 修复时未涉）；隔离实证为——**View 层** `get_queryset_for_user`（damaged_asset_view.py:94-96）经 `RecordcodeLookupMixin.get_object()`（views/_mixins.py:24-42）对单对象写路径（update/partial_update/destroy/approve/reject）强制部门作用域，跨部门 recordcode 一律 404；by_asset（:190）另有资产预检；create 路径 `ensure_asset_visible`（:46-47）与资产删除路径 `get_asset_by_code(user=user)` 兜底（不成立表述：原注称「Asset 主表 :172 已 ensure_asset_visible」——:172 仅为 Asset 行锁，隔离不在锁上）。**例外（独立加固项，预先存量，非本批射程）**：`batch-delete`（damaged_asset_view.py:211-225）将 ids（资产 recordcode 列表）原样透传 Service → `cancel_asset_recordcode` → `get_asset_recordcode_for_update`，零 user 零作用域（`BatchDeleteValidationMixin.validate_ids` 仅验长度/去重），权限门控为角色级 `IsDeptManagerOrAbove`（非部门范围）→ A 部门 dept_manager 可输入 B 部门资产 recordcode 取消其待报废记录并连带恢复其资产状态（跨部门写）。最小加固形态：ids 先经 `get_queryset_for_user` 预筛，或 Service 方法加 `user=None` 可选参数 + `apply_user_scope` 风格过滤（B12 模式）——改动面 2 方法 + 调用点透传，暂不排期。
- **加固落地（2026-09-22，A-29 例外项闭环）**：`batch-delete`（及同族写路径）经用户拍板执行独立安全修复——Service 写路径 approve/reject/cancel/update + `batch_delete_asset_recordcodes` 全加 `user=None` 透传，Selector `get_asset_recordcode_for_update`/`get_for_update` 加 user 参数并经 `get_asset_linked_queryset_for_user` 过滤（B12 模式：越界≡不存在→`DAMAGED_ASSET_NOT_FOUND` fail_item）；View 六动作（approve/reject/destroy/update/partial_update/batch_delete）传 `user=request.user`。**`of=("self",)` 启用技术修正**：作用域 Q 对可空 `asset_recordcode` 生成 LEFT OUTER JOIN，叠加裸 `select_for_update()` 复现实测的 A-22 NotSupportedError——两锁查询统一 `select_for_update(of=("self",))` 仅锁主表，该写法由 v2.9.35 观察项①的「可选优化增强」升级为**本修复的启用前置（mandatory）**。批量契约守护：走 Service 锁内取消（Option B 定案），不经 ids 预筛（Option A 否决理由：`batch_delete_execute` total=len(ids) 且 success+fail==total，预筛剔除破坏响应语义）。`DamagedAssetBatchDeleteSerializer.ids` help_text 修正为「关联资产 recordcode 列表」（原「待报废记录编码列表」误导；ides 实为 FK 资产 recordcode，spectacular 不输出 ListField child help_text，schema 逐字节无 diff）。新增 `TestWritePathDeptScope` 5 用例（红→绿：跨部门批删拒绝不触碰记录/状态、同部门批删回归、部门经理 approve 作用域 JOIN+锁路径不抛阻塞、跨部门 update 拒绝、同部门 update 通过）。
- **决策反转留痕**：A-21 于 2026-09-20 定案「HTML 历史快照 `batch-create-optimization-plan.html` 未改写」（Bug修复活账本 :948 同述）；经用户 2026-09-22 拍板**反转**——HTML :832（错误码示例表 `<td>`）/ :899（示例 JSON `error_code`）同步为 `ASSET_HAS_OUTASSET`，两处上方各加注记，方案文档随现行契约更新。
- **边界声明（gate 扩围口径）**：下沉后 Service 层残余非 filter ORM 直查 4 处（均非裸过滤查询，import 保留）：`out_asset_service.py:67`（create）/ `:177`（锁内 `get(pk)` 复用引用）、`damaged_asset_service.py:62`（create）、`repair_asset_service.py:260`（create）；gate `rg "OutAsset\.objects\.filter|DamagedAsset\.objects\.filter" apps/assetmanagement/services` = 0 残留。
- **验证命令**：`rg "OutAsset\.objects\.filter|DamagedAsset\.objects\.filter" apps/assetmanagement/services`（0）; `rg "HAS_OUTASSET_RECORDS" apps core --glob "*.py"`（0，全仓仅历史快照/A-21 已关闭记录）; 定向 5 套件（asset/recycle/out/damaged/recycle_damaged_waste_selector）110 passed；全量 `pytest apps -q` 1043 passed（整体 81.11%）；`--cov=apps.assetmanagement.services` 96.44%（单文件最低 recycle 91% ≥90%）；`ruff` scoped 0 错；`mypy` scoped 0 新增（7 存量噪声不变）；`python scripts/check_duplicate_invariants.py` PASS。

### A-30. 【关闭 2026-09-22】包─模块同名影子死文件治理 + 护栏 G-5 通用化（B-11/B-14 应用级同型，§1.8 新发现义务登记）
- **编号冲突规避**：顺延登记（A-29 已占用），沿用 v2.9.23/v2.9.34 先例。
- **状态**：✅ 已关闭 | 关闭日期：2026-09-22 | 本批修复
- **判定**：B-11（assetmanagement 5 死文件）/B-14（usermanagement views.py）同型——「包优先解析使同名 .py 成死代码」在存量代码中仍有残留，且 B-11 收尾声明「根级仅剩正常模块（admin…）」不实（2026-09-22 扫描实证）。
- **新发现（实测，find_spec/is_package 证实）**：
  1. `apps/assetmanagement/admin.py`（201 行、28 处 `@admin.register`）与 `admin/` 包并存——包内 `asset_admin.py` 以 `@admin.register` 注册 16 模型（Storage/AssetType/Contract/Asset/OutAsset/RecycleAsset/DamagedAsset/WasteAsset/HardDiskSN + Broken/Lost/Found/Repair/AssetOperationLog/AssetStateLog），为 `admin.py` 9 模型注册的**超集**，`admin.py` 整文件死亡；Django `autodiscover` 导入解析到包，`admin.py` 从未被加载。
  2. `apps/authusermanagement/tests.py`（1 行占位 `# Create your tests here.`）与 `tests/` 包并存被遮蔽，包内 6 个测试文件全量生效。
  - 无影子风险例外（合法平模块，不拦截）：`authusermanagement/services.py`、`unregisteredasset/services.py`（无同名包）。
- **修复内容**：整文件删除上述两处 + 对应 `__pycache__` 残留 pyc（`admin.cpython-313.pyc`/若存在的 `tests` pyc）。删除前先跑 admin 注册冒烟基线（21 模型），删除后复跑**逐字节一致**——零注册变化。
- **护栏升级（G-5 通用检查，取代窄化方案）**：`scripts/check_duplicate_invariants.py` 新增 `check_g5_no_shadow_modules()`（约 10 行）——`rglob("__init__.py")` 递归枚举 `apps/` 全部包目录，断言同级 `<同名>.py` 不得存在；全面覆盖 B-11 的 5 个路径 + B-14 + 本次 admin/tests + 未来任何层级复现（含 `management/commands` 等深层嵌套）；取代 v2.9.24 A-23 附带建议的窄化 5 行 `services.py` 检查（v2.9.37 定案）。docstring 退出码同步为「G-1~G-3、G-5 任一命中阻断」。CI `duplicate-guard.yml:18` 直接跑本脚本，G-5 自动生效，零 CI 改动。
- **验证命令**：删除后 `python manage.py check` no issues（1 silenced）+ registry 21 模型与删除前逐字节一致；`pytest apps/authusermanagement apps/assetmanagement -q` 824 passed（基线无回归）；先红后绿——touch `usermanagement/services.py` → `[BLOCK] G-5` exit=1（1 项）→ 补 touch `assetmanagement/admin.py` → exit=1（2 项）→ 双删 → PASS exit=0；`python -m ruff check scripts/check_duplicate_invariants.py` 0 错。
- **边界声明**：`admin/` 包内未被 `__init__` 导入的孤儿模块（`broken_asset.py`/`found_asset.py`/`lost_asset.py`）非 G-5 射程（包内死文件，非包─模块并存），未处置，如需清理另立条目。

### A-31. 【关闭 2026-09-22】生命周期销毁删除写路径部门作用域收口（批次①：#10 限定域实施——A-29 的 lifecycle 面，B12 模式）
- **编号冲突规避**：顺延登记（A-30 已占用）。
- **状态**：✅ 已关闭（本次已修复） | 关闭日期：2026-09-22 | 本批修复
- **判定**：broken/lost/found/repair 四条删除链路（单删+批删）零 user 零部门作用域（Service 层 `delete_*_asset` 仅 `is_deleted=False` 直查），与 A-29（damaged 写路径）及 core `batch_delete_execute` 框架先例（B12 模式）不一致——系 v2.9.35 观察项③「批量删除框架时代预存量零部门作用域」在生命周期域对应面。
- **修复内容**：四单删方法（`delete_repair/broken/lost/found_asset`）加 `user: Any | None = None` 尾参，`get()` 后 `if user is not None and obj.asset_recordcode is not None: AssetSelector.ensure_asset_visible(obj.asset_recordcode, user)`（与 `_run_lifecycle_transition` 同口径，越权抛 `ASSET_NOT_VISIBLE`）；两批量方法（`batch_delete_lifecycle_asset`/`batch_delete_repair_asset`）加 user 并闭包逐条透传 → `ASSET_NOT_VISIBLE` 入 fail_items，**不经 ids 预筛（Option B 定案，success+fail==total 契约保持）**；四单删补 `# [HALT]`（§1.3 敏感操作标注）；View 三处透传 `user=request.user`（`_lifecycle_base.batch_delete` / `repair_asset_view.destroy` / `repair_asset_view.batch_delete`）。
- **证据**：`asset_lifecycle_mixin.py` 6 个删除签名全部含 user 参数；越权路径抛 `AppValidationError(error_code="ASSET_NOT_VISIBLE")`；`repair_asset_view.destroy/batch_delete`、`_lifecycle_base.batch_delete` 均传 `user=request.user`。
- **验证命令**：`pytest test_asset_lifecycle_service.py test_lifecycle_view_api.py test_batch_contract_snapshot.py -q`（52 passed）+ `test_b5_baseline_snapshot.py` 8 passed + raft 0 错 + mypy scoped 0 新增（资产 FK `Asset | None` 经 `and obj.asset_recordcode is not None` 收窄，不引入 ignore）+ `manage.py check` no issues + 护栏 PASS。新增 `TestDeleteServiceUserScope` 5 用例（跨部门批删拒绝/同部门批删回归/维修批删越权/单删越权/单删同部门回归+审计），夹具镜像 A-29 `TestWritePathDeptScope` 部门 A/B 模式（模块级 `lifecycle_cross_dept_data`）。
- **边界声明**：destroy 硬删 vs 批量软删不对称（broken/lost/found destroy 走 `core/mixins.py::ResponseWrapperMixin.destroy` 物理删除）由批次②a 处理（已落地，见 v2.9.40）；本批只收口 Service/批量语义的 user 作用域。
- **批次②b 收口（v2.9.41）**：三 ViewSet `batch_delete` 弃手写 `ids` 判空逻辑，改挂 `batch_delete_serializer`（`Broken/Lost/FoundAssetBatchDeleteSerializer`，继承 A-15 二代基类 `BaseBatchDeleteSerializer`），与全仓其余 8 端点入参校验同一骨架——同部门回归用例零改动通过（OpenAPI 描述不变，批量契约快照 PASS）。
- **批次③收口（v2.9.42）**：三 ViewSet 的手写 `batch_delete` action 本体随全仓 13 端点一并收敛至 `BatchDeleteViewMixin`（见 A-32），本 A-31 条目（Service 层 user 收口）与 A-32（View 层骨架收敛）形成闭环；越权语义保持：`batch_delete_passes_user=True` 逐条透传 user，`ASSET_NOT_VISIBLE` 入 fail_items。

### A-32. 【关闭 2026-09-22】批量删除视图层手写 action ×13 → BatchDeleteViewMixin（批次③：#10 三批修复计划最后一笔，A-21/A-15/A-31 的 view 面，B12 模式）
- **编号**：顺延登记（A-31 已占用）。**状态**：✅ 已关闭（本次已修复） | 关闭日期：2026-09-22 | 本批修复
- **判定**：克隆。13 个域的 `@action(detail=False, url_path="batch-delete")` 手写骨架逐字同构——`serializer 校验 → resolve_operator → Service 编排 → BatchResponseHelper.delete_response(message="批量删除完成,成功 X 条,失败 Y 条")`（A-21 已收 asset_service 单条守卫与批量执行框架、A-15 已收序列化器校验、A-31 已收生命周期 user 作用域，View 层仍存 13 份副本；证据 `rg "def batch_delete\(self" apps` = 13）。差异谱系：employee/department 不传 operator（Service 签名仅 `(ids)`）；damaged/repair/lifecycle/asset 需传 `user=request.user`（A-29/A-31 部门作用域 RBAC）；asset 需 ids 预筛（`get_queryset` 部门预筛）；lifecycle 需注入 `delete_service_method` 字符串（三子类唯一差异）。
- **修复内容**：核心 `core/batch_mixins.py::BatchDeleteViewMixin`（约 +50 行）：唯一 `batch_delete` action + message 模板契约沿用 `BatchResponseHelper.delete_response`；4 差异类属性 `batch_delete_serializer / batch_delete_service / batch_delete_passes_operator(默认 True) / batch_delete_passes_user(默认 False)`；2 差异钩子 `batch_delete_prefilter(默认恒等) / batch_delete_invoke(默认直调)`；`batch_delete_invoke` 对存于类属性的普通函数做 `__func__` 解绑——实例访问会被绑定到 ViewSet(self) 造成 Service 多收一个 self（mypy strict 下 `cast(dict[str, Any], ...)` 收口 warn_return_any）。13 处手写 action 全部删除改类属性声明：`damaged/repair/lifecycle base/asset` +passes_user；`department/employee` +passes_operator=False；`asset` 覆写 prefilter；`lifecycle base` 覆写 invoke 注入 `delete_service_method`；`repair` 专属 `@extend_schema` 文档移入类级 `@extend_schema_view(batch_delete=...)` 逐字保留。unregistered 独苗一并纳入收编：新建 `UnregisteredAssetBatchDeleteSerializer(BaseBatchDeleteSerializer)`（ids help_text="未登记资产编码列表"），视图挂 Mixin，弃手写 `if not ids` 400；全仓唯一非 `BaseBatchDeleteSerializer` 批删序列化器清零。新建 `core/tests/test_batch_delete_view_mixin.py` 4 用例（空 ids 200 noop / prefilter 透传改写 / 默认只传 operator 不传 user / passes_user+invoke 注入 user）。
- **行为等价/唯一漂移**：12+1 端点零改动回归（`test_b5_baseline_snapshot` / `test_batch_contract_snapshot` 全文锁定 message 模板与响应键集）；唯一行为漂移为 **unregistered 空 ids**：`400 "请提供要删除的 ID 列表"` → `200 {total:0, success_count:0, fail_count:0}`（与其余 12 端点对齐；前端双层禁用态防护已核实——表格按钮 `:disabled="selectedRows?.length === 0"`（如 ContractDetails.vue）与 `useDepartmentEmployeeActions.ts` 显式长度检查，空列表请求不可发出，风险边界已记录）。`status`/`error_response`/`BatchResponseHelper` 等失效 import 经 ruff 清理（净删 7 处）；`MAX_BATCH_SIZE` 无删除序列化器调用点（②b 已删），批量创建面不动。
- **Schema 漂移（M-3 非破坏性，已重导出）**：schema 基线实含 14 个 batch-delete 端点 description（自动取自旧 action docstring，生命周期版为过时的"支持 pk/recordcode 双模式查找…"、unregistered 版为已删除手写循环的实现细节）。收敛后统一为"批量删除(全仓统一骨架, 差异仅 serializer/service/operator·user 开关)"——旧文案描述的是已被删除的实现，保留即失真文档。已重导出 `api-schema-baseline.json` 随本批提交（description 类漂移，CI 仅警告不失败；repair 专属描述除外，见上）。
- **验证命令**：视图层守卫 `rg "def batch_delete\(self" apps --glob "*.py"` = 0（core 内 = 1）；`pytest apps/assetmanagement/tests apps/usermanagement/tests apps/unregisteredasset/tests -k batch` 140 passed；全量 `pytest apps -q` = 1053 passed（CT-5 绿，CT-1/CT-3 覆盖未退化）；ruff scoped（apps/core/utils）= 仅存量 1 处（HEAD 同款）+ 新增 0；mypy scoped 22 存量（=HEAD 基线，新引入 1 处已 cast 收口)；`manage.py check` no issues；护栏脚本 G-1~G-5 PASS；`spectacular --validate` 重导出随批提交。

### A-33. 【关闭 2026-09-23】update_outasset 使用地点手工同步 vs `_build_asset_people_update` 三行重复（DR-1，审查/拆分核查发现）
- **编号**：顺延登记（A-32 已占用）。**状态**：✅ 已关闭（本次已修复） | 关闭日期：2026-09-23 | 本批修复（BR-4 拆分连带收敛）
- **判定**：克隆。`out_asset_service.create_outasset` 路径已收敛至公共 helper `_build_asset_people_update(asset, applicant, manager, using_location)`（`out_asset_service.py:135-147`），同一文件 `update_outasset` 却传 `using_location=None` 后在函数体内手工重写同一 `if using_location is not None: asset.asset_using_location = ...; update_fields.append("asset_using_location")` 三段逻辑（原 :214-217）——两条写路径同步已落库的主表字段各自实现，违反 DR-1「业务逻辑唯一实现」。
- **修复内容**：`update_outasset` 改传 `update_data.get("outasset_using_location")` 至 `_build_asset_people_update`，删除函数体内手工三段重复（净删 3 行）。拆分后 `update_outasset` 53 → 37 逻辑行（BR-4 达标，该函数原为护栏「未登记超长函数」红灯唯一来源，本次行数回落自动清零）；同时抽出 `_build_update_audit_snapshot`（before/after 审计快照构建，26 行，原冗余内联）。
- **证据**：`rg "_build_asset_people_update"` 全仓仅 `out_asset_service.py` 3 处（def :135 + create :161 + update :227），using_location 落库同步单一实现；`check_function_length_guard.py` 由 FAIL（update_outasset 53>50）转 PASS（0/0）。
- **验证命令**：`python scripts/check_function_length_guard.py`（PASS exit=0）；`pytest apps/assetmanagement/tests/test_out_asset_service.py apps/assetmanagement/tests/test_out_asset_view_api.py -q`（含 `test_update_out_asset_using_location` 双表同步断言:视图层 + before/after 审计快照回归）；Service 覆盖率 ≥90% 专项目标。`python -m ruff check apps/assetmanagement/services/out_asset_service.py` + mypy scoped 0 新增。

### A-34. 【关闭 2026-09-23】core/constants.py 9 组枚举常量双源残留 → Model TextChoices 单一来源（DR-1），SECRET_KEY 硬编码兜底移除（B1）
- **编号**：顺延登记（A-33 已占用）。**状态**：✅ 已关闭 | 关闭日期：2026-09-23 | 本批修复
- **判定（问题 1 — DR-1）**：`core/constants.py` 残存 9 组 `*_CHOICES` 枚举列表，与各模型侧 TextChoices 同值同义（数据双源）。核查订正用户分析的两处失真：① `asset.py:218`/`storage.py:36` 引用的 `ASSET_STATUS_CHOICES`/`STORAGE_TYPE_CHOICES` 是**模型类自身属性**（`= AssetStatus.choices`/`= StorageType.choices`），非 core.constants 模块级列表，STATUS 清单早已收敛不存在"与现状矛盾"；② core.constants **唯一真实消费者**仅 2 处视图 label map（`damaged_asset_view.py:32/:211` APPROVAL、`storage_view.py:23/:84` STORAGE），其余 7 组为零消费死代码。另核查发现 `usermanagement/models.py:170` 员工状态仍为普通元组列表（非 TextChoices，第三处语义重复源）。
- **修复内容（Choices 收敛，零 DB 变化）**：
  1. 2 处视图 label map 改引模型 TextChoices（`dict(DamagedAsset.ApprovalStatus.choices)` / `dict(Storage.StorageType.choices)`，值 pending·approved·rejected / newasset·recycle·broken·damaged 完全同值），删除对应 core.constants import。
  2. 删除 `core/constants.py:13-87` 全部 9 组 `*_CHOICES`（ASSET_APPEARANCE/OUTASSET_TYPE/EMPLOYEE_STATUS/DEPARTMENT_STATUS/APPROVAL_STATUS/CONTRACT_TYPE/CONTRACT_SETTLEMENT/STORAGE_TYPE/HARDDISK_STATUS）；文件头注明定位（仅存分页/批量尺寸常量，枚举一律 Model TextChoices 禁止回流）。
  3. `EmployeeStatus(models.TextChoices)`（active/left/retirement 同值，usermanagement/models.py）替换普通元组列表，保留兼容别名 `EMPLOYEE_STATUS_CHOICES = EmployeeStatus.choices`（`base.py:371` ENUM_NAME_OVERRIDES 路径字符串与 selectors/views/service 引用 `Employee.EMPLOYEE_STATUS_CHOICES` 均不变）。
  4. **护栏**：`test_status_choices_singleton.py` 新增源码级断言 `"_CHOICES" not in core/constants.py`（防任何枚举回流，最简且不逐项枚举）。
- **修复内容（问题 2 — SECRET_KEY B1，SC-1 残余风险）**：`development.py` 硬编码兜底 `os.environ.get("SECRET_KEY", "*4h%...42")`（随仓库分发的真实密钥）改为 `config("SECRET_KEY", default=get_random_secret_key())`（decouple 读 .env/env 优先、运行时随机天生兜底，仓库零硬编码）；denylist 校验保留。配套：CI `backend-test` job 注入 `SECRET_KEY`（development settings 现为首选，避免踩新兜底路径不确定性）。关键核查订正：**pytest.ini 强制 `config.settings.development`**（非 test.py），`os.environ.get` 不读 .env（无 load_dotenv），故原方案"改 os.environ.get + 空值 fail-fast"会红全量测试。
- **行为等价**：枚举值/标签逐字节同值，schema `api-schema-baseline.json` diff **零漂移**（生成对比 `a == b` True）；`makemigrations --dry-run` `No changes detected`（choice 不改列类型，无 DB 变更）。
- **验证命令**：`python manage.py makemigrations --dry-run`（No changes）+ `python manage.py check`（no issues）；`python -m ruff check` scoped 6 文件（All checks passed）；`python -m pytest apps/assetmanagement apps/usermanagement -q`（858 passed：assetmanagement 750 + usermanagement 108）；`python scripts/check_duplicate_invariants.py`（PASS）；mypy scoped 与基线 20 errors in 8 files 完全一致（零新增）；`spectacular` 重导出 + `a == b` 比对 True。
- **回滚风险**：若未来向 core/constants.py 新增任何枚举常量，将触发 `_CHOICES` 护栏红灯（有意为之）。

### A-35. 【关闭 2026-09-23】common-forms.scss form-container 内嵌 .card-header 与独立 card-header mixin 同体样式双写（DR-2）
- **编号**：顺延登记。**状态**：✅ 已关闭 | 关闭日期：2026-09-23 | 本批修复
- **判定（DR-2）**：`common-forms.scss` 中 `form-container` mixin 内嵌 `.card-header` 块（原 :35-58）与文件末尾独立 `@mixin card-header`（原 :647-670，现 :626）**逐属性同值双写**：`display:flex / align-items:center / gap:12px / font-weight:600 / color:var(--color-primary) / padding:18px 24px / linear-gradient(135deg,#f0f7ff→#e6f0ff) / border-bottom / .el-icon 20px / span 16px`。行号相对先前记录（57-80/664-692）漂移 ~22 行，系 #44（commit 330c7d5）删除头部 15 个 SCSS 变量块所致；#44 仅做变量双轨收敛未触碰本结构。第三处 `info-card` 内嵌 `.card-header`（:241，简化版：无渐变底、text-dark、padding 12px 16px、`.section-icon`）视觉规格不同，**判定保留不合并**。
- **修复内容**：内嵌重复体（24 行）替换为 `.card-header { @include card-header; }`（3 行，净 -21 行）。**关键语义**：直接平铺 `@include card-header;` 会令 mixin 内的 `.el-icon`/`span` 子选择器编译为 form-container 内所有 `.el-icon`/`span` 匹配（选择器作用域污染），故必须保留外层 `.card-header {…}` 包裹，与消费端现状（`.section-header { @include card-header(); }`）同构。差异化核对免做：两处值已实测零差异，无需要保留的差异属性。
- **行为等价**：编译产物验证——`DamagedAssetForm`/`UserBatchImport` 均输出 `.box-card .card-header [data-v-*]` 含 `gap:12px`/渐变底/`.el-icon 20px`/`span 16px`，逐值一致；`DamagedAssetBasicDetails` 等详情页 `.section-header` 值不变。文件 670→624 行。
- **验证命令**：`npm run build-only`（built in 13.30s，零报错）；`npm run type-check`（vue-tsc 零错）；`npm run lint`（eslint --fix 零报错）；`npm run format:check`（All matched files use Prettier code style!）；编译 CSS 抽查 `rg "card-header" dist/assets/css/*.css`（Scoped data-v 值一致）；`rg -n "padding: 18px 24px" src/assets/styles/common-forms.scss`（仅 mixin :632 一处，双写已消）。
- **回滚风险**：低——纯样式单文件收敛，双写两侧编译值一致，视觉零变化；若未来修改独立 mixin 会影响 form-container 头部（行为即 DR-2 收敛意图）。

### A-36. 【关闭 2026-09-24, 后续候选 2026-09-25 收编 ×8】行锁超时 409 映射 ×8（repair×3 + out×5）+ batch fail_items 组装 ×3 → 单一实现（DR-1）
- **编号**：顺延登记（A-35 已占用）。**状态**：✅ 已关闭（2026-09-24，F-P2-8 融合批量）| 修复延伸 2026-09-25（F-P2-4 阶段 0）：台账原标注"未纳入"的两个遗留裸锁点收编为 `guard_lock_conflict` 统一映射 | 关闭日期：2026-09-24 | 本批修复（F-P2-8 融合批量）
- **判定（问题 1 — DR-1）**：`Model.objects.select_for_update().get(...)` 的锁超时（OperationalError）→ 409 `ResourceConflictError` 语义映射在 `repair_asset_service`（`_lock_asset_for_repair`/complete_repair/fail_repair）与 `out_asset_service`（`_apply_outasset_to_asset`/update_outasset/_delete_one）反复出现；其中仅 repair 创建路径 1 处带 try/except 守卫，其余 5 处裸锁（锁超时将冒泡为 500）；`ASSET_LOCKED` 业务码字面量散布多文件。
- **判定（问题 2 — DR-1）**：`core/batch_mixins.py::batch_execute` 四个异常分支（AppValidationError / ResourceConflictError / serializers.ValidationError / Exception）各自复制同一段 fail_item 组装（item_key 取值 + row_number + input_data 归一化）；F-P2-8 若继续就地补 409 分支将进一步膨胀并逼近 C901 阈值。
- **修复内容**：
  1. 新增 `core/locks.py`：`lock_row_or_409(qs, **filters)` ——接收调用方已 `select_for_update()` 的查询集，捕获消息含 "lock" 的 OperationalError → `ResourceConflictError(detail="资产被其他用户锁定,请稍后重试", error_code=ASSET_LOCKED)`；`ASSET_LOCKED` 常量唯一来源；禁止 import apps 模型（防 core→apps 循环依赖）。repair×3 + out×3 全部改调：create_repair 行为等价（原有守卫迁移），complete/fail_repair 与 out_asset 3 路径**新增 409**（行为增强）。
  2. `core/batch_mixins.py`：四异常分支收敛为静态 `_make_fail_item(...)` 公共组装（净减重复 ~30 行，C901 按默认阈值 ≤10 保持绿）；`batch_delete_execute` 补 `except ResourceConflictError` → fail_items（保留 `e.error_code`），不中断整批循环。
  3. **F-P2-4 阶段 0 延伸（2026-09-25）**：`lock_row_or_409` 内部再抽调 `guard_lock_conflict(fn: Callable[[], T]) -> T`（PEP695 泛型 helper，try/except→409 映射的唯一实现），`lock_row_or_409` 退化为委托 `guard_lock_conflict(lambda: qs.get(**filters))`；台账原"后续候选"的 `out_asset_service:209` update OutAsset 行锁与 `out_asset_selector:172` 批量删除守卫（`.filter(...).first()` 锁内取数路径）一并改调。至此 8 个锁点（repair×3 + out×5：_apply/_delete/update-OutAsset/update-Asset/selector 守卫）全部收敛，无任何就地 try/except 残留于 409 映射语义。
- **证据**：`rg "ResourceConflictError" core/batch_mixins.py` → 两个批量分支；`rg "ASSET_LOCKED"` → `core/locks.py` 唯一定义；`rg "guard_lock_conflict" core/locks.py apps/assetmanagement` → helper 定义 + `lock_row_or_409` 委托 + `out_asset_selector.py` 1 处 `select_for_update().filter().first()` 锁点。锁定事实：**核心外仍有 ≈25 处裸 `select_for_update()`**（recycle/damaged/asset_service/waste/lifecycle_mixin/state_machine 等），属 F-P2-4 变异门禁之后续候选，不在本批次范围（A-36/BF-043 关闭注释"后续候选扩大"，由后续批逐步收编）。
- **验证命令**（F-P2-4 阶段 0 延伸）：`pytest apps/assetmanagement/tests/test_out_asset_service.py apps/assetmanagement/tests/test_batch_contract_snapshot.py apps/assetmanagement/tests/test_asset_lifecycle.py`（67 passed）；全量 `pytest --ds=config.settings.test`（**1385 passed**）；`python -m ruff check/format --check` + `--select C901`（全绿）；`python -m mypy . --strict`（27 存量错误不变，改动文件 0 新增）；`makemigrations --dry-run`（No changes detected）。新增测试 ①update 真 409（select_for_update().get 经 guard）②selector 守卫 409 ③混合批单条锁超时→fail_items ASSET_LOCKED 其余成功 ④批量创建单条锁超时→fail_items ⑤取消出库 usage_type 保持 used 回归锚。ac-patterns 回归护栏未受影响（无前端改动）。
- **回滚风险**：低——helper 单点收敛，语义为 superset（裸锁 500→409 属明确修复）；若未来再手写锁超时 try/except 或就地复制 fail_item 组装，将复现本模式（由 code review + 台账判定拦截）。

### A-37. 【关闭 2026-09-25】`GET /users/employees/search/` 端点 API 层三处独立实现 → 单一实现（DR-1 / FR-3；审查报告 Q-02）
- **编号**：顺延登记（A-36 已占用）。**状态**：✅ 已关闭 | 关闭日期：2026-09-25 | 登记来源：`docs/Review/opencode-2026-09-25-检查报告.md` Q-02（P2，规范/DRY）
- **判定（DR-1 / FR-3）**：同一端点 `/users/employees/search/` 在 API 层存在三处独立 `request.get` 实现——`api/user.ts:66`（`getFuzzySearch`）、`api/user.ts:98`（`getUserByName`）、`api/authusers.ts:111`（`searchEmployees`）；同文件 2 处 + 跨文件 1 处，同名能力分散，新增参数需改三处，查询行为可能漂移。
- **修复内容**：
  1. `api/user.ts`：`getUserByName` 内部改为委托唯一实现 `userAPI.getFuzzySearch({ keyword })`，保留原 `try/catch + logError` 契约（行为等价，无契约变更）。
  2. `api/authusers.ts`：`searchEmployees` 改为导入 `userAPI` 复用，并**修正契约缺陷**——原实现把 DRF 分页对象当数组直接返回，现正确取 `.results` 返回 `Employee[]`（后端 `employee_view.py:301` 经 `paginate_queryset` + `get_paginated_response` L316/L319 返回 `{count,next,previous,results}`；`unwrapResponse` 只解包 `res.data`，不碰 `.results`）。
  3. 连带修正上游类型失真：删除虚构类型 `EmployeeBrief`，新增 `BoundEmployee extends Employee { auth_user: number | null }`，对齐后端 `EmployeeDetailSerializer`（`employee_serializers.py:70-72` `fields = "__all__"` → `auth_user` 序列化为 `authusermanagement/models.py:110` `auth_id = AutoField` 即 number）。**`auth_user_username` 在后端全仓（含 `api-schema-baseline.json`）零命中 → 判定为前端虚构字段**，`BindAuthUserDialog.vue:34` 改用 `props.authUser?.username` 渲染。
- **证据**：生产代码对 `/users/employees/search` 的 `request.get` 仅剩 1 处（`api/user.ts:66`）；另 3 处 grep 命中全部位于 `api/__tests__/user.spec.ts` 的断言文本，非实现。`EmployeeBrief` 全仓 grep = 0 命中。`auth_user_username` 后端仓库 grep = 0 命中。
- **验证命令**：`npm run type-check`（vue-tsc 0 错）；`npm run lint` = 0；`npm run format:check` = 0；整改面 vitest（`user.spec.ts` + `authusers.spec.ts` + `userStore.spec.ts` + `authUserStore.spec.ts` + `BindAuthUserDialog.spec.ts`）5 files / 67 tests passed；全量 `npx vitest run` = **136 files / 1860 tests passed**。新增/更新测试：`authusers.spec.ts` 新增「复用 getFuzzySearch 端点并提取 results」用例；`BindAuthUserDialog.spec.ts`（新建 2 用例）锁定用户名渲染。`python scripts/check_duplicate_invariants.py` = PASS（G-1~G-5 未受扰）。
- **契约影响**：**无**——未新增/修改/删除端点，未改响应结构（仅复用既有端点 + 修正前端类型与解包）。故 api-schema 基线**不需重导出**。
- **回滚风险**：低——收敛为单点委托；`searchEmployees` 的 `.results` 解包属**缺陷修复**（原实现会把分页对象当数组，返回值不可用），回滚将复现该缺陷。

### A-38. 【关闭 2026-09-25】`CommonList.getRowKey` 标识符候选链标量判定重复 → 提取 `asRowKey`（DR-1；Q-01 迁移中触发复杂度门禁）
- **编号**：顺延登记（A-37 已占用）。**状态**：✅ 已关闭 | 关闭日期：2026-09-25 | 登记来源：Q-01 迁移的复杂度门禁命中（§1.8 新发现义务）
- **判定（DR-1）**：`CommonList.vue::getRowKey` 内对候选标识符字段的"取值 → 判空 → 判标量 → 返回"四步判定**完整复制两遍**：一遍用于 `props.rowKey` 指定字段，一遍用于 14 个回落候选字段（`id`/`code`/`asset_code`/…/`waste_asset_code`）。同函数内重复实现，且使该函数圈复杂度达 **11**（超 `complexity: 10` 门禁）。
- **修复内容**：提取模块级常量 `ROW_KEY_FALLBACK_FIELDS`（消除每次调用的数组重建）与纯函数 `asRowKey(value)`（标量判定唯一实现）；`getRowKey` 退化为对 `[props.rowKey, ...ROW_KEY_FALLBACK_FIELDS]` 的单循环，复杂度降至 4。**语义等价**：`rowKey` 为空串或其值非标量时仍回落候选字段链；`null`/`undefined`/对象值仍被跳过。
- **证据**：`npx eslint src/components/commoncomponents/CommonList.vue --rule "complexity: ['error', 10]"` 迁移前命中 L163 复杂度 11 → 迁移后 0 错。行为等价由 `CommonList.spec.ts` 的 3 个 `getRowKey` 用例守护（指定字段优先 / 回落候选链 / 跳过 null·undefined·非标量）。
- **验证命令**：`npx eslint <两组件> --rule "complexity: ['error', 10]"` = 0；`npx vitest run .../CommonList.spec.ts` = 15 passed；`npm run type-check` = 0。
- **回滚风险**：低——纯函数提取，无行为变更；候选字段顺序与集合逐字保持。

### A-39. 【关闭 2026-09-26】扫码资产查询与二维码 URL 双源：组件直连 `@/api` 绕过 Store + 视图内联 BASE_URL 拼串（DR-1 / FE-01 分层；审查报告 Q-03）
- **编号**：顺延登记（A-38 已占用）。**状态**：✅ 已关闭 | 关闭日期：2026-09-26 | 登记来源：审查报告 Q-03 拆分核查
- **判定（DR-1 + FE-01 分层）**：同一份"公开扫码资产"契约存在两处独立实现——① `ScanAssetView.vue` 自建 `request.get('/assets/public/scan/${recordcode}/')` 并**内联 interface 重复声明响应结构**；② `BasicAssetDetails.vue` 内联 `` `${BASE_URL}/assets/${id}/qrcode/` `` 重复构造二维码 URL，而 `assetAPI` 已有同类 URL 构造职责。二者均绕过 Pinia Store，与 FE-01（组件禁直连业务 API）冲突。
- **修复内容**：新增 `src/api/scan.ts`（`scanAPI.fetchPublicScanAsset()`）承载请求；类型 `PublicScanAsset` 按 F15 归位 `src/types/scan.ts`（API 层仅转出）；`assetStore` 新增 `fetchPublicScanAsset()` / `getQrCodeImageUrl()` 两个 action 作唯一代理；二维码 URL 构造收敛至 `assetAPI.getQrCodeImageUrl()`；两组件改走 Store，视图内联 interface 与 `BASE_URL` 拼串一并删除。
- **证据**：`npm run lint` = 0（`no-restricted-imports` 对 `.vue` 直连业务 `@/api/*` 报红，是本条的自动化回归护栏）；`npx vitest run` = 137 files / 1867 tests passed；整体覆盖 93.11%。`PublicScanAsset` 落地位置由 F15（模型入 types）裁定，非自选。
- **验证命令**：`npm run lint`；`npm run type-check`；`npx vitest run --maxWorkers=4`；`npx vitest run --maxWorkers=4 --coverage --coverage.threshold=80`。
- **回滚风险**：低——纯代理层新增，无字段与端点变更；`scanAPI` 沿 `cache.ts` 先例未入 `src/api/index.ts` 桶导出。

### A-40. 【关闭 2026-09-26】资产类型下拉 `page_size: 9999` 与后端 `MAX_PAGE_SIZE = 100` 双源（DR-1；审查报告 Q-04）
- **编号**：顺延登记。**状态**：✅ 已关闭 | 关闭日期：2026-09-26 | 登记来源：审查报告 Q-04 拆分核查
- **判定（DR-1）**：前端 3 处下拉硬编码 `page_size: 9999/2000` 意图"一次取全量"，后端 `core/constants.py:12 MAX_PAGE_SIZE = 100` 与 `core/pagination.py:35` 静默钳位——两侧对同一分页契约各持一套数值，属分页上限双源。前端 9999 无任何效果，>100 的数据被后端**静默截断**（无报错、无日志），调用方无从感知。
- **修复内容**：3 处统一为 100 并就近注释后端上限来源——`useAssetListConfig.ts:36`、`AssetTypeDetails.vue:223`、`UserForm.vue:284`（后者注释原误写 `defaultPageSize: 10`，实际为 20，一并订正）；`useAssetListConfig.ts` 与 `UserForm.vue` 各增 `count/total > list.length` 截断告警（复用既有 `logError`），使静默截断转为可观测。
- **证据**：`res.count` 类型本就存在于 `src/types/common.ts:28` 与 `src/types/assettype.ts:98`，无需补声明；`npx vitest run` = 1867 passed（`useAssetListConfig.spec.ts` 新增截断/未截断 2 例守护）。
- **验证命令**：`npx vitest run --maxWorkers=4`；`npm run type-check`；`npm run format:check`。
- **遗留（已由 A-41 关闭，2026-09-26）**：导出族 `useOperationLogExcelExport.ts:59` / `useUserExcelExport.ts:75` 曾传 `pagination.total` 作为 `page_size`，同样受 100 钳位，属未关闭的同型缺陷。BF-046 已将两个导出族整体切换为服务端流式导出（新增 `?limit=`/`?offset=` 分批语义 + `EXPORT_MAX_ROWS` 兜底），前端不再以 `page_size` 拉全量，该同型缺陷随之关闭，详见 A-41。
- **回滚风险**：低——仅改请求参数并新增日志，无响应结构变更。

### A-41. 【关闭 2026-09-26】Excel 导出能力三处重复：后端 Mixin 跨 app 不可达 + 前端 Blob 下载三实现 + 列表/导出两套筛选（DR-1 / DR-4；BF-046，承接 A-40 遗留）
- **编号**：顺延登记。**状态**：✅ 已关闭 | 关闭日期：2026-09-26 | 登记来源：BF-046（审查报告 Q-05 收尾 + 导出族遗留）
- **判定（DR-1 + DR-4 三重同型）**：
  ① **后端 Mixin 跨 app 不可达**——`apps/assetmanagement/views/_export_mixin.py` 是 10 个资产类 ViewSet 的导出唯一实现，但 `EmployeeViewSet` 位于 `apps/usermanagement`，跨 app import 会制造反向依赖，致员工导出只能各自手写（若不落 Mixin 即第二份实现）。
  ② **前端 Blob 下载三实现**——`useExcelExport.ts`（通用流程）、`excelExporter.ts`（xlsx→Blob→a.click）、`batchImport/templateExport.ts`（模板下载）各写一套 `URL.createObjectURL` + `revokeObjectURL` + `a.download`，文件名解析策略亦不一致。
  ③ **列表/导出两套筛选**——操作日志列表与导出各自组装查询参数，导出遗漏筛选条件即产生"导出内容 ≠ 列表所见"缺陷（DR-1 业务逻辑唯一实现）。
- **修复内容**：
  ① 后端内核迁至 `core/excel_export/`（`widths.py` / `workbook.py` / `streaming.py` / `mixin.py` / `schema.py`），与 `core` 工具单一仓库定位一致；11 个 ViewSet 统一 `core.excel_export.ExportExcelMixin`（DR-4），`_export_mixin.py` 删除。`build_excel_export_response(..., params=...)` 统一解析 `limit`/`offset`，Mixin 与 APIView 共用同一分批语义。
  ② 前端新增 `src/utils/fileDownload.ts`（`downloadBlobFile()`，唯一 Blob 下载实现 + `Content-Disposition` 文件名解析），`excelExporter.ts` 与 `templateExport.ts` 改调，`useExcelExport.ts` 通用流程不动。
  ③ `OperationLogDetails.vue` 抽取 `buildQueryParams()` 供列表与导出共用；`operation_log_filters.py::parse_operation_log_filters` 成为列表/导出参数解析单一入口。
- **证据**：`pytest apps/assetmanagement apps/usermanagement core` = **1229 passed**；`--cov=core.excel_export` 各模块 89%–100%、`operation_log_service.py` 99%、整体 **97.37%**（CT-2 门槛 80%）；`ruff check ... --config lint.mccabe.max-complexity=10` = All checks passed（含 C90）；`mypy . --strict` = 27 errors in 12 files，与本条改动文件**零交集**（零新增）；`npx vitest run` = 138 files / 1878 tests passed，覆盖率 statements 92.7%；`scripts/check_duplicate_invariants.py` PASS。
- **验证命令**：`python -m pytest apps/assetmanagement apps/usermanagement core -q`；`python -m mypy . --strict`；`python -m ruff check . --config lint.mccabe.max-complexity=10`；`npx vitest run`；`python scripts/check_duplicate_invariants.py`。
- **契约影响**：`ExportExcelMixin` 首次挂 `@extend_schema`，致 10 个既有资产导出端点的 200 响应声明由错误的 `application/json` 更正为 xlsx 二进制（运行时行为零变化——端点本就 `as_attachment=True` 返回 xlsx）。`oasdiff breaking` 报 10 × `response-media-type-removed`，经用户 2026-09-26 人工拍板批准（§1.3 红线确认）；实测 CI 该步不拦截（本地 v1.29.1 对合成真破坏用例亦退出 0）。无运行时消费方依赖旧声明——全仓仅 CI + 文档引用基线，前端资产导出仍走客户端路径。
- **遗留（已由 A-42 关闭，2026-09-26）**：员工导出不接受列表搜索/状态/部门筛选（后端 `EmployeeViewSet.get_queryset()` 无筛选入参），原登记 **BF-047**。BF-047 已落地 `get_export_queryset()` 钩子 + `_filtered_employee_queryset()` 单一入口，员工导出与列表/搜索/统计同口径，详见 A-42。
- **回滚风险**：中——schema 侧回滚需同步还原基线；内核迁移为纯重构，`test_export_excel` / `test_export_excel_rbac` / `test_employee_export` / `test_operation_log_export_scope` 四套共 50 例锁定行为。

### A-42. 【关闭 2026-09-26】员工域取行口径四处分叉 + 声明/消费不一致（DR-1 / DR-3；BF-047）
- **编号**：顺延登记（A-42 前序为空）。**状态**：✅ 已关闭 | 关闭日期：2026-09-26 | 登记来源：BF-047 修复（承接 A-41 遗留）
- **判定（DR-1 业务逻辑唯一实现 + DR-3 查询统一入口）**：同一语义「当前可见的员工集合」在**四条路径**上各自独立实现，且互不一致——

  | 路径 | `keyword` | `employee_status` | `department_code` |
  |---|:---:|:---:|:---:|
  | 列表 `list` | ❌ 不消费（只认 DRF `search=`） | ✅ | ⚠️ 只认 ORM 别名 |
  | 搜索 `search` | ✅ | ❌ | ❌ 静默失效 |
  | 统计 `statistics` | ❌ | ❌ 忽略 | ❌ 忽略 |
  | 导出 `export` | ❌ | ❌ | ❌ 忽略 |

  ① **取行口径分叉**：`global_search` 直调 `EmployeeSelector.search_employees(keyword)`（`base=None` 自建基准），`statistics` 直调 `get_employee_statistics()`（内部三处独立 `Employee.objects`，与列表 queryset 无关），`export` 走 `ExportExcelMixin` 的 `self.get_queryset()`（不跑 `filter_queryset`）——三处各写一套「哪些行可见」的判定。
  ② **声明/消费不一致（`department_code` 静默失效）**：`filterset_fields` 的值必须是**模型字段路径**，而 `department_code` 挂在关联对象上（`Employee` 上无此字段），写业务名会在构造 filterset 时抛 `FieldDoesNotExist`——于是前端 `ContactsView.vue` 两个分支（`getFuzzySearch` / `getList`）都传业务名，**列表**只认别名故无效、**搜索**不跑 `filter_queryset` 故无效，两个控件均**静默失效无提示**。同型面：DRF `SearchFilter` 的 `?search=`（`search_fields` 不含部门名、无状态别名映射）与 `selector.search_employees` 的 `?keyword=` 两套搜索语义并存，前端只用后者。
- **修复内容（DR-1 收敛）**：
  ① `core/excel_export/mixin.py` 新增 `get_export_queryset()` 钩子（默认 `return self.get_queryset()`），`export_excel` 改走该钩子。**未采用**「直接把 `mixin.py` 改成 `self.filter_queryset(self.get_queryset())`」——全局 `DEFAULT_FILTER_BACKENDS` 生效，该改法会连带改变 10 个资产导出端点的行序/搜索行为（越界）；改钩子后 11 个未覆写端点行为字节级不变。
  ② 新建 `apps/usermanagement/employee_filters.py`（**本项目首个 FilterSet 类**）：`department_code` 显式 `field_name` 映射到关联字段路径并兼收 ORM 别名，**前端零改动**即修复两分支静默失效（用户拍板 B2 方案：不改前端声明、不删别名，避免 §1.3 参数删除审批）；`employee_status` 用 `ChoiceFilter` 保住既有取值校验与 OpenAPI enum（初版误用 `CharFilter`，重导出基线时发现 enum 消失即回退，注释留痕"不得降级"）。
  ③ `EmployeeSelector.search_employees(keyword, base=None)` 支持在调用方 queryset 上叠搜索；`get_employee_statistics(queryset=None)` 三处独立 `Employee.objects` 收为单一 `base`。
  ④ `EmployeeViewSet._filtered_employee_queryset(keyword)` 成为员工域取行口径唯一实现，`list` / `global_search` / `get_export_queryset` / `statistics` 四条路径共用。
  ⑤ 前端：`usePaginationSearchState` 新增**可选** `onSearchStateChange` 回调（含 `clearSearch` 出口——`performSearch` 收不到空串，缺此出口则清空后搜索词残留），`userStore` 新增模块级 `currentKeyword` + trim 归一化 setter，`useUserExcelExport` 按搜索词转发 `params`。
- **证据**：先红后绿——`git stash` 仅回退 3 个后端源文件（保留测试）后 `pytest test_employee_filters + test_employee_export + test_export_excel` = **15 failed / 22 passed**（三类缺陷逐条命中）；恢复后同三套件 **37 passed**。全量 `pytest --cov=.` = **1581 passed**、整体 **85.86%**（CT-2 门槛 80%）；`ruff check .` = All checks passed（含 `--select C90 --config lint.mccabe.max-complexity=10`）；`mypy . --strict` = Success, 216 files；`manage.py spectacular --validate` = components 零漂移 + paths 零增删 + 参数差异仅 `+department_code` ×3（无删除项）；`check_duplicate_invariants.py` PASS（G-1~G-5）；`check_frontend_invariants.py` PASS。前端先红后绿 3 failed → 14 passed；`npx vitest run --coverage` = **138 files / 1893 tests passed**，statements 92.72% / branches 87.34% / functions 87.17% / lines 93.51%，`userStore.ts` 98.46%（Store ≥90%）；type-check / lint / format:check 全 0。
- **验证命令**：`python -m pytest apps/usermanagement/tests/test_employee_filters.py apps/usermanagement/tests/test_employee_export.py apps/assetmanagement/tests/test_export_excel.py -q`；`python -m pytest --cov=. --cov-fail-under=80 -q`；`python -m mypy . --strict`；`python -m ruff check . --config lint.mccabe.max-complexity=10`；`python manage.py spectacular --format openapi-json --file api-schema-baseline.json --validate`；`npx vitest run --coverage`；`python scripts/check_duplicate_invariants.py`；`python scripts/check_frontend_invariants.py`。
- **契约影响**：纯增量（新增请求参数 `department_code` ×3 端点，components 与响应体零变化），未触发 §1.3。**不删除** `employee_department__department_code` 别名（删参数须人工审批），已登记技术债与退场条件。
- **OpenAPI 手工声明覆盖机制（收尾复查新增教训）**：`@extend_schema(parameters=…)` / `responses=…` 与 drf-spectacular 自动注入是**同名覆盖、非互补合并**——手工声明不补全也不校正。本次三处同源：①`global_search` 手工写 `employee_status` 削平了 FilterSet 自动注入的 enum/title（**已修**：删手工声明，声明权交回 `employee_filters.py`，即 DR-1 在文档层的延伸）；②`ExportExcelMixin` 共享参数覆盖掉导出端点的筛选参数（**BF-049** 待修）；③`statistics` 手工 `responses=EmployeeDetailSerializer(many=True)` + `name` path 参数未被校正（**BF-050** 待修）。**可推广结论：凡 FilterSet / 分页器 / 认证类已能自动产出的声明，不要手工再写一遍。**
- **遗留**：`scripts/check_function_length_guard.py` FAIL，但为**存量且与本次改动零交集**（`apps/assetmanagement/services/recycle_asset_service.py` `_finalize_broken_or_lost()` 53 行 / `create_recycle_asset()` 52 行未登记台账；该文件本次未改动，工作树 == HEAD）——留待 BR-4 批次拆分，非本条射程。导出行级 RBAC 缺失见 B-24。
  - **2026-11-06 订正（批次 12 F20 证据闭合）**：上述「遗留」为**陈旧信息**——53/52 反弹（210cfa7 格式化重排）早已由 `4cc80b8`（2026-09-26）拆分修复（抽 `_create_broken_or_lost_record` + 塌缩 broken/lost 双分支，见 BR-4 台账头「规模化回归事故」段），2026-11-06 `check_function_length_guard.py` 权威复测 `[PASS] 0 超长/0 未登记`；「留待 BR-4 批次拆分」不再成立（以 BF-181 §五与审计报告 2026-11-06 续记为准）。
- **回滚风险**：低—中——筛选语义为纯增量，回滚只需还原 4 个源文件；但 `ChoiceFilter` 的 enum 契约须随 `api-schema-baseline.json` 一并还原。

### A-43. 【关闭 2026-09-26】员工域「行集合授权口径」缺失 + 三个旁路绕开取行口径（B12 未落地 / DR-3；BF-048，闭合 B-24）
- **编号**：顺延登记（A-43 前序为空）。**状态**：✅ 已关闭 | 关闭日期：2026-09-26 | 登记来源：BF-048 修复（承接 A-42 / B-24）
- **判定（B12 未落地 + DR-3 三处旁路）**：A-42 收敛了「筛选口径」，但「授权口径」从未定义——根级 B12 要求「Selector 层**必须**实现 `get_queryset_for_user(user)`」，员工域是**唯一**未落地的域。修复中另发现**三个旁路绕开取行口径**，即同一语义「当前可见的员工行集合」共 4 处独立实现（列表族 1 处 + 旁路 3 处）：

  | 旁路 | 原实现 | 越权面 |
  |:---|:---|:---|
  | `active_employees` | 裸 `EmployeeSelector.get_active_employees()` | 全公司批量 PII |
  | `by_auth-user/{auth_id}` | 裸 `Employee.objects.select_related(...).get(...)` | ID 可枚举任意员工 |
  | `employees/{jobcode}` | 用未 `filter_queryset` 的 `self.queryset` | 工号可枚举任意员工 |
  | `retrieve` | 经声明式筛选但**无行级** | **本条新发现的第 4 个旁路**：任意登录用户按工号读任意员工档案 |

- **修复内容（DR-3 查询统一入口，零新业务规则）**：① `core/department_scope.py` 新增 `get_employee_scoped_queryset_for_user(user, qs)`——完全委托既有 `get_department_codes_for_user` + `filter_queryset_by_department(qs, codes, "employee_department")`，与 `get_asset_linked_queryset_for_user` 命名同型，**不新立任何范围规则**（DR-1）；② `EmployeeSelector.get_queryset_for_user(user)`，与 `UnregisteredAssetSelector` 同型；③ 收窄入口**唯一化**为覆写 `EmployeeViewSet.get_queryset()`——因 DRF `get_object()` 内部即 `filter_queryset(get_queryset())`，一次覆写即覆盖 list/retrieve/search/statistics/export **5 条路径**（**`retrieve` 的修复是覆写的副产品**）；④ 三个旁路显式改走 `get_queryset()`。
- **人工决策（2026-09-26 拍板）**：dept_manager = 本部门+全部下级部门（与 `OperationLogSelector._scope_by_user` 同源）；`statistics` 聚合随之收窄判定为**非 §1.3 红线**（无迁移/响应结构不变/不碰 FSM/不改枚举）但按 P1 走轻量审批；`active_employees` 一并收窄（前端实测 0 消费方，不收窄即等于留一个批量 PII 口子）。
- **修复中发现的两个附带缺陷**：`by-auth-user` 畸形 `auth_id` → `ValueError` **500**（已收敛 404）；**更关键的是自测抓到的实现级 bug**——首版把转换失败的 `auth_id` 回落 `None`，而 `filter(auth_user_id=None)` 会去匹配「未绑定账号的员工」并**误返 200**（收窄实现自身变成新的泄露面）。**教训：行级收窄代码必须被负例测试覆盖，正例锚定「谁能看见」不够。**
- **证据**：`test_employee_rbac_scope.py` **14 用例全通过**（三态语义 + statistics 聚合==可见行数 + **导出行集合==列表行集合** + search 不可越权 + 3 旁路 + retrieve 越权 404 + by-auth-user 正反两面 + 畸形 ID）；`pytest apps/usermanagement` **153 passed**；`pytest` 全量 **1594 passed**；`ruff check .` / `ruff format --check .`（328 files）/ C90 三门禁 exit 0；`check_function_length_guard.py` `[PASS] 0 超长`；`mypy --strict` **改动文件零错误**（全量 27 errors / 12 文件**均为存量**，见下方「事实订正」）；`spectacular --validate` 退出 0，重导出后**仅 description 文本 + 增量参数，零 schema/响应/参数删除**。
- **验证命令**：`python -m pytest apps/usermanagement/tests/test_employee_rbac_scope.py -q`；`python -m pytest apps/usermanagement -q`；`python -m pytest -q`；`python -m ruff check .`；`python -m ruff format --check .`；`python -m ruff check . --select C90 --config lint.mccabe.max-complexity=10`；`python scripts/check_function_length_guard.py`；`python -m mypy . --strict`；`python manage.py spectacular --format openapi-json --file api-schema-baseline.json --validate`。
- **契约影响**：`statistics` 聚合**数值范围**随调用者权限变化（结构/字段名不变），8 个端点的**返回行集合**收窄。逐条比对 §1.3 四项红线均不命中，判定**不触发 [HALT]**，但按 P1 走轻量审批包；已写「对外行为变更声明」章节供外部消费方自查。
- **规则留痕**：`Rules_Fiels/backend-business-rules.md` 新增 §4.7「员工域细则（增补，4.2 矩阵原文不改）」，v1.16 变更日志；Bug 活账本 BF-048 状态 → ✅ 已修复。
- **事实订正（2026-09-26）**：A-42 证据行原写「`mypy . --strict` = Success, 216 files」，**与实测不符**——同命令实测为 `Found 27 errors in 12 files`（`dateutil` stubs、untyped 第三方库等）。该 27 项与 A-42/A-43 改动文件**零交集**（mypy 错误按文件自洽，改动文件实测零错误），属**存量**，但 A-42 的「Success」结论据此订正为「改动文件零错误 / 全量 27 存量」。此前多条提交自述的「27 存量不变」与本次实测一致。
- **遗留**：`get_department_by_jobcode` 返回部门而非员工档案，跨部门部门可见性未评估；`mypy . --strict` 27 项存量（12 文件）未处理。
  > **【遗留项订正 2026-10-13】** 上句「mypy 27 项存量未处理」**已推翻**——`.venv` 规范环境复跑实为 **0 errors / 209 files**（检查报告 Q-08，2026-09-25；CI 同口径 mypy --strict = 0 errors，AGENTS CT-7 事故实证）。推翻根因：**工具链钉版对齐，非代码修复**——`dev.txt` 钉 mypy 2.1.0 + django-stubs 6.1.0 + djangorestframework-stubs 3.18.0；此前「27」系用户级过期桩（django-stubs 5.2.9 / drf-stubs 3.16.9）误报，**非真实债务、非被悄悄清零的债**（本条显式留此语境防未来 reader 误判）。原文其余证据行（A-41/A-42/A-44/A-46 等「27 存量不变」）为各条提交当时的钉版前快照，属历史留痕，不回溯改写。
- **回滚风险**：低——收窄为纯读取侧约束，无迁移/无枚举/无 FSM 影响；但**回滚即恢复 P1 越权**，须同步回滚 `test_employee_rbac_scope.py` 与 §4.7 文档，否则回归屏障与规则会与代码矛盾。


---

### A-44. 【关闭 2026-09-26】OpenAPI 声明失真的两条独立机制（`_is_list_view()` 门控 + 手工声明只替换不校正）（DR-1；BF-049 / BF-050）
- **编号**：顺延登记（A-44 前序为空）。**状态**：✅ 已关闭 | 关闭日期：2026-09-26 | 登记来源：BF-049 / BF-050 修复
- **判定（同一失真机制在多端点重复发生）**：两处端点各自出错，但根因是**两条互不相同**的框架机制——把它们当一条会导致误修（BF-049 登记时即把机制 ② 当成 BF-049 的根因，实测不成立，已订正）：

  | # | 机制 | 表现 | 重复面 |
  |:--|:--|:--|:--|
  | ① | `AutoSchema.get_filter_backends()` 受 `_is_list_view()` 门控，非 list 响应**整体关闭**筛选参数发现 | 端点支持筛选但文档没有 | 员工 `export`（xlsx 二进制）、员工 `statistics`（聚合字典）——**同一 ViewSet 2 处** |
  | ② | `@extend_schema(parameters/responses=…)` 与自动注入是**同名覆盖**而非互补合并，且不校正 | 手工写错直接进基线 | `statistics`（错误 `responses` + 幽灵 path/分页参数）、`global_search`（削平 enum，BF-047 回归）——**3 处** |

- **重复实现面（DR-1 视角）**：修复前全仓**零处**对这两条机制有显式处理，每个受影响端点各自"手写补丁或干脆不写"；现已把机制 ① 收敛为**单一机制件** `core/schema.py::ForceFilterDiscoverySchema`（通用，非员工域专用），把机制 ② 的共享声明收敛为 `core/excel_export/schema.py::EXPORT_ACTION_SCHEMA`。
- **修复内容**：① 新增 `ForceFilterDiscoverySchema` + ViewSet 显式 opt-in 名单 `frozenset({"export_excel", "statistics"})`（**禁改全局启发式**，OS-1）；② `EXPORT_ACTION_SCHEMA` 抽为 Mixin `@extend_schema` 单一来源，子类重声明 action 时复用（OS-4）；③ `EmployeeStatisticsDataSchema`（`inline_serializer`）描述聚合结构，删 `PaginatedEmployeeDetailList`（`statistics` 唯一引用点）与 3 条幽灵参数；④ DR-5/BR-6 强制拆分：`employee_view.py` 505 行 → `EmployeeQueryActionsMixin`（260 行）+ 主类 **376 行**。
- **最易复发的坑（OS-2）**：opt-in 名单里是 **action 方法名**（`export_excel`）而非 `url_path`（`export`）——写错**不报错、不警告、静默不生效**。本次首版即踩中，靠基线 diff 才发现。
- **证据**：重导出后基线 diff **仅 2 个目标端点** + 组件 `+EmployeeStatistics` / `-PaginatedEmployeeDetailList`；`export` 参数 = `keyword` + `limit`/`offset` + 自动找回的 `department_code`（含别名）/`employee_status`(enum 完好)/`ordering`/`search`，与运行时逐项对应；`/list`、`/search` 及 11 个导出端点**零变化**；新增护栏 `test_employee_openapi_contract.py` **6 用例**（含**反向护栏**：10 个裸资产导出端点不得被过度声明）；全量 **1601 passed**；ruff check/format、C90、BR-4 全过；改动文件 `mypy --strict` 零错误（全量 27 errors / 12 文件为存量，未新增）。
- **为什么能长期潜伏**：BF-050 的三处错误在 **1595 用例全绿**下存在——既有测试全部断言 HTTP 行为，**无一处断言文档**。`test_employee_rbac_scope.py` 能证明聚合值等于可见行数，却无法发现"文档把它说成分页数组"。故 OS-7 规定契约端点必须有对照运行时事实的 schema 护栏，且必须含反向护栏。
- **验证命令**：`python -m pytest apps/usermanagement/tests/test_employee_openapi_contract.py -q`；`python -m pytest -q`；`python -m ruff check .`；`python -m ruff format --check .`；`python -m ruff check . --select C90 --config lint.mccabe.max-complexity=10`；`python scripts/check_function_length_guard.py`；`python -m mypy . --strict`；`python manage.py spectacular --format openapi-json --file api-schema-baseline.json --validate`。
- **契约影响**：`statistics` 200 响应 `PaginatedEmployeeDetailList` → `EmployeeStatistics`（**响应组件替换**），删 3 条幽灵参数；`export` 新增 6 个参数。逐条比对 §1.3 四项红线：未删/未重命名 API 字段或表、`code` 语义未变、未动 FSM 主流转路径、跨端枚举未改（`employee_status` 仍 `enum[3]`）——**判定不触发 [HALT]**，但属跨端契约变更，`oasdiff breaking` 须由 CI `api-schema-check` job 最终判定（本地无 `oasdiff`）。**外部消费方提示**：若有生成客户端读 `statistics` 的分页数组结构，需改为读聚合对象。
- **规则留痕**：`Rules_Fiels/backend-business-rules.md` 新增 §4.8「OpenAPI 契约声明细则」，OS-1~OS-7，v1.17 变更日志（并订正 v1.16 只改 changelog 未升头部版本的失真）；Bug 活账本 BF-049（**部分修复**）与 BF-050 状态 → ✅ 已修复。
- **BF-049 标注"部分修复"的原因**：其余 10 个资产导出端点走 Mixin 默认 `get_export_queryset()`，**运行时不执行 `filter_queryset`**，只声明 `limit`/`offset` 属**如实**而非失真。**未修且不应"修"**：禁止为迁就文档去改运行时口径（OS-5 双向红线）。
- **遗留**：① `components.securitySchemes` 为空但全局 `SECURITY` 引用 `BearerAuth`（HEAD 即如此，**存量**缺陷）；② `JWTCookieAuthentication` 无 `OpenApiAuthenticationExtension`（BF-051，影响全 API 每个 operation 的 `security` 数组，且本地无 `oasdiff` 可验 breaking，**已延后**至独立批次）；③ `?search=` 与 `?keyword=` 匹配语义不一致（`search` 命中字段名、`keyword` 命中半角昵称），属语义设计问题未处理。**〔2026-10-13 订正：已于次日 `c1ff7dd`（2026-09-27）消解——双语义定性为既定设计，`employee_search.py` 文档化 + `test_employee_search_contract.py` 16 条合同测试护栏化，前端 keyword-only；本行为登记时点（2026-09-26）留痕，不回溯改写〕**
- **回滚风险**：中——`statistics` 响应组件替换会被 `oasdiff` 判为 breaking，回滚须同时回滚护栏、§4.8 与基线，否则文档与规则将与代码矛盾。


---

## B — 待修复（To Fix）

### B-1. 审计适配器克隆（DepartmentAuditAdapter vs EmployeeAuditAdapter）
- **判定**：克隆（结构同构：try/except + GenericAuditService 委托 + record_code/app_label/description 模式），差异仅为模型字段与 app_label；Employee 版多一个 `log_state_change`。
- **位置**：`apps/usermanagement/audit_adapter.py` vs `apps/usermanagement/employee_audit_adapter.py`（log_create/log_update/log_delete 三方法同构）。
- **修复建议**：抽公共基类 `BaseAuditAdapter`（参数化 app_label/实体名/快照字段），约省 150 行。
- **状态**：✅ 已关闭（2026-08-24，commit a7fb4ca）。提取 `safe_audit_log()` 辅助函数，3 个适配器（department/employee/role）全部收敛；修复 exc_info 漂移（6 处）。净减 29 行。
- **验证命令**：`ruff check apps/usermanagement/audit_adapter.py apps/usermanagement/employee_audit_adapter.py apps/usermanagement/role_audit_adapter.py apps/usermanagement/audit_helper.py`

### B-2. types/outasset.ts::outassetStatusMapping 死副本
- **位置**：`src/types/outasset.ts:47`，与 `src/utils/Format.ts::outassetStatusMapping` 内容完全一致。
- **证据**：全仓仅 `types/outasset.ts` 定义导出，无任何消费方 import 它（`@/types/outasset` 的 outassetStatusMapping）。
- **修复建议**：删除该导出（属公共导出面变更，需批准后执行）；保留方为 `Format.ts`（被 useOutAssetDetailCards / OutAssetBasicDetails 消费）。
- **优先级**：低。**状态**：✅ 已修复（2026-09-09 复核核实，前端 commit `bbccfbe` M-7 状态映射去重统一）——`types/outasset.ts` 的死副本导出已删除，保留方为 `Format.ts`；文件头注释仍提及该方法名（无害，指引至 Format.ts）。

### B-3. asset_lifecycle_view.py 三重复制 ViewSet（Broken/Lost/Found）
- **判定**：克隆（batch_delete/batch_create/by_asset/get_queryset/get_serializer_class/get_permissions 90% 同构）。
- **位置**：`apps/assetmanagement/views/asset_lifecycle_view.py`（338 行，三 ViewSet 各 ~105 行）。
- **修复建议**：提取 `AssetLifecycleViewSetBase` 基类，子类声明化（batch_create 按方案 A 留在子类）。
- **状态**：✅ 已关闭（2026-08-24，commit 0259664）。asset_lifecycle_view.py 338→127 行 + 基类 _lifecycle_base.py 145 行；batch_create 按方案 A 留在 Broken/Lost 子类。
- **验证命令**：`python -m pytest apps/assetmanagement/tests/test_lifecycle_view_api.py apps/assetmanagement/tests/test_batch_contract_snapshot.py -q`（48+ 用例锁定契约）

### B-4. MAX_BATCH_SIZE=100 重复定义（31 处/17 文件）
- **判定**：常量重复（另有 core/batch_mixins.py DEFAULT_MAX_BATCH_SIZE=100 存量定义）。
- **位置**：apps/assetmanagement/serializers/*、apps/usermanagement/services/employee_service.py、department_service.py 等。
- **修复建议**：收敛至 core/constants.py::MAX_BATCH_SIZE；序列化器 validate 方法体去重列为后续独立提交。
- **状态**：✅ 已关闭（2026-08-24，commit 550a9af）。常量收敛至 core/constants.py；batch_mixins fallback 改为常量引用；字面量残留 0 处。序列化器 validate 方法体去重列为后续独立提交。
- **复现补记（2026-11-02，批次 5 M-07）**：`DEFAULT_MAX_BATCH_SIZE` 虽已收敛，14 处调用点仍以显式实参 `max_batch_size=MAX_BATCH_SIZE` 逐文件回传同一常量（审计 M-07 定性「参数伪装的重复链」，B-4 同型回潮）。已删除 14 处显式实参统一回落 batch_mixins 默认值（提交 1cc185f）；`rg "max_batch_size=" apps` 生产 0 命中（batch_mixins 形参定义与其 docstring 合规保留）。护栏未覆盖此形态（G-1~G-8 值域外），以补记留痕代替新增不变量。
- **验证命令**：`rg -n "MAX_BATCH_SIZE = 100" --glob "*.py" asset_management_backend`（预期无命中）

### B-5. batch-result dict 手写组装（Service 层 10+ / View 层 10+）
- **判定**：克隆（循环 + try/except AppValidationError 取 error_code + 兜底 INTERNAL_ERROR + 结果 dict 组装）。
- **位置**：employee_service.py:289-342 等；View 层 batch_create/batch_delete action 二次搬运。
- **修复建议**：复用既有 core/batch_mixins.py::batch_execute/batch_delete_execute；View 层新增 BatchResponseHelper（message 必须由调用方显式传入，禁止默认兜底文案）。
- **状态**：✅ 已关闭（2026-08-24，commits e85b6cf/90adf24/d7d2351，第二阶段收编剩余 10 处）。
  - damaged/waste：View 手写循环下沉至 Service.batch_delete_*（错误码透传修正漂移，
    前端证据 b5-frontend-error-code-search.md）
  - asset_type/contract/storage/out_asset/recycle batch_delete → delete_response
  - asset_type batch_create 逐条推导式 → create_response（many=True 等价性实证锁定）
  - unregistered：CREATE_FAILED 单码制消灭（三层异常分层）、MAX_BATCH_SIZE 常量化、
    组装迁移 delete_response；**400 超限契约按原样保留**
  - 例外保留：repair_asset 静态 message"批量删除完成"；unregistered 400 超限契约
- **验证命令**：`python -m pytest apps -q`（864 全绿）+ 基线快照 test_b5_baseline_snapshot.py

### B-6. employee_service / department_service 批量方法镜像结构
- **判定**：克隆（batch_create_*/batch_delete_* 循环骨架逐行同构，仅模型与单条方法名不同）。
- **位置**：apps/usermanagement/services/employee_service.py vs department_service.py。
- **修复建议**：随 B-5 迁移至 batch_execute 自动解决，不额外抽泛型实体函数（避免 mypy 类型推断退化）。
- **状态**：✅ 已关闭（随 B-5，commit d0a78dc）。循环框架已收敛至 batch_execute，两 Service 仅剩声明式闭包差异。
- **验证命令**：同 B-5。

### B-7. throttles.py 登录用户名提取逻辑三重复制
- **判定**：克隆（LoginRateThrottle.get_cache_key 与 LoginLockoutThrottle._get_username/get_cache_key 完全相同，含相同 silent except）。
- **位置**：core/throttles.py。
- **修复建议**：提取模块级 `_extract_login_username(request, owner)`；**日志前缀按类名保留原文**（LoginRateThrottle/LoginLockoutThrottle 各自文案不变）。
- **状态**：✅ 已关闭（2026-08-24，commit 76b0180）。提取模块级 _extract_login_username(request, owner)，日志前缀按类名保留原文。
- **验证命令**：`rg -n "无法读取请求数据" core/throttles.py`

### B-8. 【新发现】员工批量创建失败条目携带部门时响应 500
- **判定**：存量缺陷（非重复代码，但由 B-5 快照测试暴露）。
- **证据**：`EmployeeService.batch_create_employee` 将 validated_data 原样放入 fail_items[].input_data；当条目含 employee_department_code 时 validated_data 中 employee_department 为 Department 模型对象，DRF JSON 渲染抛 `TypeError: Object of type Department is not JSON serializable` → 500。
- **位置**：apps/usermanagement/services/employee_service.py:289-342（input_data 组装处）。
- **修复建议**：input_data 改存原始请求 dict（serializer.initial_data）或对模型对象做序列化降级；需人工确认后单独 PR。
- **优先级**：高（用户可触发的 500）。**状态**：✅ 已关闭（2026-08-24，commits 8403b10/bb5c785）。
  采用 BatchResponseHelper.create_response 新增 request_items 参数方案：失败条目 input_data 以
  serializer.initial_data 按 index 回写（键名/值与用户提交逐字一致，天然可序列化）。
  受影响 4 端点（employees/assets/out-assets/recycle-assets batch-create）全部接入；
  排查确认 departments/lifecycle/contract/asset_type/storage 无 SlugRelatedField 不受影响。
  遗留：unregisteredasset 的 CREATE_FAILED 变体另行登记治理。
- **验证命令**：`python -m pytest apps/assetmanagement/tests/test_batch_contract_snapshot.py -q`
  （含 B-8 回归屏障用例：移除 request_items 传参即精确复现修复前 500）

---

### B-10. 【新发现】unregistered batch-create 早退分支误用 error_response 参数致 500
- **判定**：存量缺陷（2026-08-24 B-5 基线快照测试暴露）。
- **证据**：`error_response()` 签名为 (message, errors, status_code)，无 data 参数；
  空 items 与超限两分支调用 `error_response(data={"message": ...})` 抛 TypeError，
  被全局异常兜底转为 500（代码意图为 400）。
- **位置**：apps/unregisteredasset/views.py L243、L245-247。
- **修复**：commit d784848 改为正确 message= 传参，恢复 400 契约；基线快照锁定。
- **状态**：✅ 已关闭。

---

### B-11. 【新发现 2026-09-01】后端同名模块死文件簇（模块被同名包遮蔽）
- **判定**：死代码 + 维护误导（非双活实现，实际运行走包目录）。
- **证据**：`apps/assetmanagement/` 下 5 个被 git 跟踪的根级 .py 与同名包共存，Python 导入系统
  中包优先于同名模块（实测 `django.setup()` 后 `serializers.__file__` 等全部解析到包 `__init__.py`），
  根级文件永不可达：`serializers.py`（1846 行）、`views.py`（1507 行）、`operation_log_service.py`
  （612 行，全仓零引用）、`services.py`、`selectors.py`。且死文件仍在被持续维护
  （serializers.py 最后修改 2026-08-23 `32a6eb9`，views.py / operation_log_service.py 2026-08-24），
  存在"改了不生效"的误导风险；均超 500 行且无 TECHNICAL_DEBT 标记（DR-5 风险面）。
- **验证命令**：`DJANGO_SETTINGS_MODULE=config.settings.test python -c "import django; django.setup(); import apps.assetmanagement.serializers as s; print(s.__file__)"`
- **修复建议**：确认无 importlib 按路径加载后，直接删除 5 个死文件（零行为变更，1063 测试回归验证）。
- **优先级**：高（维护成本与误导风险）。**状态**：✅ 已修复（2026-09-09 核实，后端 commit `c64675c` "删除5个被包遮蔽的死文件（~4800行不可达代码）"）——5 个根级死 .py（serializers/views/operation_log_service/services/selectors）已全部删除，根级仅剩正常模块（admin/apps/audit/urls 等）。

---

### B-12. 【新发现 2026-09-01】前端员工状态映射双源（键集与文案不一致）
- **判定**：重复定义（DR-1 风险面，改标签易漏改一处）。
- **证据**：`src/utils/statusMapping.ts` `EMPLOYEE_STATUS_MAP`（active/left/retirement → 在职/离职/退休）
  与 `src/utils/Format.ts:247-252` `userStatusMapping`（active/left/retirement/dismissed → 在职员工/
  离职员工/退休员工/辞退员工）键集与文案均不一致，两份独立维护。
- **修复建议**：Format 侧改为从 `EMPLOYEE_STATUS_MAP` 派生并补 dismissed 键，收敛单一来源。
- **优先级**：低。**状态**：✅ 已修复（2026-09-09 核实，前端 commit `2ced9dd`）——Format.ts `userStatusMapping` 已改为从本地 `USER_STATUS_DISPLAY_MAPPING` 派生（Object.fromEntries + '员工' 后缀，L272-274，注释明示单一事实源），双源文案维护问题消除。实现与原建议有两点偏差，均合理：① dismissed 键未补——`EmployeeStatus` 枚举本身仅 active/left/retirement 三态，原报告所称 dismissed 分支已不存在于类型层；② 派生源为 Format.ts 本地表而非 statusMapping.ts 的 `EMPLOYEE_STATUS_MAP`——后者是带 tag type 的 UI 标签映射，与纯文案表用途不同，语义上不构成双源。

---

### B-13. 【已修复 2026-09-09】UserBatchImport 模板导出第 9 处的残留内联实现
- **判定**：克隆（`src/components/componentsdetails/detils/UserBatchImport.vue::downloadTemplate` 与 A-17 收敛的同构现有第 9 处，依旧内联 `new ExcelJS.Workbook()`，未走 `downloadExcelTemplate`）。
- **证据（修复前）**：`UserBatchImport.vue:295-325` 手写创建工作簿/表头/示例行/下载；导出的 `userTemplateData` 单元格含**非字符串值**（`排序: 100` 数字），强行走 `downloadExcelTemplate`（签名 `Record<string, string>[]`）会产生类型不匹配，需先规范数据映射。
- **修复方式（2026-09-09 实施）**：`downloadTemplate` 迁移至 `downloadExcelTemplate`（改名 `handleExportTemplate`，与其余 8 组件一致），删除内联实现与 `import ExcelJS`；`templateExport.ts` 参数类型从 `Record<string, string>[]` 拓宽为 `Record<string, TemplateCellValue>[]`（`TemplateCellValue = string | number`），非字符串单元格（`排序: 100`）原样直通，缺失/空值统一补空字符串。配套新增 `src/utils/batchImport/__tests__/templateExport.spec.ts` 4 条用例（CT-4 回归护栏：数值保留 / 空值补空 / 触发下载+成功提示 / 写入失败提示）。
- **优先级**：低（与 A-17 同构但无功能缺陷）。**状态**：✅ 已关闭（2026-09-09，任务清单 ① 合并 PR）。
- **验证命令**：`rg -n "new ExcelJS.Workbook" src/components/componentsdetails/detils/UserBatchImport.vue`（预期 0 命中，实测 0）；`rg -n "import ExcelJS" src/components/componentsdetails/detils`（预期 0，实测 0）；`npx vitest run src/utils/batchImport/__tests__/templateExport.spec.ts`（4 passed）。

---

### B-14. 【新发现 2026-09-10】usermanagement 域同名模块被同名包遮蔽（R6-03 同型死文件，已闭环）
- **判定**：死代码 + 维护误导（B-11 同型，应用级而非根级）。
- **证据**：`apps/usermanagement/views.py`（894 行）与同名包 `views/` 共存，Python 导入系统包优先于同名模块；`urls.py:13` `from apps.usermanagement.views import (...)` 与 `views/employee_view.py:27` 均解析到包（`views/__init__.py:1-13` re-export 5 个 ViewSet）。全仓代码引用仅此两处，其余 `rg "usermanagement\.views"` 命中全为历史文档/注释，无 importlib/字符串路径加载。文件含过期契约残留（`'code': 200` 旧响应格式），持续"改不生效"误导。
- **修复（2026-09-10）**：确认无路径级引用后整文件删除（对齐 B-11 资产域 `c64675c` 处理）；删除后 `python manage.py check` no issues、全量 pytest 1074 passed 回归。
- **验证命令**：`rg -n "apps\.usermanagement\.views" asset_management_backend --glob "*.py"`（预期仅 `urls.py:13` 与 `views/` 包内引用，views.py 模块零命中）；`python manage.py check`（no issues）。
- **优先级**：高（维护误导）。

---

### B-15. 【已关闭 2026-09-22】审计值 JSON 安全归一化双实现（asset_service._normalize vs operation_log_service._to_json_safe）
- **判定**：重复实现（DR-1 风险面）。同一语义「审计快照值归一位 JSON 安全类型」两处各自内联：`asset_service._normalize` 为方法内嵌局部函数（不可跨模块 import，处理 FK→recordcode + Decimal/date/datetime/time/UUID→str），本次修复在日志唯一写入点新增 `operation_log_service._to_json_safe`（模块级，另支持 dict/list 递归）。两实现幂等且结果一致，存在漂移风险（一方改语义另一方不同步）。
- **来源**：BE-05（审计留痕）修复过程中为打通 date 序列化雷（修复前 before/after 含 date 时 JSONField 序列化失败被 `_safe_log` 静默吞掉）在写入收口点新增归一化，未在 out/damaged service 复制第三处；此收敛候选需人工排期。
- **位置**：原 `apps/assetmanagement/services/asset_service.py:192`（`update_asset` 内嵌局部函数）vs `apps/assetmanagement/services/operation_log_service.py:31`。旧条目位置记 `:173（update_asset_info 内嵌）`为早期方法布局，已随本次修正。
- **修复（2026-09-22 实施，用户批准）**：删除 `asset_service.py` 内嵌 `_normalize` 局部函数完整体（原 :192-200 含 `return value`）；before_data 改 `{key: getattr(asset, key) for key in update_data}`、after_data 直传 `update_data` 原值；归一化由 `log_operation` :134-135 已落库的 `_to_json_safe` 幂等收口（行为零变化）。同步删除三个孤儿 import（`from datetime import date, datetime, time` / `from decimal import Decimal` / `from uuid import UUID`，均为 `_normalize` 唯一消费方），保留模块级 `import uuid`（:74 消费）。docstring 归一化表述改指写入收口。未采纳替代案：提升至 `utils/` 公共工具（需动三端且与"写入收口"收敛方针相悖）；跨模块 import 私有 `_to_json_safe`（违反模块封装）。
- **测试（CT-4 新增锚点）**：`test_update_asset_fk_instance` 扩展——update_data 含 FK 模型实例 + `Decimal("2000.00")`，新增快照断言：`before_data` FK 键 == `str(旧类型.recordcode)`、金额 == `"1000.00"`；`after_data` FK 键 == `str(new_type.recordcode)`、金额 == `"2000.00"`。该方法 docstring 本已声明「审计快照归一化」而断言缺失，本次补锚即兑现既有声明。
- **优先级**：低（幂等等效、非缺陷，收敛候选）。**状态**：✅ 已关闭（2026-09-22）。
- **验证命令**：`pytest apps/assetmanagement/tests/test_asset_service.py apps/assetmanagement/tests/test_operation_log_service.py apps/assetmanagement/tests/test_asset_view_api.py -q`（97 passed）；`rg -n "def _normalize|_normalize\(" apps/assetmanagement/services/asset_service.py`（实测无命中）；ruff 两改动文件 0；mypy `asset_service.py` 零新增（其余报错为 dateutil stubs/var-annotated 存量，测试目录经 `.*test.*` exclude 不纳入 gate）。

### B-20. 【已修复 2026-09-18】employee 批量删除守卫直查 Asset（A-19 未收敛的第 4 处裸查询）
- **判定**：DR-3 风险面（资产查询绕过 Selector 层）——`apps/usermanagement/services/employee_service.py`（修复前 L342-357）在批量删除员工守卫中直接 `Asset.objects.filter(asset_applicant_recordcode__in=..., is_deleted=False).values_list(...)`（申请人/保管人两个 recordcode 集合），与 A-19 收敛的三处删除守卫同属「删除前引用存在性检查」家族。
- **与 A-19 差异**：跨 App 引用（usermanagement 查询 assetmanagement 的 Asset）、返回值是 recordcode 集合而非 bool exists。
- **修复（2026-09-18 实施，用户批准）**：新增 `AssetSelector.referenced_employee_recordcodes(employee_recordcodes: Iterable[str]) -> set[str]` 单一实现（豁免清单 #10，保持现状全局语义=无部门范围，仅登记豁免不 scoped）。FK `to_field="recordcode"` 语义下沉至 Selector 并注释留痕；django-stubs 将 FK `values_list(flat=True)` 推算为 pk 类型 int，运行时为 recordcode 字符串，统一 `str()` 归一。employee_service 预检查块改为委托（局部 import AssetSelector，保留 recordcode 提取行，`# type: ignore[var-annotated]` 随类型明确删除）；**闭包注入机制与 _delete_one 不变**，仅预检查生产来源由内联 ORM 收敛为 Selector 委托（先期条目"改动闭包注入逻辑"措辞精化为此）。
- **测试（CT-1/CT-4）**：`test_asset_selector.py` 新增 `TestReferencedEmployeeRecordcodes` 6 条单测（空集/申请人命中/保管人命中/双角色去重/软删资产排除/未引用排除）；`test_service_coverage.py` 新增保管人端到端 `HAS_RELATED_ASSETS` 用例（申请人路径既有用例自动经新方法回归）。
- **优先级**：低（无缺陷、无泄漏，仅入口未统一）。**状态**：✅ 已关闭（修复完成）。
- **验证命令**：`pytest apps/assetmanagement/tests/test_asset_selector.py apps/usermanagement/tests/test_service_coverage.py -q`（66 passed）；全量 1162 passed、整体覆盖率 81.62%；usermanagement Service 层 91.60%；mypy 双 app scoped-strict 改动文件零新增。

### B-21. 【已关闭 2026-09-22】写路径 IntegrityError→业务码兜底多实现（hard_disk_sn ×3 + damaged ×1 → core 单实现）
- **判定**：重复模式（DR-1 风险面）。同一语义「DB 唯一约束冲突 = 并发窗口穿透预检 → 映射为业务错误码而非通用 400」独立内联。**台账低估订正**：初记「双实现」，实测 `hard_disk_sn_service.py` 内部自身三份同构拷贝（:49 `create` / :99 `update` / :154 `batch_save`，均 `except IntegrityError` + 列 token `"harddisk_sn_code"` + `AppValidationError(DUPLICATE_SN_CODE) from exc` + 未命中裸 `raise`），叠加 `damaged_asset_service.py:63`（`create_damaged_asset`，PR-1 修复时按该先例新增，列 token=`asset_recordcode`、错误码 `DUPLICATE_DAMAGED_RECORD`）共 **4 调用点**。
- **来源**：审查报告 #15（B5 TOCTOU）修复过程中发现并登记（§1.8 新发现义务）。
- **修复内容（v2.9.38，DR-1 收敛）**：`core/exceptions.py` 新增 `re_raise_or_map_integrity_error(exc, column_token, error_code, detail) -> NoReturn`（命中 token → `raise AppValidationError(...) from exc`；未命中 → 裸 `raise` 原样重抛）；4 调用点各删 6-8 行内联改 1-4 行委托。落点选 `core/exceptions.py`（AppValidationError 所在地，两 service 已 import，零新增依赖）；不复用 `exception_handler._parse_integrity_error`（handler 私有、按 unique/foreign_key 泛化关键字分类、返回文案而非抛异常——HTTP 层与业务层职责不同层）。设计前置核对：helper 内裸 `raise` 经 `python -c` 实证可从 except 块嵌套调用中正确重抛活动异常。detail/错误码逐字保留（create 用外层 `sn_code`、update 用 `new_sn or harddisk.harddisk_sn_code`、batch_save 静态文案、damaged 用 `asset.asset_code`）。
- **验证命令（门禁口径修正）**：`pytest apps/assetmanagement/tests/test_damaged_asset_service.py apps/assetmanagement/tests/test_hard_disk_sn_service_integrity.py apps/assetmanagement/tests/test_hard_disk_sn_service.py -q` 69 passed（语义锁）；`rg -n 'in str\(exc\)' apps core -g "*.py"` 仅 `core/exceptions.py:141` 一处；`rg -n '"harddisk_sn_code" in str\(exc\)|"asset_recordcode" in str\(exc\)' apps/assetmanagement/services` 0；`rg -c "except IntegrityError" apps/assetmanagement/services -g "*.py"` = 4（except 子句按设计保留调用点，映射逻辑已收敛，grep「except 归零」不成立故弃用）；`python -m ruff check` 3 改动文件 0 错；`mypy` scoped 3 文件 0 错（5 存量错误均在未改动文件：models/selectors dateutil stubs 与 var-annotated）；`python manage.py check` no issues。
- **状态**：✅ 已关闭 | 关闭日期：2026-09-22 | v2.9.38

### B-24. 【已关闭 2026-09-26 → 归档为 A-43】员工域无行级数据权限（RBAC），批量导出放大越权读取面（B12 模式；BF-048）
- **状态**：✅ 已关闭（2026-09-26）——修复内容、决策、证据与回归屏障见 **A 区 A-43**。以下为原始登记内容，保留备查。
- **编号说明**：**跳过已退役的 B-22 / B-23**（二者已分别归档为 A-25 / A-24，见 v2.9.29、v2.9.30 变更记录），复用会让同一编号在本文档内指向两处不同条目，故顺延登记。
- **判定**：DR-3 风险面 + 安全缺口。「当前可见的行集合」只定义了**筛选口径**（A-42 已收敛），从未定义**权限口径**——`EmployeeViewSet.get_queryset_with_bind_status()` 返回全量员工（仅 `select_related`），故 `dept_manager`（持 `CanExportExcel`）可导出**全公司**员工档案（工号/姓名/状态/部门/位置；手机号已被 BF-046 刻意排除）。对照：操作日志侧有 `OperationLogSelector.build_operation_logs_queryset()` 承载 `_scope_by_user`（部门 + 子部门、空列表 `.none()`、`None` 不限），**员工域无对应实现**。
- **与 A-42 的边界**：A-42 修的是「筛选口径分叉」（列与行的**筛选**一致性），本条是「权限口径缺失」（行集合的**授权**边界），二者正交；A-42 修完后「导出 = 列表可见」成立，但「列表可见」本身仍是全量，故本条**不因 A-42 关闭而消解**。
- **与 BF-046 的边界**：BF-046 收敛了导出**列**（最小化 PII），未收敛**行**；批量导出把泄露面从"逐条查询可见"放大为"一次拖走全量"。
- **影响面**：scope 一旦引入，`list` / `search` / `statistics` / `export` 四条路径须同时收窄——**`statistics` 当前为全量聚合，语义会随之变化**（属对外行为变更，须走 §1.3）。
- **状态**：🔴 待修复 | 登记日期：2026-09-26 | 登记来源：BF-047 核查（§1.8 新发现义务）
- **证据**：`get_queryset_with_bind_status()` 全文仅 `select_related`、无任何 `filter`（源码直读）；`dept_manager` 在导出权限矩阵内（`test_employee_export.py::test_export_denied_for_non_export_roles` 注释明确记载"dept_manager **可以**导出"）。[推测] 组织上是否本就期望部门经理可见全公司通讯录，属业务口径未知，**未做用户验证**——故只登记不擅自收窄，避免误伤合法可见性。
- **验证命令**：`rg -n "def get_queryset_with_bind_status" -A 8 apps/usermanagement/selectors.py`（预期无 `filter`）；待修复后补 scope 单测（部门 A/B 夹具镜像 A-29）。

---

### B-25. 【已关闭 2026-09-28 → v2.9.53】合同支付金额三处分叉 + 三条写入路径静默丢弃（DR-1；BF-053 / BF-054 / BF-055）
- **编号**：顺延登记（B-25 前序为空；B-24 已归档为 A-43）。**状态**：✅ 已关闭 | 登记日期：2026-09-28 | 关闭日期：2026-09-28 | 登记来源：v2.9.53 参数层分诊（§1.8 新发现义务）
- **判定**：三处缺陷同属一个根因族——**「`amount_paid` 这个反规范化字段既有多个写入者、又没有单一真值来源」**。`paid_record`（JSON 明细）是唯一事实，`amount_paid`/`amount_unpaid` 是派生缓存，但代码把派生缓存暴露成了可写输入，且**重算只在一处发生**。

- **BF-053｜删除/审核不重算金额（数据一致性）**：`contract_service.py::add_payment_record`（`:122-130`）在追加付款后执行 `amount_paid += amount` 并重算 `amount_unpaid`（结算类状态用 `settlemented_price - amount_paid`，否则 `contract_amount - amount_paid`）；但 `delete_payment_record`（`:304-305`）与 `approve_payment_record`（`:335-336`）只 `save(update_fields=["paid_record", "updated_at"])`，**完全不触碰两个金额字段**。后果：软删（`status → deleted`）一笔付款后，`amount_paid` 仍含该笔且**永不回落**，金额与明细长期不一致。
  - **证据**：`delete_payment_record` / `approve_payment_record` 全文逐行核对（源码直读）；`amount_unpaid` 的 `help_text` 明写「未支付金额**(自动计算)**」（`models/contract.py:108`），与「只在 add 时算」的实现矛盾。
  - **既有测试为何没抓到**：`tests/test_contract_service.py` 17 处调用**只断言 `paid_record` 内容**（如 `:254` 断言 `status == "approved"`），**无一处断言 delete/approve 后的 `amount_paid`**——属 A-44 已记录的「既有测试全部断言 HTTP/业务行为，无一断言跨字段一致性」同型盲区。

- **BF-054｜无法回填历史付款（能力缺失）**：`add_payment_record`（`:110-118`）硬编码 `"date": timezone.now()`、`"payment_method": "bank_transfer"`、`"status": "pending"`，View 层（`contract_view.py:210-212`）也只读 `amount` 与 `description`。后果：上传**已执行**合同时，真实付款日期与支付方式**无法录入**，每笔历史付款还须额外发一次 approve 才能变 `approved`；且全仓**无批量回填入口**。
  - **与用户原始诉求的对应**：本次分诊由用户提问「`amount_paid` 不可写时，上传已执行合同怎么记录支付」触发，该缺口即由此暴露。

- **BF-055｜三条 `amount_paid` 写入路径全部静默失效（前后端断链）**：前端**三条**路径都能构造 `amount_paid`，但**没有一条**能把它送到后端——UI 有输入/校验/映射、后端无接收，DRF 对未声明键**静默丢弃**，全程无报错：
  | 路径 | 前端构造点 | 断链位置 |
  |---|---|---|
  | 单条创建 | `ContractForm.vue:188-195` 输入框存在 | `submitData`（`:379-391`）是**显式白名单**，不含 `amount_paid` |
  | 单条编辑 | 同上，且该输入框**未**绑定 `:disabled="isEdit"`（同文件 `:36/:48/:62/:74/:105/:120` 均已绑定）→ 用户改了以为生效 | 同上 |
  | 批量导入 | `contractBatchImport.config.ts:172` 构造、`transformToApiData` 消费 | `batch_serializers.py::ContractBatchCreateItemSerializer`（`:25-62`）**未声明** `amount_paid`，View 序列化阶段丢弃 |
  - **唯一可用路径是裸 API 客户端**（直接 POST `POST /contracts/`）。
  - **既有测试为何没抓到**：`__tests__/contractBatchImport.config.spec.ts` 有 6 处 `amount_paid` 断言（`:211-224`、`:289-300`），但**只断言前端 payload 构造，不断言后端接收**——断链点在两侧测试的缝隙里。

- **三者的相互依赖（为何不能只修其一）**：BF-053 若按「`amount_paid` = Σ 非 deleted 付款」全量重算，会把「无 payment 记录但有 `amount_paid`」的合同金额**归零**——而该形态恰是 BF-055 未修复前的**常态**（裸 API 写入）。故 BF-055 修完（期初已付有真实入口）之前，BF-053 的重算语义**不安全**。三者须一并处置。

- **修复方向（用户 2026-09-28 拍板）**：① 抽 `_recalc_paid_amounts()` 为**单一实现**（DR-1），`add`/`delete`/`approve` 三处共用；② 创建时把 `amount_paid` **规范化为一条 `approved` 期初付款记录**（`payment_method="opening_balance"`），此后 `amount_paid` 恒等于「Σ 非 deleted 付款」，重算恒等无损，**无需区分「期初基线」**、**无 DB 迁移**；③ `status` **不开放**为用户输入（保持状态机单一入口 + 审批留痕），批量端点内部 add→approve 两步收敛为一次请求；④ 前端三条路径接通（`submitData` 补字段、编辑态禁用改由付款记录 UI 维护、批量 item 补字段）。
- **[推测]** 三条写入路径的失效**自 `amount_paid` 被加入这些前端界面时即存在**，非近期回归；**引入时点未考证**。`.vue` 文件的 `submitData` 白名单与后端序列化器字段集之间**无任何一致性护栏**，同类断链在其他域可能复发（本条只登记已实证的合同域 3 处）。

- **修复内容（v2.9.53，DR-1 收敛）**：
  1. **单一重算实现**：`contract_service.py` 新增 `_parse_paid_record` / `_sum_active_paid` / `_recalc_paid_amounts`（含脏 JSON 三段容忍：金额非数字、数组型纯文本、缺 payments 键），`add_payment_record` / `delete_payment_record` / `approve_payment_record` 三处共用（BF-053）。
  2. **批量回填能力**：新增 `add_payment_record_batch`（默认当日 / `pending`），批量端点内部 `add → approve` 两步收敛为一次请求，`status` 不开放为用户输入（BF-054）。
  3. **期初已付规范化**：`create_contract` 把 `amount_paid` 规范化为一条 `approved` 期初付款记录（`payment_method="opening_balance"`），创建后无条件重算派生金额——无 DB 迁移（BF-055 后端侧）。
  4. **序列化器/视图接通**：`ContractCreateSerializer.amount_paid` 转可写且 Create 的 `paid_record`/`amount_unpaid` 转只读；Update 三字段全只读；批量创建 item 补 `amount_paid`；单条付款端点接受 `payment_date`/`payment_method`；`POST /contracts/{recordcode}/payment_record/batch/` 端点登记 `admin_actions`；`perform_create` 改道 Service（修复 REST 绕过 Service 的既有缺陷）。
  5. **前端接通（BF-055 前端侧）**：`ContractForm.vue` Create `submitData` 补 `amount_paid`、Edit 该输入 `:disabled="isEdit"` + tooltip；批量导入路径后端已接收（spec 断言本就覆盖 payload 构造）。
- **验证命令与结果**：
  - `pytest apps/assetmanagement/tests/test_contract_service.py apps/assetmanagement/tests/test_contract_view_api.py -q` — **80 passed**（新增：delete/approve 后重算、期初已付规范化、批量回填、日期/支付方式、脏数据容忍、非管理员 403、read_only、创建审计）。
  - 全量 `pytest apps/assetmanagement -q` — **955 passed**。
  - `python manage.py makemigrations --check --dry-run` — `No changes detected`（无迁移；CT-6 通过）。
  - `python -m ruff check apps/`、C90（max-complexity=10）— 通过。
  - 前端：`npx vitest run --coverage` — **1898 passed**，整体覆盖率 **92.8%**；`npm run type-check` / `npm run lint` / `npm run format:check` 三项全绿。
  - 平台说明：本环境 `rg` 静默返回空，护栏检索用 `grep`。

### B-26. 【新发现 2026-10-13】`.section-title` 同款样式块 ×5 重复（前端 SCSS；§1.8 新发现义务）
- **编号**：顺延登记（B-25 后最大号 +1）。**状态**：✅ 已关闭 | 登记日期：2026-10-13 | **关闭日期：2026-11-05（批次 10 Stage 3）** | 登记来源：P3 批次 C（项5 类型迁移）执行中 rg 顺带实测——重复账本原 **0 命中**，依 §1.8 新发现义务登记，非口头带过。
- **判定**：同名类 **8 个共同属性全等**（`color`/`font-size: 16px`/`font-weight: 600`/`padding: 12px 16px`/`border-left: 4px solid var(--color-primary)`/`border-radius: 4px` 及背景同值、外边距同值），5 处独立书写；**2 处真差异须先归一再收敛**：
  - **`margin`**：`common-forms.scss:78` `28px 0 20px 0` ≡ `AssetForm.vue:473`/`RecycleSharedInfo.vue:130`/`RecycleAssetForm.vue:414` `28px 0 20px`（写法等价），但 `SelectedRecordsTable.vue:66` **独为 `0`**（是否有意待确认）；
  - **`background` 来源**：`common-forms.scss:80-84` **内联** `--color-primary-lighter` 渐变，其余 4 处 `var(--gradient-card-highlight)`——亮色态两值同值（`#f0f7ff→#e8f4ff`，`src/styles/variables.css:65`），但 `html.dark` 下仅 var 版切换（`variables.css:190` rgba 蓝灰），**内联版暗色不跟随**（差异非纯样式重复，含暗色适配语义）。
- **位置**（2026-10-13 实测行号）：`src/assets/styles/common-forms.scss:74-87`、`src/components/componentsdetails/detils/AssetForm.vue:469-478`（`:deep(.section-title)` 形态）、`src/components/componentsdetails/detils/detilschildcomponents/SelectedRecordsTable.vue:62-71`、`src/components/componentsdetails/detils/detilschildcomponents/RecycleSharedInfo.vue:126-135`、`src/components/componentsdetails/detils/RecycleAssetForm.vue:410-419`。
- **修复方案**：[待决策] ① 先归一两差异项（SelectedRecords `margin:0` 是否有意；内联渐变是否改 `var(--gradient-card-highlight)` 以恢复暗色跟随——改法则 common-forms 与其余 4 处完全同源）；② 共同属性收敛至 `common-forms.scss` 单源，`.vue` 删本地块（`AssetForm.vue` 同步去 `:deep` 形态）。
- **验证命令**：`rg -n "\.section-title" vue-assetmanagement/src -g '*.vue' -g '*.scss'`（当前 5 文件命中；收敛后应剩 1）
- **修复与关闭证据（2026-11-05，前端 `34ee807`）**：`src/assets/styles/common-forms.scss` 头部新增 `@mixin section-title-block`（按 D-9 命名冲突警示与 dashboard `@mixin section-title` 严格异名）承载共同属性，背景改 `var(--gradient-card-highlight)` 恢复暗色跟随（B-26-② 结论采纳）；form-container 内 `.section-title` 改 `@include`，4 组件（AssetForm / RecycleAssetForm / RecycleSharedInfo / SelectedRecordsTable）各补 `@use ... as *` + include；SelectedRecordsTable 按 **B-26-①** 显式保留 `margin: 0`（最小差异留痕）。验证复测：`@include section-title-block` 5 处、`margin: 28px 0 20px` .vue 0 命中、`@mixin section-title` 定义仅 dashboard 1 处；build/type-check/lint/format 全 0。5 页 × 亮/暗双主题目视验收移交用户移交留痕（代码侧编译与令牌双主题直证在位）。

### B-27. 【已关闭 2026-10-15】el-pagination `@size-change` 直连 fetch ×3 不回退页码（前端；§1.8 新发现义务 + M-3 同型）
- **编号**：顺延登记（B-26 后最大号 +1）。**状态**：✅ 已关闭 | 登记日期：2026-10-15 | 登记来源：P3 批次 M-3 修复执行中依 §1.8 新发现义务登记——原审查仅列 3 处直连，实测同型面为 5 处（含 composable 钳制与已正确的 NotificationList），修完即关闭留痕。
- **判定**：同型直连模式（`@size-change="fetchXxx"` 不置 1）在 3 个视图独立书写：`ContactsView.vue`（fetchContacts）、`RoleManage.vue`（fetchRoles）、`AuthUserManage.vue`（fetchAuthUsers）；与 `usePaginationSearch.handleSizeChange`（composable 钳制实现）语义不一（DR-1/DR-2 同型点散落）。第 5 处 `NotificationList.vue:102` 已正确回 1（非重复，登记留痕防误改）。
- **修复**（2026-10-15，BF-093/M-3）：① composable `handleSizeChange` 统一置 1（删钳制逻辑）；② 3 直连视图各加 `handleSizeChange` 包装（置 1 + fetch），模板接线改 `@size-change="handleSizeChange"`。
- **验证命令**：`rg -n "@size-change=\"fetch" vue-assetmanagement/src`（预期 0 命中，全部已包装）；`npx vitest run src/composables/__tests__/usePaginationSearch.spec.ts`（handleSizeChange 置 1 用例通过）。

### B-28. 【已关闭 2026-10-30】关键词过滤链双实现：asset 4 字段 icontains ×2 + out_asset 5 分支 ×1（DR-1；批次4 M-06）
- **编号**：顺延登记（B-27 为前序最大号）。**状态**：✅ 已关闭 | 关闭日期：2026-10-30 | 登记来源：merge-audit-20261029 批次4 M-06（W P2-3，DR-3 View 层手写 ORM 下沉 Selector）
- **判定（DR-1 双实现 + 同型三处）**：
  ① **asset 4 字段 icontains 链逐字节双份**——`asset_view.py:122-129`（`get_queryset`）与 `asset_selector.py:262-268`（`search_assets`）各自手写 `Q(asset_code__icontains)|Q(asset_name__icontains)|Q(asset_brand__icontains)|Q(asset_specification__icontains)`，字段增删须双处同步（原票据 :279-342 为误指，实指 `search_available` 尾部与废弃 `change_status`）。
  ② **out_asset 5 分支关键词链独立实现**——`out_asset_view.py:97-121`：`asset_cond`（asset_code/asset_name 两字段）+ `user_cond`（applicant/manager 的 jobcode/name 四字段）× `searchType` 三分支（asset/user/all），全在 View 层手写 ORM，Selector 无对应能力。
- **证据**：`rg -n "icontains" apps/assetmanagement/views/asset_view.py apps/assetmanagement/selectors/asset_selector.py`（收敛前 view 4 命中 + selector 4 命中；`out_asset_view.py` 另 6 命中）。
- **修复内容**：
  1. `AssetSelector.apply_keyword_filter(queryset, keyword)` 静态方法为 asset 4 字段链唯一实现（空串短路），`search_assets` 与 `AssetViewSet.get_queryset` 均改调。
  2. `OutAssetSelector.apply_keyword_filter(queryset, keyword, search_type)` 承载 5 分支链（空串短路），`OutAssetViewSet.get_queryset` 改一行调用。
  3. 行为零变更：Q 树逐字节搬运，无谓词改写。
- **验证命令**：`rg -n "icontains" apps/assetmanagement/views/asset_view.py apps/assetmanagement/views/out_asset_view.py`（预期 0 命中）；两 Selector 新方法最小单测（命中/不命中/空串短路）；`python ../scripts/check_file_length_guard.py --print`（逻辑行数守恒）。
- **回滚风险**：低——纯方法搬运，端点契约与查询语义不变。
- **登记日期**：2026-10-30 | 关联：**merge-audit M-06**（批次4）

### B-29. ✅ 已关闭 2026-11-02 —— M-RC-09 提示层同型残留 ×6 收编单出口（前端；§1.8 新发现义务）
- **编号**：顺延登记（B-28 后最大号 +1）。**状态**：✅ 已关闭 | 关闭日期：2026-11-02 | 登记日期：2026-11-02 | 登记来源：批次 4 M-05（usePaginationSearch.ts:113-114 修复双 toast）执行时同类排查实测——6 处残留超本批范围（各处有正向 spec 需同步），依 §1.8 单列登记，非口头带过。
- **判定（2026-11-02 关闭时事实修正，ID-2/Fact-1）**：原登记措辞「catch 内 `notifyCallerError` 后又无条件 `ElMessage.error`」**不属实**——实测 5 个表单文件原本零 import `notifyCallerError`（rg 直证），真实形态是 catch 内**手写 `logError` + `ElMessage.error(fallback)`，未走 M-RC-09 单出口**；AxiosError 场景拦截器（request.ts）已提示，此处再弹 → 必双弹。**修复方向与 M-05 相反**：M-05 是删多余的 `ElMessage.error`，B-29 是**手写 toast 收编为 `notifyCallerError`**。已修基准同文件在即：Unregistered/Damaged 的 `notifySubmitError`（P1-4 批次已收编为 `notifyCallerError` + 显式 `logError` 两行并存），B-29 六处恰是同一收编批被漏掉的 loadEditData 路径。
- **位置（2026-11-02 复核实测，目录笔误订正 `formsareas/` → `componentsdetails/detils/`）**：`src/components/commoncomponents/SmartListContainer.vue:174`、`src/components/componentsdetails/detils/WasteAssetForm.vue:211`、`UnregisteredAssetForm.vue:412`、`StorageForm.vue:161`、`HardDiskSNForm.vue:353`、`DamagedAssetForm.vue:407`。**批次外新发现（同文件第二触点，一并收编）**：`StorageForm.vue:193-203` 与 `HardDiskSNForm.vue:437-447` submit catch 手写 `isAxiosError` 三分支消息提取 + 无条件弹——与 `getErrorMessage`（errorHandler.ts）逐语义重复（DR-1），各 2 行触点同改。
- **修复内容（8 触点 / 6 生产文件 + 1 spec）**：① 6 主触点 = 保留既有显式 `logError(...)` 行 + `ElMessage.error(fallback)` → `notifyCallerError(error, fallback)`（与 `notifySubmitError` 基准完全同构；**关键**：helper 只在 AxiosError 分支写日志，删显式 logError 会丢非 Axios 观测面——终审实测修正了早稿「helper 内部含 logError 不重复调」的错误前提）；SmartListContainer 改后 ElMessage import 删除（唯一使用点消失）、补 notifyCallerError import；Waste/Storage/HDSN 补 import。② 2 第二触点 = 手写 `isAxiosError` 三分支删除 → `notifyCallerError(error, '操作失败' / '操作失败，请重试')` + 既有 logError 保留 + `isAxiosError` import 各删 1（消息提取 DR-1 单源到 `getErrorMessage`）。
- **行为变化（M-RC-09 既定契约，errorHandler.spec 已锁）**：AxiosError 双弹 → 拦截器单弹；非 Axios Error 文案 fallback → `err.message`；非 Error 抛出物文案不变；HDSN submit「操作失败」前缀拼贴消失。
- **测试（CT-4 先红后绿）**：`SmartListContainer.spec.ts` 3 处改动——:106 断言 `'自定义加载失败'` → `'network down'`（修复前红）；fallback 用例输入改非 Error（`'disk-full'`）断言保持 `'加载数据失败'`（两侧绿锚，防 fallback 链被误删）；新增 AxiosError 用例（`messageError` 0 次 + `logError` 仍被调，修复前 1 弹 → 红）。5 表单无既有 spec，按拍板方案 A 不新建（锚 = errorHandler.spec 既有 notifyCallerError 双轨单测 + 全量回归 + rg 收敛）。
- **验证证据（2026-11-02 实测）**：证红 2 failed / 11 passed → 证绿 13 passed（定向 spec）；`vue-tsc --build` 0 error；`eslint .` 0 error；`format:check` 本批 7 文件 0 告警（既有 3 文件基线漂移非本批引入）；rg 收敛：6 文件 catch 内 `ElMessage.error` 直弹 0（业务分支直弹 14 处保留）、Storage/HDSN `isAxiosError` 0 命中；全量 coverage 见提交记录。**提交留痕**：前端 `39b7118`（恰 7 文件：6 生产 + 1 spec）；根仓账本 `7ecce40`。
- **登记日期**：2026-11-02 | 关闭日期：2026-11-02 | 关联：**M-05**（同型首例，方向相反）；**P-1-4**（notifySubmitError 收编基准）；**B-27/B-28**（前序 FE 收敛条目）；`errorHandler.spec.ts`（双轨契约锚）

### B-30. 【新发现 2026-11-02】M-RC-09 手写双轨第 7 处漏网：RoleManage.vue handleDelete 删除失败双弹（前端；§1.8 新发现义务）
- **编号**：顺延登记（B-29 后最大号 +1）。**状态**：✅ 已关闭（2026-11-12，批次 1/M-09）| 登记日期：2026-11-02 | 登记来源：B-29 关闭后的文档同步（核查 2026-10-27 审计报告 RC-09 行）实测——RC-09 点名清单 8 处中 RoleManage 原点名 `:165`（获取列表失败）已收编 `notifyCallerError`，但 `handleDelete` 为**未点名的另一处漏网**，B-29 八触点清单亦未覆盖。
- **判定**：`src/views/system/RoleManage.vue:266-272` `handleDelete` catch 手写 `response?.data?.message || err.message || '删除失败'` 三级消息提取 + `ElMessage.error(msg)` 直弹——AxiosError 场景拦截器（request.ts `notifyApiError`）已提示 → **双弹**，与 B-29 六处同型；三级提取与 `getErrorMessage`（errorHandler.ts）逐语义重复（DR-1）。注意该 catch 当前**无显式 logError 行**（与 B-29 六处形态有别），收编时按 `notifySubmitError` 基准补 `logError` + `notifyCallerError` 两行并存还是仅 `notifyCallerError`（非 Axios 观测面取舍），执行前拍板。
- **修复方案**：catch 收编 M-RC-09 单出口（`notifyCallerError(error, '删除失败')`），删手写三分支；`ElMessage` import 保留（业务成功分支仍在用）。
- **验证命令**：`rg -n "response\?\.data\?\.message" vue-assetmanagement/src`（预期 0 命中）；`rg -n "ElMessage\.error" vue-assetmanagement/src/views/system/RoleManage.vue`（预期仅手写校验等业务分支）；`npx vitest run src/utils/__tests__/errorHandler.spec.ts`（双轨契约锚）。
- **关联**：**B-29**（同型收编前批，形态差异 = 无 logError）；**M-05**（双 toast 家族首例）；RC-09 行续记见 `docs/Review/ExpiredAuditReport/20261027/opencode-codegraph-audit-2026-10-27.md`
- **关闭证据（2026-11-12，批次 1/M-09）**：`RoleManage.vue::handleDelete` catch 收编为 `logError('views/system/RoleManage', '删除角色失败', error)` + `notifyCallerError(error, '删除失败')` 两行并存（B-29 基准，D2 已拍板），删手写三级提取与 `ElMessage.error`；`ElMessage` import 保留（成功分支在用）。**证红**：新增组件级用例（`RoleManage.spec.ts`「[B-30] 删除失败」）在修复前被 `ElMessage.error` 以参数 `数据库连接失败`（后端原文）命中 1 次；**证绿**：`npx vitest run src/views/system/__tests__/RoleManage.spec.ts src/utils/__tests__/errorHandler.spec.ts` → 21 passed（含 errorHandler 双轨契约 17 例零回归）；`rg -n "response\?\.data\?\.message|ElMessage\.error" vue-assetmanagement/src/views/system/RoleManage.vue` → 0 命中。
- **预期双日志声明（防后续误判）**：AxiosError 删除失败路径产出 **2 条结构化日志**——① `views/system/RoleManage`「删除角色失败」（业务上下文）、② `utils/errorHandler`「删除失败（AxiosError 已由拦截器提示）」（helper 内部）。二者为同一事件的互补观测面，**非重复缺陷、非双弹**，后续审查不得据此重新立项；非 AxiosError 路径仅 ① 一条 + 单弹。判定基线：`errorHandler.ts:95-101`。
- **验证命令口径订正**：原「`vue-assetmanagement/src` 全局 0 命中」不可达——收口时全量 `rg` 仍有 4 处：`errorHandler.ts:40` 为 `getErrorMessage` 单源实现（合法）；`OutAssetForm.vue:411-420`、`DepartmentForm.vue:209-218`、`stores/auth.ts:172-182` 为本条同型面，已按 §1.8 新发现义务登记为 **B-34 / B-35 / B-36**。
- **提交哈希**：[待提交]（本轮未执行 git commit）

### B-31. 【新发现 2026-11-07】缺陷族「解码序/静默跳过」：护栏自实现 read_text 解码序缺失 + except/空文本 continue 静默跳过（DR-1 + fail-closed；merge-audit-20261107 M-02/M-17）
- **编号**：顺延登记（B-30 后最大号 +1）。**状态**：✅ 已关闭 | 关闭日期：2026-11-18（MA-26 / BF-198，根 commit `0398228`：②③④⑤ 全部收编）| 登记日期：2026-11-07 | 登记来源：批次 1 修复方案评审（2026-11-07）15/15 锚点直证，§1.8 新发现义务。分区说明：条目留 B 区原地翻牌不迁移 A 区（对齐 B-30/B-32/B-33 先例），见变更记录 v2.9.83
- **家族定义**：护栏类脚本自实现文本读取/AST 解析，解码或解析失败后**静默跳过**（skip/continue），使目标文件绕过全部不变量——「解码序缺 utf-8-sig + except/空文本跳过」双缺陷，属 DR-1（计数与读取单源）+ fail-closed（向失败而非向跳过）同型。
- **四实例**：
  ① `scripts/line_metrics.py::read_text`（:44-57，utf-8-sig 打头）——**已关闭基线**（v3.6.1，2026-09-30）：解码序唯一正确实现，全家族单源；
  ② `scripts/check_duplicate_invariants.py` :40-52 自实现 read_text（utf-8→gbk，**缺 utf-8-sig**）+ :116-123 `_iter_ast_trees` 的 `except SyntaxError: continue`（continue 实位 :122）——**M-02 本体，本批关闭**：带 BOM 的 .py 使 `ast.parse` 抛 SyntaxError 被静默跳过 → G-1~G-8 全可绕过（假绿）；
  ③ `scripts/check_frontend_invariants.py` :60-66 read_text（utf-8 先行）——**M-17 收窄项，本批关闭**：BOM 文件经 utf-8 解码保留首字符 U+FEFF，:119 `^<template` 正则 `strip()` 不剔 U+FEFF → 失配 → template 段整段不计（501 算 500，假绿）；
  ④ 留尾面（**已收编 2026-11-18，MA-26 / BF-198，commit `0398228`**；原留尾登记：`check_function_length_guard.py` :58/:62（空文本 / SyntaxError continue）、`check_file_length_guard.py` :82-83/:86-88（空文本 / SyntaxError WARN+skip），残余不可解码面另批处置）——收编后现状（分述）：**BR-4/BR-6**（④ 本体，`check_function_length_guard.py:57-68` / `check_file_length_guard.py:81-93`）= 零字节豁免 + 非空不可解码 BLOCKING + SyntaxError BLOCKING；**FR**（⑤，同 commit 收编，`check_frontend_invariants.py:263-270`）= 零字节豁免 + 非空不可解码 BLOCKING（扫 .ts/.vue，无 AST/SyntaxError 面）；夹具：`scripts/tests/test_function_length_guard.py` / `test_file_length_guard.py` / `test_frontend_invariants.py`。**已知边界留痕（2026-12-15 登记，非回归）**：仅含 BOM（EF BB BF，st_size=3）文件经 utf-8-sig 解码为空串 → 落入「非空文件不可解码」BLOCKING 红——分类文案不精确（实为解码成功但内容为空），但 fail-closed 方向正确、不构成漏放行；本批只登记不修码。
- **修复方案**（BF-183 批次 1，方案 v3.1）：②③ 删自实现改 line_metrics 单源导入；G 护栏新增 `_source()`（零字节 → 合法跳过；非空解不出 → BLOCKING「G-0 解码失败」）+ `_iter_ast_trees` SyntaxError → BLOCKING「G-0 解析失败」（删 continue）；FR 护栏仅 read_text 单源，TS 计数/台账分区不动；G 侧 +6 证红用例（BOM×2/无 BOM 对照/SyntaxError/零字节恒绿锚/不可解码）、FR 侧 +2 用例（BOM-on-template 证红 + composable 漂移绿-绿锚点）；新增护栏不变量 **G-0**（见附：回归护栏表）。
- **关联**：merge-audit-20261107 **M-02**（P1）/**M-17**（P2，收窄）；**P-2** scripts/ 规模零护栏兜底（本批轻量断言 + 另立 M 项）；BF-183。
- **验证命令**：`python -m pytest scripts/tests/test_duplicate_invariants.py scripts/tests/test_frontend_invariants.py -q`（证红用例先红后绿）+ `python scripts/check_duplicate_invariants.py` + `python scripts/check_frontend_invariants.py`（现实仓 PASS）。④⑤ 收编追加（v2.9.83）：`python -m pytest scripts/tests/test_function_length_guard.py scripts/tests/test_file_length_guard.py scripts/tests/test_frontend_invariants.py -q`（含 `--print` 定向夹具：三护栏 BLOCKING 非空时 --print 判红）+ 真仓 `check_function_length_guard.py` / `check_file_length_guard.py` PASS。

### B-32. 【S12 已执行 2026-12-14】fetchNotifications 双实现收敛（merge-audit-20261107 M-32；BF-188）
- **编号**：顺延登记（B-31 后最大号 +1）。**状态**：✅ 已关闭 | 关闭日期：2026-12-14 | 登记日期：2026-11-11 | 登记来源：C-14「收敛另立 S12」原为口头挂账（本账本与 Bug 活账本均无 S12 条目），按 §1.8 新发现义务转为正式条目。
- **判定**：`src/stores/notificationStore.ts::fetchNotifications`（Pinia 单例 + 筛选参数 + `pagination.total`，异常外抛）与 `src/composables/useNotification.ts::fetchNotifications`（实例级数据态 + WS 推送 + `fetchError` 单出口）在职责、容器、错误语义上均不同；C-14（2026-11-09 S4）已裁决**保留双实现**，竞态面由两处 `listRequestSeq` 守卫 + 3 个交错用例闭环。本条仅承接未来的收敛工作，**不表示当前双实现为违规**。
- **触发条件**：S12 执行前须先补齐架构决策——WS 推送归属、`fetchError`/`isMarkingAll` 模块级态归属、`pagination.total` 归属、NotificationBell 8 个返回项与 NotificationList `usePagedList` 适配层的等价性；并与 `eslint.config.ts` A-45「composable 为 API 适配层」决策对齐。
- **修复内容（2026-12-14，S12/B-32 收口）**：`notificationStore.ts` 成为唯一 fetchNotifications 与通知业务状态源——新增 `unreadCount`/`fetchError`（composable 独占写入）/`isMarkingAll` state 与 `applyNotificationPush`（替换式 WS 推送入口）/`fetchUnreadCount` action；`fetchNotifications` 改返回写回载荷 `{ results: readonly NotificationItem[]; count }` 或过期 `null`（skipWrite 通道）。`useNotification.ts` 退化为「WS 连接适配 + store 转发」薄层（storeToRefs 解构数据态、方法转发 store action、fetchError 独占写入、onMounted refcount 0→1 调 store.fetchUnreadCount）。`NotificationList.vue` fetcher 改 `[...payload.results]` 浅拷贝快照 + null→skipWrite 映射。4 项架构决策 + fetchError 写入权 + 边界①②③ + 行为变化声明登记于 `docs/adr/ADR-002-fetchNotifications-store-convergence.md`（含「非既有裁决的推测落法」小节）。
- **验证命令**：`npx vitest run src/__tests__/notificationDualImpl.contract.spec.ts src/stores/__tests__/notificationStore.spec.ts src/composables/__tests__/useNotification.spec.ts src/composables/__tests__/useNotificationShared.spec.ts src/components/commoncomponents/__tests__/NotificationBell.spec.ts src/views/__tests__/NotificationList.spec.ts`（84 passed）+ `npm run type-check && npm run lint:ci && npm run format:check`（全 0）+ `npm run test:coverage`（stores 96.77 ≥90，NotificationList.vue 78.48 棘轮不降）+ `npm run test:mutate`（notificationStore 98.48，总分 83.73 ≥80）+ `npm run build`（exit 0）。
- **回归屏障与同步义务**：`src/__tests__/notificationDualImpl.contract.spec.ts` 已按 S12 裁决改写为「store 单源收敛后的等价性与边界固化」（7 用例：错误边界/分页契约/容器共享/WS 推送共享/快照隔离/等价性/skipWrite 映射），原四处分叉断言（含 :173 ref 身份断言）已按裁决消除，**不得按线上缺陷回滚**。边界①②③统一措辞「已知边界，本批不修，非回归」（ADR-002/账本/spec 注释三处一致）。
- **关联**：C-14（M-32 降级 / M-13 立条目）；BF-188；merge-audit-20261107 M-32 / M-13 / M-21；ADR-002；A-45（eslint.config.ts:97-109）。

### B-33. 【新发现 2026-11-12】响应拦截器 default 分支结构化后端 msg 直弹（前端；§1.8 新发现义务）
- **编号**：顺延登记（B-32 已占用，本账本 :724）。**状态**：✅ 已关闭（2026-11-12，批次 1/B-33 追加）| 登记日期：2026-11-12 | 登记来源：批次 1 / M-12 收口时的同型排查。
- **判定**：`src/api/request.ts:315-316` `default: ElMessage.error(msg)` 对 4xx/5xx 结构化响应体（`detail` / `message` / `error` / 字段级）直出后端文案，与 500 分支同型。非 JSON 字符串/HTML 响应体经 `pickErrorMessage`（:275-284）回落「请求失败」，**不在本条范围**；网关 HTML 原文写日志的路径已由 M-12 收口。
- **不本批修复的原因**：7 条字段级提示用例（`request.responseHandler.spec.ts:274-327`）依赖该文案，改固定文案属产品交互决策，须与 M-07 拍板包分离。
- **验证命令**：`npx vitest run src/api/__tests__/request.responseHandler.spec.ts`；`rg -n "case 5|default:" vue-assetmanagement/src/api/request.ts`。
- **M-12 收口留痕（2026-11-12）**：同文件的 **500 分支**已按 M-12/F-05 收口——固定文案「服务器内部错误，请稍后重试」+ trace 前 8 位短号，完整 trace_id 入结构化日志 `{status, request_trace_id}`，后端原文不再直出；导出失败非 JSON 响应的网关原文（原 `text.slice(0,200)`）改结构化 `logWarn({content_type, body_length})`。本条（default 分支）当时**未收口**，已于同日按下方「关闭证据」口径关闭。
- **关联**：M-12（500 分支已收口）；M-07（产品口径包）。
- **关闭证据（2026-11-12，口径：5xx 全族固定、4xx 保留）**：`showStatusMessage` 的 `case 500` 与 default 的 5xx 判定合并为单一 `notifyServerError(status, traceId)`（DR-1，一处实现两处调用），判定条件 `500 <= status < 600`——502/503/504 等网关/上游错误同构为「服务器内部错误，请稍后重试（追踪号：前 8 位）」+ 结构化日志 `{status, request_trace_id}`（真实状态码，非硬编码 500）；4xx 维持 `ElMessage.error(msg)`，表单字段级校验提示不吞（7 条既有字段级用例零改写）。**证红**：临时短路 5xx 判定后 `-t "[B-33]"` → exit 1（502/503 断言失败）；**证绿**：还原后 `npx vitest run src/api/__tests__/request.responseHandler.spec.ts src/api/__tests__/request.spec.ts` → **85 passed**（新增 3 例：502 带 trace / 503 无 trace / 4xx 保留）。**提交哈希**：[待提交]。

### B-34. 【新发现 2026-11-12】OutAssetForm 提交失败三分支直弹后端原文（B-30 同型第 8 处）
- **编号**：顺延登记（B-33 后最大号 +1）。**状态**：✅ 已关闭（2026-11-12，批次 1/M-09 追加）| 登记日期：2026-11-12 | 登记来源：批次 1 / M-09 关闭时全局 `rg "response\?\.data\?\.message"` 同型排查。
- **判定**：`src/components/componentsdetails/detils/OutAssetForm.vue:410-420` `handleFormSubmitError` 按 `isAxiosError / Error / 兜底` 三分支各自 `ElMessage.error` 直弹；AxiosError 分支 `error.response?.data?.message || error.message` 直出后端原文，而拦截器 `notifyApiError` 已提示 → **双弹**；三分支消息提取与 `getErrorMessage`（`errorHandler.ts:35-45`）逐语义重复（DR-1）。
- **修复口径（执行前拍板）**：按 B-29/B-30 基准收编 `logError + notifyCallerError`；既有 `操作失败：` 前缀是否保留（影响既有文案与用例）需拍板。
- **验证命令**：`rg -n "ElMessage\.error" vue-assetmanagement/src/components/componentsdetails/detils/OutAssetForm.vue`；`npx vitest run src/components/componentsdetails/detils/__tests__`（相关 spec）。
- **关联**：B-30（同型收编基准）；B-33。
- **关闭证据（2026-11-12）**：`handleFormSubmitError` 收编为 `logError(...) + notifyCallerError(error, error instanceof Error ? \`操作失败：${error.message}\` : '操作失败，请检查网络连接后重试')`——AxiosError 由 helper 抑制二次弹窗，非 Axios 文案逐字保留（`操作失败：${message}` / 原兜底句）；`isApiError as isAxiosError` import 同步移除。**证红**：`OutAssetForm.spec.ts`「[B-34]」修复前 `ElMessage.error` 收到 `操作失败：数据库连接失败`；**证绿**：`npx vitest run .../__tests__/OutAssetForm.spec.ts .../DepartmentForm.spec.ts` → 7 passed；`rg -n "response\?\.data\?\.message" <OutAssetForm.vue>` → 0 命中；静态锚断言源码不含该提取。**提交哈希**：[待提交]。

### B-35. 【新发现 2026-11-12】DepartmentForm 提交失败三分支直弹后端原文（B-30 同型第 9 处）
- **编号**：顺延登记（B-34 后最大号 +1）。**状态**：✅ 已关闭（2026-11-12，批次 1/M-09 追加）| 登记日期：2026-11-12 | 登记来源：同 B-34 全局 `rg` 排查。
- **判定**：`src/components/componentsdetails/detils/DepartmentForm.vue:209-218` catch 三分支（`isAxiosError / Error / 兜底`）直弹；AxiosError 分支 `const msg = error.response?.data?.message || error.message` 直出后端原文，与拦截器提示形成双弹。
- **修复口径（执行前拍板）**：同 B-34。
- **验证命令**：`rg -n "ElMessage\.error" vue-assetmanagement/src/components/componentsdetails/detils/DepartmentForm.vue`；`npx vitest run src/components/componentsdetails/detils/__tests__`（相关 spec）。
- **关联**：B-30；B-34。
- **关闭证据（2026-11-12）**：catch 收编为 `logError(...) + notifyCallerError(error, error instanceof Error ? \`操作失败：${error.message}\` : '操作失败：发生未知错误')`，非 Axios 文案逐字保留；`isApiError as isAxiosError` import 同步移除。**证红**：`DepartmentForm.spec.ts`「[B-35]」修复前 `ElMessage.error` 收到 `操作失败：数据库连接失败`；**证绿**：两 spec 合计 7 passed；`rg -n "response\?\.data\?\.message" <DepartmentForm.vue>` → 0 命中。**提交哈希**：[待提交]。

### B-36. 【新发现 2026-11-12】auth store 自实现登录错误文案提取（DR-1 候选）
- **编号**：顺延登记（B-35 后最大号 +1）。**状态**：✅ 已关闭（2026-11-12，核查并收编）| 登记日期：2026-11-12 | 登记来源：同 B-34 全局 `rg` 排查。
- **判定**：`src/stores/auth.ts:172-182` `extractLoginErrorMessage` 自实现「`response.data.message || fallback`」，与 `errorHandler.getErrorMessage`（`errorHandler.ts:35-45`）语义重复（DR-1）。当前形态为**返回文案交由调用方展示**（`:224`），是否与拦截器 `notifyApiError` 构成双弹取决于 LoginView 是否再次 `ElMessage.error`——**尚未取证**，故先登记不改。
- **核查结论（2026-11-12）**：
  1. **双弹取证（否定）**：调用方是 `views/LogIn.vue:239`，写入内联 `el-alert` 横幅（`loginError`），**全文件零 `ElMessage.error`**；且 `/auth/login/` 的 401 在 `request.ts:211-213` 被 `handleUnauthorized` 提前 `reject`（凭据错误≠Token 过期），不进入 `notifyApiError`——**无双 toast**。非 401（400/500）时拦截器会 toast，内联横幅同时存在，属既有双通道展示，非重复实现，不纳入本条。
  2. **实为功能缺陷**：原实现把 `error instanceof Error` 判在 axios 分支之前，而 `AxiosError extends Error`，故真实登录失败**恒返回 axios 英文文案**「Request failed with status code 401」，`response.data.message` 分支只对「非 Error 的普通对象」可达（既有用例 519 行正是这种假对象，掩盖了缺陷）。
  3. **收编形态**：删除本地函数，改调 `getErrorMessage(error, '登录失败，请检查用户名和密码或后端服务器状态')`（axios 优先、后端 message 直取、无 message 时回落中文兜底），DR-1 单一实现，净减 14 行。
- **验证命令**：`rg -n "extractLoginErrorMessage" vue-assetmanagement/src`（预期 0 命中）；`npx vitest run src/stores/__tests__/auth.spec.ts`。
- **关联**：B-30 / B-34 / B-35；DR-1。
- **关闭证据（2026-11-12）**：**证红**——先写真实形态用例（`Object.assign(new Error('Request failed with status code 401'), {isAxiosError:true, response:{...}})`）对旧实现跑 `-t "[B-36]"` → exit 1（返回 axios 英文文案）；**证绿**——收编后 `auth.spec.ts` **33 passed**（新增 2 例：AxiosError 取后端 message / 无 message 回落中文兜底；原假对象用例改写为「非 AxiosError 普通对象回落兜底」）。`vue-tsc` 0 error、`eslint` 0 error、`prettier --check` 全绿。**提交哈希**：[待提交]。

### B-37. 【新发现 2026-11-12】批量导入成功后的裸 `setTimeout` 延时跳转（2 处重复 + 无句柄泄漏）
- **编号**：顺延登记（B-36 后最大号 +1）。**状态**：✅ 已关闭（2026-11-12，批次 1/M-10）| 登记日期：2026-11-12 | 登记来源：M-10（F-02）修复时同型排查。
- **判定**：`UserBatchImport.vue:273-275`（2000ms → `/main/departmentmanagement`）与 `DepartmentBatchImport.vue:292-294`（1500ms → `/main/departmentdetails`）各自内联 `setTimeout(() => router.push(...), N)`——① 同一「延时跳转」行为两处独立实现（DR-4 工具/行为收敛）；② 定时器句柄未保存、无任何清理路径，用户主动导航后被延时跳转覆盖（F-02 本体）。
- **修复方案**：新增 `src/composables/useDelayedRoute.ts`（`schedule` / `cancel` + `onBeforeRouteLeave` / `onDeactivated` / `onUnmounted` 三钩子清理）；两处改调 `schedule(...)`，参数（延时与路径）逐字保留。
- **验证命令**：`rg -n "setTimeout\(" vue-assetmanagement/src/components/componentsdetails/detils/{UserBatchImport,DepartmentBatchImport}.vue`（预期 0 命中）；`npx vitest run src/composables/__tests__/useDelayedRoute.spec.ts src/components/componentsdetails/detils/__tests__/UserBatchImport.spec.ts src/components/componentsdetails/detils/__tests__/DepartmentBatchImport.spec.ts`。
- **关联**：M-10（F-02）；DR-4。
- **关闭证据（2026-11-12）**：两处改调 `schedule(...)`，`setTimeout` 零残留（组件级静态锚断言 `not.toContain('setTimeout(')` 且 `schedule(` 恰 1 次）；composable 5 例（到时跳转 / 卸载取消 / 路由离开取消 / keepAlive 失活取消 / 重复 schedule 只执行最后一次）+ 两组件锚点 2 例，定向 9 passed；`vue-tsc --build` 0 error、`eslint` 0 error、`prettier --check` 全绿；`check_frontend_invariants.py` PASS（FR-6 composables 56 文件 / 0 超限）。**提交哈希**：[待提交]。

### B-38. 【新发现 2026-11-12】审计适配器宽吞 + 内联计数重复面（批次 2 收敛到 core 单实现）
- **编号**：顺延登记（B-37 后最大号 +1）。**状态**：✅ 已关闭（2026-11-12，批次 2/M-01+M-02；子项「4 处内联计数」已于 2026-12-12 收口，见 BF-227）| 登记日期：2026-11-12 | 登记来源：`docs/Review/merge-audit-112.md` M-01/M-02（AtomCode A-02/A-03）。
- **判定**：① `apps/authusermanagement/audit_adapter.py` 三处自写 try/except + `logger.error(..., exc_info=True)`（无指标）与 `apps/usermanagement/audit_helper.py::safe_audit_log` 同型，异常处理骨架重复 ≥ 4 处（DR-1）；② `apps/assetmanagement/audit.py:350` 装饰器 except 仅 logger.error 吞掉、无计数，与 `_safe_log:104` / `audit_service.py:69` 的分渠道计数口径不齐（AtomCode A-02 本体）。
- **修复方案**：新建 `core/audit_failure.py` 唯一收口（`record_audit_failure` 计数+脱敏日志 / `safe_audit_call` 骨架）；装饰器接 `asset_audit_decorator` 渠道、auth 三方法与 audit_helper 薄委托接 `generic_audit_dispatch` 渠道（与写失败渠道互斥，单次失败只计一处）。
- **验证命令**：`rg -n "except Exception" apps/authusermanagement/audit_adapter.py`（预期 0 命中）；`python -m pytest core/tests/test_audit_write_failure.py -q`（8 passed：新增 A1/A2/A3/A4/A6 + 既有 3 例含 A5 防双计断言）。
- **子项（✅ 已收敛，BF-227，2026-12-12）**：既有 4 站点 / 7 处内联计数（`audit.py::_safe_log`、`audit_service.py`、`unregistered_adapter`×4、`unregistered_safe_call`）已迁移至 `core/audit_failure.record_audit_failure()` 单实现（DR-1 完整收口），与 D-14 同型泄露面一并收敛。验证命令：`rg -n "AUDIT_WRITE_FAILED\.labels" asset_management_backend/apps/assetmanagement/audit.py asset_management_backend/core/audit_service.py asset_management_backend/apps/unregisteredasset/audit_adapter.py asset_management_backend/apps/unregisteredasset/services.py`（预期 0 命中）+ test_log_hygiene AST 防回潮护栏红绿双夹具。
- **关联**：D-12 / D-14 / BF-189 / BF-227（子项收口）；M-01 / M-02。

### B-39. 【新发现 2026-11-13】前端搜索表单接口三份拷贝（批次 4 收敛至 composable + types 单源；merge-audit-112 M-14/C-1）
- **编号**：顺延登记（B-38 后最大号 +1）。**状态**：✅ 已关闭（2026-11-13，批次 4/M-14 → 归档于 A-56）| 登记日期：2026-11-13 | 登记来源：`docs/Review/merge-audit-112.md` C-1 仲裁（采信 AtomCode A-05，CG 报告「前端类型无重复」结论过时）+ M-14 行。
- **判定**：`interface SearchForm` 三份逐字拷贝——`ScrapableAssetsSearch.vue:164` / `RecyclableOutAssetsSearch.vue:176` / `WastedAssetsSearch.vue:158`，同一搜索表单接口 ×3（DR-2/FR-2）；且 searched/buildExtraParams/handleSearch 提交链在四搜索组件内四份独立实现。
- **修复方案**：`src/types/assetSearch.ts`（AssetSearchBase + 四表单类型，键名逐字保留——含 Wasted 无前缀 `contract_name/contract_code`）+ `src/composables/useAssetSearchForm.ts`（initial 深拷贝 + buildExtraParams 空值过滤 + resetPage 可选回调，Exportable 不传保留「不重置」语义）；四组件删本地 interface/reactive/searched/buildExtraParams/handleSearch，改消费单源。
- **验证命令**：`rg -n "interface SearchForm" vue-assetmanagement/src` → 0 命中（2026-11-13 实测）；`npx vitest run src/components/componentsdetails/detils/detilschildcomponents/__tests__/` 四搜索 spec + `useAssetSearchForm.spec.ts` 全绿。
- **关联**：A-56（收敛条目）；M-14；批次 4。

---

### B-40. 【新发现 2026-11-13】EP 输入框 `:deep(.el-input__wrapper)` focus 配色链 ×3 组件内联重复（批次 4 收敛至 SCSS mixin；merge-audit-112 M-16）
- **编号**：顺延登记（B-39 后最大号 +1）。**状态**：✅ 已关闭（2026-11-13，批次 4/M-16 → 归档于 A-57）| 登记日期：2026-11-13 | 登记来源：`docs/Review/merge-audit-112.md` M-16 行（AtomCode A-07）。
- **判定**：AssetTypeForm:252/262、DepartmentForm:287/299、StorageForm:279/291 三组件内联同语义 focus 配色链（wrapper `.is-focus` / textarea `:focus`，SHADOW_ORDER 三段等值）——同款样式逐字重复 ×3（DR-2/FR-2）。
- **修复方案**：`common-forms.scss` 追加 `@mixin form-input-overrides` 单源；三表单删内联块改 `@include`；`LogIn.vue:401` 布局语义刻意保留（C-18）。
- **验证命令**：`rg -n "is-focus" vue-assetmanagement/src/components/componentsdetails/detils/{AssetTypeForm,DepartmentForm,StorageForm}.vue` → 0 命中；护栏 `batch4DryInvariants.spec.ts` A 系列（三表单不含内联块断言）。
- **关联**：A-57（收敛条目）；C-18（保留面）；M-16；批次 4。

### B-41. 【新发现 2026-11-13】分页块 ×4 页手写 el-pagination + 本地样式重复（批次 4 收敛至 CommonPagination 单源组件；merge-audit-112 M-15 分页部分）
- **编号**：顺延登记（B-40 后最大号 +1）。**状态**：✅ 已关闭（2026-11-13，批次 4/M-15 → 归档于 A-58）| 登记日期：2026-11-13 | 登记来源：`docs/Review/merge-audit-112.md` M-15 行（AtomCode A-06；义务「能接则接，不能接的至少收敛分页块」）。
- **判定**：ContactsView:79,88 / NotificationList:204,259 / AuthUserManage:42,97 / RoleManage 四页手写 el-pagination + 本地分页状态与样式，绕开公共件——分页面 ×4 重复（DR-2/FR-1）。
- **修复方案**：新建 `CommonPagination.vue` 单源（v-model 代理 + 事件转发 + align/hideWhenEmpty/M-27 单源）；4 页 + CommonList 接入删本地块；底座接入评估不通过降级 C-19。
- **验证命令**：`rg -n "el-pagination" vue-assetmanagement/src/views/{ContactsView,NotificationList}.vue vue-assetmanagement/src/views/system/{AuthUserManage,RoleManage}.vue` → 0 命中；`CommonPagination.spec.ts` + `CommonList.spec.ts` 桥断言绿。
- **关联**：A-58（收敛条目）；C-19（底座降级）；A-50；M-15；批次 4。

### B-42. 【新发现 2026-11-15】check_secret_tracking.py 子进程管道 GBK 解码崩溃致钩子误阻断（B-31 解码缺陷族同型）
- **编号**：顺延登记（B-41 后最大号 +1）。**状态**：✅ 已修复（2026-11-15，同批收口：两处 `subprocess.run` 显式 `encoding="utf-8"`，对齐 line_metrics.read_text 单源口径；B-31 同型收编）| 登记日期：2026-11-15 | 登记来源：根仓提交会话实测（pre-commit 钩子直跑触发）。
- **判定**：`scripts/check_secret_tracking.py:70-73` 以文本模式读取 `git diff --cached` 子进程输出（未显式 `encoding="utf-8"`），Windows 默认 GBK 遇 staged 内容含非 GBK 可解码字节即 UnicodeDecodeError → reader 线程吐 None → `AttributeError: 'NoneType' object has no attribute 'splitlines'`，钩子以 HOOK-ABORT 阻断提交——属护栏自身崩溃误红，非真违规。
- **修复方案**：子进程调用显式 `encoding="utf-8"`（对齐 line_metrics.read_text 单源口径，B-31 同型收编）；可顺手以 `errors="strict"` 保持 fail-closed 语义（真乱码仍红，但不再 None 崩溃）。
- **验证命令**：`$env:PYTHONUTF8='1'` 下钩子 PASS（临时旁证）；修复后须在**不设** PYTHONUTF8 的 GBK 环境 staged 含 UTF-8 多字节内容时直跑 PASS。
- **关联**：B-31（解码缺陷族）；G-0 fail-closed 口径；LT-1（显式 UTF-8 读取先例）。

### B-43. 【新发现 2026-11-15】check_secret_tracking 键前缀 `${` 插值引用误判为赋值（B-42 同次会话连带发现）
- **编号**：顺延登记（B-42 后最大号 +1）。**状态**：✅ 已修复（2026-11-15，同批收口：`scan_staged` 增键前缀 `${` 判定放行 + `test_staged_doc_prose_interpolation_reference_passes`/`test_staged_real_metrics_token_still_red` 先红后绿护栏）| 登记日期：2026-11-15 | 登记来源：根仓 docs 批次提交会话实测（docs/Review/merge-audit-112.md F-04 行 prose 触发 HOOK-ABORT）。
- **判定**：文档 prose 中的 `${METRICS_TOKEN:-}` 引用形态：正则命中键后 `:` 取 `-}...` 尾段为「值」，不匹配占位前缀 → 误报 `[staged]` 违规阻断提交——护栏自身误红，非真凭据。
- **修复方案**：键匹配起点前两字符为 `${` 时视为插值引用跳过；真实赋值形态（`KEY=值`）拦截效力以 `test_staged_real_metrics_token_still_red` 锁定，不放水。
- **验证命令**：`python -m pytest scripts/tests -q` → 147 passed；红证：修复前新用例 1 failed（prose 两形态）、修复后全绿。
- **关联**：B-42（同次会话登记）；BF-190（compose `:?` 必填形态前例）；G-0 fail-closed 口径。

---

### B-44. 【新发现 2026-11-17】导入提交管线 failedMap 三份同型 + useBatchImport 内联 id map（4 处消费方）
- **编号**：顺延登记（B-43 后最大号 +1）。**状态**：单源下沉（2026-11-17，C3-1/MA-10）| 登记日期：2026-11-17 | 登记来源：`docs/Review/merge-audit-20261116.md` MA-10（A-FE-3 + B-N-01/02）。
- **判定**：AssetBatchImport.vue / AssetTypeBatchImport.vue 各 4 helper（extract400Items/isFailItem/buildFailedMap/applyFailedMapToRows）同型复制；ContractBatchImport.vue:222-248 内联 index map；useBatchImport.ts:105-124 内联 id map。
- **修复方案**：新建 `src/utils/batchImport/failedMap.ts` 单源——extract400Items（统一取带 status===400 闸的版本）+ isFailItem + buildFailedMapByIndex + applyFailedMapToRows + buildFailedMapFromIds；两套映射语义（index/id）并存不合并；4 消费方全部切单源。
- **验证命令**：`npx vitest run src/utils/batchImport/__tests__/failedMap.spec.ts` → 7 passed；`npm run type-check` 全绿；`git log` 前端 `e6e51d9`。
- **【批次 D 追加 2026-11-18】语义决策登记**：MA-21 收编时在 utils/pagination.ts 新增 `DEFAULT_SUGGESTION_LIMIT=20`（下拉联想/模糊搜索条数上限），与 `DEFAULT_PAGE_SIZE` 语义隔离、独立导出——联想桶 5 处引前者、分页桶引后者，均非 DR-1 漏引。反向断言见 stores/__tests__/paginationDefaults.spec.ts。

### B-45. 【新发现 2026-11-17】dashboard.ts 8 处内联 catch（logError + isApiError 分支 + ElMessage.error）与 notifyCallerError 同构
- **编号**：顺延登记（B-44 后最大号 +1）。**状态**：单源收编（2026-11-17，C3-2/MA-10）| 登记日期：2026-11-17 | 登记来源：`docs/Review/merge-audit-20261116.md` MA-10（B-N-01）。
- **判定**：stores/dashboard.ts 行 197/221/244/271/295/315/336/356 八处同型三行 catch，与 M-RC-09 双轨契约单出口 notifyCallerError 同构。
- **修复方案**：保留 logError('stores/dashboard') 补上下文，弹窗交 notifyCallerError；删 isApiError 分支与 ElMessage/element-plus import；fetchAssetTrend requestId 竞态守卫原位保留。
- **验证命令**：`rg "isApiError\(" src/stores/dashboard.ts` → 0；`npx vitest run src/stores/__tests__/dashboard.edge.spec.ts` → 3 passed（8 条断言零改）；dashboard 全量 52 passed；`git log` 前端 `1824ee1`。

### B-46. 【新发现 2026-11-17】9 文件 15 处删除/批量删除硬编码文案（ElMessage.error 直弹无 logError）
- **编号**：顺延登记（B-45 后最大号 +1）。**状态**：规则式收口（2026-11-17，C3-3/MA-10）| 登记日期：2026-11-17 | 登记来源：`docs/Review/merge-audit-20261116.md` MA-10（B-N-02）。
- **判定**：componentsdetails 下 9 文件 catch 块硬编码「删除失败，请重试/请刷新页面重试/批量删除失败，请重试」15 处，未走 M-RC-09 单出口。
- **修复方案**：Type A（已有 logError）12 处——ElMessage.error → notifyCallerError；Type B（无 logError）3 处（StorageDetails:222、AssetTypeDetails :402/:438 else 分支）——补 logError + notifyCallerError；AssetTypeDetails 400 专项文案分支保留。
- **验证命令**：`rg "ElMessage\.error\((['\`])[^'\`]*删除失败" src` → 0；type-check 全绿；eslint 9 文件 0 告警；本批 C3-3 提交。

### B-47. 【新发现 2026-12-17】全仓批删签名收口专项：4 处 batch_delete_* 的 user 仍为可选形态（规则 B14；§1.8 新发现义务登记）
- **编号**：顺延登记（B-46 后最大号 +1）。**状态**：✅ 已修复（2026-12-18，先红后绿 + 全门禁实测；G-9 护栏已随本批上线，2026-12-18 独立 §5.2 [HALT] 审批通过） | 登记日期：2026-12-17 | 登记来源：A-73 收口时的同型排查（G-6 扫描范围实测）。
- **判定**：除 A-73 已收口的 recycle 外，G-6 扫描范围内（apps/ + 「父目录 services 或文件名 services.py」谓词）尚有 **4 处** `batch_delete_*` 的 `user` 为可选形态（`Any | None = None` 或 `Any = None`）。四处视图层**均已 `batch_delete_passes_user = True` 接线**，故属**签名纪律缺口（与 A-73 同类），非越权**——行级隔离实际生效，仅签名未强制 kw-only 必填。
- **位置**（4 处）：
  - `apps/assetmanagement/services/damaged_asset_service.py:380` `batch_delete_asset_recordcodes`（`user: Any | None = None`）
  - `apps/assetmanagement/services/asset_lifecycle_mixin.py:537` `batch_delete_lifecycle_asset`（`user: Any | None = None`）
  - `apps/assetmanagement/services/asset_lifecycle_mixin.py:563` `batch_delete_repair_asset`（`user: Any | None = None`）
  - `apps/unregisteredasset/services.py:472` `batch_delete_unregistered`（`user: Any = None`；登记时 :454 为陈旧行号，2026-12-18 rg 实测订正，修复后 def 仍在 :472）
- **测试直调点 13 处**（改 kw-only 必填后须补 `user=`）：damaged 3（test_damaged_asset_service.py:404/627/643）+ lifecycle 5（test_asset_lifecycle_service.py:33/62/78/203/218）+ test_lifecycle_mixin_gaps.py:307 1 + repair 4（test_asset_lifecycle_service.py:89/105/114/232）+ unregistered 0（仅定义）。注：test_asset_lifecycle_service.py 内 lifecycle 调用为 5 处（:33/62/78/203/218），:232 属 repair 不重复计。
- **签名形态注记**：`batch_delete_unregistered:473` 的 `operator_jobcode: str` 是**必填位置参**（无默认值；登记时 :455 为陈旧行号，rg 实测订正），改 `*, user: Any` 时 `*` 须插在 `operator_name` 之后——`(ids, operator_jobcode, operator_name=None, *, user)`，**不可把 `operator_jobcode` 挤成 kw-only**（语义漂移）。
- **G-9 护栏暂缓原因（历史，已消解）**：若直接沿用 G-6 谓词新增「user 必须 kw-only 无默认值」断言，上线必判红本条 4 处。故 G-9 暂缓，并入本专项统一收口后再上。**本条 4 处已于 2026-12-18 收口完毕（见下「修复内容」段），G-9 随即于同日经独立 §5.2 [HALT] 审批上线**（护栏枚举 G-1~G-3、G-5~G-9，见根级 AGENTS.md v3.8.0）。
- **专项立项前置**（已完成，2026-12-18）：① 复用 `G6_G7_EXEMPT`（check_duplicate_invariants.py:31-39）按名字排除 5 豁免域（asset_type/contract/storage/department/employee——此 5 域签名根本无 `user`，「合规」仅因豁免名单排除，非签名符合 G-9）；② 谓词沿用 G-6（已验证测试 stub 不误扫：`staticmethod(...)` 是 `ast.Call`、lambda 在方法体内、core/tests/ 不在 apps/ 扫描根下）；③ 4 处签名改 kw-only 必填（含上述 unregistered `*` 插入位置注记）；④ 补 13 处测试直调点；⑤ 真仓 0 违规复核后再上 G-9——**五项前置均已落实**（G-9 落地实现另将范围谓词与 AST 遍历抽为 `_iter_service_batch_delete_defs()` 供 G-6/G-9 共用，DR-1）。
- **关联**：A-73（recycle 已收口，本条为其 4 处同型残留）；A-51（G-6/G-7 护栏先例）；BF-170（OP-02/OP-03 同型收口前序）；BF-232（活账本侧镜像登记，2026-12-18；修复细节/留痕/验证以本条为唯一事实源）；根级 §1.8 新发现义务、§5.2 [HALT]。
- **修复内容（2026-12-18，本批落地）**：① 4 处签名改 `*, user: Any` kw-only 必填（`*` 一律插 `operator_name` 之后；unregistered 严格保留 `operator_jobcode` 必填位置参）——damaged_asset_service.py:380 / asset_lifecycle_mixin.py:537（batch_delete_lifecycle_asset）/ asset_lifecycle_mixin.py:564（batch_delete_repair_asset，登记时 :563 因 lifecycle 签名插入 `*,` 行下移 1，rg 实测）/ unregisteredasset/services.py:472；② 8 处测试直调点补 `user=full_scope_user`——**直调点总数 13 处中仅 8 处缺 user=**（damaged :404 + lifecycle :33/62/78 + repair :89/105/114 + mixin_gaps :307，各用例签名同步加形参），另 5 处登记时已传（damaged :627/643、lifecycle :203/218/232）未动，盲目全补会触发重复关键字参数 TypeError；③ unregistered docstring 改必填口径 + `if user is not None` 跳过分支收敛为无条件 `get_queryset_for_user(user)`（显式 None→空集→全 NOT_FOUND，失败关闭非放大，A-73「必填无跳过」同口径；全仓 grep 确认无 Service 直调点，HTTP 路径恒传 request.user）；④ 新增红测 `apps/assetmanagement/tests/test_batch_delete_user_signature_closure.py`（16 用例：逐方法 `list(sig.parameters)` 正向锁 + operator_jobcode POSITIONAL_OR_KEYWORD + user KEYWORD_ONLY/empty + 缺-user/位置溢出 `Signature.bind` TypeError——bind 判定不执行函数体，规避修复前 `batch_delete_execute` 首语句 `len(object())` 体级 TypeError 伪绿；先红 12 failed+4 名称锁绿 → 后绿 16 passed）。
- **None 旁路留存（同域相关 6 处，明确留存待后续批次）**：
  - damaged 侧：`damaged_asset_selector.py:57`（单条件 `if user:`，经 `cancel_asset_recordcode:340` 在批删链路上；另 `damaged_asset_service.py:329` 单条签名 `cancel_asset_recordcode` 的 user 仍可选，同类缺口不在 B-47 范围）；
  - lifecycle 删除路径·双条件（`if user is not None and obj.asset_recordcode is not None:`）：`:325`(repair)/`:362`(broken)/`:390`(lost)；
  - lifecycle 删除路径·单条件（`if user is not None:`）：`:418`(found)；
  - lifecycle 更新路径·双条件：`:457`(`update_lifecycle_record`)。
  批次 1 落地后，批删链路 HTTP 路径恒传非 None，`:325/:362/:390/:418` 在批删链路上变为恒真分支；残留旁路仅影响单删直调与显式 None 调用（`user: Any` 仍允许显式 None，非绝对不可达）——已以调用链检索复核（2026-12-18）：批删 `_delete_one` 三处恒透传 `user=user`（damaged :400 / lifecycle :554 / :580）；单删直调入口 = `_lifecycle_base.destroy:132`（已透传 request.user）与 `damaged_asset_view.destroy:117`、`repair_asset_view.destroy:186`（未透传，靠 `get_object()` 行级过滤兜底，非越权）及测试直调。
  全仓另有约 20 余处 `if user` / `if user is not None` 形态（含 lifecycle `:132/:265`、damaged selector `:83/:99` 及各 selector 层真值判断统一范式；两形态语义微差——`if user:` 对假值非 None 同样放行），散落 selector/service 层，均不在本条范围；精确计数待后续批次立项时专项清点（口径：按形态分三次检索 + 行首锚定）。
- **验证（2026-12-18，本地中间量，权威以 CI $GITHUB_STEP_SUMMARY 为准 CT-7）**：CT-7 版本对齐 requirements/dev.txt 零漂移（mypy 2.1.0 / django-stubs 6.1.0 / djangorestframework-stubs 3.18.0 / types-channels 4.3.0 / ruff 0.17.1 / pytest 9.1.1）。红测先红后绿：修复前 **12 failed + 4 passed**（名称锁用例为绿属设计内——参数名未变，红测屏障由 kind/默认值/bind 断言承担）→ 修复后 **16 passed**。定向五套件（damaged/lifecycle/mixin_gaps/新红测/unregistered 全目录） **292 passed**；全量 **3032 passed**；整体覆盖率 **92.25% ≥ 80**；Service 层（apps.assetmanagement.services）**98% ≥ 90**（1731 stmts/31 miss，自全量 run `.coverage` 数据提取——同一套件同一代码数字一致，未单独重跑）。`ruff check .` + `ruff format --check .`（512 文件）+ C90（max-complexity=10）全绿；`mypy . --strict`（243 文件 0 错）。根仓：`check_duplicate_invariants.py` PASS（G-6/G-7 不受扰）/ `check_file_length_guard.py` PASS（exit 0，最大 asset_lifecycle_mixin.py 489≤500）/ `check_ci_orchestration.py` PASS / `pytest scripts/tests` 243 passed。零迁移（CT-6 不适用）、`@action` 签名未变（schema 免重导）、跨端契约不动、§1.3 无触发。变异分由 CI 兜底（T7），本次不改 mutmut-baseline.json。
- **G-9 后续（✅ 已完成，2026-12-18）**：顺序 = 本条已全绿 → 修后树跑 G-9 谓词取「真仓 0 违规」证据 → 提交补丁（AGENTS.md §1.8 枚举 + ci.yml 护栏自测注释 + check_duplicate_invariants.py 脚本三处 + scripts/tests 红绿夹具 + §5.4 判定入变更日志）→ 审批后启用并同步本条 G-9 注记——**五步全部落实**：真仓 G-9 谓词实测 **13 个 `batch_delete_*` = 8 合规 / 5 豁免 / 0 红 / 0 缺 user**（0 违规，满足上线前置）；自测先红后绿（2 红各归因自身判定分支 → 实现后 37 passed，scripts/tests 243→247）；变异敏感性直证（改真仓一处签名 → 判红 → 还原即绿）；§5.4 判定入根级 AGENTS.md v3.8.0 变更日志。G-9 实现要点：新增 `check_g9_batch_delete_user_kwonly_required()`——位置参数形态红、kw-only 带默认值红、`user` 缺失不判红（交 G-6）；范围谓词与 AST 遍历抽为 `_iter_service_batch_delete_defs()` 供 G-6/G-9 共用（DR-1）；豁免名单复用 `G6_G7_EXEMPT` 单源；G-6 的 `user` 检测同步补齐 `posonlyargs`。
- **规范缺口登记（2026-12-18 新增，路径 A 附带项）**：批删 service 的 `user` 必须 kw-only 必填这一签名纪律，目前**仅存于账本实践**（A-52「必填无跳过」先例 + 本条 4 处收口 + A-73 recycle 收口），`Rules_Fiels/backend-business-rules.md` 的 B14 条文只规定**运行时行为**（「批量删除/批量更新必须逐条校验权限，无权限的条目跳过并返回错误，禁止整体校验」），**未规定任何签名形式**——故 G-9 上线时该纪律尚不构成「成文既有规范」，缺口在此登记：待补入 `backend-business-rules.md`（建议位置：第四节 B11-B14 表后增列或增条「批量删除服务签名纪律」），补入后方成为完整表述。§5.2 审批依据：2026-12-18 用户结构化拍板「路径 A（维持不触发 §5.4 沙盒期 + 登记本规范缺口）」；§5.4 判定：落地前实测真仓 0 违规，属护栏覆盖面扩展而非红线收紧，依 v3.5.1/v3.7.3/v3.7.4 先例不触发沙盒期。

---

## C — 降级/待决策（Downgraded / Decision Gate）

### C-1. 前端资产状态回退行为三态分歧（已解决）
- **状态**：✅ 已解决（2026-08-13，用户决策：原始值回退），详见 [A-9](#a-9-前端资产状态回退行为统一c-1-决策落地本次修复)。

### C-2. outasset 映射语义碰撞（命名冲突，不可合并）
- **描述**：同名 `outassetStatusMapping` 实为两套不同域：
  - `statusMapping.ts::OUTASSET_STATUS_MAP`（active/returned/overdue = 出库单记录状态）
  - `Format.ts`（recycled_pending/in_use/damaged/scrapped = 资产当前状态；原 `types/outasset.ts:47` 死副本已随 B-2 删除）
- **判定**：不可合并，仅命名易混淆。建议后续重命名（如 `OUTASSET_RECORD_STATUS_MAP` vs `OUTASSET_ASSET_STATUS_MAP`）。
- **阻塞原因**：重命名触及公共导出面，需批准；且需同步 types/outasset.ts 枚举语义。

### C-3. 错误码字符串与 BusinessCode 命名不一致（v1.7 修正）
- **描述**：服务层 `error_code` 字符串（如 `INVALID_STATE_TRANSITION`/`ASSET_NOT_FOUND`）与 `BusinessCode` 常量（如 `INVALID_TRANSITION`/`ASSET_NOT_FOUND=1003`）命名不同但语义重叠。两套体系独立运作：`BusinessCode` 用于响应体 `code` 字段（现仅保留 `SUCCESS=0`），`error_code` 字符串仅用于批量操作 `fail_items` 日志（前端不消费）。
- **判定**：降级处理，不纳入本次修复。`error_code` 字符串无注册表需求，仅作日志标识。
- **验证命令**：`rg -n "business_code" asset_management_backend/utils/response_utils.py`（预期无命中，已删除该参数）。

### C-4. 前端批量导入页「上传提示 + 导入指南」区块重复（P3 登记，部分收敛）
- **判定**：克隆（`.upload-tip` 提示块 + `.import-guide-card` 区块在 8 个批量导入页逐字同构，含相同 CSS 与结构）。
- **位置**：`AssetBatchImport.scss` / `StorageBatchImport.vue` / `ContractBatchImport.scss` / `OutAssetBatchImport.scss` / `UnregisteredAssetBatchImport.vue` / `DamagedAssetBatchImport.vue` / `DepartmentBatchImport.vue` / `AssetTypeBatchImport.vue`。
- **证据**：8 处 `.upload-tip { margin-top: 8px; color: var(--text-secondary); ... }` 结构一致；`BatchImportGuideCard.vue` 已封装的指南卡片小于实际复用范围。
- **用户决策（2026-09-08）**：`.upload-tip` 提示块整体**不重构**（8 处保留），未来若采用 `ListPageShell` 类底座随 P3 统一处理。
- **局部收敛（2026-09-09，本次修复）**：2 处残留手写 `.import-guide-card`（`DamagedAssetBatchImport.vue` / `DepartmentBatchImport.vue`）改为复用已封装的 `BatchImportGuideCard` 组件（DR-2），净删 ~90 行重复模板；`.upload-tip` 提示块按 09-08 决策保留不动。
- **验证命令**：`rg -n "import-guide-card" src/components/componentsdetails/detils --glob "*.vue"`（不再命中 Damaged/Department）；`rg -c "upload-tip" vue-assetmanagement/src --glob "*.vue" --glob "*.scss"`（预期 ≥8，保持）。

### C-5. 前端详情页「页标题 + child-page-header」双结构（P3 登记，不重构）
- **判定**：近重复（主容器 `@mixin child-router-container` 提供的 `child-page-header h2` 与详情组件自身的 `.page-title` 均为页标题；P0/P1 已将两者统一为 20px，结构未合并）。
- **位置**：`assets/styles/common-forms.scss`（`child-page-header`、`detail-container .page-title`）与 `BasicAssetDetails.scss` 等详情组件。
- **用户决策（2026-09-08）**：仅登记，**不重构**（结构合并涉及详情页模板重构，风险大于收益）。
- **验证命令**：`rg -n "child-page-header|page-title" vue-assetmanagement/src/components --glob "*.vue" --glob "*.scss"`

### C-6. 前端列表页骨架逐页组装（P3 登记，不重构）
- **判定**：结构重复（各列表页自行组装：搜索栏 + 表格容器 + 分页 + 页面头声明；P0 已将页头收敛至 MainView 统一渲染，剩余骨架未见公共底座）。
- **位置**：`views/` 与 `components/componentsdetails/` 下各列表页。
- **用户决策（2026-09-08）**：仅登记，**不重构**。未来 `ListPageShell` 底座可作为独立架构项推进。
- **验证命令**：`rg -l "SmartListContainer|CommonList" vue-assetmanagement/src/components/componentsdetails vue-assetmanagement/src/views`（预期多文件命中，印证无公共底座）。

### C-7. 前端底部悬浮操作栏 form-actions 模式重复（P3 登记，不重构）
- **判定**：样式克隆（`@mixin table-container form-actions` 底部浮层样式在表单/详情编辑场景重复出现）。
- **位置**：`assets/styles/common-forms.scss`（form-actions 内联块）及各表单页组件。
- **用户决策（2026-09-08）**：仅登记，**不重构**。
- **验证命令**：`rg -ln "form-actions" vue-assetmanagement/src --glob "*.vue" --glob "*.scss"`

### C-8. 资产/合同域「detail 路由 = recordcode，batch-delete = asset_code」双约定契约特性（ID-2 资产域实证，不可统一）
- **判定**：跨端契约特性（非重复代码，登记以防后续"统一取键"引入回归）。后端对同一资源的两类端点使用**不同的定位键**，前端两套键不可互换。
- **资产域实证（2026-09-09）**：
  1. detail 路由（GET/PUT/DELETE `/assets/assets/{id}/`）：`AssetViewSet` `lookup_field="recordcode"`（`apps/assetmanagement/views/asset_view.py:57`）+ `RecordcodeLookupMixin.get_object`（`mixins/_mixins.py:24-42`，数字 pk → recordcode → 404）。前端传 `asset_code`（业务编码 "AST-A001"）必然 404——即 ID-2 根因（资产列表页编辑/单删曾传 asset_code）。
  2. batch-delete 端点（`POST /assets/assets/batch-delete/`）：显式按业务编码处理——`filter(asset_code__in=ids)` 并按 asset_code 做 RBAC 范围校验（`asset_view.py:357-367`）。前端批删**必须**传 asset_code，若"统一"改 recordcode 会改坏。
- **合同域同构**：detail 路由 = recordcode（ContractViewSet 同 lookup 机制）；`contract_code` 为纯展示字段，不参与定位（A-5 已落地 4 处修正：`ContractDetails.vue` L216/237/261/279）。
- **合法例外（非 bug，勿误改）**：部门 `lookup_field="department_code"`（`apps/usermanagement/views/department_view.py:64`）、未登记资产 `lookup_field="unregistered_code"`（`apps/unregisteredasset/views.py:85`）——这两个域的 detail 路由以业务编码为键，与资产/合同的 recordcode 约定不同。
- **前端防线（已落地）**：`api/asset.ts`（updateAsset/deleteAsset/getAssetByCode 入参语义 = recordcode，batchDeleteAssets 入参语义 = asset_code，均带契约注释）、`stores/assetStore.ts`（api 绑定行内注释）、`AssetContentDetails.vue`（编辑/单删取 row.recordcode，批删取 row.asset_code 并注释双约定）、`types/asset.ts::AssetUpdateForm`（recordcode 必填）。防回归断言：`assetStore.spec.ts`（批删原样透传 asset_code）、`asset.spec.ts`（recordcode URL 拼装 4 断言）。
- **验证命令**：`rg -n "row\.asset_code" vue-assetmanagement/src/components/componentsdetails/AssetContentDetails.vue`（预期仅剩批删 1 处）；`rg -n "recordcode" vue-assetmanagement/src/api/asset.ts`（updateAsset URL/校验均用 recordcode）。
- **登记日期**：2026-09-09 | 来源：前端展示 Bug 审核 · ID-2 独立核验（后端双约定实证）

### C-9. 前端主色令牌三源不同步（亮色 CSS 变量 / 编译期 SCSS 变量 / 暗色 EP 变量）
- **判定**：令牌契约特性（非可直接删除的重复，登记以防"统一取值"误改；同时是暗色模式修复的前置阻塞项）。
- **证据（2026-09-09 核验）**：同一"主色"概念三处独立声明——
  1. 亮色运行时：`src/styles/variables.css:4` `--color-primary: #2b5fd7`（CSS 变量，`html.dark` 中重定义 79 个变量）；
  2. 编译期固化：`src/assets/styles/common-forms.scss:11` `$primary-color: #2b5fd7`（SCSS 变量编译为字面量，暗色不切换）；`AsideMenu.vue:171-215` 等 8+ 处直接引用 `$border-color/$text-primary/$primary-color`；
  3. 暗色 EP 侧：`src/styles/dark.css:10` `--el-color-primary: #4a90e2`（Element Plus 变量，与亮色 #2b5fd7 色相不同）。
- **影响**：暗色模式下 EP 组件主色（#4a90e2）与自定义组件固化亮色（#2b5fd7）并排呈现两种蓝；三源同值但独立维护，任一改色即漂移。ECharts（useDashboardCharts.ts/useDashboardPage.ts）硬编码 #333/#e5e7eb/#fff，不读任何令牌，暗色完全失效。
- **决策**：暗色修复**须先收敛三源**（SCSS 变量改引用 CSS 变量；dark.css 主色与亮色对齐或声明暗色专用色阶——后者需产品决策）；组件级替换（AsideMenu/LogIn/Dashboard）在三源收敛后进行，否则白做。
- **优先级**：中（暗色模式前置阻塞项）。**状态**：✅ 已修复（2026-09-09，Phase 1 实施）——组件裸引用清零（AsideMenu/LoginDialog/DashboardPage/AssetDetails/ContractOfDetails/UserBatchImport.scss 全部换 var()，4 处 rgba 预派生 --color-primary-8/-12）；ECharts 经 useChartTheme.ts 主题化（theme computed 内消费 isDark.value，4 个 option computed 全部接入），硬编码色值清零；SCSS 变量定义保留（52 处 var(--x,$var) fallback 依赖）。遗留决策项：暗色主色色相统一（#4a90e2 vs #2b5fd7）待产品拍板。
- **续记（2026-11-12，批次 1/M-06：首屏双蓝收口）**：`variables.css` 的 `:root` 补齐 `--el-color-primary: var(--color-primary)` 与 `--el-color-primary-rgb: 43, 95, 215`，新用户/清缓存首屏不再回落 EP 默认 `#409eff`；`dark.css` 主色改引 `var(--color-primary)`（rgb 同步 `74, 144, 226`），删 `global-reset.scss` 的 `, #409eff` 回退。**仍未收口**：交互态 `--el-color-primary-light-3/5/7/8/9`、`dark-2` 仍为 EP 默认蓝族派生值，随 **M-07 / 本条产品拍板**统一色阶；本批明确不做（避免未经色阶设计擅定 9 档）。验证：`npx vitest run src/styles/__tests__/primaryTokens.spec.ts`。
- **续记（2026-11-15，批次 5 / M-07：主色色阶收敛，本条销项）**：M-06 遗留的「交互态 `--el-color-primary-light-3/5/7/8/9`、`dark-2` 仍为 EP 默认蓝族派生值」随本批**收口**——variables.css 亮 `:root` / 暗 `html.dark` 各补齐 8 档色阶（含 interactive 档 r=0.08 定稿），EP 桥 6 档改 var() 引用自定义色阶（亮/暗成对，构建期静态 hex）；暗主色 D0 = mix(#2b5fd7, #fff, 0.2) = #557fdf（D1=B 同色相提亮单列登记），暗 `--color-primary-dark` 保留品牌锚 #2b5fd7（双 dark token 登记）。C-9 三源契约（亮 CSS 变量 / 编译期 SCSS 变量 / 暗 EP 变量）至此全部锚定 variables.css 单一真源，**本条销项**。口径登记 `frontend-business-rules.md §3.3`（v1.8）；等值断言 `primaryTokens.spec.ts` 13 例 + 运行时直证 `walkthrough.cjs`（12 页明暗 206/206）。登记：BF-192。
- **验证命令**：`rg -n "2b5fd7" vue-assetmanagement/src`；`rg -n '\$primary-color' vue-assetmanagement/src/assets/styles/common-forms.scss`；`rg -nE "#333|#e5e7eb|getComputedStyle" vue-assetmanagement/src/composables/useDashboardCharts.ts`
- **登记日期**：2026-09-09 | 来源：前端设计与质量审计核验

### C-10. 详情页 :deep(.el-table) 覆盖战争（全仓 63 处 !important）
- **判定**：样式交叉覆盖（各详情页用 `!important` 对抗公共组件内部样式；改 `CommonList` 样式会被静默拦截或引发连锁回归）。
- **证据（2026-09-09 复验修正拆分）**：全仓 `!important` 共 **63 处**——6 个详情页样式文件各 8 处（WasteAsset/UnregisteredAsset/OutAsset/OperationLogDetails.scss/HardDiskSN/DamagedAssetDetails.scss，48 处）+ `CommonList.vue` 8 + `common-forms.scss` 6 + `MainView.vue` 1。`:deep(.el-table)` 为 `CommonList.vue` 8 处 + 4 个详情页各 2 处重复（OutAsset/UnregisteredAsset/HardDiskSN/WasteAsset）。
- **修复建议**：提取共享 SCSS mixin 收敛 `:deep` 覆盖；以 CSS 变量/组件 props 传参替代 `!important`；与 Phase 3 DRY 重构合并为"表格样式覆盖"专项。
- **决策（2026-09-09）**：登记不立即重构（涉及 5+ 文件样式回归验证，需独立专项）。
- **状态**：✅ 已修复（2026-09-10，第一阶段 + 收尾两批，commits `eb73f17`/`03f5630`）——`--table-*` 令牌体系（9 变量，后退役 min-width 项余 8）收敛三层覆盖：mixin 6 处 + CommonList 8 处 + 6 详情页 48 处 `:deep !important` 全部清除，改外层变量覆盖（M2 继承机制）；随后修复收尾引入的表头截断（根 min-width 撑开 EP clientWidth 布局基准）。**残余 1 处已收口（归因订正 2026-12-14）**：MainView 移动端 el-main 内边距覆盖（原 :205 `padding: var(--el-main-padding) !important`）**实际随批次 A1（commit `06653d6`，design token 收敛/!important 清除）令牌化收口**，现为 `MainView.vue:208 --el-main-padding: 8px`（无 !important）——并非 C-10 三 commit 所收，亦无独立"MainView 专项"存在。详见变更记录 v2.9.11/v2.9.12/v2.9.13。
- **验证命令**：`rg -n "!important" vue-assetmanagement/src --glob "*.vue" --glob "*.scss" --glob "*.css"`（预期 **0 处活规则**——命中仅 8 行注释文字：6 详情页"C-10 收敛"注释 + variables.css:135 禁令注释 + GroupedAssetTable.vue:439 注释）；`rg -c ":deep\(\.el-table__" vue-assetmanagement/src/components/componentsdetails/`（预期 0）。静态护栏：`vue-assetmanagement/src/styles/__tests__/tableTokens.spec.ts`（v2.9.80 批次 7 新增，E-1~E-4）。
- **批次 9 指针注记（2026-12-17，正文上方各段为批次 7 史实保留不改写）**：C-10 收口表述中「mixin 内层 th/td/tr:hover 运行时死规则」相关口径经批次 7 运行时裁决与批次 9 复核已精确化——padding/word-break 生效源 = CommonList `:deep` 规则 + `--table-*` 变量跨 scoped 继承（非 mixin 内层规则）；mixin 内层 tr:hover 死规则已删、hover 缺口已由批次 9 方案 B+ 桥接收口。生效机制精确表述与全部订正见 C-22 条目批次 9 注记及变更记录 v2.9.85。
- **登记日期**：2026-09-09 | 来源：前端设计与质量审计核验

### C-11. bottom-buttons sticky 悬浮遮盖列表内容（布局范式问题，非层级问题）
- **判定**：交互遮盖缺陷（`position: sticky + z-index: 50` 使按钮组悬浮盖住从其下方滑过的表格内容；调 z-index/令牌无法解决，已按 App 壳式布局根治）。
- **证据（2026-09-09）**：`bottom-buttons` mixin（common-forms.scss）原为 sticky 悬浮方案；`table-container` 有 `margin-bottom: 100px` sticky 预留 hack；`.common-list` `min-height: calc(100vh - 120px)` 整页滚动范式。
- **修复（已实施）**：改为 App 壳式布局（页面名/筛选不压缩 + 表格区 `flex:1; min-height:0; overflow:auto` 自滚 + 分页/按钮组流内页脚常驻）——共享层 8 处改动（list-container/table-container/bottom-buttons 三 mixin + responsive 两处 bottom 残留 + MainView/CommonList/SmartListContainer/SearchBar flex 链），16 个列表页经共享 mixin 零模板改动自动生效；`--z-sticky-bar` 令牌退役（D-6 阶梯同步更新）。
- **边界（不参与）**：Dashboard/通讯录/通知/独立视图页；子路由详情（child-router-container 200）与全屏遮罩（router-mask 1000）行为不变。
- **对抗审核结论**：UserDetails/DamagedAssetDetails/OperationLogDetails 三页初判"无 list-container 链路"系误报（实经外链 .scss `@include` 走共享 mixin，无断链）；组件内 6 处自写 `.bottom-buttons` 覆盖均无 sticky/z-index 残留；el-table fixed 列（5 文件）位于 overflow:auto 容器内表现正常；sass 编译/lint 通过。
- **优先级**：中（用户可见交互缺陷，已根治）。**状态**：✅ 已修复（2026-09-09，前端 commit `cb7b48f` + `4cddc43` + `bb71ff4` + `09d5bc5`）——App 壳式布局落地（8 处共享层改动，16 列表页零模板改动生效），AssetDetails 包装容器入链、DepartmentDetails 80px sticky 残留清除，两处后续断点经用户报告修复。
- **登记日期**：2026-09-09 | 来源：用户复审方案（第②点遮盖问题）+ 对抗审核

### A-45. 【降级 2026-09-28】前端 `use*.ts` composable 分层与命名不统一（C 区，仅留痕不迁移）
- **判定**：用户已决策**仅登记不迁移**。composable 按业务域聚合成大文件 vs 单文件细粒度拆分的风格差异，属分层口味而非缺陷；不构成 DR-1/DR-2 意义上的重复实现，故不列入 B 区待修复。
- **证据（2026-09-28）**：`vue-assetmanagement/src/composables/` 下按域聚合的 `useAsset*.ts` / `useUser*.ts` 与细粒度单文件并存；命名存在 `useXxx` / `useXxxList` / `useXxxDialog` 多种后缀习惯，同一域内亦有交叉。
- **决策**：保持现状。若后续 FR-6 孤儿 composable 清理或目录重组时自然收敛，届时再评估升格。
- **不参与**：后端子仓同名文件；Vue 官方推荐的单文件 composable 风格本身不算重复。
- **状态**：⚠️ 已降级至 C 区（2026-09-28，用户拍板「仅留痕不迁移」）| 来源：前端 A3 审查项 + 对抗审核
- **登记日期**：2026-09-28

### C-12. 后端分组端点 query 筛选字段声明式重复（3 键 × 2 Serializer，B4 引入，刻意保留）

### C-13. contract/storage 全局资源读面豁免（M-41 挂账，合规形态保留）
- **登记（2026-11-09，批次 3 组A 序6 M-41）**：`apps/assetmanagement/views/contract_view.py:114-116` 与 `storage_view.py:86-88`（`_base_queryset`）的 View 层直查 ORM（`Contract.objects.filter(is_deleted=False)` / `Storage.objects.filter(is_deleted=False)`）**不改代码，登记豁免**。
- **理由**：Contract/Storage 为全局资源（无部门归属），RBAC 行级隔离不适用，仅按软删过滤；注释已声明"RBAC: 全局资源,仅按软删除过滤"意图。收敛为 Selector 读法无行级收益，纯形态迁移。
- **边界**：豁免仅覆盖读面；两域写面已走 Service（contract_service/storage_service），不放宽。
- **验证命令**：`rg -n "objects.filter" apps/assetmanagement/views/contract_view.py apps/assetmanagement/views/storage_view.py`（仅命中上述两处注释豁免行）。

### C-12. 后端分组端点 query 筛选字段声明式重复（3 键 × 2 Serializer，B4 引入，刻意保留）
- **判定**：**声明式 schema 重复，非业务规则重复**。`AssetGroupQuerySerializer`（汇总）与 `AssetGroupChildrenQuerySerializer`（明细）各自逐字声明了 `asset_current_status` / `asset_type_recordcode` / `asset_storage_recordcode` 三个 `CharField(required=False, allow_blank=True)`，共 6 处。
- **位置**：`apps/assetmanagement/serializers/asset_grouped_serializers.py`（两个 Serializer 类各 3 个字段声明）。
- **为何不收敛为共享常量/动态注入**：真正构成 DR-1 违规的**业务规则**——「query 键 → ORM 字段路径」的映射——已唯一实现于 Selector 的 `SUMMARY_FILTER_PATHS`，明细侧的子集由 `PASS_THROUGH_FILTER_PATHS` **派生**（去掉 `contract_code`），无第二份。剩下的只是 6 行 DRF 字段声明；而从字典动态注入字段会使 OpenAPI 生成与 `mypy --strict` 失去静态可见性，为省 3 行而牺牲可读性与工具链支持不划算。
- **风险与护栏**：若日后只改一侧的键名/增删键，两端即分叉，**破坏契约不变量 I-1**（明细数 ≠ 汇总数）且不报错。故以**测试**而非 DRY 兜底：`test_pass_through_filters_match_summary_endpoint` 静态断言两端键集相等、且每个键的字段路径逐个一致。改任一侧必须同步，否则该用例变红。

### C-16. 前端内联状态语义映射盘点（批次 4b 阶段 0 口径固化，收编 6 处 + 排除面留档）
- **状态**：✅ 已收口（批次 4b，2026-12-13 翻牌核验）——就地补状态行，不搬区不改编号（同 C-22 :1036 / D-10 :1451 先例）。收口证据：五个域 map 单源定义于 `statusMapping.ts:73/82/88/113/126`（NOTIFICATION_TYPE_COLOR_MAP / NOTIFICATION_TYPE_LABEL_MAP / NOTIFICATION_PRIORITY_COLOR_MAP / PAYMENT_METHOD_MAP / STORAGE_NAME_TO_CODE_MAP）；四消费文件全部接线单源——`NotificationList.vue` 直接引用 map（:24 import，:219/:233 模板消费）、`NotificationBell.vue` 引用 `getNotificationTagType` / `getNotificationTypeLabel` 双 helper（:87 import）、`ContractPaymentRecord.vue` 引用 `getPaymentMethodText`（:152 import，:50 模板消费）、`StorageBatchImport.vue` 引用 `normalizeStorageTypeCode`（:118 import，实际 3 行命中 :118/:125 注释/:128 赋值，不影响接线结论）。收口提交（vue-assetmanagement）：4950538（通知域）/ dae983a（支付方式）/ d9c92f1（仓库名），均 2026-11-10 批次 4b。
- **验证命令（2026-12-13 核验，2026-12-17 复跑）**：定义与引用——`rg -n "NOTIFICATION_TYPE_COLOR_MAP|NOTIFICATION_TYPE_LABEL_MAP|NOTIFICATION_PRIORITY_COLOR_MAP|PAYMENT_METHOD_MAP|STORAGE_NAME_TO_CODE_MAP" vue-assetmanagement/src/utils/statusMapping.ts`（预期 10 行命中：5 个 export const 定义 + 5 处 helper 引用）。消费面（同时匹配 map 名与 helper 名）——`rg -n "NOTIFICATION_TYPE_COLOR_MAP|NOTIFICATION_TYPE_LABEL_MAP|NOTIFICATION_PRIORITY_COLOR_MAP|PAYMENT_METHOD_MAP|STORAGE_NAME_TO_CODE_MAP|getNotificationTagType|getNotificationTypeLabel|getPaymentMethodText|normalizeStorageTypeCode" vue-assetmanagement/src/components/commoncomponents/NotificationBell.vue vue-assetmanagement/src/views/NotificationList.vue vue-assetmanagement/src/components/componentsdetails/detils/ContractPaymentRecord.vue vue-assetmanagement/src/components/componentsdetails/detils/StorageBatchImport.vue`。**核对口径：按文件命中判断，不按行数判断**——NotificationList.vue 命中 map 名；NotificationBell.vue 命中两个 helper；ContractPaymentRecord.vue 命中 getPaymentMethodText；StorageBatchImport.vue 命中 normalizeStorageTypeCode（3 行，见上注记）。
- **口径固化（命令 A，可复现）**：`grep -rnE "(const|function) [a-zA-Z]*(ColorMap|TypeMap|StatusMap|MethodMap|LabelMap|IconMap|Mapping)[a-zA-Z]*[:=(]|const map: Record<string" vue-assetmanagement/src --include="*.vue" --include="*.ts" | grep -v "__tests__" | grep -v "src/utils/statusMapping.ts"`——含函数内 `const map: Record<string,...>` 形态（NotificationBell 双 map 即此形态，`statusMap|getStatusType` 粗扫恒零命中）；排除规则：导入表头/图标/字段名 labelMap、query 参数与 errors 收集用 Record、测试夹具不算。
- **口径固化（命令 B，裸 hex，仅留档不阻断）**：`grep -rnE "#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}[^0-9a-fA-F]" src --include="*.vue" --include="*.scss" --include="*.ts" | grep -v "__tests__"`，口径 = 仅样式声明值、排除注释与字符串。**事实订正**：此前「33 处 / GroupedAssetTable 6 处组件内联 hex」均为 `#default` 插槽误判污染——实测 `.vue` 生效样式裸 hex **0 处**，GroupedAssetTable 命中全在对比度审计注释（`:409-423`）且生效值走 `var()`。
- **真实收编面（6 处，非此前误估的 13/14 处——后者把 19 个 statusMapping import 点误计入，import 即已合规）**：

| # | 位置 | 形态 | 键集 | 差异类型 | 处置 |
|:--|:--|:--|:--|:--|:--|
| 1 | `NotificationBell.vue:118`（getTagType 函数内 map） | 类型→颜色 | approval/status_change/system | **值冲突**（#3） | **已裁决（2026-11-10 用户拍板）：以 NotificationList 列表页为准**（approval=primary / status_change=success / system=info），Bell 弹层改为同口径 |
| 2 | `NotificationBell.vue:127`（getTypeLabel 函数内 map） | 类型→文案 | approval/status_change/system | 等值（单源） | 直接接线 |
| 3 | `NotificationList.vue:94` typeColorMap | 类型→颜色 | approval/status_change/system | **值冲突**（#1）：approval warning↔primary、status_change primary↔success、system 同 info；Bell 文案「状态」↔List 无 label map | **已裁决：为权威口径**（approval=primary / status_change=success / system=info） |
| 4 | `NotificationList.vue:89` priorityColorMap | 优先级→颜色 | high/medium/low | 等值（独立域单源） | 收编新域 map |
| 5 | `ContractPaymentRecord.vue:180` paymentMethodMap | 支付方式→文案 | bank_transfer/cash/check/other | 等值（独立域单源） | 收编新域 map |
| 6 | `StorageBatchImport.vue:132`（函数内 map） | 仓库中文名→编码 | 新货仓库/回收仓库/待报废仓库 | 等值（导入域解析映射） | **已裁决（2026-11-10 用户拍板）：收编 statusMapping 新域 map**（STORAGE_NAME_TO_CODE_MAP），纳入阶段 2 护栏覆盖 |

- **排除留档（非欠账）**：`types/auditlog.ts` 3 个 + `types/operationlog.ts` 2 个 *Mapping——类型层各域单源导出（各定义一次、消费面单一），非重复，原位保留；`Format.ts` 内部 map——G-3 子集（assetCurrentStatusMapping 等已派生自 statusMapping）或域单源；`AssetTypeBatchImport.vue:137` labelMap——导入错误文案的字段中文名，非状态语义；12 处 `var()` 回退 + useChartTheme FALLBACK + app.ts/statusMapping.ts/variables.css/dark.css 令牌定义——合法形态（4b-1 终态全数豁免）。
- **跨端锚**：`Asset.AssetStatus` 8 键定义于 `models/asset.py:81-91`（`class AssetStatus(models.TextChoices)` 整块；`:82-88` 为截断范围不可作解析锚），与 `ASSET_STATUS_MAP` 8 键全等（`statusMapping.spec.ts:194` 键集断言在位）。
- **登记日期**：2026-11-10 | 来源：批次 4b 执行方案（阶段 0/0.5，§1.8）

### C-15. `_parse_date` 日期解析双实现（批次 5 M-45 批A 登记处，刻意保留）
- **判定**：**函数体逐字等值的工具性重复，外层错误策略分叉**。`apps/assetmanagement/operation_log_filters.py:59` 与 `core/audit_log_filters.py:66` 各持一份 `_parse_date(raw, field) -> tuple[datetime | None, str | None]`（解析单个 `YYYY-MM-DD` → `timezone.make_aware(strptime(...))`，`ValueError` 回 `f"{field} {DATE_FORMAT_ERROR}"`），两处 8 行逐字一致；`DATE_FORMAT` / `DATE_FORMAT_ERROR` 常量亦同名同值。
- **为何不收敛为共享 util**：原 `utils/date_utils.py` 的 `parse_date` 等 5 函数即为此类「预建共享层」的反例——生产零引用，实际消费方各自持有本地实现，共享层沦为死代码（M-45 批A 已整删，-105 行）。两处 `_parse_date` 的真实分叉在**外层错误语义**：operation_log 版以 tuple 传递错误（`parse_time_range` 返回 `error` 字符串）；audit 版由 `_parse_time_range` 将 error 转抛 `InvalidAuditLogFilters`（`str(exc)` 即用户文案）。强行抽公共 util 需把两种错误策略参数化，复杂度反而上移；且审计链（core/）与操作日志链（apps/assetmanagement/）分属不同依赖方向，下沉 core 会造成 apps→core 之外的第二条工具耦合。
- **风险与护栏**：若日后只改一侧的 `DATE_FORMAT` 或时区处理语义，两端分叉且无测试互证。回查命令：`md5sum <(grep -A8 "def _parse_date" asset_management_backend/apps/assetmanagement/operation_log_filters.py) <(grep -A8 "def _parse_date" asset_management_backend/core/audit_log_filters.py)`——两侧 hash 应一致（2026-11-10 实测 `07443549359b99cb82d17f30bafa425d`）；分叉即须重判本条目（收敛或差异留档）。
- **登记日期**：2026-11-10 | 来源：merge-audit-20261107 M-45①（批次 5）

### C-14. 批次 4 前端三项登记（M-33 已关闭 / M-32 降级 / M-13 立条目）
- **M-33 ✅ 已关闭（2026-11-09，S3）**：ContractPaymentRecord.vue 内联支付状态映射（statusMap/getStatusType/三状态字面量）收编 `statusMapping.PAYMENT_STATUS_MAP` + `types/contract.PaymentStatus`（as const，键集与 APPROVAL_STATUS_MAP 不同，刻意不合并）。T4 先红×3 转绿。验证：`npx vitest run src/utils/__tests__/statusMapping.spec.ts src/components/componentsdetails/detils/__tests__/ContractPaymentRecord.spec.ts`（33 用例）；组件源码 `grep -cE "'pending'|'approved'|'deleted'|const statusMap|const getStatusType"` → 0。
- **M-32 ✅ 已关闭（2026-12-14，S12/B-32 收敛执行）**：fetchNotifications store/composable 双实现保留——职责（Pinia 单例+筛选参数 / 实例级+WS 推送）、容器、错误语义（异常外抛 / catch 单出口置 fetchError）均不同；本批两处各补 `listRequestSeq` 序号守卫（范式同 auditLogStore loadDataSeq），竞态交错用例先红×3 转绿。验证：`npx vitest run src/stores/__tests__/notificationStore.spec.ts src/composables/__tests__/useNotification.spec.ts`；store 层覆盖率 100%（≥90%）。**竞态面已完成（2026-11-11，BF-188）**：新增 `src/__tests__/notificationDualImpl.contract.spec.ts`（4 用例契约快照，固化错误语义 / 分页契约 / 容器 / WS unshift 四处经裁决分叉），验证 `npx vitest run src/__tests__/notificationDualImpl.contract.spec.ts`（4 passed）+ `npm run test:coverage`（267 文件 / 2644 用例，stores 96.84/97.18/91.18/97.22 ≥90，.vue 棘轮保持）+ `npm run test:mutate`（85.15 ≥80）。竞态面销项。**S12 已执行（2026-12-14，方向=store 单源）**：B-32 收口，`notificationStore.ts` 为唯一实现，`useNotification.ts` 退化为 WS 连接适配 + store 转发薄层；4 项架构决策 + fetchError 写入权 + 边界①②③登记于 `docs/adr/ADR-002-fetchNotifications-store-convergence.md`；契约 spec 已同步改写为收敛后等价性与边界固化（7 用例）。验证：`npx vitest run src/__tests__/notificationDualImpl.contract.spec.ts src/stores/__tests__/notificationStore.spec.ts src/composables/__tests__/useNotification.spec.ts src/composables/__tests__/useNotificationShared.spec.ts src/components/commoncomponents/__tests__/NotificationBell.spec.ts src/views/__tests__/NotificationList.spec.ts`（84 passed）+ `npm run test:coverage`（stores 96.77 ≥90）+ `npm run test:mutate`（83.73 ≥80）。本行关闭。
- **M-13 ⏳ 立条目（2026-11-09，S7 评估）**：`@typescript-eslint/no-floating-promises` 一次性 type-aware 评估（D9 临时块，评估后已删除、不提交）命中 **115 处**（src 全量 .ts/.vue，含测试目录）。原审计「main 4 处」证据不成立（4 处均有 .catch）。处置：不启用规则、不新增红线（D13 硬约束：禁止常驻写入 config、禁止 CLI 进 CI——BF-086 教训）；命中项待逐条补 `.catch`/`void` 后另行评估常驻启用（复审周期：待 CI 基础设施就绪或团队投票）。证据留存：评估命令 `npm run lint:ci`（D9 块在位时）命中计数 115；**本地一次性评估（node v24.19.0），不代表 CI npm ci 后声明版本基线（CT-7）**。**评估面已完成（2026-11-11，BF-188）**：本批未启用规则、未新增红线，D13 硬约束保持；验证命令 `rg -n "no-floating-promises" vue-assetmanagement/eslint.config.ts` → 0 命中（commit 1 的 ESLint diff 亦零字面量，证明 D13 未被顺手绕过）；§5.4 适用性判定（既有 F11 执行面闭合 + 存量清零后落地零违规、CI 阻断行为不变 → 不触发沙盒期）见 BF-188。115 处命中项与 D13 复审周期不变，本行维持 ⏳ 不关闭。
- **状态**：⚠️ 已降级至 C 区（2026-10-04，B4 落地时识别并留痕）——刻意保留，以测试护栏替代 DRY。
- **登记日期**：2026-10-04 | 来源：v2.3 阶段 2 · B4（§1.8 新发现义务）
- **验证命令**：`python -m pytest apps/assetmanagement/tests/test_asset_group_children_view.py -k pass_through -q`（预期 1 passed；键集分叉即红）

### C-17. M-11 静态列表 index key 两处降级保留（批次 4 主体已修，影响微小）
- **状态**：⏳ 降级保留（2026-11-13，批次 4 C8 登记）——刻意保留，理由：静态列表（无增删/splice）的 index key 无状态错位风险。
- **判定**：merge-audit-112 M-11 的可增删列表主体（`AssetTypeDetails.vue` 批量行）已修复（`_rowId` 稳定 id + `batchRowSeq` 单调分配，行为锁 `AssetTypeDetails.batchRowKey.spec.ts` 先红转绿）；剩余 `DashboardStatCard.vue:31` / `BatchImportGuideCard.vue:56` 两处为纯静态渲染列表，v-for 无增删路径，index key 影响微小。
- **验证命令**：`rg -n ":key=\"index\"" vue-assetmanagement/src/components/commoncomponents/DashboardStatCard.vue vue-assetmanagement/src/components/commoncomponents/BatchImportGuideCard.vue`（2 处保留）；主体修复面 `rg -n "_rowId" vue-assetmanagement/src/components/componentsdetails/AssetTypeDetails.vue` ≥ 3 处。

### C-18. LogIn.vue:401 输入框覆盖刻意保留（M-16 布局语义非 focus 链，批次 4）
- **状态**：⏳ 降级保留（2026-11-13，批次 4 C8 登记）——刻意保留，理由：该块为布局语义（radius/padding 塑形），非 focus 配色链（SHADOW_ORDER border-color-input → color-primary-light），与 mixin 收敛对象不同语义，不强行同源。
- **判定**：`LogIn.vue:401` 附近的 `:deep(.el-input__wrapper)` 块仅含 radius/padding（布局塑形）；批次 4 M-16 收敛的是三表单（AssetTypeForm/DepartmentForm/StorageForm）的 focus 配色链，已收敛至 `@mixin form-input-overrides`。
- **验证命令**：护栏断言 `src/__tests__/batch4DryInvariants.spec.ts` LogIn 登记项（断言源码仍含该块 + 三表单不含，防扩散）；`rg -n "deep\(\\.el-input" vue-assetmanagement/src/views/LogIn.vue`（1 处保留）。

### C-19. M-15 四页不接 CommonList/SmartListContainer 底座（仅收敛分页块，C-6 同面）
- **状态**：⏳ 降级保留（2026-11-13，批次 4 C8 登记）——刻意保留，理由：4 页（ContactsView/NotificationList/AuthUserManage/RoleManage）的 `usePagedList` 闭包 fetcher 与 `SmartListContainer` 的 `PaginationSearchConfig.store.getList` 契约不兼容（评估直证），接入成本 > 收益。
- **判定**：merge-audit-112 M-15 义务为「逐页评估接入 CommonList 成本，能接则接；不能接的至少收敛分页块」——评估结论：不接底座（与 C-6「列表页骨架逐页组装」同面）；分页块已收敛至 `CommonPagination.vue`（单源，4 页 + CommonList 全接入）。
- **验证命令**：`rg -n "CommonPagination" vue-assetmanagement/src/views/ContactsView.vue vue-assetmanagement/src/views/NotificationList.vue vue-assetmanagement/src/views/system/AuthUserManage.vue vue-assetmanagement/src/views/system/RoleManage.vue vue-assetmanagement/src/components/commoncomponents/CommonList.vue`（5 文件接入）；`CommonPagination.spec.ts` + `CommonList.spec.ts` 分页桥断言绿。

### C-20. 设计签字观察项：hover 上限 ≈3.5:1 / 登录渐变浅端 ≈2.19:1（结构性，不承诺 4.5:1）
- **状态**：⏳ 降级保留（观察项，2026-11-15 设计签字确认接受现状）——hover 是「较深主色文字 × 极浅底色」、登录是「渐变浅端白字」，在任何候选 r（含 r→0 极限）下两项都无法同时达 4.5:1，属结构性上限（hover 极限 ≈3.5:1；登录浅端白字 ≈2.19:1）。
- **现值**（色阶表换值后实测，较 EP 旧值单调改善）：hover 亮 2.83→4.19 / 暗 1.84→1.31（唯一略降因暗底色改深，仍属同量级）；登录浅端白字 1.86→4.83。
- **消费点**：`CommonPagination.vue:109-114`（pager hover 链）；`LogIn.vue:383-388`（渐变背景）。
- **处置**：`frontend-business-rules.md` §3.3 防扩散条款不含这两项达标承诺；重开条件 = 未来立项「深一档文字或加深 hover 底色」（属设计决策，需产品拍板）。设计签字依据见 `primary-scale-table.md:36-45` 签字栏（gitignore 区，盘上留痕，2026-11-15）。

### C-21. 前端内联请求序号守卫 9 处存量豁免（第6批 §5.2 批准登记；迁移触发条件 = 各文件下次功能改动时顺带迁移）
- **状态**：⏳ 存量豁免（2026-12-10 第6批 §5.2 用户批准：零代码登记，不本批迁移）
- **判定**：9 处文件内 `let xxxSeq = 0` 内联竞态守卫（仅最新请求响应可写状态，丢弃慢响应防覆盖新数据），范式同 `usePagedList [M-14]`。第6批新建 `utils/requestSequence.ts::createRequestSequence` 为**新增代码唯一范式**；存量 9 处经批准不本批切换（等价替换零行为收益、引入无必要回归面），登记豁免防 §1.8「重复范式」误判。
- **豁免清单（取证 `rg -n "let .*[Ss]eq" src`，2026-12-10 实测 14 命中）**：
  - **请求序号守卫 9 处（本豁免范围）**：`composables/usePagedList.ts:75`（listRequestSeq，[M-14] 范式出处）、`composables/useExportableAssets.ts:33`（listRequestSeq，[M-39]）、`composables/useGroupedAssetList.ts:97`（summaryRequestSeq，[M-22]）、`composables/useNotification.ts:153`（listRequestSeq，[M-32] REST/WS 共用）、`composables/usePaginationSearchState.ts:61`（searchSeq，[I-8]）、`composables/useSuggestionFetcher.ts:42`（fetchSeq，[BF-095/M-9] 乱序守卫）、`stores/notificationStore.ts:38`（listRequestSeq）、`stores/createEntityStore.ts:114`（listRequestSeq，[I-8] 工厂级）、`stores/auditLogStore.ts:40`（loadDataSeq，[M-17]）。
  - **域外 2 处（非请求序号语义，不列豁免）**：`composables/useFormLinkage.ts:81`（blurSeq——blur 建议竞态守卫，属表单联动域）、`components/componentsdetails/AssetTypeDetails.vue:219`（batchRowSeq——批量新增行 ID 生成器，非竞态守卫）。
  - **非守卫命中 3 处（rg 噪声，留档防误读）**：`components/commoncomponents/CommonList.vue:332` 与 `components/asset/GroupedAssetChildTable.vue:232`（syncSeq——第6批 Step 4 新增的选中同步乱序序号，非请求守卫）、`utils/requestSequence.ts:43`（工厂内部变量）。
- **迁移触发条件**：各文件下次功能改动时顺带迁移至 `createRequestSequence`（next/isCurrent/invalidate 等价替换，生命周期归调用方）；迁移一个移除一行，本清单清空后条目关闭。
- **观察项收口（同批）**：「CommonList.vue:43-45 无差别 $slots 转发」观察项**作废 → 已收口（P3/D-4）**——:42-51 现状为 `matchedColumnSlots(column)` 选择性转发（仅转发本列实际消费且父级提供的插槽），经第6批重读实证确非无差别转发。
- **登记日期**：2026-12-10 | 来源：第6批·Step 6（§5.2 豁免批准 + §1.8 义务性登记）| 关联：A-67/A-69（同批新增守卫范式的消费方）

### C-22. 表格 tr:hover 背景未应用 `--table-row-hover-bg` 覆盖（批次 7 诊断唯一真实缺口；先记录后修复）
- **状态**：✅ 已收口（批次 9，2026-12-17，方案 B+ EP hover 变量桥接；收口详情见下方批次 9 注记与变更记录 v2.9.85）
- **判定**：批次 7（C 诊断模式）走查实测，`--table-*` 变量覆盖经 `.table-container` 根覆盖块跨 scoped 边界继承至内层 th/td **真实生效**（padding/word-break 收口有效，EP 默认 left=0 vs :root 默认 left=12px 双基线对照裁决），**推翻"6 覆盖页运行时死规则"初判**。唯一未生效属性为 `tr:hover` 背景：token `#f5f7fa`（:root 默认 `--background-color`）vs applied 白色 `rgb(255,255,255)`，三页（07-outasset/08-damaged/09-broken baseline）light 主题一致 diff。
- **证据**：`docs/compose/reports/batch7/walkthrough/TABLE-DIAGNOSTIC-REPORT.md`（裁决证据链）+ `report.json`（light 三页 rows:1 实测；dark 三页 n/a-empty 系 refresh 令牌池固有约束，非缺陷）。mixin 内层 `tr:hover` 规则（common-forms.scss:384-386）scoped 编译后 `[data-v]` 落 EP 内部 `tr`，hover 背景未应用覆盖值。
- **修复方向（独立小批评估，未拍板）**：方案 A = mixin `tr:hover` 内层加 `:deep`（真实样式变更，回归面 ~17 页需全量明暗双主题走查）；方案 B = EP hover 变量桥接（EP 默认 tr hover 背景 = `--el-table-row-hover-bg-color`，与 `--background-color` 色值不同，评估桥接 `--el-table-row-hover-bg-color: var(--table-row-hover-bg)` 的可行性）。**需先裁决 tr:hover 与 padding/word-break 的生效机制差异**（为何变量继承对 padding 生效、对 hover 背景不生效）再定方案。
- **边界（不参与）**：padding/word-break 变量继承已生效（C-10 收口有效），本条目仅约束 tr:hover 背景缺口；dark 主题与 light 同源（dark.css 仅覆写颜色令牌），裁决对 dark 同样成立。
- **登记日期**：2026-12-14 | 来源：批次 7·C 诊断模式运行时裁决 | 关联：C-10（变量覆盖体系）、TABLE-DIAGNOSTIC-REPORT.md
- **批次 9 收口注记（2026-12-17，方案 B+ 桥接，正文上方各段为批次 7 史实保留不改写）**：
  - **修法**：EP 官方变量桥接——`vue-assetmanagement/src/assets/styles/element-variables.scss` 追加 `body .el-table { --el-table-row-hover-bg-color: var(--table-row-hover-bg, var(--el-fill-color-light)); }`（(0,1,1) > EP 变量声明处 `.el-table` (0,1,0)，与导入顺序无关）；`vue-assetmanagement/src/styles/variables.css` 令牌派生 `--table-row-hover-bg` 改 `var(--el-fill-color-light)`（EP 官方同源：`var.scss:990` `row-hover-bg-color = fill-color/light`；亮色 #f5f7fa 零视觉变化，暗色 #2b2b2c 可见）；删 `vue-assetmanagement/src/assets/styles/common-forms.scss` 原 :384-386 死规则与 `vue-assetmanagement/src/components/commoncomponents/CommonList.vue` 原 :442-444 并列规则（特异度 (0,4,2) 平 EP、胜负靠样式表顺序的确定性缺陷源），CommonList :427-440 的 `:deep` th/td 规则保留（padding/word-break 唯一生效来源）。
  - **三缺陷定性订正**：(a) mixin `tr:hover` 死规则——scoped 编译后 scope id 落 EP 内部 `tr`，永不匹配；(b) CommonList 自有 hover 规则与 EP (0,4,2) 并列，prod 构建顺序可能翻转；(c) 令牌暗色派生与 EP 官方脱钩。方案 A（mixin 加 `:deep`）否决：覆盖不全（scope id 只到子组件根元素一级）/ 打不过 EP (0,4,1)<(0,4,2) / 涂错面（EP 涂 td 自带不透明底色）/ 架构倒退（违反 E-3 护栏）。
  - **测量伪影口径订正**：批次 7「rowHoverBg diff（token #f5f7fa vs applied 白色 rgb(255,255,255)）」系静态 `getComputedStyle` 观测不到 `:hover` 的伪影——applied 值恰为 tr 静态底色 = EP `--el-table-tr-bg-color` 亮色解析值 #fff（EP 2.13.7 派生链 `var.scss:995` `tr-bg-color = fill-color/blank`，产物 `dist` 直证），不能证明 hover 未生效，只证明探针测错对象。探针口径：真实 hover 后只读 `td.el-table__cell` 的 computed backgroundColor（EP hover 规则目标元素，`table.scss:402-403/:580-581`）。
  - **缺陷 (c) 成立性改述**：EP 2.13.7 行/根底色 = `--el-table-tr-bg-color/--el-table-bg-color = var(--el-fill-color-blank)`，项目暗色块未覆盖 `--el-fill-color-blank`（全 src 仅 NotificationBell.vue:204 一处消费、零定义）→ 暗色下整表（根+行）为 EP 亮色默认 #fff；暗色 hover 可见性靠 #2b2b2c 与行底色差值成立。原「暗色 hover 与行底色同值 #141414 不可见」表述作废。
  - **影响面计数订正**：`@include table-container` = 16 文件（13 .vue + 3 外链 .scss，原估 ~17 作废）；直接渲染 `<el-table>` = 31 文件（复核正则 `rg -l --glob '*.vue' '<el-table($|[^-])' src`）；16 ∩ 31 = 空集——16 个 include 文件均经 CommonList / GroupedAssetTable 等子组件托管（el-table 至少隔一层 → 页面 scope id 到不了 EP 内部元素），故删 mixin 死规则对 16 页运行时零影响。
  - **已知副作用归属（防日后当新 bug 重复排查）**：暗色下 tr 底色 = #fff（`--el-fill-color-blank` 未覆盖）而 hover = #2b2b2c → 暗色悬停是「深色块压白行」，与亮色「#f5f7fa 浅灰压白行」方向相反。本批只保证 hover 可见且顺序无关；亮暗方向统一归另批覆盖暗色 `--el-fill-color-blank`（与另批「暗色整表白底」同源，合批处理）。
  - **另批边界（本批不混入）**：① mixin 内层 th/td 死规则统一化（`common-forms.scss:375-393` 剩余部分，影响面按 31 直接渲染文件集盘点，修法二选一：统一 `:deep` 化 or 全收进 CommonList/全局，需全量明暗视觉回归）；② 暗色整表白底（`--el-fill-color-blank` 暗色覆盖，与上述副作用合批）。
  - **护栏**：`vue-assetmanagement/src/styles/__tests__/tableTokens.spec.ts` E-1 派生断言改锁新值；E-2 维度一 hover 计数迁移（mixin 0 / CommonList 0 / 桥接 1，维度一扩读 element-variables.scss 第三消费文件）、维度二一致清单 6→5 项（hover 项移出——旧 fallback 字面量已不存在于生产文件，新单源一致性由 E-5 承接）；新增 E-5（tr:hover 零命中 + 桥接全串计数 1 且 fallback 逐字 == 令牌派生源 + 全 src 唯一消费点 = 桥接；扫描复用 collectFiles 的 SKIP_DIRS + `*.spec.*` 排除防自命中；注释明写 th/td 内层规则归另批不锁）。先红后绿双 mutation 闭环：变异体 1 删桥接 → E-5 两条断言红；变异体 2 令牌回退旧派生 → E-1 + E-5 fallback 两条红；还原后 13/13 绿。
  - **验证命令与实测（2026-12-17，产物级口径）**：`cd vue-assetmanagement && npx vitest run src/styles/__tests__/tableTokens.spec.ts`（13 passed）；`npm run build`（exit 0，含 type-check）后 `grep -c -- '--el-table-row-hover-bg-color:var(--table-row-hover-bg,var(--el-fill-color-light))' dist/assets/css/index-*.css` = 1 且 `grep -c -- '--table-row-hover-bg:var(--el-fill-color-light)' dist/assets/css/index-*.css` = 1（项目分包：桥接声明 + 令牌新值）；`grep -c 'tr:hover>td.el-table__cell{background-color:var(--el-table-row-hover-bg-color)}' dist/assets/css/element-plus-*.css` = 1（EP 分包：hover 规则在位，两分包共存 = 桥接改变量值、EP 规则消费变量值，顺序翻转风险产物结构层面闭合）；暗色链 `grep -o -- '--el-fill-color-light:#[0-9a-f]*' dist/assets/css/*.css`：EP 分包 #f5f7fa（亮）/ 项目分包 html.dark 块 #2b2b2c（暗覆盖胜出，变量声明顺序同源码序保留）。
  - **运行时验证移交声明（诚实标注）**：本批运行时验证为**产物级降级口径**（用户拍板）——playwright 不在依赖中、4 类矩阵页全部 requiresAuth + 角色门槛（guards.ts:45-51）、暗色验证依赖 refresh 令牌签发链，完整探针成本高于本批范围。真实 hover 读数（亮色期望 rgb(245,247,250) / 暗色期望 rgb(43,43,44)）移交本地全栈环境复跑：起 Django 后端（`asset_management_backend/.venv` + `manage.py runserver`）+ `npm run dev`（Vite 代理 `/api` → `VITE_API_TARGET || 127.0.0.1:8000`）+ 浏览器真实 hover 后读 `td.el-table__cell` computed backgroundColor；矩阵 4 类页：CommonList 托管页（/main/outassetdetails、/main/damagedassetdetails）+ 直渲染页（/main/auditlogdetails）+ fixed 列页（RoleManage.vue :63 / AuthUserManage.vue :75，`/main/roledetails` 路由承载）+ 弹窗内表格（DepartmentBatchAddDialog）；dev 与 build 产物各验一次。
- **批次 4 收口注记（2026-12-18，另批边界两点收口；正文上方各段为批次 7/9 史实保留不改写）**：本批收口上方「另批边界」点名的两件事——① **mixin th/td 死规则统一化（G1-1）**：删 `common-forms.scss` 原 :375-389 内层 `.el-table__header-wrapper th` / `.el-table__body-wrapper td` 死规则（scoped 编译后 scope id 落 EP 内部元素永不匹配；16 @include 页与 31 直渲染页交集为空，删除零视觉变化），否决统一 `:deep` 化扩散（F12 禁令 + 批次 9 方案 A 四硬伤 + DR-2 31 份复制），th/td padding/word-break/header-bg 唯一生效源 = CommonList `:deep`（:427-440）+ `--table-*` 变量跨 scoped 继承；② **暗色整表白底（G2-4 案 B + G2-2）**：根因 = 项目暗色块未覆盖 `--el-fill-color-blank`（EP 亮色 #fff）且 EP 官方暗色 css-vars 未加载（main.ts 仅引 `element-plus/dist/index.css` 亮色）→ 暗色整表 #fff。修法 = 行底桥进 `--table-*` 体系（**不覆盖 EP 全局 blank 令牌**，G2-3 波及面锁表格）：`variables.css` :root 增 `--table-tr-bg: var(--el-fill-color-blank)`（亮色 #fff 零回归）+ html.dark 增 `--table-tr-bg: #1d1e1f`（G2-2 定稿，与 hover #2b2b2c 微差 1.180:1 对标亮色 #fff vs #f5f7fa 1.073:1 量级，hover 方向与亮色一致：暗行底 + 略亮 hover）；`element-variables.scss` 追加 `body .el-table { --el-table-tr-bg-color / --el-table-bg-color: var(--table-tr-bg, var(--el-fill-color-blank)); }`（与批次 9 hover 桥同构，(0,1,1) > EP 变量声明处 (0,1,0)）。**暗色 hover 实际色值口径**：项目 variables.css 暗色块 :279 覆盖 `--el-fill-color-light: #2b2b2c`（非 EP 官方暗色 #262727），hover 经批次 9 桥 `--el-table-row-hover-bg-color` 消费该值。**护栏（tableTokens.spec.ts，20 用例）**：新增 E-6（G1-1 mixin th/td 死规则清零 + G2-4 行底桥接单源 + G2-5 暗色派生 + G2-3 blank 零定义防回潮）；E-1 `TABLE_TOKENS` 数组扩 `--table-tr-bg`（8→9）+ 暗色块放行 `--table-tr-bg` 一处主题派生（非第二真源：亮色派生 blank、暗色派生 #1d1e1f 是同一令牌主题分派）；E-2 三维度口径随 G1-1 死规则删除重定（mixin 仅余 `--table-layout`、th/td 六令牌 + width 唯一生效源 = CommonList、hover/tr-bg 仅桥接、body-padding 唯一源 CommonList 6px 8px——2026-12-14 入账的「mixin 12px / CommonList 6px 有意差异」随死规则删除消解）；:281/:317 两条「th/td 归另批不锁」陈旧注释同步改写。**先红后绿（实测 2026-12-18）**：E-6 七条断言样式未改前全红（7 failed/13 passed）→ 样式落地 + E-1/E-2 口径重定后 20/20 绿。**验证（2026-12-18，产物级口径，沿用批次 9 降级声明）**：`npx vitest run src/styles/__tests__/tableTokens.spec.ts`（20 passed）；全量 `test:coverage` 303 文件 / 3249 passed 零 threshold 违规；type-check / lint:ci / format:check / build 全 exit 0；产物级 `dist/assets/css/index-*.css` 直证——桥接 `el-table-tr-bg-color:var(--table-tr-bg,var(--el-fill-color-blank))` + `el-table-bg-color:…` 各 1、:root `--table-tr-bg:var(--el-fill-color-blank)` 1、html.dark 块 `--table-tr-bg:#1d1e1f` 1、mixin 死规则 `el-table__header-wrapper th|el-table__body-wrapper td` 0 残留。**运行时验证移交声明（诚实标注，沿用批次 9 口径）**：明暗双主题全量视觉走查 + 真实 hover 读数复跑移交本地全栈环境（本环境无浏览器 e2e 工具链、无 docker、happy-dom 仅 DOM 仿真无真实排版，不可执行、不伪造）——暗色行底 #1d1e1f 与 hover #2b2b2c 的对比度 1.180:1 经 WCAG 公式计算定稿（对标亮色微差量级），产物级桥接/派生/清零已直证；浏览器实测移交后补。**关联**：C-10（变量覆盖体系）、C-22 批次 9（hover 桥先例，本批行底桥同构）、遗留问题清单20261217.md 批 4（G1-1/G2-4 拍板 + G1-2/G2-3 盘点）。

### C-23. EMPLOYEE_NOT_FOUND 两域各自抛出（BF-230 批次 3 新发现；刻意接受不合并，§1.8 新发现义务登记）
- **状态**：⏳ 降级保留（2026-12-17，BF-230 批次 3 登记）——刻意接受不合并，理由见下。
- **判定**：「员工 FK 挂接前锁内复检缺失 → 抛 EMPLOYEE_NOT_FOUND(400)」这一**错误码语义**在两域各自实现：① assetmanagement 侧经 `apps/assetmanagement/services/employee_fk_guard.py::_ensure_employees_not_deleted`（400 wrapper，内部 `lock_employees_for_attach` 弱锁 + 锁内复检）；② unregisteredasset 侧 `apps/unregisteredasset/services.py::create` 直接调 `lock_employees_for_attach` + 内联复检抛 AppValidationError(error_code="EMPLOYEE_NOT_FOUND")。两处错误码字符串逐字一致，但**抛出路径与文案分叉**（asset 侧 `f"员工 {label} 不存在或已删除"`，unregistered 侧 `f"发现人 {target_jobcode} 不存在或已删除"`）。
- **为何不收敛为共享 helper**：① 两域**锁原语已单源**——`apps/usermanagement/selector_locks.py::lock_employees_for_attach`（recordcode 升序弱锁 + all_objects+is_deleted=False 锁内复检）是唯一对外锁入口，DR-1 在锁原语层已满足；② 剩余分叉仅在**错误文案的领域措辞**（「员工」vs「发现人」）与**wrapper 归属域**——asset 侧 employee_fk_guard.py 是 assetmanagement 私有模块（其 docstring 明定「接线处零跨包 import」），unregisteredasset 侧若复用会破坏该边界并扩大 BF-230 范围（D6=B 裁定不并入 assetmanagement 私有 guard）；③ 强行抽共享 helper 需把「领域措辞 + 状态码映射」参数化，复杂度上移而收益仅为省 2 行内联复检。
- **风险与护栏**：若日后只改一侧的锁原语调用序或复检字段，两端分叉且无测试互证。回查命令：`rg -n "lock_employees_for_attach" asset_management_backend/apps`（应命中 selector_locks.py 定义 + employee_fk_guard.py + unregisteredasset/services.py 三处消费）；锁原语本体分叉即须重判本条目。错误码字符串分叉：`rg -n "EMPLOYEE_NOT_FOUND" asset_management_backend/apps`（两域各自抛出点，字符串须逐字一致）。
- **登记日期**：2026-12-17 | 来源：BF-230 批次 3（concurrency recheck 实现时发现两域同码异路径）| 关联：C-3（错误码字符串无注册表需求，仅作日志标识——本条目同口径）、BF-230（活账本独立条目）、BF-223（G2 写侧守卫先例，employee_fk_guard 三分支消费）；DR-1（锁原语单源已满足，剩余分叉为领域措辞非业务规则重复）。

---
### C-24. 【批次 4 登记 2026-12-18】表格样式专项两点收口——mixin th/td 死规则统一化（G1-1）+ 暗色整表白底行底桥接（G2-4 案 B / G2-2）｜来源：C-22 批次 9「另批边界」两点 + 遗留问题清单20261217.md 批 4
- **编号**：顺延登记（C-23 后最大号 +1）。**状态**：✅ 已收口（2026-12-18，先红后绿 + 全门禁实测；运行时读数移交本地全栈） | 登记日期：2026-12-18 | 登记来源：C-22 批次 9「另批边界」点名两点的合批收口（用户批 0-4 拍板）。
- **判定**：C-22 批次 9 收口 tr:hover 后留「另批边界」两点未混入——① mixin 内层 th/td 死规则统一化（`common-forms.scss` 原 :375-389）；② 暗色整表白底（`--el-fill-color-blank` 暗色覆盖缺失，与「深色块压白行」hover 方向反转同源）。本批合批收口。
- **G1-1 拍板（删死规则，否决 :deep 扩散）**：mixin 内层 `.el-table__header-wrapper th` / `.el-table__body-wrapper td` 无 `:deep`，scoped 编译后 scope id 落 EP 内部元素永不匹配，本就是死规则（16 @include 页与 31 直渲染页交集为空，删除零视觉变化）；否决统一 `:deep` 化扩散——F12 禁令（组件内禁 :deep 覆盖全局）+ 批次 9 方案 A 四硬伤（覆盖不全/打不过 EP 特异度/涂错面/架构倒退违反 E-3）+ DR-2（31 文件复制）。th/td padding/word-break/header-bg 唯一生效源 = CommonList `:deep`（:427-440）+ `--table-*` 变量跨 scoped 继承（批次 9 裁决）；border 由 EP 自带 `.el-table__cell` 规则提供。
- **G2-4 拍板（案 B 桥 --table-tr-bg，不覆盖 EP 全局 blank）**：暗色整表白底根因 = 项目暗色块未覆盖 `--el-fill-color-blank`（EP 亮色 #fff）且 EP 官方暗色 css-vars 未加载（main.ts 仅引 `element-plus/dist/index.css` 亮色）→ 暗色整表 #fff。案 A（html.dark 覆盖 blank）波及 EP 全局令牌（input/popover 等消费，G2-3），否决；案 B 桥行底进 `--table-*` 体系（C-10 令牌族，波及面锁表格，element-variables.scss 批次 9 hover 桥先例同构）。
- **G2-2 色阶定稿（先算对比度再落色，WCAG 公式）**：暗色 hover 实际色 = #2b2b2c（项目 variables.css 暗色块 :279 覆盖 `--el-fill-color-light`，非 EP 官方暗色 #262727）。暗色行底定稿 #1d1e1f（`--background-color-light` 同源），vs hover #2b2b2c 对比度 **1.180:1**——对标亮色既有微差量级（#fff vs #f5f7fa = 1.073:1），hover 方向与亮色一致（暗行底 + 略亮 hover），杜绝「深色块压深行」不可见。文本可读性：#1d1e1f 行底 vs text-regular #cfd3dc = 11.13:1（远超 AA）。亮色零回归：`--table-tr-bg` 亮色派生 `var(--el-fill-color-blank)`（#fff 现状）。
- **代码落地（子模块 vue-assetmanagement，4 文件）**：① `src/assets/styles/common-forms.scss` 删原 :375-389 两条内层 th/td 死规则（保留根级 `table-layout` 令牌消费）；② `src/assets/styles/element-variables.scss` 追加 `body .el-table { --el-table-tr-bg-color / --el-table-bg-color: var(--table-tr-bg, var(--el-fill-color-blank)); }`（(0,1,1) > EP 变量声明处 (0,1,0)）；③ `src/styles/variables.css` :root 增 `--table-tr-bg: var(--el-fill-color-blank)` + html.dark 增 `--table-tr-bg: #1d1e1f`；④ `src/styles/__tests__/tableTokens.spec.ts` 扩 E-6 + E-1/E-2 口径重定（详见 C-22 批次 4 收口注记护栏段）。
- **护栏（tableTokens.spec.ts，20 用例）**：新增 E-6（G1-1 mixin th/td 死规则清零 + G2-4 行底桥接单源 + G2-5 暗色派生恰一次 + G2-3 `--el-fill-color-blank` 项目侧零定义防回潮）；E-1 `TABLE_TOKENS` 数组扩 `--table-tr-bg`（8→9）+ 暗色块放行 `--table-tr-bg` 一处主题派生（非第二真源）；E-2 三维度口径随 G1-1 死规则删除重定（mixin 仅余 `--table-layout`、th/td 六令牌 + width 唯一生效源 = CommonList、hover/tr-bg 仅桥接、body-padding 唯一源 CommonList 6px 8px）；:281/:317 两条「th/td 归另批不锁」陈旧注释同步改写。
- **先红后绿（实测 2026-12-18）**：E-6 七条断言样式未改前全红（7 failed / 13 passed，mixin 死规则仍在 / `--table-tr-bg` 未定义 / 桥接缺失 / 消费点为空）→ 样式落地 + E-1/E-2 口径重定后 20/20 绿。
- **验证（2026-12-18，产物级口径，沿用批次 9 降级声明）**：`npx vitest run src/styles/__tests__/tableTokens.spec.ts`（20 passed）；全量 `test:coverage` 303 文件 / 3249 passed 零 threshold 违规；type-check / lint:ci / format:check / build 全 exit 0；产物级 `dist/assets/css/index-*.css` 直证——桥接 `el-table-tr-bg-color` + `el-table-bg-color` 各 1、:root `--table-tr-bg:var(--el-fill-color-blank)` 1、html.dark 块 `--table-tr-bg:#1d1e1f` 1、mixin 死规则 0 残留。**运行时验证移交声明（诚实标注）**：明暗双主题全量视觉走查 + 真实 hover 读数复跑移交本地全栈环境（本环境无浏览器 e2e、无 docker、happy-dom 仅 DOM 仿真无真实排版，不可执行、不伪造）；对比度经 WCAG 公式计算定稿，产物级桥接/派生/清零已直证。
- **§1.8 核查结论（新发现义务）**：本批无新增重复模式入账——行底桥与批次 9 hover 桥同构复用（DR-1 正向收敛，未新建第二桥接机制）；`--table-tr-bg` 令牌单源（:root 派生 + 暗色主题分派，E-1 锁非第二真源）；blank 令牌项目侧零定义（G2-3 防回潮，E-6 锁）。`python scripts/check_duplicate_invariants.py` 未在本批改动护栏面（零 G 护栏文件改动）。
- **关联**：C-22（批次 9 hover 桥先例，本批行底桥同构 + 另批边界两点来源）、C-10（变量覆盖体系）、遗留问题清单20261217.md 批 4（G1-1/G2-4 拍板 + G1-2/G2-3 盘点 + G2-2 取色硬约束）、BF-232/G-9（同日批次，根级 AGENTS v3.8.0）；DR-1/DR-2/DR-5；F12/E-3 护栏。

---
### A-46. 【已关闭 2026-09-29】OpenAPI 声明失真的**第三个独立机制**：显式 `responses` 与分页推断的优先级（DR-1；BF-057）
- **编号**：顺延登记（A-45 为前序最大号）。**状态**：✅ 已关闭 | 关闭日期：2026-09-29 | 登记来源：BF-057 修复
- **⚠️ 与 A-44 的关系（勿混为一谈）**：A-44 登记的是**两条**机制——① `AutoSchema.get_filter_backends()` 受 `_is_list_view()` **门控**（非 list 响应**关闭**筛选参数发现）、② `@extend_schema(parameters/responses=)` 与自动注入是**同名覆盖**而非互补合并。本条是**第三条、且与之均不相同**的机制：`_is_list_view()` **判 True 之后的分支走向**——即「补上正确的 `responses` 声明，会被 ViewSet 的分页推断二次覆盖，反而制造新的失真」。**沿用 A-44 或 v2.9.49 的措辞会误修**：A-44 机制 ① 的解法是「**强制打开**筛选参数发现」，本条的解法恰恰是「**关闭**数组+分页推断」，方向相反。
- **判定（机制层重复）**：全仓**任何**「运行时返回裸数组、但 ViewSet 挂了 `pagination_class`」的 action 都会命中。**当前重复面 = 1 处**（`EmployeeViewSet.batch_sort`）。未构成多端点重复，故不按 DR-1 判定为「重复实现」，但**属可复发的框架级机制**，值得留痕：下一次新增 PUT/POST 批量端点时必然再次踩中。
- **机制（实测确认）**：`responses` 传序列化器实例时，`_get_response_for_code` 在 `openapi.py:1486` 用 `_is_list_view(serializer)` 判定，`many=True` 使其判 True → 进 `:1492-1518` 分支 → `_get_paginator()` 返回 `CustomPageNumberPagination` → 裸数组被**重新包成** `PaginatedEmployeeList`。**声明被推断覆盖**。故「显式 `responses` 不敌分页推断」。
- **解法（库内建旁路，无需自定义 `AutoSchema`）**：`responses` 传 **raw dict**（非序列化器实例）时，命中 `openapi.py:1471-1475` 的 `isinstance(serializer, dict)` 分支，该分支显式 `serializer = None`；随后 `:1486` 的 `_is_list_view(None)` **恒判 False**，整条「数组 + 分页」推断分支一并跳过，raw dict 原样透传。**副作用同时被跳过**——`many=True` 还会翻转 `_is_list_view()` 打开 `get_filter_backends()`，给 `batch_sort`（`methods=["put"]`，直接调 Selector、**全程不跑 `filter_queryset`**）凭空加上 5 条运行时从不消费的查询参数（`department_code` / `employee_department__department_code` / `employee_status` / `ordering` / `search`），那正是 OS-5 双向红线禁止的「文档超前于运行时」反向失真。
- **修复内容**：`employee_view.py::batch_sort` 的 `@extend_schema` 补 `responses={200: {"type":"array","items":{"$ref":"#/components/schemas/Employee"}}}`，删前序会话含错误陈述的遗留注释。**`core/schema.py` 零改动**——raw dict 是库内建旁路，无需新增 `AutoSchema` 覆写与 opt-in 名单（对比 A-44 机制 ① 需 `ForceFilterDiscoverySchema`）。
- **最易复发的坑**：**raw dict 是字面量，组件名拼错时 drf-spectacular 不报错**（实测写 `EmployeeTYPO` 照常生成、退出码 0、组件不存在），是**静默失败面**。故护栏必须用**完整 ref 路径**断言（子串匹配会漏过 `EmployeeExtended` 之类前缀撞名）**并额外断言组件存在**。序列化器改名（`ref_name` / `ENUM_NAME_OVERRIDES`）时该字面量**不会自动跟随**——已知耦合点，护栏以红提示。
- **前序误登记订正**：前序会话把现象误记为「基线为 `PaginatedEmployeeList`」并在代码注释中留痕，实测基线为 `{"$ref": "#/components/schemas/Employee"}`（**单对象**）。真实成因是**两个失败模式叠加**：无 `responses` 声明时 `_is_list_view()` 判 False → 跳过数组分支 → 产出单对象；补 `many=True` 时判 True → 被包成分页对象。**两条路都不是裸数组**。错误注释已随本次修复删除。
- **证据**：基线逐叶子 diff **仅 3 处**、全在 sort 端点（`schema/$ref` 删、`schema/items/$ref` 增、`schema/type` 增），其余端点 / components / parameters **零漂移**；`spectacular --validate` 23 warnings (17 unique) / 23 errors (6 unique) 与存量基线一致；新增护栏 `test_employee_openapi_contract.py` **3 用例**（`test_sort_response_is_bare_array` 含完整 ref + 组件存在性双断言、`test_sort_declares_no_runtime_unused_params` 反向护栏、`test_sort_change_does_not_affect_list`）；**先红后绿已实测**——`git checkout` 还原后 `test_sort_response_is_bare_array` FAILED（1 failed, 8 passed），恢复后 9 passed；**错误解法反向验证**——改用 `EmployeeSerializer(many=True)` 实测得 `PaginatedEmployeeList` + 7 条参数，证明两条护栏非摆设；`apps/usermanagement` **185 passed**、`test_employee_search_contract.py` 16 passed 无回归；ruff check/format、C90 全过；`mypy --strict` 27 errors / 12 files 与存量一致（改动文件零错误）。
- **与既有护栏的分工（不重复）**：`test_employee_search_contract.py:75` 的 `NON_SEARCH_EMPLOYEE_OPERATIONS` **已含** sort 端点，但只挡 `search` 一项，挡不住 department_code / employee_status / ordering；「`list` 未受波及」更是其完全不覆盖的方向。故为补齐而非重复。
- **可推广结论**：**响应形状失真应先问「推断是否比声明更强势」，再决定怎么声明**——不是所有「显式声明无效」都意味着「写错了」，也可能是推断侧强制（此时要走旁路而非改声明写法）。判断方法：把目标 serializer 逐个喂给 `responses`（`many=True` / 无 `many` / raw dict）现场生成 schema 比对，三种输入对应三条不同分支。
- **验证命令**：`python -m pytest apps/usermanagement/tests/test_employee_openapi_contract.py -v`；`python -m pytest apps/usermanagement -q`；`python -m ruff check .`；`python -m ruff format --check .`；`python -m ruff check . --select C90 --config lint.mccabe.max-complexity=10`；`python -m mypy . --strict`；`python manage.py spectacular --format openapi-json --file api-schema-baseline.json --validate`；`python scripts/check_duplicate_invariants.py`；`python scripts/check_api_doc_consistency.py`
- **规则留痕**：本条仅登记机制与解法，**不新增业务规则条文**。既有 OS-5（双向红线）「文档超前于运行时同属失真」已覆盖本条要防的副作用；OS-7（契约类端点必须有 schema 护栏 + 反向护栏）是本次 3 条护栏的依据。若后续发现同类端点增多，再考虑在 `Rules_Fiels/backend-business-rules.md` §4.8 增补「推断优先级」条款。
- **登记日期**：2026-09-29

---
### A-47. 【已关闭 2026-10-06】搜索栏下拉选项加载抽离 + 资产类型双值空间单源派生（DR-1；前端 B 批 9 键筛选）
- **编号**：顺延登记（A-46 为前序最大号）。**状态**：✅ 已关闭 | 关闭日期：2026-10-06 | 登记来源：v2.3 阶段 2 · B 批收尾（§1.8 新发现义务 / 收敛登记）
- **判定（DR-1 防复发 + 收敛落地）**：搜索栏「下拉选项 = 资产类型 + 仓库」须同时服务于平铺/分组两套字段集。若分组侧在 `useAssetListConfig` 内联另行实现，会形成**两份**「`page_size=100` + 截断日志 + 失败留空」的选项加载链（资产类型两份、仓库为全新第三份），违反 DR-1。本次抽 `useAssetSearchOptions.ts` 为选项加载**唯一数据源**，平铺/分组共用。
- **双值空间派生（同一 fetch 派生两套 value，零新增请求）**：`loadAssetTypeOptions`（useAssetSearchOptions.ts:93-106）一次 `getAssetTypes({page:1,page_size:OPTIONS_PAGE_SIZE})` 的响应派生出 `assetTypeOptions`（value=`type_code`，供平铺分类筛选 `asset_type_category`）与 `assetTypeRecordcodeOptions`（value=`recordcode`，供分组筛选 `asset_type_recordcode`；先行 `.filter((t)=>Boolean(t.recordcode))` 剔除无 recordcode 项，防 el-select 匹配失效）。仓库选项 `storageOptions`（:108-123）value 取 `Storage.recordcode`（**非** `storage_code`，后端经 FK `to_field="recordcode"` 命中）。`onMounted`（:125-128）门控加载：类型恒拉，仓库**仅 `enableGrouping` 时**拉取（对比平铺模式不引入额外请求）。
- **证据（2026-10-06，行号实测）**：`vue-assetmanagement/src/composables/useAssetSearchOptions.ts`（新建）L54 `OPTIONS_PAGE_SIZE=100`、L78-80 平铺值空间、L83-87 recordcode 派生值空间、L91-123 storageOptions 与两 loader（截断告警经 `logError('composables/useAssetSearchOptions', ...)`，L98/L113）；`useAssetListConfig.ts` L25 import、L47 `useAssetSearchOptions({enableGrouping: options.enableGrouping ?? false})`、L97-99 `groupedSearchFields` 经 `isGroupedFieldDropped` 过滤、L213 导出；`constants/assetGroupedFilters.ts` L30 `GROUPED_PASS_THROUGH_KEYS`（9 键单一事实源，= 后端 `PASS_THROUGH_FILTER_PATHS` 孪生）、L55 `GROUPED_FIELD_DROP_KEYS=['asset_type_category']`、L58-59 `isGroupedFieldDropped`；`useGroupChildrenCache.ts` L40 `PASS_THROUGH_KEYS = GROUPED_PASS_THROUGH_KEYS`（3→9 键，改引常量）。
- **规模（护栏逻辑行口径，`check_frontend_invariants.py --print` 实测）**：HEAD 基线 `useAssetListConfig.ts` 160（未超限）；分组字段集**草案内联**阶段曾实测触发 FR-6 ≥200（草案未提交，故以抽离收口）；抽离后 71（useAssetSearchOptions）/ 174（useAssetListConfig）/ 120（useGroupChildrenCache），均 < FR-6 200。
- **验证命令**：`npx vitest run --coverage`（144 files / 1978 passed；Stmts 92.99% / `src/stores/**` 97.73%）；`npm run type-check` / `npm run lint` / `npm run format:check`（均 0）；本批 7 文件 eslint complexity `[2,10]` 命中 0（个仓 52 条为存量）；`python scripts/check_frontend_invariants.py --print`（71/174/120，实测）；`python scripts/check_duplicate_invariants.py`（PASS，G-1~G-5 未受扰）。
- **遗留**：启用分组入口无调用方传 `enableGrouping=true`（L-1）；`no_contract` 哨兵筛选无 UI 控件、常量测试锚定（L-2）；「使用性质」筛选两侧均未实现（L-3）——详见 `docs/资产分组展开表格-实施方案-v2.3.md` §3.12.10。
- **登记日期**：2026-10-06 | 关联：A-40（资产类型下拉 page_size 同源，本案继续沿用 100 + 截断告警口径）；C-12（后端分组 query 字段声明保留路径，本案为其前端孪生侧收敛）

### A-48. 【已关闭 2026-10-08】详情页本地样式块冗余覆写 detail-container mixin 同名属性 ×8（DR-2 样式值级重复；§1.8 新发现义务登记）
- **编号**：顺延登记（A-47 为前序最大号）。**状态**：✅ 已关闭 | 关闭日期：2026-10-08 | 登记来源：`vue-assetmanagement/docs/style-optimization-proposal.md` §6.3 修复执行（BF-075）
- **判定（样式单源）**：`detail-container` mixin 已声明 `min-height`，但 6 个详情 .vue（Damaged/HardDiskSN/OperationLogDetail/OutAsset/Recycle/Waste）与 `UnregisteredAssetBasicDetails.scss` 各自在同一选择器内重复手写同值 `min-height: 100vh`——值级重复且有覆写漂移风险（mixin 改值后本地副本会静默回钉旧值，本次修复即实际触发该风险：mixin 改 `100%` 后 7 处本地 `100vh` 必须同步删除，否则双滚动条照旧）；`BasicAssetDetails.scss` 无 `@include`、手工复刻 mixin 属性块（含同值 min-height），同属一族。
- **证据**：修复前 `min-height: 100vh` 于 detils/ 共 8 命中（`common-forms.scss:127` mixin 1 处 + 冗余 7 处）；修复后 detils/ **0 命中**，mixin 单源 `common-forms.scss:127 min-height: 100%`（8 处 `@include detail-container()` 统一生效）。
- **验证命令**：`rg -n "min-height: 100vh" vue-assetmanagement/src/components/componentsdetails`（预期 0 命中，2026-10-08 实测 exit=1）；全量 `npx vitest run --coverage`（150 files / 2049 passed，exit 0）；`npm run build`（SCSS 真编译）成功；`npm run type-check` / `lint` / `format:check` 全 0。
- **登记日期**：2026-10-08 | 关联：**BF-075**（同批四模块：列表页横向滚动条埋底 + 详情页双滚动条 + 系统页 100vh）；**暂缓留痕**：`common-forms.scss:23` form-container 的 `min-height:100vh`（约 5 站点，需逐父级审计）与 RoleManage/AuthUserManage 表格同权优化，均入 BF-075 §六。

### A-49. 【已关闭 2026-10-08】分组两 spec 同名 `expandGroup` 测试 helper 双份实现且共载与真实 EP 不符的载荷字面量（DR-1 测试侧；§1.8 新发现义务登记）
- **编号**：顺延登记（A-48 为前序最大号）。**状态**：✅ 已关闭 | 关闭日期：2026-10-08 | 登记来源：BF-078 需求2（`onExpandChange` 归一化）执行中发现
- **判定**：`GroupedAssetTable.spec.ts` 与 `GroupedAssetTable.statusTag.spec.ts` 各自维护同名 `expandGroup` helper，走 EP `expand-change` 事件通道展开组——同一测试能力的两份独立实现（DR-1 测试侧重复）。两份**共载同一错误载荷** `(row, true)`：真实 element-plus@2.13.7 的载荷为行对象数组 `(row, [row])`，`true` 形态在真实环境不存在，靠测试桩宽容才未报错——重复实现叠加同源错值，后果是缺陷修复（BF-078 需求2 本体）必须双处同步改动，漏一处即静默回归。
- **证据**：修复前两 spec 均 `$emit('expand-change', row, true)`（`git show HEAD` 实测 GAT:219、statusTag:167）；修复后统一为 `$emit('expand-change', row, [row])`，statusTag 侧注释补「element-plus@2.13.7 实证，BF-078」留痕。
- **验证命令**：`npx vitest run`（152 files / 2075 passed，exit 0）；`npm run type-check` / `lint` / `format:check`（均 0）；`python scripts/check_duplicate_invariants.py`（PASS，G-1~G-5 未受扰）。
- **登记日期**：2026-10-08 | 关联：**BF-078**（需求2 本体修复在 `GroupedAssetTable.vue` 的 `onExpandChange` 载荷归一化；本条登记测试侧双份 helper 的收敛留痕）

### A-50. 【已关闭 2026-10-30】页容量选项双源：`[20,50,100,200,500]` 与后端 `MAX_PAGE_SIZE=100` 静默夹取矛盾（DR-1；批次4 M-23）
- **编号**：顺延登记（A-49 为前序最大号）。**状态**：✅ 已关闭 | 关闭日期：2026-10-30 | 登记来源：merge-audit-20261029 批次4 M-23（F F-01 + A FE-6）
- **判定（DR-1 双源）**：`usePaginationSearch.ts:67` 默认与 `CommonList.vue:143` 各自硬编码 `[20, 50, 100, 200, 500]`，后端 `core/constants.py:12 MAX_PAGE_SIZE = 100` 对超限 `page_size` 静默夹取（`core/pagination.py` 钳位，无报错无日志）——用户选 200/500 后实际只取 100 行，产生「选了没生效」错觉（A 件所述「渲染 500 行卡顿」前提不成立，见 C-8）。同源双源史见 **A-18**（`[10,20,50]` 五页收敛，当时 CommonList 分档被显式豁免「保持不变」，本条即关闭该豁免遗留）；上限口径来源见 **A-40**（`MAX_PAGE_SIZE=100` 双源判定与 9999 下拉治理）。
- **修复内容**：
  1. **单一常量改值**：`utils/pagination.ts::PAGE_SIZE_OPTIONS` 由 `[10, 20, 50]` 收敛为 `[20, 50, 100]`（删除 200/500 超限档、10 与主流档位不齐一并收敛），新增 `MAX_PAGE_SIZE = 100` 镜像常量（注释锚 `core/constants.py:12`）。
  2. **四处散点改引用**：`usePaginationSearch.ts:67`（默认值）、`CommonList.vue:143`（props 默认）、`AuditLogDetails.vue:137`（内联 `[20,50,100]`）、`useGroupedAssetColumns.ts` `CHILD_PAGE_SIZE_OPTIONS` 改 alias——全仓 `page-sizes` 字面量归零，唯一来源回归。
  3. **首帧归一化**：`usePaginationSearch.ts` `pageSize` getter 就近向下吸附（500→100、40→20，兜底 20）——URL/残留态经 `createEntityStore.ts:162` 进入的非法档位不再产生首帧显示异常与非法初值请求；`createEntityStore.ts:263` 服务端回拉保持第二道防线。
  4. **一致性断言**：`pagination.spec.ts` 新增 `max(PAGE_SIZE_OPTIONS) <= MAX_PAGE_SIZE`，防止「选了没生效」再现。
- **消费面影响（交付说明）**：`PAGE_SIZE_OPTIONS` 改值同时作用于 5 页——`ContactsView:113` / `NotificationList:22` / `RoleManage:129` / `AuthUserManage:159` / `DepartmentEmployeeList:219`，各页下拉移除 10、新增 100（与后端夹取对齐，方向正确；回归时点检 5 页分页器）。
- **证据**：修复前散点 4 处（grep `[20, 50, 100, 200, 500]` 2 命中 + 内联 2 处）；修复后 `rg -n "200, 500" vue-assetmanagement/src` 0 命中。必红随批：3 份硬断言 spec（`usePaginationSearch.spec.ts:73` / `pagination.spec.ts:6` / `CommonList.spec.ts:94`）由 `[20,50,100,200,500]`/`[10,20,50]` 更新为 `[20,50,100]`，排序/正整数断言保持。
- **验证命令**：`npx vitest run src/composables/__tests__/usePaginationSearch.spec.ts src/utils/__tests__/pagination.spec.ts src/components/commoncomponents/__tests__/CommonList.spec.ts`（70 passed，含归一化 500→100 / 40→20 两例与上限一致性断言）；`npm run type-check`（0）；`python scripts/check_duplicate_invariants.py`（PASS）。
- **回滚风险**：低——仅改下拉档位与初值归一化，无响应结构变更；更大批量走独立导出接口（P2-04 服务端流式导出已承接）。
- **登记日期**：2026-10-30 | 关联：**merge-audit M-23**（批次4）；**A-18**（五页收敛史，其 CommonList 豁免由本条关闭）；**A-40**（`MAX_PAGE_SIZE=100` 口径来源）

---

### A-51. 【关闭 2026-11-01】批量删除用户身份携带双缺口收口 + 护栏 G-6/G-7（B14/B12 同型：waste + out 两 Service 不收 user，view 层 flag 漏接；§1.8 新发现义务登记）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-01 | 本批修复（BF-170 批次 2）
- **判定**：OP-02/OP-03（merge-codegraph-audit-20261101，P1）——`waste_asset_service`（cancel/batch_delete）与 `out_asset_service`（batch_delete/_delete_one）均不收 user，全表取行删除，同仓 asset/recycle/damaged 三链已收口（`ensure_asset_visible`，ASSET_NOT_VISIBLE 入 fail_items），出库/报废为唯一漏网；view 层缺 `batch_delete_passes_user = True` 接线。同型于 A-31（lifecycle 面 user 收口），本条为其报废/出库两域补齐。
- **修复内容**：两 Service 签名追加 `*, user` kw-only 必填（operator_* 有默认值，语法上无法追加必填位置参；kw-only 防位置错传）；`ensure_asset_visible` 无条件执行（无跳过分支）——out 在 `lock_row_or_409` 持锁后状态校验前（TOCTOU 模板），waste 在资产解析后 delete 前；view 接线 `batch_delete_passes_user = True`（out destroy/cancel 另补 `user=request.user`）；既有直调 15 处显式补 user（superuser/属部门经理，原断言不改）。
- **护栏升级（G-6/G-7 通用检查）**：`scripts/check_duplicate_invariants.py` 新增 `check_g6_batch_delete_services_carry_user()`（service 层 `def batch_delete_*` 必须含 user 参数；范围谓词＝父目录 `services` 或文件名 `services.py`）与 `check_g7_view_batch_delete_wired()`（含 `batch_delete_service =` 赋值的类必须 `batch_delete_passes_user = True`，赋值尾段标识符查共享豁免名单）；共享豁免 5（asset_type/contract/storage/department/employee，system_admin-only 域，权限类已在视图层兜底）。docstring/argparse 退出码同步「G-1~G-3、G-5~G-7 任一命中阻断」。配套自测 `scripts/tests/test_duplicate_invariants.py` +9 用例（红绿双向，含单文件 services.py 布局、views/ 不受检、False 接线红）。
- **边界声明**：G-6 仅断言 user 参数存在（AST 检测），不断言默认值/跳过分支——「必填无跳过」由签名纪律与 CT-1 用例运行时约束；G-7 目标节点同时接受 ast.Name（类体）与 ast.Attribute（属性）。
- **验证命令**：`python scripts/check_duplicate_invariants.py`（PASS，真仓绿）；`pytest scripts/tests/test_duplicate_invariants.py`（16 passed，先红后绿——G-7 初版 ast.Attribute 误判被自测红夹具捕获后修正）；三组跨部门用例 `test_employee_rbac_scope.py`（19）/`test_waste_asset_rbac.py`（4）/`test_out_asset_rbac.py`（5）全绿；批次回归 `pytest apps/assetmanagement core/tests` 1657 passed。
- **登记日期**：2026-11-01 | 关联：**BF-170**（批次 2）；**A-31/A-32**（同型闭环前序）；根级 AGENTS §1.8 同批补 G-6/G-7（v3.7.3）

---

### A-52. 【关闭 2026-11-02】资产写侧归属四入口同型越权统一收口 + 合同读面三旁路 + 合同导出绕过（D1-D4 拍板口径，[HALT] 经产品确认；§1.8 新发现义务登记）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-02 | 本批修复（批次 3，M-01/M-12/OP-04/D4）
- **判定**：
  1. **写侧归属四入口同型越权**：`create_asset` / `batch_create_asset` / `update_asset` / `change_outasset_employee` 均不校验归属范围——部门级角色可把资产归属落到他部门（写侧越权，读侧已隔离）；统一修复为 `department_scope.ensure_asset_attribution_in_scope`（D1/D2 拍板：OR 交集语义、三路全空 fail-closed、kw-only user 必填）。
  2. **合同读面三旁路**：资产详情 `AssetDetailSerializer.asset_contract` / 出库详情 `OutAssetDetail.contract` 嵌套完整合同（含五财务字段）——D4 白名单 `ContractBriefSerializer` 剥离；`contract_by_asset` 端点 R4 拍板豁免（数据主体合同财务域，资产仅查询索引；保护性断言锁定认证+行级隔离门禁）。
  3. **合同导出绕过 BF-127**：`resolve_viewset_permissions` 中 export_excel 短路优先于 action_overrides——`ContractViewSet.get_permissions` 局部覆写 `[IsSystemAdmin()]`（公共 resolve 不动，impact=53 符号）。
- **修复内容**：`core/department_scope.py` `_ASSET_ATTRIBUTION_CHAIN` 三路径单一事实源（读面 Q 同源重构，删除第二份字面量）+ `asset_attribution_codes` / `ensure_asset_attribution_in_scope`；M-12 `get_overview_statistics` kw-only `can_view_contracts`（D3：View 注入 `is_system_admin`，Selector 不 import permissions）；前端 `ContractBrief` 类型 + 金额行有值才出 + Format 四数字字段宽松判空（R5 同型）。
- **位置**：`core/department_scope.py` | `services/asset_service.py`（4 方法）| `selectors/dashboard_selector.py:59` | `views/dashboard_view.py:57` | `views/contract_view.py:80` | `serializers/base_model_serializers.py`（ContractBriefSerializer）| `serializers/asset_crud_serializers.py:96` / `out_asset_serializers.py:149`
- **测试锚（7 条写面 + 5 角色×3 组 + 矩阵 8 行 + 豁免门禁 3 条）**：`test_asset_write_scope.py`（create 跨部门 400 / 三路全空双角色 / 下级部门 201 / batch 混合部分成功 / update 400+OR 兼容 200 / change_outasset_employee 400）、`test_dashboard_contract_scope.py`（5 角色参数化，auditor 坑位锁定）、`test_contract_export_scope.py`（5 角色 200/403 + 行数断言 + 401）、`test_export_matrix.py`（8 端点×权限行为矩阵）、`test_contract_brief_scope.py`（401/404/财务字段在位）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-02
- **验证命令**：`pytest apps/assetmanagement core/tests -q`（1882+ passed）+ `pytest apps/usermanagement/tests/test_employee_rbac_scope.py -q`（19）+ 前端 4 spec 126 passed + `vue-tsc --build`（0 error）+ schema 基线重导（嵌套合同收窄 + Brief 组件，非破坏）+ ruff/mypy 改动文件全绿
- **登记日期**：2026-11-02 | 关联：**BF-170**（批次 2 前序同型）；**A-51**（护栏 G-6/G-7）；**A-31/A-32**；R4/R6 定性留痕见 BF-170 票外本条与 `test_contract_brief_scope.py` docstring

### A-53. 【关闭 2026-11-02】OutAssetCurrentStatus 第二份 8 态真值源 → 别名 re-export AssetCurrentStatus（DR-1；§1.8 新发现义务登记）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-02 | 本批修复（批次 4 OP-14 可选加固，别名化路线经用户拍板）
- **判定**：`types/outasset.ts:49-58` 的 `enum OutAssetCurrentStatus` 与 `types/asset.ts:45-54` 的 `enum AssetCurrentStatus` 8 值（in_store/in_use/recycled_pending/broken/repairing/lost/damaged/scrapped）完全重复；全仓 rg 实测 `OutAssetCurrentStatus` 代码零消费者（仅 `outasset.ts:5` 头注释与 `statusMapping.ts:45` 注释提及），且 `types/asset.ts` import 闭包（assettype/user/contract/storage/harddisksn/common）均不引用 outasset——无循环依赖。
- **修复内容**：枚举替换为 `export { AssetCurrentStatus as OutAssetCurrentStatus } from '@/types/asset'`（导出名保留，`statusMapping.ts` 注释引用不掉线）；`outasset_current_status` 字段由 `string | null` 收紧为 `AssetCurrentStatus | null`（3 处生产消费点均为 enum→string 协变安全，2 处测试字面量经双重断言不触发）；`statusMapping.ts:45` 注释补 1 行消歧标注。
- **验证命令**：`rg -n "OutAssetCurrentStatus" vue-assetmanagement/src`（仅余 ~/types/outasset.ts 与 statusMapping.ts 注释命中）；`npx vitest run src/composables/__tests__/useAssetLifecycleActions.integration.spec.ts src/stores/__tests__/{broken,lost,found,repair}AssetStore.spec.ts`（119 相关用例全绿，其中 M-06 集成 4 条真链路删除单出口）；`npm run type-check`（0 error）。
- **登记日期**：2026-11-02 | 关联：**A-9**（前端资产状态映射单源前序）；**B-2**（outasset 死副本前序）

---

### A-54. 【关闭 2026-11-02】role/employee_status 七处历史字面量跨域同型 → 枚举收编 + 护栏 G-8（M-08，§1.8 新发现义务登记）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-02 | 本批修复（批次 5 v1.1，提交 1cc185f/cd3e49f）
- **判定（DR-1 跨域字面量）**：`role="dept_manager"` / `employee_status="active"` / `["active","left","retirement"]` 三组字面量散布 notification/usermanagement 两域七处，与 `apps/usermanagement/models.py:155-199` 的 `EmployeeRole/EmployeeStatus` 枚举真值源独立并存——调用点各自硬编码字符串，枚举改值即静默漂移。
- **修复内容（七处收编）**：`apps/notification/helpers.py:54-55`（延迟 import 扩 `Employee, EmployeeRole, EmployeeStatus`）、`apps/usermanagement/providers.py:37`、`apps/usermanagement/selectors.py:201/:237`、`apps/usermanagement/views/department_view.py:117`（`valid_statuses = list(EmployeeStatus.values)`，400 文案「有效值为: active, left, retirement」逐字不变）、`apps/usermanagement/employee_serializers.py:174`（**本批执行中发现原 M-08 清单漏网的第 7 处** `default="active"`，并入收编）。
- **执行过程订正（登记录）**：① 通知域归属订正——原审计报告将一处收编点归到 notification，实测真路径为 `providers.py:37`；② 行号漂移——报告锚 226 与实测 312/306 不符（批次 2/3 合入所致），以 rg 重锚为准。
- **四排除项（实证，非收编面）**：permissions `_ROLE_*`（映射 key 而非调用点）、SEARCH_STATUS_ALIASES（别名表）、迁移种子（CT-6 禁改）、unregisteredasset 400 前置文案。
- **护栏升级（G-8）**：`scripts/check_duplicate_invariants.py` 新增 `check_g8_enum_literals_absent()`（口径批次 5 v1.1 拍板：AST 收窄仅 kwargs/赋值两类节点，docstring/help_text/错误文案噪音不误红；值域白名单 = {dept_manager, active, left, retirement}；范围 = apps/**.py，migrations/ 与 tests/ 在范围外）；配套自测 +6 用例；`ci.yml:38` 护栏自测注释 G-5~G-7→G-5~G-8；根级 AGENTS §1.8 同批补 G-8（v3.7.4）。
- **CT-1 补测（mock 盲区修复）**：既有 TestNotifyDeptManagers 以整类 mock Employee 不校验 filter kwargs、departments-employees 端点 status 白名单零覆盖——补真库 3 用例（TestNotifyDeptManagersRealDb：active 收 / left 不收 / asset_admin 不收）+ RBAC 2 用例（status=active 仅在职 / status=bogus 400 白名单文案）+ `test_enum_literal_equivalence.py` 枚举等价断言 2 条（顺序即契约）。
- **验证命令**：rg 三组字面量生产零命中 + `pytest apps/assetmanagement apps/usermanagement apps/notification apps/unregisteredasset -q`（1875 passed）+ `ruff check .`（绿）+ `ruff format`（本批触碰面 20 文件清零；存量 14 文件漂移非本批引入，留 CI 复核）+ `mypy . --strict`（0 issues，228 files）+ `python scripts/check_duplicate_invariants.py`（真仓 PASS）；护栏自测 22 passed。2 条新收费用例（_notify helper 初版被 @patch 注入破坏 self 捕获后改显式 context manager）。
- **登记日期**：2026-11-02 | 关联：**B-4**（batch 常量收敛前序，同批 M-07 下沉 DEFAULT 回落）；**A-51**（护栏先例 G-6/G-7，§5.4 判据延用）；根级 **v3.7.4**

### A-55. 【关闭 2026-11-05】写端点缓存失效双时序并存（18 fire-and-forget + 14 删除后失效）→ writeThenInvalidate 内核收敛 + epoch 代际守卫（M-13，批次 9；§1.8 新发现义务登记）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-05 | 本批修复（批次 9，前端 `0a9a399`，BF-179）
- **判定**：`src/api/` 写端点缓存失效分两套时序——14 处 `await unwrapResponse(...)` 后失效（正确）vs 18 处 `const result = unwrapResponse(...); invalidateAssetCache(...)` fire-and-forget（不等写完成即同步发起失效）；「已失效、写未完成」窗口内并发详情 GET 以「写前状态」回填缓存，而写响应拦截器只按写 URL 清缓存（够不到详情/列表 key），脏数据残留至 TTL 5min。同根因第二竞态：响应拦截器 writeCache 在 await 之后才取代际，在途旧快照可在失效后回填。
- **修复内容**：① `assetCache.ts` 新增 `writeThenInvalidate<T>(write, invalidate)` 时序内核（await 写成功 → 失效 → 返回 data；写失败不失效）+ `invalidateAssetListCache()` 仅列表薄壳（P0-3 同构，禁止宽失效）；② `cache.ts` 新增 `epoch` 代际（clear/clearByPattern 内自增）+ `setIfFresh` 竞态安全写入，`request.ts::writeCache` 快照代际在 await 前、写入时守卫；③ 18 A 类必修（7 模块 fire-and-forget → 内核）+ asset.ts 5 处（update/delete 详情 pattern 显式化 + 失效移入写完成后——详情 key 生产中此前由拦截器按写 URL 清，行为等价；batchCreateAssets 列表薄壳；markBroken/batchDelete 纯收敛）+ 14 D 类收敛（既有 await 形态 → 内核，产出 pattern 含顺序不变，零行为变更）；④ damagedAsset 匿名审批类型抽具名 `DamagedApproveResult`；⑤ assetCache.ts 头注释行号锚改方法名锚（行号漂移修复）+ 接入清单 37/43 计数同步。
- **验证命令**：rg 四连——`writeThenInvalidate\(` 合计 **37** / 调用侧 `invalidate*`（排除 assetCache.ts 定义文件）**43** / `const result = unwrapResponse` **0** / asset.ts `clearCacheByPattern\(` **0**；新增 `src/api/__tests__/assetCacheTiming.spec.ts` 45 用例（37 时序主用例全序全等 + 8 失败分支，先红后绿：asset.ts 3 红 → 修后绿）+ `cache.spec.ts` 5 条 + `responseHandler.spec.ts` 2 条全绿；8 件既有 spec（asset + 7 生命周期模块 + subResourceCache 契约）零改写原样绿；`npm run test:coverage` exit 0（192 files / 2521 tests，覆盖率 src ≥80 / stores ≥90）+ vue-tsc 零输出 + lint/format 绿。
- **登记日期**：2026-11-05 | 关联：**BF-179**；审计 **M-13**（`merge-codegraph-audit-20261101.md:90`，与后端 M-13 同号消歧锚）；**B-29**（提示层单出口收敛先例，DR-1）；**A-54**（收敛 + 护栏先例）

### A-56. 【关闭 2026-11-13】前端搜索表单接口三份拷贝收敛至 types + composable 单源（M-14，批次 4；DR-2/FR-2）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-13 | 本批修复（批次 4，merge-audit-112 M-14；登记来源 B-39）
- **判定**：`interface SearchForm` 三份逐字拷贝（ScrapableAssetsSearch.vue:164 / RecyclableOutAssetsSearch.vue:176 / WastedAssetsSearch.vue:158，merge-audit-112 C-1 仲裁采信 AtomCode A-05）+ 四搜索组件 searched/buildExtraParams/handleSearch 提交链四份独立实现——同构业务规则多份实现（DR-1/DR-2）。
- **修复内容**：新建 `src/types/assetSearch.ts`（`AssetSearchBase` + ScrapableSearchForm/ExportableSearchForm/RecyclableOutSearchForm/WastedSearchForm，键名逐字保留——含 Wasted 无前缀 `contract_name/contract_code`，跨端契约零改动）+ `src/composables/useAssetSearchForm.ts`（唯一实现：initial 深拷贝 + buildExtraParams 空值过滤 + resetPage 可选回调，Exportable 调用方不传保留「不重置分页」语义）；四组件删本地 interface/reactive/searched/buildExtraParams/handleSearch + 清未用 vue import，改消费单源。
- **先红后绿**：新建 `useAssetSearchForm.spec.ts` + 四既有搜索 spec 行为锁（S9 同型），先红 4 后绿。
- **验证命令**：`rg -n "interface SearchForm" vue-assetmanagement/src` → 0 命中；`npm run test:coverage` exit 0；type-check/lint/format 绿；护栏 `batch4DryInvariants.spec.ts` A 系列（含 A7 `rg "export (type|interface)" src/components → 0` 护栏，变异敏感性抽证：临时复活 `export type` 抓红 → 撤销回绿）。
- **登记日期**：2026-11-13 | 关联：**B-39**；merge-audit-112 M-14/C-1（AtomCode A-05）；批次 4。

### A-57. 【关闭 2026-11-13】EP 输入框 `:deep(.el-input__wrapper)` focus 配色链 ×3 组件收敛至 SCSS mixin（M-16，批次 4；DR-2 样式值级重复）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-13 | 本批修复（批次 4，merge-audit-112 M-16）
- **判定**：`common-forms.scss` 表单基座之外，三个表单组件（AssetTypeForm:252/262、DepartmentForm:287/299、StorageForm:279/291）各自内联同语义 focus 配色链（`--el-input-border-color, var(--color-input)` → `--el-input-border-color, var(--color-input-dark)` → `var(--color-primary-light)`，wrapper 用 `.is-focus`、textarea 用 `:focus`）——同款样式逐字重复 ×3（DR-2）；`CommonList.vue:416-451` 同族块已随 M-15 迁入分页组件面。
- **修复内容**：`common-forms.scss` 追加 `@mixin form-input-overrides`（SHADOW_ORDER 等值迁移，wrapper `.is-focus` / textarea `:focus` 混排）；三表单删内联块 + `@use '@/assets/styles/common-forms.scss' as *` + `@include form-input-overrides`；`LogIn.vue:401` 为布局语义（radius/padding）刻意保留（降级登记 C-18）。
- **先红后绿**：`src/__tests__/batch4DryInvariants.spec.ts` 3 failed（三表单仍含内联块）→ 4/4 绿；零正则断言（AR-2，SHADOW_ORDER 用 indexOf 递增断言）。
- **验证命令**：`rg -n "is-focus" vue-assetmanagement/src/components/componentsdetails/detils/{AssetTypeForm,DepartmentForm,StorageForm}.vue` → 0 命中（mixin 内 1 处）；`rg -n "form-input-overrides" vue-assetmanagement/src/assets/styles/common-forms.vue` 1 处定义 + 3 处消费；双主题目视走查 6 项（人工，验收单留痕）。
- **登记日期**：2026-11-13 | 关联：**B-40**；C-18（LogIn 保留）；merge-audit-112 M-16；批次 4。

### A-58. 【关闭 2026-11-13】分页块 ×4 页手写 el-pagination 收敛至 CommonPagination 单源组件（M-15 分页部分，批次 4；DR-2 重复 UI 面）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-13 | 本批修复（批次 4，merge-audit-112 M-15「不能接则至少收敛分页块」）
- **判定**：ContactsView:79,88 / NotificationList:204,259 / AuthUserManage:42,97 / RoleManage 四页手写 `el-pagination` + 本地分页状态与样式，绕开公共表格件——分页面 ×4 重复（DR-2）；底座接入评估不通过（`usePagedList` 闭包 fetcher 与 `PaginationSearchConfig.store.getList` 契约不兼容，评估留痕 stage0-baseline.md → 降级登记 C-19）。
- **修复内容**：新建 `src/components/commoncomponents/CommonPagination.vue`（v-model 代理原样转发 `$event`；size-change/current-change 转发；align center/end；hideWhenEmpty 默认 true；M-27 flex-shrink:0 单源；CommonList :deep pill 样式迁入）；4 页（三页默认 + NotificationList `align="end"` + jumper + `:hide-when-empty="false"`）+ CommonList 接入，删本地分页块与样式；`CommonList.spec.ts` 分页桥 5 断言等值改写（findComponent CommonPagination / props('page') / update:page 桥）。
- **先红后绿**：`CommonPagination.spec.ts` 先红 6 断言 → 绿；NotificationList.spec shallow 补 CommonPagination 显式 stub（VTU stubs 实证）；`AssetTypeDetails.batchRowKey.spec.ts` 等行为锁零回归。
- **验证命令**：`rg -n "el-pagination" vue-assetmanagement/src/views/{ContactsView,NotificationList}.vue vue-assetmanagement/src/views/system/{AuthUserManage,RoleManage}.vue` → 0 命中；`npm run test:coverage`（274 files / 2697 tests，exit 0）+ `npm run test:mutate`（85.75 ≥80）。
- **登记日期**：2026-11-13 | 关联：**B-41**；C-19（底座降级）；A-50（页容量选项双源先例）；merge-audit-112 M-15；批次 4。

### A-59. 【关闭 2026-11-25】View 层 17 处内联过滤下沉 Selector 单源（codegraph-audit A-01/A-02 → M-LAY-01/02，批次 4 分层治理；BR-1/DR-3）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-25
- **判定**：① out_asset_view.py:106-107 状态过滤紧邻已下沉的关键词过滤（:104），View 层手写 ORM 链自相矛盾（A-01）；② 6 个 View 共 16 处内联 `.filter()`/`.count()`（日期区间/approval_status/SN/recordcode），查询条件未收敛 Selector，且 `approval_status="pending"` 硬编码违反 BR-3 枚举约束（A-02）。
- **口径**：总量 17 处 = 9 处可见性检查（收敛至 `AssetSelector.exists_by_code_for_user` bool 语义 / `get_visible_asset_by_code` 对象语义两入口）+ 8 处其它过滤点（各自 `apply_*` 唯一实现）；`AssetSelector.exists_by_code`（asset_selector.py:90 全局唯一性校验行级豁免）保持不 scoped 化。
- **修复内容**：6 个 Selector 新增 9 个方法（asset_selector ×4、out/waste/recycle/damaged/hard_disk_sn 各 1-2 个，均「空值短路 + 原谓词逐字保留」）；8 个 View 改参数透传（out/waste/recycle/damaged/hard_disk_sn/asset/_lifecycle_base/repair）。
- **验证命令**：先红 ×3（8 failed + 1 error，红因 AttributeError/ModuleNotFoundError/断言）→ `pytest apps/assetmanagement/tests/test_selector_apply_helpers.py -q`（7 passed）；`grep get_queryset_for_user(request.user).filter` views → 0 命中；全量 `pytest -q` **2590 passed**；`ruff check .` 0 错误；G-0~G-8 PASS；`makemigrations --dry-run` No changes；OpenAPI 基线空 diff。
- **回滚风险**：低——纯谓词搬运，`_scoped(get_assets_for_list())` ≡ `get_queryset_for_user(user)` 同构已证；回滚 revert 对应 commit 即可。
- **登记日期**：2026-11-25 | 来源：codegraph-audit A-01/A-02（批次 4 分层治理）| 关联：**A-60/A-61**（同批分层项）

### A-60. 【关闭 2026-11-25】Department.save 缓存失效抽至域内 utils，消除 Model→Service 私有依赖（codegraph-audit A-03 → M-LAY-03，批次 4）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-25
- **判定**：`usermanagement/models.py:102-109` Department.save() 延迟 import `DepartmentService._collect_ancestor_recordcodes` / `_invalidate_ancestors_cache` 两个私有方法，Model→Service 方向倒置。
- **修复内容**：新增 `apps/usermanagement/utils/department_cache.py`（缓存键/祖先收集/批量失效三函数唯一实现，DR-4 域专用落位，函数体内延迟 import Department 防环）；Model.save 与 Service 两个私有方法均改委托；logger 名保持 `apps.usermanagement.services.department_service`（BF-160/M-47 caplog 断言不变）。
- **验证命令**：先红 → `pytest apps/usermanagement/tests/test_department_cache.py -q`（1 passed，patch.dict 隔离 Service 模块仍失效成功）；`pytest apps/usermanagement/tests/test_department_service.py -q`（39 passed）；`grep "from apps.usermanagement.services" apps/usermanagement/models.py` → 0 命中。
- **回滚风险**：低。
- **登记日期**：2026-11-25 | 来源：codegraph-audit A-03（批次 4 分层治理）

### A-61. 【关闭 2026-11-25】audit 顶层 services 导入消除，入口次序敏感环切断（codegraph-audit A-04 → M-LAY-04，批次 4）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-25
- **判定**：`audit.py:33` 顶层 import OperationLogService，经 `services/__init__.py:30` → `asset_service.py:14`（顶层 `from ...audit import AuditLogger`）构成导入期环，任何顶层 import 顺序变动可引爆 ImportError。
- **修复内容**：audit.py 改 `_operation_log_service()` 函数体内延迟获取，10 个调用点全部改走；`unregisteredasset/handlers.py` M-16 workaround（强制加载链）拆除；`core/tests/test_audit_write_failure.py` isort:off 导入锁拆除；新增 AST 静态护栏 `core/tests/test_audit_import_order.py`（模块级 services 导入零命中结构门）。
- **验证命令**：先红（`offenders == []` 断言失败命中 `operation_log_service`）→ `pytest core/tests/test_audit_import_order.py core/tests/test_audit_write_failure.py -q`（9 passed）；冷导入 audit 不再触碰半初始化回边。
- **回滚风险**：低——护栏测试会把环再引爆为红。
- **登记日期**：2026-11-25 | 来源：codegraph-audit A-04（批次 4 分层治理）| 关联：M-16（前序 workaround）

### A-62. 【关闭 2026-11-25】lazyLoadDirective 观察者泄漏 + 旧 src 闭包回写竞态（codegraph-audit FE-01 → M-FE-01，批次 5）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-25
- **判定**：`src/utils/Image.ts` 的 lazyLoadDirective 两项真实缺陷——① 只有 `mounted` 无 `unmounted`，元素经 v-if/列表项销毁后 IntersectionObserver 不断开（泄漏）；② `mounted` 回调闭包捕获旧 src，`updated` 直改 `img.src` 但未重建 observer，元素入视口时**旧 src 回写覆盖新值**（竞态，Image.spec.ts 先红用例实证 `expected new.jpg / received old.jpg`）。
- **修复内容**：重写为双 WeakMap 单源（`observers` el→observer / `sources` el→当前生效 src）：`mounted` 记录 src→置占位图→建 observer；`updated` 三分支（空值释放置占位 / 同值短路 / 释放旧 observer→置占位→重建）；回调经 `entry.target` 只释放自己（作用于本闭包 observer，不影响重建的新 observer），写 src 前读 `sources` 当前值——迟到回调也写新值，竞态从根上消除；`unmounted` 断开并清两表。
- **先红后绿**：新 Image.spec.ts（观察者实例数组 mock）对旧实现先红 **5 failed | 4 passed**（unmounted 缺失 / src 变更不重建 / 竞态旧回调回写旧值等）→ 重写后 **9 passed**。
- **验证命令**：`npx vitest run src/utils/__tests__/Image.spec.ts`（9 passed）；`npm run test:coverage` exit 0。
- **登记日期**：2026-11-25 | 来源：codegraph-audit FE-01（批次 5 前端正确性）

### A-63. 【关闭 2026-11-25】实体批量删除三套重复实现收敛 useEntityBatchDelete 单源 + 连点守卫（codegraph-audit FE-02 → M-FE-02，批次 5；DR-1 + CT-4）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-25
- **判定**：批量删除「预检→confirm→removeBatch→清选刷新」流程存在**三套独立实现**（11 个 Details inline handler / useAssetLifecycleActions / useDepartmentEmployeeActions），均无 in-flight 守卫——连点叠加确认框并对已删编码重复发 `batch_delete`，产生 `fail_items` 误报（同型一次清，DR-1）。
- **口径（17 个批删入口 + 2 个组件防重点）**：11 inline Details（Contract / AssetContent 平铺 / AssetType / Department / Damaged / HardDiskSN / Unregistered / User / Recycle / Out / Storage）+ 分组 `handleDeleteGroup`（AssetContentDetails）+ 4 个生命周期视图（Broken/Lost/Found/Repair 经 useAssetLifecycleActions）+ 部门员工列表（经 useDepartmentEmployeeActions）= **17 入口**；GroupedAssetTable（组删除按钮 `batchDeleting` disabled 防重）/ AssetTypeChildList（批删按钮 `:loading` 防重）= **2 组件防重点**。原「16+2」表述作废。
- **修复内容**：新建 `src/composables/useEntityBatchDelete.ts`（82 逻辑行，唯一实现）：预检（空选择/缺 id，`null` 静默保留 AssetTypeDetails 现状）→ guard 置位（confirm 之前）→ confirm → removeBatch → onSuccess → clearSelection → refresh → finally 复位；双击第二次调用在 guard 处直接返回；取消值集合（分组 ['cancel','close']）命中直接返回；配置化逐字保留各入口差异（getIds 五种取键 recordcode/employee_jobcode/type_code/asset_code/asset_codes、缺码文案、confirm 文案、onSuccess/onError 出口含 User 的 showErrorMessage）。useAssetLifecycleActions（unknown[] 薄包装，返回新增 `isBatchDeleting`）与 useDepartmentEmployeeActions（删本地 ref，语义扩为全程挂起）委托之；11 inline Details 全改配置调用 + 按钮 `:loading`；4 生命周期视图按钮 `:loading`；OperationLogDetails 注释块注明不计入口、解注释须走单源。
- **先红后绿（CT-4 回归屏障）**：`ContractDetails.batchDelete.spec.ts` 对重构前 inline 实现先红（连点两次 `confirm` 调用 2 次 vs 断言 1 次）→ 重构后转绿（confirm/removeBatch 各仅 1 次）。
- **验证命令**：定向 vitest（useEntityBatchDelete 16 / useAssetLifecycleActions+integration 22 / useDepartmentEmployeeActions 18 / ContractDetails.batchDelete 1 / Image 9 / GroupedAssetTable+AssetTypeChildList 22）全绿；`npm run type-check` / `npm run lint:ci` / `npm run format:check` 全过；`npm run test:coverage` exit 0（.vue 棘轮只升不降 T14 未回退）；`python ../scripts/check_frontend_invariants.py` PASS（FR-6 composables 58 文件 / 0 超限，新 composable 82 逻辑行 ≤200）。
- **回滚风险**：低——三套旧实现为纯委托替换，逐字语义保留在配置项；回滚 revert 对应 commit 即可。
- **登记日期**：2026-11-25 | 来源：codegraph-audit FE-02（批次 5 前端正确性）| 关联：A-62（同批）；entityStoreRequestControl 并发去重非本守卫替代（确认框在请求前串行阶段，双击测试不依赖它）

### A-64. 【关闭 2026-11-26】JSON 往返深拷贝 ×5 收敛 deepClone util 单源（M-HYG-05 → 批次 6；DR-4）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-26
- **判定**：表单快照与日志上下文存在 **5 处重复的 `JSON.parse(JSON.stringify(...))`** 内联实现（UnregisteredAssetForm.vue:405 / HardDiskSNForm.vue:350 / DamagedAssetForm.vue:404 / outAssetFormEditLoader.ts:94 / frontendLogSink.ts:206），语义同型（JSON 往返、循环引用抛错、Date→string），无共享 util。
- **修复内容**：新建 `src/utils/deepClone.ts`（JSON 往返语义逐字等价；**不用 structuredClone**——它会保留 Date/Map 类型，改变 5 处调用点既有语义）；5 处收敛调用，frontendLogSink.ts 保留原 try/catch 与 undefined 回退；新建 `deepClone.spec.ts` 锁定语义（嵌套隔离 / Date→ISO 字符串 / undefined 与函数丢弃 / 循环引用抛错；**期望值一律字面量构造**，禁用 JSON 往返克隆造期望值，防 rg 零残留断言假红）。
- **验证命令**：`npx vitest run src/utils/__tests__/deepClone.spec.ts`（6 passed）；`rg 'JSON\.parse\(JSON\.stringify' src` → 仅 deepClone.ts 1 处。
- **登记日期**：2026-11-26 | 来源：merge-audit-2026-11-23 批次 6（Hy DUP-3 → M-HYG-05）| 关联：DR-4

### A-65. 【关闭 2026-12-09】未登记资产更新字段白名单双定义漂移收敛 constants 单源（第4批·步骤6；DR-1）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-09
- **判定**：`UNREGISTERED_UPDATE_ALLOWED_FIELDS` 存在**两处同名独立定义且已漂移**——`apps/unregisteredasset/constants.py`（12 字段 tuple，自述「Serializer 与 Service 共用/唯一来源(DR-1)」但全仓零生产引用，实为误标的创建字段表，含 scenario_type/discovery_date/related_asset 三个创建期字段）与 `apps/unregisteredasset/services.py`（9 字段 frozenset，活版被 `_apply_whitelist_edits` 严格白名单 `apply_whitelisted_updates` 与 `update` 审计快照 `filter_whitelisted_fields` 引用）。二者字段集不一致（constants 多 3 个创建期字段），违反 DR-1「业务规则唯一实现」。
- **修复内容**：constants.py 收敛为 9 字段权威 tuple（移除 scenario_type/discovery_date/related_asset，与 services 活版 + `UnregisteredAssetUpdateSerializer.Meta.fields` 三方一致）；services.py 删本地 frozenset 改 `from apps.unregisteredasset.constants import UNREGISTERED_UPDATE_ALLOWED_FIELDS`（引用点名不变；`apply_whitelisted_updates`/`filter_whitelisted_fields` 形参为 `Collection[str]`，tuple 直用零改 helper）；UpdateSerializer.Meta.fields 改 `list(UNREGISTERED_UPDATE_ALLOWED_FIELDS)` 引用单源；CreateSerializer 保留 12 创建字段（创建期契约，不经更新白名单）。**行为零变更**（活白名单本为 9 字段，三个创建期字段本就不可更新；收敛仅消除 constants 死定义与漂移，并杜绝「统一引用 12 字段」扩权陷阱）。
- **验证命令**：`pytest apps/unregisteredasset/tests/test_services.py -q`（`test_update_disallowed_field_fails` scenario_type + 新增 `test_update_disallowed_create_time_fields_fail[related_asset/discovery_date]` 参数化锚 → AppValidationError「不允许修改字段」）；`rg -n "UNREGISTERED_UPDATE_ALLOWED_FIELDS = " apps/unregisteredasset` → 仅 constants.py 1 处定义；`rg -n "import UNREGISTERED_UPDATE_ALLOWED_FIELDS" apps/unregisteredasset` → services.py + serializers.py 2 处引用。ruff/mypy 改动文件全绿。零迁移、schema 免重导（UpdateSerializer 字段集不变）。
- **登记日期**：2026-12-09 | 来源：第4批·步骤6（同型收口与健壮性，M-轻微项）| 关联：DR-1；A-25（同模块审计收敛先例）

### A-66. 【关闭 2026-12-10】部门子树员工数求和双实现收敛 sumSubtreeEmployees 单源（第6批·Step 1/3；A-66 编号经撞号核查无冲突；DR-1）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-10
- **判定**：`DepartmentTree.vue:144-150` 的 `calculateTotalEmployeeCount`（单节点递归）与 `DepartmentInfoCard.vue:171-177` 的 `calculateSubtreeCount`（外壳内递归）为**两份同构实现**——`(node.employee_count || 0) + children.reduce(递归求和)` 逐字同型，无共享 util，违反 DR-1。
- **修复内容**：新建 `src/utils/departmentTree.ts::sumSubtreeEmployees`（`(node.employee_count || 0) + (node.children ?? []).reduce(递归)`，缺省按 0 归一）；DepartmentTree.vue 删除本地 `calculateTotalEmployeeCount`，`processNodes` 新建分支改调单源；DepartmentInfoCard.vue 删除 `calculateSubtreeCount`，保留 `calculateTotalEmployeeCount(nodes, targetCode)` 外壳（查找+求和语义不变：未命中返回 0），命中分支改调单源。
- **验证命令**：`npx vitest run src/utils/__tests__/departmentTree.spec.ts`（22 passed，含 sumSubtreeEmployees 5 例：叶子/缺省归一/多层递归/0 与缺省同语义/空 children）；`npx vitest run src/components/componentsdetails/components/__tests__/DepartmentTree.spec.ts src/components/componentsdetails/components/__tests__/DepartmentInfoCard.spec.ts`（29 + 5 passed）；`rg -n "calculateSubtreeCount" src` → 0 残留。
- **登记日期**：2026-12-10 | 来源：第6批·Step 6（§1.8 新发现义务登记）| 关联：DR-1；A-64（同批 util 单源收口先例）

### A-67. 【关闭 2026-12-10】部门编码收集双实现收敛 collectSubtreeCodes 单源（第6批·Step 2；DR-1）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-10
- **判定**：`DepartmentEmployeeList.vue:300-309` 的 `extractAllDepartmentCodes`（for 循环递归 push）与 `utils/departmentTree.ts::collectSubtreeCodes`（前序深度优先）为**两份同型实现**——均收集「自身 + 全部后代编码」，前者仅消费方命名不同，违反 DR-1。
- **修复内容**：删除 DepartmentEmployeeList 本地 `extractAllDepartmentCodes`，根部门路径改 `props.departmentTree.flatMap((node) => collectSubtreeCodes(node)`（编码顺序 = 前序深度优先，与原实现一致）；同批配套性能①：`Promise.all` 无上限改 `mapWithConcurrency(allCodes, DEFAULT_CONCURRENCY=5, ...)`（fail-fast 语义 = 现状，显式记录不改）+ `createRequestSequence` 序号守卫（写回/catch/finally 三处 isCurrent 判定）+ `onBeforeUnmount(invalidate)`。
- **验证命令**：`npx vitest run src/components/componentsdetails/components/__tests__/DepartmentEmployeeList.load.spec.ts`（7 passed：并发峰值 ≤5 全调用/乱序取新/旧错零 toast/参数透传/卸载不写/筛选透传/fail-fast 记录）；`rg -n "extractAllDepartmentCodes" src` → 0 残留。
- **登记日期**：2026-12-10 | 来源：第6批·Step 6（§1.8 新发现义务登记）| 关联：DR-1；C-21（同批序号守卫范式登记）

### A-68. 【关闭 2026-12-10】资产列表四插槽×2 重复实现收敛 AssetListCell 单源（第6批·Step 5；G-④；DR-2）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-10
- **判定**：`AssetContentDetails.vue` 平铺路径（SmartListContainer + CommonList，:92-109）与分组路径（GroupedAssetTable，:38-55）各写一份**四类自定义列插槽**——status（StatusTag v-if/缺值 — 占位）、type（AssetTypeTag）、contract（getContractCode 归一）、quantity（常数 1），共 8 处重复模板 + 1 份 `getContractCode`（:279）仅平铺侧定义，违反 DR-2「重复 UI 面」。
- **修复内容**：新建 `src/components/commoncomponents/AssetListCell.vue`（`kind: 'status'|'type'|'contract'|'quantity'` + `row`；getContractCode 原样迁入；status 缺值渲染 — 保留 v-if 语义防 StatusTag Invalid status 告警；quantity 恒 1【D-2】）；两分支四插槽各缩为单行 `<AssetListCell kind="..." :row="row" />`（8 行重复 → 8 行单源调用，模板重复面消除）；AssetContentDetails 删 StatusTag/AssetTypeTag import 与 getContractCode 定义。
- **验证命令**：`npx vitest run src/components/commoncomponents/__tests__/AssetListCell.spec.ts`（8 passed：四 kind + 缺值 — + 零告警 + 合同三形态 + 数量恒 1）；`npx vitest run src/components/componentsdetails/__tests__/AssetContentDetails.enableGrouping.spec.ts`（34 passed，含新增 4 例：分组槽四类等价/缺值 —/两路径等价/源码锁 `<AssetListCell` 恰 8 次、内联 `<StatusTag`/`<AssetTypeTag`/getContractCode 调用形态各 0 次）。**注**：方案原定源码锁「恰 4 次」经核为按分支计数口径——实际结构为两分支各 4 插槽共 8 处使用，锁按真实结构断言 8。
- **登记日期**：2026-12-10 | 来源：第6批·Step 6（§1.8 新发现义务登记，G-④ 测试盲区补齐项）| 关联：DR-2；A-9（状态回退口径先例）

### A-69. 【关闭 2026-12-10】受控选中全页回写双组件收敛 syncTableSelection 差集单源（第6批·Step 4；性能③；DR-2）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-10
- **判定**：`CommonList.vue:322-338` 与 `GroupedAssetChildTable.vue:230-245` 各持一份「deep watch + 当前页每行 `toggleRowSelection` 全量回写」——selectedKeys 每变化一次对当前页每行各调一次（页大小 × 变化频次），且两份同步逻辑同构（isSyncingSelection 守卫 + 逐行置位），违反 DR-2。
- **修复内容**：新建 `src/utils/tableSelection.ts::syncTableSelection`（trigger='rows' 全量置位 / 'keys' 对称差最小化：仅 lastAppliedKeys 与期望键对称差中当前页可见行产生调用；跨页移除回退：clearSelection + 当前页期望行重放）；两组件改调单源 + 各新增 `syncSeq` 乱序守卫（data 与 selectedKeys 同 tick 双触发作废旧触发）+ setup 局部 `lastAppliedKeys` 跨页信念集（handleSelectionChange 非同步窗口按实际选中行刷新）；GACT 拆合并 watch（rows→'rows'、selectedKeys→'keys'）+ onMounted 幂等守卫（信念集空才补置位，消除首屏双触发浪费）。
- **验证命令**：`npx vitest run src/utils/__tests__/tableSelection.spec.ts`（11 passed）；`npx vitest run src/components/commoncomponents/__tests__/CommonList.selection.spec.ts`（13 passed：vi.spyOn 保 __sel + 差集断言 + 5 新例「增选恰 1 次/清空 2 次/值不变 0 次/翻页全量/跨页回退」）；`npx vitest run src/components/asset/__tests__/GroupedAssetChildTable.spec.ts`（16 passed，含 3 新差集例）。
- **登记日期**：2026-12-10 | 来源：第6批·Step 6（§1.8 新发现义务登记）| 关联：DR-2；C-21（同批序号范式登记）

### A-70. 【关闭 2026-12-11】13 个 *Details.vue 假双向绑定 slotProps 伪 v-model 与三事件上行双通道（阶段 4·P4-9 收口；DR-2）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-11
- **判定**：13 处 slotProps 只读快照赋值无效，靠三事件上行，属 DR-2 重复实现。slotProps 为 SmartListContainer 默认插槽只读快照，`v-model:*="slotProps.*"` 回写无效，真实数据流靠 `@current-change`/`@size-change`/`@search` 三事件上行——双通道同写同一状态，伪 v-model 仅制造「已双向绑定」假象。
- **位置**：src/components/componentsdetails/ 下 BrokenAssetDetails / ContractDetails / DamagedAssetDetails / DepartmentDetails / FoundAssetDetails / HardDiskSNDetails / LostAssetDetails / RepairAssetDetails / RecycleAssetDetails / UnregisteredAssetDetails / OutAssetDetails / WasteAssetDetails / StorageDetails 各 3 行（v-model:current-page/page-size/search），共 39 行。参照范式：AssetContentDetails.vue:72-74（批次 6 已修）。
- **修复内容**：13 文件各 3 行 `v-model:current-page/page-size/search="slotProps.*"` → 单向 `:current-page/:page-size/:search="slotProps.*"`，三事件行保留不动（CommonList 双通道 emit :171-177 已核实安全）。防回潮：scripts/check_frontend_invariants.py 新增 FR-M 模式不变量（剥离 HTML 注释后正则 `v-model:[a-zA-Z-]+=["']\s*slotProps\.` 命中即 BLOCKING，严格无台账豁免）；scripts/tests/test_frontend_invariants.py 扩展三态红夹具（违规命中/注释内不命中/other.search 不命中，复用 _run(tmp_path, ...) 范式）+ 13 文件基线夹具；既有 test_real_repo_default_root_green 原样保留（1a 先红 13 命中 → 1b 转绿，未弱化 assert fr.main([]) == 0）。CI 编排脚本不改（GUARD_REAL_REPO_ANCHORS 锚点已含该文件）。
- **验证命令**：`rg -n 'v-model:[a-zA-Z-]+=.slotProps\.' vue-assetmanagement/src --glob '*.vue'`（0 命中）；`python scripts/check_frontend_invariants.py`（[PASS] FR-M slotProps 0 命中）；`python -m pytest scripts/tests/test_frontend_invariants.py -q`（16 passed，含既有真仓绿锚）；`python scripts/check_ci_orchestration.py`（[PASS]）；`npx vitest run src/components/componentsdetails/__tests__`（20 files / 70 tests passed）。
- **登记日期**：2026-12-11 | 来源：P4-9 收口（BF-225 职责②）| 关联：BF-225、前端不变量护栏（FR 族模式不变量 FR-M）

### A-71. 【关闭 2026-12-12】硬盘 PATCH 与 batch_save 的 ASSET_MISMATCH 双实现收敛 _reject_foreign_asset 单源（批次 4·G5；DR-1）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-12
- **判定**：hard_disk_sn_service.py 内两处独立的「禁止跨资产改挂 → ASSET_MISMATCH」实现——`_validate_asset_rebind`（PATCH 守卫，:210-223）与 `_resolve_targets`（batch_save 守卫，:235-240）各持一份等值判断 + 抛错，违反 DR-1；另有次级重复：create() :46-47 与 _validate_asset_rebind :216 各写 `isinstance(ref, Asset)` → recordcode 归一。BF-218 M8 / P2-5 已关闭，本条为留痕型重构（任何行为变化等于重开 P2-5）。
- **修复内容**：_resolve_asset 之后新增两个私有静态方法——`_normalize_asset_ref(ref)`（None→None / Asset→getattr(recordcode, None) / 其余→str(ref)，getattr 形态保住「Asset 实例 recordcode 为空 → None → ASSET_NOT_FOUND」分支语义）+ `_reject_foreign_asset(bound_rc, target_rc, *, detail)`（等值即 return，否则抛 AppValidationError(error_code="ASSET_MISMATCH")，detail 由调用方传入保留两种既有文案，前端只消费 error_code 契约不受影响）。三处接线：create() 可见性归一改用 helper（data 内原始 asset_ref 不动）/ _validate_asset_rebind 步骤 3 归一 + 步骤 5 可见性先行后调 helper / _resolve_targets 归属校验换用 helper。文档串过期的「对齐 batch_save :203-204」改为指向 _reject_foreign_asset 单源。五步语义零变化：步骤 4 同资产早退保持在 _resolve_asset 解析前、ref is None 仍抛 ASSET_MISMATCH、batch_save 文案原样。可见性解析留在调用方不进 helper（batch_save 已 :158 解析过，helper 再解析会多一条查询并改变变异命中面——共享的是「拒跨资产」规则不是「解析时机」）。
- **验证命令**：`pytest apps/assetmanagement/tests/test_hard_disk_sn_service.py apps/assetmanagement/tests/test_hard_disk_sn_service_integrity.py -q`（35 passed）；先红后绿：`test_reject_foreign_asset_helper_is_single_source` 重构前 AttributeError 红 → 实现后绿，`test_cross_asset_guard_consistent_between_patch_and_batch_save` 双路径口径回归锁前后皆绿；`python scripts/check_file_length_guard.py --print`（hard_disk_sn_service.py 273 逻辑行 ≤500，DR-5）；ruff check + format --check + mypy 全绿。零迁移、零 API schema 变更。
- **登记日期**：2026-12-12 | 来源：批次 4·G5（BF-223 留尾收口）| 关联：BF-218 M8、A-70（FR 族护栏格式先例）、DR-1/DR-5

### A-72. 【关闭 2026-12-12】子资源缓存失效 FR-C 静态护栏（invalidateByRoot 面，批次 4·G8；FR 族模式不变量）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-12
- **判定**：assetCache.ts 是 DR-1 内核（invalidateByRoot 私有不导出 + 三薄壳 + writeThenInvalidate 时序），14 个子资源接入点在 7 个模块；但无任何静态护栏防止新增端点漏接或有人直调 clearCacheByPattern（A-55 fire-and-forget 复发形态），验证此前靠人工 rg。subResourceCache.spec.ts 覆盖运行时语义但非静态防回潮。
- **修复内容**：新建 scripts/cache_invariant.py FR-C1~C6 七规则——C1 内核私有禁导出（`function invalidateByRoot(` 私有声明必须存在，export 形态即红）/ C2a 8 业务模块禁直调 clearCacheByPattern / C2b A-55 精确形态（`const X = (await )?unwrapResponse(` 且同一箭头函数方法体含 invalidate…( 才红，纯读路径/豁免 update 放行）/ C3 7 子资源模块各 ≥2 次 invalidateSubResourceCache / C4 根字面量精确匹配 / C5 damaged 批删宽失效禁逐条、其余批删带 codes / C6 recycle·out·damaged 各 ≥2 次 invalidateAssetCache。存在性门控：src/api/ 缺失或业务模块为 0 → WARNINGS 跳过不写 BLOCKING（照 check_frontend_invariants.py iter_vue_files 范式，防既有 _run 夹具集体变红）。check_frontend_invariants.py main() 薄接线并入 BLOCKING。**不登记 check_ci_orchestration.py 锚点**（GUARD_REAL_REPO_ANCHORS 只装自测文件且强制 test_real_repo_default_root_green，登记纯 helper 会判红；cache_invariant.py 由 test_scripts_length_guard.py glob("*.py") 自动受检 ≤500 逻辑行，单向硬约束零登记）。实测订正三处：C2b 窗口收窄为箭头函数方法级（对象级窗口误判 asset.ts:349 timeline GET）/ C5 仅约束批删调用（damaged 单删带 [code] 合法）/ damaged 禁逐条正则排除 batch-delete URL 子串。subResourceCache.spec.ts 增量 3 条薄壳→clearCacheByPattern 调用序列契约断言（静态护栏运行时桥接）。enableCache 重启用须补 7 个 update 接入边界**不纳入**本批（[待确认] 留痕）。
- **验证命令**：`python scripts/cache_invariant.py`（[PASS] 7/7 子资源模块）；`python scripts/check_frontend_invariants.py`（[PASS] FR-C 缓存护栏 7/7）；`python -m pytest scripts/tests -q`（210 passed，含 7 条 FR-C 夹具：4 红自建完整 8 模块树 + 1 绿 + 门控跳过 + 真仓绿锚）；`python scripts/check_ci_orchestration.py`（[PASS] 锚点未动）；`npx vitest run src/api/__tests__/subResourceCache.spec.ts`（27 passed）。零迁移、零后端改动。
- **登记日期**：2026-12-12 | 来源：批次 4·G8（BF-223 留尾收口）| 关联：A-70（FR-M 同族格式先例）、BF-164/A-55（缓存失效收敛先例）、FR 族护栏（FR-5~FR-8 + FR-M 同族接入）、DR-1/DR-5

### A-73. 【关闭 2026-12-17】recycle 批量删除 user 透传与校验位置收口（规则 B14；§1.8 新发现义务登记）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-17 | 本批修复
- **命名**：本条为**规则 B14**（backend-business-rules.md:237「批量操作逐条校验」）之缺口，**非账本 B-14 条目**（:580 是已闭环的 usermanagement 同名模块遮蔽）——登记时勿混用裸「B-14」。
- **判定**：`recycle_asset_view.py` 的 `destroy()` 与 `cancel_recycle()` 调 `batch_delete_recycle_asset` 未透传 `user`，而 `batch_delete` 路径经 `batch_delete_passes_user = True` 透传；Service 内 `_ensure_recycle_visible` 遇 `user is None` 直接 return。行级隔离被降级为可选开关，HTTP 层恰只有 batch_delete 一条路径打开。不构成越权（`get_object()` 经 `get_queryset_for_user` 已过滤），属防御纵深缺口 + check-then-lock 理论窗口。
- **修复内容**：① `batch_delete_recycle_asset` 签名改 `*, user: Any` kw-only 必填（对齐同文件 `reissue_recycle_asset` 与 `out_asset_service.batch_delete_outasset`）；② 删 `_ensure_recycle_visible` 的 `if user is None: return` 跳过分支，签名 `Any | None`→`Any`，docstring「user 提供时」改无条件口径（A-52 按**「必填无跳过」**口径引用——`ensure_asset_attribution_in_scope(user: Any, asset_data)` 是位置参数、必填无默认、无跳过，非 kw-only 先例）；③ `_delete_one` 内 `_ensure_recycle_visible(user, record_code)` 整体搬移到 Asset 行锁（`select_for_update().get`）之后、状态校验前，消除 check-then-lock 窗口（**不改 helper 本体、不引入 `ensure_asset_visible`**）；④ 视图 `destroy()`/`cancel_recycle()` 各补 `user=request.user`（照抄 `out_asset_view.cancel_outasset`）；⑤ 补 10 处测试直调点 `user=full_scope_user`。
- **锁形态与 out_asset 同构**：`RecycleAsset 行锁 → Asset 行锁 → 校验` vs `OutAsset 行锁(get_outasset_for_update，out_asset_selector.py:218-220) → Asset 行锁 → ensure_asset_visible`。真实三处差异：① 校验对象与错误信封（out_asset 持锁 Asset → `ASSET_NOT_VISIBLE`；recycle 持锁后关联查询 → 本域 helper → `NOT_FOUND`/"回收记录 X 不存在"）；② 锁超时映射（out_asset `guard_lock_conflict`+`lock_row_or_409` → 409 `ASSET_LOCKED`；recycle 裸 `select_for_update()` 无映射，既有形态本次不改）；③ 残留窗口（见下）。
- **残留窗口（搬移引入，仅留痕不改码）**：跨部门 ∧ 关联资产已软删时，Asset 行锁的 `Asset.DoesNotExist` 先于可见性校验抛出，落 `core/batch_mixins.py:236` 的 `except Exception` → `fail_items` `INTERNAL_ERROR`（"服务器内部错误,请稍后重试"）+ Sentry/结构化日志上报，**批次继续不中断**（非整批上抛/500）；原 `NOT_FOUND`（按不存在处理）信封丢失。受三守卫约束**不可达**：软删需 `IN_STORE`（asset_service.py:321-324）+ `RECYCLED_PENDING` 无回 `IN_STORE` 边（state_machine/transitions.py:47）+ `delete_asset:352` 同型不兜 `DoesNotExist`。附：同部门 ∧ 软删在搬移前即为 `INTERNAL_ERROR`，搬移后两者一致（属同向收敛）。
- **范围外声明**：`create_recycle_asset`/`batch_create_recycle_asset` 的 `user` 仍为可选形态（视图已接线 `user=request.user`），是否收口另立条目，不随本条关闭。
- **CT-4 测试锚**：新增 `test_recycle_batch_delete_user_closure.py` 9 用例——签名红测（不传/第 4 位置传值 TypeError + `inspect.signature` KEYWORD_ONLY 无默认值）/ HTTP spy 红测（用请求者可见记录使请求穿过 `get_object`，断言 `user is request.user`；不可用 recycle_b+admin_a——跨部门 get_object 在到达 Service 前即 404，spy 永不触发）/ 锁序红测（`_RecordingAsset` 代理 patch 模块级 Asset，只拦 `objects.select_for_update` 记 events、`__getattr__` 透传 `Asset.AssetStatus` 防污染状态比较；断言 `events == ["lock","check"]`）/ no-skip 防回归护栏（传 user 时 helper 必被调用，非红测，省去 user 由签名红测覆盖）/ 跨部门 404 纯回归护栏（get_object 已过滤，修复前后都 404）。既有 10 处直调点补 `full_scope_user`（SuperUser 可见性必过；:198/:301 原 `user.employee_jobcode` 引用不动）。
- **验证命令**：`pytest apps/assetmanagement/tests/test_recycle_asset_service.py apps/assetmanagement/tests/test_recycle_service_gaps.py apps/assetmanagement/tests/test_row_level_isolation_r1.py apps/assetmanagement/tests/test_asset_employee_write_guard.py apps/assetmanagement/tests/test_recycle_batch_delete_user_closure.py -q`（95 passed）；`pytest --cov=. --cov-fail-under=80 -q`（整体 92.31%，2995 passed）；`pytest --cov=apps.assetmanagement.services --cov-fail-under=90 -q`（Service 层 98.21%）；`ruff check .` + `ruff format --check .` + `ruff check . --select C90 --config lint.mccabe.max-complexity=10`（全绿）；`mypy . --strict`（242 文件 0 错）；`python scripts/check_duplicate_invariants.py`（PASS，仓根全路径）；`python scripts/check_file_length_guard.py --print`（recycle_asset_service.py 393 逻辑行 ≤500，DR-5）；CT-7 版本对齐 requirements/dev.txt。零迁移、零 API schema 重导（@action 签名未变）。
- **登记日期**：2026-12-17 | 来源：B-14 批量删除接口不对称 finding（会话内产出，未归档 docs/Review/，本 A 区条目为唯一归档点）| 关联：A-51（G-6/G-7 护栏先例）、A-52（必填无跳过先例）、BF-170（OP-02/OP-03 同型收口前序）；B 区 B-47（4 处同型签名缺口，2026-12-18 已收口 ✅，G-9 已于 2026-12-18 经独立 §5.2 [HALT] 审批上线，护栏枚举 G-1~G-3、G-5~G-9，见根级 AGENTS.md v3.8.0）；根级 §1.8 新发现义务。

### A-74. 【关闭 2026-12-17】unregisteredasset.discovery_person 悬空引用风险三层闭合（BF-230；guard + snapshot + concurrency recheck）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-17 | 先红后绿 + §1.3 全门禁实测
- **判定**：`unregisteredasset.discovery_person`（DO_NOTHING + 必填，models.py:118-125）删除守卫缺口 + 必填列 + 无快照三者叠加。员工可被软删但无机制阻止其作为发现人被「逻辑抹除」（守卫 `_ensure_no_related_assets` 只查 Asset 三 FK）；写侧 TOCTOU（create 无锁内复检）；DBA 绕过约束硬删时详情 500。与 approver 的 SET_NULL 语义**无关、不合并、不互引**（语义反向：「删除后静默清空」vs「引用必须存活」）。
- **口径订正（推翻性）**：旧表述「DB 因 DO_NOTHING 不报错」不成立——0001_initial.py:42 未设 db_constraint=False，全仓零命中 → Django 默认 db_constraint=True，DB FK 约束真实存在；PG 侧 DEFERRABLE INITIALLY DEFERRED → 应用内硬删在事务提交期抛 IntegrityError 整事务回滚，不产生悬空行。DO_NOTHING 只让 ORM 收集器不级联，不取消 DB 约束。风险真实形态是「守卫覆盖不对称」（软删/TOCTOU），非「悬空引用导致读崩溃」。
- **修复内容（Route A，零结构改动）**：① 批次 1 快照层——`apps/usermanagement/employee_snapshot.py` 微纯函数 `employee_name_jobcode`（DR-1 跨域共用，Asset `_derive_employee_snapshots` 仅改 2 行取值）+ UnregisteredAsset 加 2 快照列 + save() 派生（门控 update_fields 含 discovery_person；except ObjectDoesNotExist 跳过派生保留旧快照）+ 迁移 0004 幂等回填（照 0027 范式，attname `discovery_person_id` 查表）；② 批次 2 guard——`UnregisteredAssetSelector.referenced_employee_recordcodes` + `_ensure_no_related_assets` 两域并集（延迟 import 防加载环；D1 文案改「员工存在关联资产或未登记资产记录」error_code=HAS_RELATED_ASSETS 不变；D3 清理死形参 related）；③ 批次 3 并发——create 内 `lock_employees_for_attach` 弱锁锁内复检（缺失抛 EMPLOYEE_NOT_FOUND，D2 补 error_code 统一顺序/竞态场景）；④ 批次 4 读侧兜底——详情捕 ObjectDoesNotExist 快照兜底 + 列表 SerializerMethodField 末级 ""（help_text 保真，schema 零漂移）；⑤ 批次 5 测试白盒 fallback 自证（patch Employee.objects.get_queryset 引擎无关，防假绿）；⑥ 批次 6 门禁账本收口。
- **硬约束（12 条禁做，全遵守）**：不改 discovery_person nullability/on_delete；不改查询层（select_related/N+1 锚/detail ≤5）；不触 Asset 已加锁写路径；approver 不并入（D6=B）；不改 core/excel_export；不自写行锁/不复用 assetmanagement 私有 guard；不改软删写集；不动 api-schema-baseline.json 字节；不用 wc -l 判行数；不用 migrate zero --dry-run；不动 selector_locks 锁原语排序键。
- **CT-4 测试锚**：`test_discovery_person_integrity.py` 14 用例（守卫单删/批删双路径 HAS_RELATED_ASSETS + 员工未删资产仍在 / 快照派生 update_fields 命中与否 / 白盒 fallback 自证详情+保存 / 行级隔离本人例外失效+部门过滤仍可见）+ `test_migration_0004_backfill.py` 6 用例（结构接线 + backfill 派生/幂等二遍零更新/空 FK 与员工缺失跳过）。先红后绿：临时摘除守卫 union → 守卫两用例红（fail_count 0 != 1）→ 恢复转绿。
- **验证命令**：`pytest apps/unregisteredasset/tests/test_discovery_person_integrity.py apps/unregisteredasset/tests/test_migration_0004_backfill.py -q`（20 passed）；CT-6 三步（makemigrations --dry-run "No changes detected" / migrate --plan 仅 0004 / findstr RemoveIndex|RemoveField|RenameField|DeleteModel 零命中）；schema 重导出语义 diff=0（OS-6）；`ruff check .` + `ruff format --check .`（511 文件）+ `mypy . --strict`（243 文件 0 错）+ C90 + `check_soft_delete_invariants.py`（PASS）+ `check_duplicate_invariants.py`（PASS）+ `check_file_length_guard.py --print`（BR-6 全量 PASS，最大 487 行 ≤500）。
- **登记日期**：2026-12-17 | 来源：BF-223 范围外留痕·另列批次（docs/Review/遗留需修复问题20261212.md:88 口径）| 关联：BF-230（活账本独立条目，本条为 §1.8 唯一归档点）、BF-223（G1 入库人追溯/G2 行锁先例）、BF-218（人员快照先例 0026/0027）、BF-231（get_approver/get_related_asset/get_result_asset 3 字段同款 500 待立）、C-23（EMPLOYEE_NOT_FOUND 两域各自抛出新发现）；DR-1（微纯函数共用）/DR-3（Selector 单源）/DR-4（业务语义归属非 utils/）/DR-5（行数余量）；OS-6（schema 零漂移）；根级 §1.8 新发现义务。

### D-4. ✅ 已关闭 2026-11-02 —— repair/broken/lost/found 四端点无导出列必 500（前端已接导出按钮）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-02 | 后端 `ae58902`
- **判定**：四生命周期端点挂 ExportExcelMixin 但未配置 `export_columns`，权限通过后 `workbook` 生成必 500「未配置导出列」；前端已接导出按钮，用户可触达。
- **拍板（2026-11-02）**：补 `export_columns`（与其它资产域端点对齐），不摘 mixin——前端能力已接通，摘按钮属能力降级。
- **修复内容**：四 ViewSet 补 `export_columns` + `export_filename`/`export_sheet_name`（Broken/Lost/Found 各 5 列、Repair 6 列，状态列 display_map 中文化；字段名按各模型实际列锚定）；导出行集与列表同源不变（mixin 默认钩子 `get_export_queryset()` = `get_queryset()`，行级隔离不放大）；`for_list()` 已带 `select_related` 无需补预取；四端点从「无列必 500」单列标注转正为 `test_export_matrix.py` `LIFECYCLE_EXPORT_STRICT` 强断言行（system_admin 200 / regular_user 精确 403，对齐资产域口径）；`test_export_columns_contract.py` `_MIN_CHECKED` 50→78（实测 82 列，列契约护栏自动纳入）。
- **验证命令**：`pytest apps/assetmanagement/tests/test_export_matrix.py core/tests/test_export_columns_contract.py -q`（13 passed）；CT-4 证红（stash 视图改动后强断言 1 failed / 500）→ 证绿；ruff/mypy 改动文件全绿。零迁移、schema 免重导、前端零改动。
- **登记日期**：2026-11-02 | 来源：批次 3 OP-04 导出矩阵回归时单列标注

### D-5. ✅ 已关闭 2026-11-02 —— out 跨部门指定使用人/保管人写侧拦截（口径 2026-11-02：禁止跨部门借用）
- **状态**：✅ 已关闭 | 关闭日期：2026-11-02 | 后端 `8afcb45`
- **判定**：两处写路径存在与 M-01 同型的归属落点（出库跨部门指定使用人；回收写 asset_manager），业务口径未确认（可能为合法跨部门业务流转）。
- **拍板（2026-11-02，口径确认）**：禁止跨部门借用——部门级角色出库不得指定本部门外的使用人/保管人（`OUTASSET_PERSON_OUT_OF_SCOPE` 400）；回收回填为导数写入（人员出库入口已校验），不加校验、留口径注释。
- **修复内容**：`core/department_scope.py` 新增 `ensure_employees_in_scope`（复用 `is_department_visible` DR-1 同源；`user is None` 放行——create 的 user 仍可选，25 处直调零改动；None 人员项跳过——partial_update 未提交字段不误拦「只改使用地点」）；`create_outasset` 插入点位于 `_validate_outasset_source` 之后（非法状态先报 `ILLEGAL_OUTASSET`，既有 400 错误码优先级不变），`batch_create_outasset` 经 user 透传自动覆盖（逐行进 `fail_items`）；`update_outasset` kw-only user 必填（4 触点：定义/view update/partial_update/既有锁超时用例）+ 锁内校验（异常整体回滚，**不加** `if user is None` 守卫防必填退化为可选）；recycle 回填处（:404 注释块）留口径留痕。
- **位置**：`core/department_scope.py`（ensure_employees_in_scope）| `services/out_asset_service.py`（create/update）| `services/recycle_asset_service.py`（口径注释）| `views/out_asset_view.py`（2 触点）
- **测试锚（11 例）**：`test_out_asset_service.py::TestOutAssetPersonScope`（create 跨部门申请人 400 / 跨部门保管人 400 / 同部门放行 / user=None 放行锁定 / superuser 放行 / 无部门员工 400 / 批量逐行 fail_items / update 跨部门 400 / 只改使用地点放行 / superuser update 放行 / 错误码优先级）
- **验证命令**：`pytest apps/assetmanagement/tests/test_out_asset_service.py -q`（27 passed）；CT-4 证红（stash 代码改动后 7 failed，全为跨部门/人员用例）→ 证绿；ruff/mypy 改动文件全绿。零迁移、API 契约不变、前端零改动。
- **登记日期**：2026-11-02 | 来源：批次 3 M-01 执行时同类排查 | 关联：**A-52**（M-01 同型写侧归属收口）

---

## D — 待核查（To Verify）

### D-1. ✅ 已关闭 2026-09-10 —— unregisteredasset batch_create 手写循环收敛至 batch_execute
- **判定**：与 `batch_execute` 不同构（7 项行为差异）。2026-09-09/09-10 逐条 diff 复核确认：
  1. 空列表 → 400（batch_execute 空列表为零计数；View 预检保留，文案不变）
  2. 超限 → 400 响应（batch_execute 抛 AppValidationError；View 预检保留原「单次批量创建」文案，防「创建/操作」漂移，test_b5 L38 锁定）
  3. DRF `ValidationError` → `VALIDATION_ERROR`（batch_execute 原无此层级，落入 `except Exception` 被吞为 INTERNAL_ERROR；已补 `except serializers.ValidationError` 分支——复用 L30 已导入的 serializers 零新依赖，完整复刻 AppValidationError 分支的 row_number/input_data 组装；core 变更，跨全部消费方）
  4. `row_number` 键——新 Service 方法内对每个 fail_item `pop("row_number", None)` 剔除，fail_items 契约与手写版逐字节一致（test_b5 逐键锁定断言零改动）；剔除仅在新方法内生效，其他 10 个 batch_execute 消费方零影响
  5. 无 logger.error——batch_execute Exception 分支自带日志异常排查，差异保留（更优）
  6. View 层调用——已下沉 `UnregisteredAssetService.batch_create_unregistered`（services.py）；View 收缩为 空/超限 400 + `resolve_operator` 循环外一次 + 委托 Service + `BatchResponseHelper.create_response(request_items=items)`；删除原三层 try 与 `drf_exceptions` import
  7. deepcopy / `_normalize_input_data`——batch_execute 提供 `_normalize_input_data` 防御层（B-8），`create_response(request_items)` 以原始提交回写 input_data，替代手写版无归一化直传
- **位置**：`apps/unregisteredasset/views.py` L246-269 | `apps/unregisteredasset/services.py` `batch_create_unregistered` | `core/batch_mixins.py` DRF ValidationError 分支
- **状态**：✅ 已关闭 | 关闭日期：2026-09-10
- **验证命令**：`pytest apps/unregisteredasset/tests/ -q`（76 passed，test_b5 断言零改动）+ `pytest apps/assetmanagement/tests/ apps/usermanagement/tests/ -q`（694 passed）+ `python scripts/check_duplicate_invariants.py`（PASS）+ `ruff`（0 error）+ `mypy`（改动文件干净）+ Service 覆盖率 90.48%（≥90）

### D-3. ✅ 已修复 2026-09-09 —— vite.config.ts 注释态插件配置副本
- **判定**：死代码/配置残留（visualizer 与 compression 插件各存在一份被整块注释的历史配置，与生产启用的配置同构，约 30 行）。
- **位置**：`vue-assetmanagement/vite.config.ts`（visualizer/compression 相关注释块）。
- **修复方式（2026-09-09 实施）**：删除整块注释态副本（含被注释的 visualizer/compression 调用）。**注意**：`vite.config.ts` 另有**在用**的 production 块（`...(mode === 'production' ? [ ANALYZE 触发的 visualizer + 两处 compression ] : [])`，约 L62-89）持续引用 `rollup-plugin-visualizer` / `vite-plugin-compression` 导入——**导入必须保留**，实施前勿按"死导入"误删（本次曾误删后立即恢复，已复核）。
- **优先级**：低。**状态**：✅ 已关闭（2026-09-09，任务清单 ① 合并 PR）。
- **登记日期**：2026-08-26 | 来源：H-1~H-3 整改期间审查发现
- **验证命令**：`rg -n "visualizer|compression" vite.config.ts`（预期仅导入 2 行 + 在用 production 块 3 处引用，无注释残留，实测相符）。

### D-4. API 详细文档双份维护（前端/后端子仓各一份）
- **判定**：文档克隆（`API详细文档0608.md` 同时存在于 `vue-assetmanagement/docs/` 与 `asset_management_backend/docs/`，内容高度一致，存在漂移风险）。
- **修复建议**：保留单份权威来源（建议随 OpenAPI 契约快照走后端侧），另一份删除或改为链接引用；触及跨端文档归属，需人工决策。
- **优先级**：低。
- **登记日期**：2026-08-26 | 来源：H-1~H-3 整改期间审查发现
- **状态**：✅ 已关闭（2026-09-10，方案 B 落地，用户拍板）——见本文件变更日志 v2.9.16。
  - 唯一事实源裁定为**后端侧**（随 OpenAPI 契约快照）；前端 `API详细文档0608.md` 副本经逐字节比对确认内容一致（仅 CRLF 镜像）后删除。
  - 同批澄清 4 份「同名不同物」文档（`API.md` / `SECURITY.md` / `TESTING.md` / `WORKFLOW.md`），经内容定性非副本，改以 `FRONTEND_` 前缀去歧义（`git mv`，内容零改动）。
  - `docs/README.md` 新增「文档索引」段，API 契约权威指向后端。
- **验证命令**：`Get-ChildItem -Recurse -Filter "API详细文档*"`（预期仅 1 命中且位于 `asset_management_backend\docs\`，前端侧 0 命中；2026-09-29 实测相符）。

### D-2. init_production_data 管理命令 3 个字段名 bug（CT-4 测试发现）
- **判定**：存量缺陷（非重复代码，但由新增测试暴露）。
- **证据**：
  1. `create_superuser(username=...)` → 应为 `auth_username=...`（自定义管理器参数名不匹配）
  2. `Employee.objects.get_or_create(department="系统管理")` → `department` 字段不存在（应删除或改为其他逻辑）
  3. `UserRole.objects.get_or_create(user=employee)` → `auth_user` FK 需要 `AuthUser` 实例，不能传 `Employee` 字符串
- **位置**：`apps/usermanagement/management/commands/init_production_data.py`
- **修复**：commit 2b36f8e，3 个 bug 全部修复。
- **状态**：✅ 已关闭 | 关闭日期：2026-08-24
- **验证命令**：`pytest apps/usermanagement/tests/test_init_production_data.py -v`（8 passed）

### D-5. 后端 getassetbyrecordcode 路径参数失效（路径与 query 双入口，纯路径调用必 400）
- **判定**：后端存量缺陷（用户决策 Q4=a：只登记、不动后端，等后端排期）。
- **证据**：`apps/assetmanagement/views/asset_view.py:182-187`——路由签名 `def getassetbyrecordcode(self, request, recordcode)` 接收了路径参数，但函数体只读 `request.query_params.get("recordcode")` 并校验 `if not recordcode`（此处是局部 query 变量遮蔽/重赋值逻辑）；当客户端以**纯路径**方式 `GET /assets/assets/getassetbyrecordcode/{recordcode}/` 调用时 query 为空 → 400「缺少记录编码」，路径参数被忽略。
- **影响面**：前端 `vue-assetmanagement/src` 全仓无 `getassetbyrecordcode` 调用方（2026-09-09 全仓 grep 0 命中），**无前端影响**；仅第三方/集成调用纯路径形态会踩坑。
- **修复建议**（供后端排期）：函数体改为优先取路径参数、query 参数兜底（或移除 query 兜底统一路径）；补一个纯路径调用的集成测试。
- **优先级**：中（无前端影响，但属 OpenAPI 契约与实现不符）。
- **状态**：✅ 已修复（2026-09-10，Q4=a 冻结经用户解除）——`asset_view.py:185` 改 `recordcode or request.query_params.get("recordcode")`（路径优先、query 兜底，query-only 调用行为不变、双传时路径优先）；新增纯路径集成测试 `test_get_asset_by_recordcode_path_only`。对抗审核实证：400"缺少 recordcode 参数"分支现为防御性代码——url_path 捕获组 `[^/.]+` 要求路径段非空，路由层无法产生空 recordcode 请求（曾尝试的空串 reverse 用例被 Django 拒绝，已改注释说明不设用例）；全仓无第二处 query-only 读取。回归：test_asset_view_api + test_asset_view_rbac 共 42 passed。
- **验证命令**：`pytest apps/assetmanagement/tests/test_asset_view_api.py::TestAssetViewSet::test_get_asset_by_recordcode_path_only -q`（应 passed）；`curl .../api/assets/assets/get_asset_by_recordcode/Asset-20260101-XXXXXXXX/`（修复后 200）
- **URL 改名联动（2026-09-20，B2 整改）**：端点 `getassetbyrecordcode` 随 B2 URL 命名一致性整改更名为 `get_asset_by_recordcode`（`asset_view.py:190` url_path 变更，路径参数与 query 兜底语义、纯路径可调用性均不变）；证据文本中的旧路径 `getassetbyrecordcode`/旧行号 `:182-187` 对应更新。验证命令同步更新为 `test_get_asset_by_recordcode_path_only`（用例名不变）。方法名 `get_asset_by_recordcode` 未动。

### D-6. 自定义浮层 z-index 无层级令牌（并列 1000 ×2 + 高层 2000，遮盖靠 DOM 顺序）
- **判定**：隐形错位风险（当前无实际遮盖缺陷，但层级值无令牌约束；EP 弹窗默认 ~2000+ 起始）。**证据经 2026-09-09 二次核验修正**（初版"仅 3 文件/各页手写无共享 mixin"两处不实，已更正）。
- **证据（2026-09-09 复验）**：全仓 z-index 共 **4 个文件 8 处**——
  1. `common-forms.scss`：bottom-buttons sticky=50（L439）、router-mask-container=**1000**（L496）、mask=100（L506）、child-router-container=200（L511）——后三者经 `@include` 被 **13 个详情页**复用（AssetContentDetails/ContractDetails/OutAssetDetails 等），非各页手写；
  2. `NotificationBell.vue:175` = **1000**（与 router-mask-container 并列，真隐患）；
  3. `MainView.vue:165` = **2000**（与 EP 弹窗起始值同量级，同样需纳入阶梯）；
  4. `AuditLogDetails.vue:328/342` 手写 100/1（唯一游离于 mixin 体系外的值）。
- **非 z-index 问题（勿误治）**：`.common-list`（CommonList.vue:307）无 position/z-index → 非 stacking context，永远被 sticky bottom-buttons(z=50) 悬浮压住——这是设计意图，令牌化不改变也不应改变；若按钮栏被遮挡，根因在祖先 stacking context（transform/filter）或 el-table fixed 列，令牌化无效。
- **触发条件**：并列 1000 两浮层（详情遮罩 vs 消息铃铛）同屏时遮盖靠 DOM 顺序；新增浮层可能意外互遮。
- **修复建议**：建立层级令牌阶梯（`--z-sticky-bar:50 / --z-mask:100 / --z-child-container:200 / --z-router-mask / --z-bell / --z-view-overlay`），收敛 4 文件 8 处 + AuditLogDetails 游离值；令牌取值按实际绘制顺序约定，避免并列。
- **状态**：✅ 已修复（2026-09-09）——variables.css 新增 `--z-*` 阶梯（content:1 / mask:100 / child-container:200 / notification:900 / router-mask:1000 / view-overlay:2000，主题无关仅 :root 定义），4 文件 8 处手写 z-index 全部收敛为 var() 引用（common-forms.scss 4 处 mixin、MainView 2000、NotificationBell 1000→**900 有意变更**：消除并列，详情遮罩明确盖过侧边栏铃铛、AuditLogDetails 游离值 100/1 归入 mask/content）。验证：sass 编译通过、裸 z-index 残留 0、var() 引用恰 8 处、对抗审核（暗色块零冲突/无重复定义/scoped 上下文完整/测试零依赖/铃铛挂载于 AsideMenu 不在遮罩内，900<1000 语义成立）全部通过。**后续演进（同日）**：bottom-buttons 随 App 壳式布局改造改为普通流内页脚（见 C-11），`--z-sticky-bar:50` 令牌退役删除——"令牌化不是遮盖问题的解药，改布局才是"的判定落地验证。
- **优先级**：低（暂无用户可见缺陷，收敛属预防性治理）。
- **登记日期**：2026-09-09 | 二次核验修正：2026-09-09 | 来源：前端设计与质量审计核验
- **验证命令**：`rg -n "z-index" vue-assetmanagement/src --glob "*.vue" --glob "*.scss"`（预期 4 文件 8 处）

### D-7. 布尔 query 参数手写解析（跨 app 词表不一致，View 层解析）
- **判定**：**同形态解析逻辑重复 + 分层违规**，当前无用户可见缺陷（notification 侧 `is_read` 的取值集合与其前端约定一致），但存在两处实质风险。
- **发现来源**：v2.3 阶段 2 · B3 收尾（2026-10-04）。B3 原实现曾在 `asset_grouped_selector._apply_summary_filters` 手写 `str(...).strip().lower() == "true"`，与 `AssetGroupQuerySerializer` 的 DRF `BooleanField` 构成**同一参数的两套词表**（DR-1 禁止）。B3 收尾已删除该手写实现，故**本条登记的是收敛后仍存留的跨 app 同形态模式**，而非已修复项。
- **现存位置（实测 `rg -n 'lower\(\) == .true.' apps/ core/` 命中唯一 1 处）**：
  - `apps/notification/views.py:31` —— `queryset.filter(is_read=is_read.lower() == "true")`
- **两处风险**：
  1. **词表不一致**：DRF `BooleanField` 接受 `true/t/yes/y/on/1` 及其否向对应项，并对无法识别的值抛 **400 响亮失败**；手写 `== "true"` 只认 `true`，其余（如 `?is_read=1`）**静默当作 False**。同一「布尔 query 参数」语义在项目内有两套真值表。
  2. **分层违规**（后端 AGENTS §1.2）：View 层只应「接收请求、调用 Service、返回 Response」，字符串→布尔的归一化属数据校验，应在 Serializer。故 notification 该行同时是 DR-1（唯一实现）与分层铁律的偏离。
- **B3 收尾采取的收敛口径（可作为 notification 的参考范式）**：归一化唯一入口 = Serializer（`BooleanField`）；Selector/View 层**只认真 bool**，违规值以 `TypeError` 响亮失败而非静默忽略。落地于 `asset_grouped_selector._resolve_no_contract`，并以 `test_non_bool_no_contract_rejected_not_silently_ignored` 钉住。**关键取舍**：宁可抛错也不静默多返回数据——静默错答比 400 更难排查。
- **修复建议**：notification 侧新增 `NotificationQuerySerializer`（含 `is_read = BooleanField(required=False, default=None)`），View 改走 `validated_data`。⚠️ **须先确认前端 `is_read` 实际下发的字面量集合**——若前端已在发 `1`/`0`，则现实现本就是隐性 Bug（`?is_read=1` 恒返回未读），改造会**变更既有响应行为**，须按 §5.2 走审批而非当纯重构处理。
- **优先级**：低（当前无用户可见缺陷）／**风险等级**：中（词表漂移方向为「静默」，一旦前端改用 `1`/`0` 即静默错答）。
- **状态**：✅ 已核查（2026-10-13）· 低风险观察——前端 `NotificationList.vue:73` `params.is_read = filters.is_read === 'true'` 赋布尔值，axios 序列化仅产 `true`/`false`，与后端 `views.py:31` 词表一致，现实现无缺陷（Backlog P2-9 D-7 同步收口）。**重开条件**：前端改发 `1`/`0` 或其他字面量即构成隐性 Bug（`?is_read=1` 恒返回未读），须重开并按上方「修复建议」走 §5.2 审批改造
- **登记日期**：2026-10-04 | 来源：v2.3 阶段 2 · B3 收尾（§1.8 新发现义务）
- **验证命令**：`rg -n 'lower\(\) == .true.' apps/ core/`（预期收敛后仅剩 `apps/notification/views.py:31` 一处）

### D-8. 【已收口（2026-10-29）】同名权限判据双实现（菜单权限码口径 vs 层级口径，判据来源分叉）
- **判定**：**DR-4 违例 + 判据来源分叉**（非纯重复——两实现语义不同源，收敛时伴随行为订正）。
- **发现来源**：merge-audit-2026-10-27 §2.4 **M-RC-17**（R-3 后双轨面收窄至四菜单项，待确认项转正收口）。
- **原形态**：`AsideMenu.vue` 四个权限码 computed（`hasPermission(PERMISSION_CODES.*)`，读 authStore.permissions 种子态）与 `usePermission.ts:105-117` 四个同名层级判据（`isDeptManagerOrAbove`/`isAdmin‖isAuditor` 等，读 ROLE_HIERARCHY）双实现并存——菜单（码口径）与路由守卫（`guards.ts` roleWhitelist 层级口径）判据分叉：有码无级→可见被拦；有级无级→隐藏可直达。
- **收敛落地**：`AsideMenu.vue` 删四个本地 computed 与 `PERMISSION_CODES` import，解构复用 usePermission 同名判据（DR-4 单一来源）；菜单/守卫/后端 permission_classes（层级）三方同口径。**方向订正**：原建议「权限码为唯一事实来源」反转——后端无权限码校验，层级为唯一可达同口径（merge-audit §3.1.8 留痕①）。**行为变更锁定**：canViewAuditLog 在 regular_user 持 `auditlog:read` 码时由可见转隐藏（与守卫一致），spec 显式锁定防改回。
- **防回归**：`usePermission.spec.ts` 三层——四判据 × 5 角色矩阵 / 3 条「有码低角色 → false」锁定 / `?raw` 源码守卫（AsideMenu 禁 `PERMISSION_CODES` 与 `hasPermission(` 两形态，先例 GroupedAssetTable.spec.ts:25）。
- **验证**：全量 vitest **179 files / 2337 passed** exit 0（基线 2328 + 9）、vue-tsc --build 零输出、eslint / prettier / FR 护栏全过。**连带登记**：活账本 BF-163；merge-audit §3.1.8。

### D-9. 【新发现 2026-11-05】D 区编号重号 + `.section-title` 非 B-26 家族已核查（2026-12-15）
- **发现来源**：merge-audit-20261101 批次 10（M-15/M-16 销项核验触发），现场取号。
- **重号事实**（本文件历史登记存在两套编号碰撞；处理＝加后缀消歧，不重排历史，避免跨报告引用断链）：
  - D-4a（:922）repair/broken/lost/found 四端点无导出列 必 500　↔　D-4b（:965）API 详细文档双份维护；
  - D-5a（:930）out 跨部门指定使用人/保管人写侧拦截　↔　D-5b（:987）getassetbyrecordcode 路径/query 双入口。
- **`.section-title` 变体家族（2026-12-12 实测订正，B/C 已收敛，D/E 待核查；2026-12-15 复核：B/C/D 已收敛〔D 经 card-header mixin 归并，1 例外〕，E 已核查〔必要消费，维持〕）**：
  - B 家族：20px / bold / border-bottom ×3（StorageForm / AssetTypeForm / DepartmentForm）——**已收敛**（P6-3，`@mixin form-section-title` 单源，3 文件保留 `.section-title {}` 包装器 + `@include`）；
  - C 家族：16px / 600 / border-bottom 批量导入预览 ×**9**（原登记 ×6 实测订正为 ×9：4 SCSS AssetBatchImport/ContractBatchImport/OutAssetBatchImport/UserBatchImport + 5 VUE AssetTypeBatchImport/DamagedAssetBatchImport/DepartmentBatchImport/StorageBatchImport/UnregisteredAssetBatchImport；嵌于 `.preview-table` / `.preview-section`）——**已收敛**（P6-3，`@mixin batch-preview-section-title` 单源）；
  - D 家族：card-header + margin-left ×6——**核查处置完成（2026-12-15，5 归并 + 1 例外登记）**：5 文件本地块归并至 `@mixin card-header` 内 `span.section-title { margin-left: 4px; }` 单源；**ContractOfDetails.vue 例外保留本地块**（手写 header 未用 mixin，改用会视觉变化）；
  - E 家族：dashboard mixin（`_dashboard-sections.scss:20`）×2（已消费 dashboard mixin，不动；**已核查：必要消费，维持**）。
  - 全仓无 18px 变体（仅 form-container 复用面 5 文件，即 B-26；原登记「3 处」实测订正为 5——`@include form-container` 实测 5 文件）。**验证命令（2026-12-12 实测）**：`grep -rn "font-size: 18px" src`（0）；`grep -rl 'class="section-title"' src`（38 文件，原登记 30 订正）；`grep -rn "@mixin section-title" src`（定义仅 `_dashboard-sections.scss:20` 1 处）；P6-3 收敛后 `@include form-section-title`（3）/ `@include batch-preview-section-title`（9）/ 12 文件 `@use ... common-forms` 全在场（`batch4DryInvariants.spec.ts` B1-B6 护栏）。
- **命名冲突警示**：`@mixin section-title` 已被 dashboard 占用 → B-26 新 mixin 必须命名 `section-title-block`（同 `@use ... as *` 时两文件同名 mixin 静默覆盖且编译不报错）。
- **B-26 事实订正**：原「亮色两值同值 / 暗色不跟随」两条观感结论均不成立——`common-forms.scss:80-84` 实为 `var(--color-primary-lighter)` 双 stop（同值恒生效 → 亮色平涂 `#ecf5ff`，fallback `#f0f7ff`/`#e8f4ff` 永不生效）；暗色 `variables.css:131` 重定义该变量为 rgba(.1)（会跟随，只是平涂）。B-26-② 改 `var(--gradient-card-highlight)` 后：双主题均由平涂→渐变，验收=5 页双主题目视（影响面=`@include form-container` 恰 5 文件，scoped 不穿透子组件）。

### D-10. 【批次 11 登记 2026-11-05】合同付款局部映射领域归属判定——✅ 已解决（批次4b C-16 收编 statusMapping 单源）
- **位置**：`vue-assetmanagement/src/components/componentsdetails/detils/ContractPaymentRecord.vue:180-191`（局部映射两枚：statusMap 3 键 pending/approved/deleted / paymentMethodMap 4 键 bank_transfer/cash/check/other）。
- **领域归属判定**：合同付款子域自身枚举（付款状态 / 付款方式），非跨域复用面——前端当前无合同域共享 constants 落点，组件内单消费方，不构成重复。
- ~~**迁移触发条件**：出现第 2 个消费方 → 落点 `src/constants/contract.ts`（同 A-54 域常量收敛口径）。~~ **已解决（批次4b C-16 域2，2026-12-13 翻牌核验）**：两枚局部映射已物理收编至 `statusMapping.ts` 单源——付款状态映射（PAYMENT_STATUS_MAP，:252-260 区）与支付方式映射（PAYMENT_METHOD_MAP + getPaymentMethodText，:113-123，:112 注释明写「收编 ContractPaymentRecord paymentMethodMap」）；M-33 静态护栏（`ContractPaymentRecord.spec.ts:209-225`）断言源文件不含 `const statusMap`/`'pending'` 等内联字面量。触发条件前提失效：单源已存在且有护栏，未来第 2 消费方直接 import statusMapping 即可，无需迁移，新建 `src/constants/contract.ts` 反会制造 DR-1 重复。
- ~~**本批不动手**：仅登记待核查区，留待触发条件满足时按上条迁移。~~ 状态：✅ 已解决（批次4b C-16）——就地标注，不搬区不改编号（同 D-3 :1295 先例）。

### D-11. 【批次 3 登记 2026-11-09】contract/storage 全局资源读面行级权限取舍（待核查区，不动手）——✅ 已裁决：维持现状（2026-12-14）
- **背景**：merge-audit-20261107 批次 3 M-06/M-41 会话，assetmanagement 域类属性 queryset 全部清零（13→0），contract/storage 读路径已统一委托 `StorageSelector.get_all_storages()` / `ContractSelector.get_all_contracts()` 单入口。
- **取舍事实**：两域为全局共享资源（仓储 / 合同），读面不套行级 scope（全库可见）（2026-12-14 行内订正：合同侧读面已由 BF-127——后端子模块 d48b283，2026-10-21，早于本条登记日 2026-11-09——收至 system_admin；「全库可见」现仅余仓储侧）；写面权限由 `IsSystemAdmin` 等权限类承担。与员工域 B-24/A-43 行级授权不同域——员工域算"人"，contract/storage 算"物"。
- **已知敞口**：regular 用户可读全量 storage/contract 列表（含对方合同主体金额字段），是否需要按部门裁剪为产品决策，缺需求输入。（2026-12-14 行内订正：合同侧同上已收至 system_admin；仓储侧无金额字段——原「含对方合同主体金额字段」敞口对仓储不成立、对合同已收口）
- ~~**迁移触发条件**：产品确认合同/仓储需要行级可见性 → 参照 A-43 员工域行级口径在同两 Selector 内加 scope 参数（禁止 View 内联过滤，DR-3）。~~ **已裁决（2026-12-14）：不新增 scope**——四条理由：① 合同侧已收口（BF-127，后端子模块 d48b283）、仓储无金额字段，敞口无实质敏感数据；② 新增归属字段触发 CT-6 迁移＋根级审批，且归属无权威定义（Contract 无归属字段、Storage 仅可空 manager FK，storage.py:49-58 null=True）；③ 四条旁路（contract_view.py:232 getcontractByname / :242 statistics / :387 global_search 绕开 get_all_contracts 单入口 + asset_view.py:407-413 contract_by_asset 直连 FK）使 Selector 加 scope 覆盖不到读面；④ A-43 负例教训（:425：行级收窄代码必须被负例测试覆盖，正例锚定「谁能看见」不够）。
- **本批不动手**：读面查询已是 Selector 单入口，无重复实现；~~仅权限取舍待决策，故落待核查区而非修复区。~~ 状态：✅ 已裁决（2026-12-14）维持现状——就地标注，不搬区不改编号（同 D-10 :1400 先例），裁决依据见下条。
- **裁决（2026-12-14）：维持现状（不加 scope，读面保持开放＋登记豁免）**——
  - 敞口定性：仓储读面（list/retrieve/statistics）对一般登录用户开放，但 StorageSerializer 仅 7 非敏感字段（recordcode/storage_code/storage_name/storage_address/storage_type/storage_description/is_active，base_model_serializers.py:38-49），未序列化 storage_manager（Employee FK）/storage_capacity/storage_location/sort_order/version——无 PII、无金额，字典数据性质（对齐 backend-business-rules §4.2.1 #3 先例）。
  - retrieve 消费方 3 处：StorageForm.vue:147 / RecycleAssetBasicDetails.vue:181 / DamagedAssetForm.vue:371（均经 storageStore.getById→getStorageByRecordcode）；statistics 前端零消费（storage_view.py:119-129 仅 Count 聚合，可由开放 list 全量派生）——已登记 backend-business-rules §4.2.1 #10/#11 豁免（v1.31）。AssetForm.vue / UnregisteredAssetForm.vue 经 composable 仅走 getList，不构成 retrieve 消费方。
  - 合同侧金额敞口已消解：BF-127（后端子模块 d48b283，2026-10-21）将合同 5 读 action（list/retrieve/getcontractByname/statistics/global_search，contract_view.py:44-50）收至 system_admin；剩余 contract_by_asset 财务字段系 BF-170 D4/R4 拍板豁免（test_contract_brief_scope.py:105-116 断言可见资产返回财务三字段，认证＋资产行级隔离门禁仍在）。
  - O-7 归属：本条即 BF-127 O-7（Bug 活账本 :8659/:8669/:8689）之 storage 半边，本批裁决收口；asset_type 半边（asset_type_view.py:44 permission_classes 被覆写 / :77-79 自有 get_permissions 无 action_overrides，读动作回落 IsAuthenticated）仍挂 O-7 待后续批次。
  - 陈旧文档残留三处（本批不修，留后续批次，本批不动前端子仓）：vue-assetmanagement/docs/FRONTEND_API.md:143（getStorageStatistics 端点行无权限口径注记）、vue-assetmanagement/GuideDocumentation/后端API.md §6.1（仓库接口认证方式未对齐 §4.2.1 登记口径）、vue-assetmanagement/asset-management-api.json.legacy（合同/仓储旧 schema 快照，:720-723 合同 list 描述仍含金额字段且无 system_admin 口径）。

### D-12. 【批次 2 登记 2026-11-12】audit_operation 装饰器零调用点 + `asset_audit_decorator` 渠道恒 0（保留 + 补指标 + 禁按渠道名挂告警）
- **判定**：`@audit_operation` 全仓零调用点（仅 `audit.py:319` 定义 + `:328` docstring/docs 示例）；其调度失败渠道 `asset_audit_decorator` 静态可达性推断生产近似恒 0（[推测]，未运行时采样）。
- **本批处置**：保留装饰器 + 补指标（§1.2 小步，不删除）；`context="审计装饰器调度失败"`（去操作类型后缀，:350 except 对未来新增 operation_type 分支同样生效）。
- **禁止事项**：告警规则**不得**按 `{channel="asset_audit_decorator"}` 过滤订阅（恒 0 面板无意义且掩盖聚合告警）；只订阅聚合式 `increase(asset_mgmt_audit_write_failed_total[5m]) > 0`（SOP §3.3 已同步）。
- **关联**：B-38 / D-14 / BF-189；backend-business-rules §5.2。

### D-13. 【批次 2 登记 2026-11-12】DB 探测 AR-3 未收口 + 编排侧 urlopen() 无 timeout + REDIS_URL dev 空值存量行为（另立批次）——✅ 已收口（2026-11-26，零 Bug 收口 A3，后端 48d9aaf）
- **判定**：① DB 探测（`SELECT 1`）无语句级超时——PostgreSQL 会话级 timeout 会污染连接池，须用 `statement_timeout` 会话内单点设置，本批不收口；② compose healthcheck 探测 `urllib.request.urlopen('http://localhost:8000/health/')` 无 timeout 参数（`docker-compose.yml:54`），依赖 urllib 默认全局超时；③ `REDIS_URL` 在真实 dev/test 未注入时为空串 → `redis.Redis.from_url("")` 抛错 → 探针恒 unhealthy，属存量行为本批不收口（`production.py:117` fail-closed 与响应体均不动）。
- **同型 AR-3 疑点归档**：与 M-04（Redis 探测超时/重试）同族；本批已收口 Redis 侧（配置化 + 编排层重试豁免），DB 侧与编排侧留待另批。
- **收口注记（2026-11-26 零 Bug 收口 A3，后端 48d9aaf；上方判定段"本批不收口"为批次 2 登记史实保留不改写）**：① `health_probe.py:32-39` PG 分支 `set_config('statement_timeout', %s, true)` 会话级兜底（第三参 true = 仅当前事务，不污染连接池；受 `settings.HEALTH_DB_STATEMENT_TIMEOUT_MS > 0` 门控）；② `docker-compose.yml:56` healthcheck `urlopen(..., timeout=3)` 已补超时参数；③ `production.py:115-117` 空 REDIS_URL fail-closed（`raise ImproperlyConfigured`）已文档化——health_probe 注释同步明写"探针 unhealthy 属本地 fail-closed 预期，非缺陷"；另 check_deploy_invariants 规则⑤文本护栏防回潮（v2.9.72 已登记）。
- **验证命令（2026-11-26 整组替换；原"statement_timeout 预期 0 命中"收口后失效不得保留）**：`rg -n "statement_timeout" asset_management_backend/core/health_probe.py`（预期 2 命中：注释行 + set_config 执行行）；`rg -n "urlopen\(.*timeout=3" asset_management_backend/docker-compose.yml`（预期 1 命中）；`rg -n "REDIS_URL|ImproperlyConfigured" asset_management_backend/config/settings/production.py`（含 :117 fail-closed 行）。
- **关联**：D-12 / B-38 / BF-189；backend-business-rules §5.2。

### D-14. 【范围外发现 2026-11-12】审计链三处同型异常泄露面（✅ 已收敛：泄露面 BF-208 收口，B-38 子项 BF-227 收口，2026-12-12）
- **判定**：`apps/assetmanagement/audit.py:81`（AuditContext.__exit__ 业务异常，f-string 含 exc_val + exc_info）、`:105`（_safe_log 写失败，f"日志记录失败: {e}" + exc_info，M-01 同链路）、`core/audit_service.py:70`（通用审计写库失败，f"通用审计日志记录失败: {e}" + exc_info）三处与本批 M-03 修复的 `config/urls.py:121,133` 同型：异常对象与完整 traceback 经 StructuredJSONFormatter 的 exception 字段落盘，存在 DB/Redis 连接串与凭据泄露面（OC-3/SC-1）。
- **本批不修依据（范围纪律）**：① `audit.py:105` / `audit_service.py:70` 的文案前缀被既有 `core/tests/test_audit_write_failure.py`、`core/tests/test_batch_d_fixes.py:63` 等断言依赖，改动会牵动既有测试并扩大回归面；② `audit.py:81` 属业务异常上下文，非 M-01~M-04 的审计写入失败路径；③ 本批仅新增路径执行「禁 str(exc)/exc_info」纪律，存量点不动。
- **收敛计划**：与 B-38 子项「既有 4 处内联计数待阶段 B 收敛」一并迁移到 `core/audit_failure.record_audit_failure()` 单实现（DR-1 完整收口），届时同步改写上述文案断言。
- **验证命令**：`rg -n "exc_info=True|logger.exception" asset_management_backend/apps/assetmanagement/audit.py asset_management_backend/core/audit_service.py`（BF-208 收口后预期 0 命中——原「仍命中 3 处」为范围外登记态表述，2026-11-25 已翻归零；B-38 子项内联计数收口见 BF-227）。
- **关联**：B-38 / D-12 / D-13 / BF-189 / BF-208（泄露面收口）/ BF-227（子项收口）；M-03 同族。

### D-15. 【已知发现 2026-11-24】前端回调式 validate 内层提交守卫缺口（13 处，本批不修，后续单独立项）——✅ 已收口（2026-11-26，前端 69505d6）
- **判定**：重复面/提交防重一致性风险，非当前批次射程。Element Plus `formRef.validate(callback)` 形态全仓 15 处；`AssetForm.vue:350` 早已具备内层 `if (submitting.value) return` 守卫，批次 0 本批补 `ContractPaymentRecord.vue:233` 后为 2 处；余 **13 处**缺内层守卫。顶层 handler 首行放置无法封住 validate 异步回调排队窗口（T0/T1 双点击均见 `submitting=false`），必须与置位紧邻置于回调内（JS 单线程下检查→置位无 await，不可插入）。
- **位置（13 处，按杠杆排序）**：`useAssetOperationForm.ts:108`（经 8 个资产操作页间接触发，最高杠杆）；`RoleManage.vue:238`；`AuthUserManage.vue:288`；`AssetTypeDetails.vue:321`；`DepartmentForm.vue:180`；`DamagedAssetForm.vue:438`；`ContractForm.vue:435`；`AssetTypeForm.vue:168`；`StorageForm.vue:169`；`RecycleAssetForm.vue:339`；`OutAssetForm.vue:440`；`HardDiskSNForm.vue:398`；`UnregisteredAssetForm.vue:422`。
- **本批不修依据（范围纪律）**：A+ 射程仅含付款端点防重口径固化与报废白名单收敛；13 处跨全部表单提交语义，统一硬化须单独立项并配套全量组件测试，避免范围蔓延。
- **修复方向**：后续立 M-FE-xx，逐处内层插入 `if (submitting.value) return`（逐字对齐 `AssetForm.vue:350`，置于 `if (!valid) return` 之后、`submitting.value = true` 之前）；禁止改用顶层 handler 首行形态（会在仓库形成第二种写法，且需额外复位逻辑）。
- **验证命令（旧组已被下方 2026-12-17 核验组替代，史实保留）**：`rg "\.validate\((async )?\(?valid" vue-assetmanagement/src` → 15 命中；`rg "if \(submitting\.value\) return" vue-assetmanagement/src` → 本批后 2 命中、统一硬化后应为 15 命中。
- **收口注记（2026-11-26 前端 69505d6 统一硬化，2026-12-17 翻牌核验；上方"13 处缺口"为批次 0 登记史实保留不回写）**：15 处回调式 validate 均已具备内层提交守卫（回调内首个 await 前同步守卫+置位，`submittingLocal` 紧贴 try 防提前 return 跳过 finally 锁死表单）；全仓守卫共 **17 处**，形态分解：`submitting.value` 8 / `submittingLocal.value` 8 / `submitState.submitting.value` 1（RecycleAssetForm.vue:355，Recycle 复用 submitState 零新 ref）；回调之外的 2 处为 `ChangePasswordDialog.vue:110` 与 `AssetTypeDetails.vue:353`（第二提交面，与主提交 handler 共享同一 submitting ref）；AssetTypeDetails.submit.spec 双提交面同 tick 并发双击各仅 1 次锁定。
- **验证命令（2026-12-17 核验组，2026-12-17 实测）**：`rg -n "if \(.*submitting.*\.value.*\) return" vue-assetmanagement/src --glob "*.vue" --glob "*.ts"`（预期 17）；`rg -n "if \(submitting\.value\) return" ...`（预期 8）；`rg -n "if \(submittingLocal\.value\) return" ...`（预期 8）；`rg -n "submitState\.submitting\.value.*return" ...`（预期 1 守卫行；裸匹配 `submitState\.submitting\.value` 为 3 行——含 :102/:145 两处模板 :loading 绑定，判守卫须带 return 尾）。
- **关联**：批次 0 A+ / M-CONC-03 / M-FE-03；`AssetForm.vue:350` 为既有范式锚点；收口提交 vue-assetmanagement 69505d6（2026-11-26）。

---

### D-16. 【阶段6 R3 登记 2026-12-12】BaseModel.delete() update_fields 固定列表技术债——✅ 已关闭（写集固化为封闭不变量，2026-12-16）
- **状态**：✅ 已关闭 | 关闭日期：2026-12-16 | 收口方式：反转为"软删写集是封闭不变量"并用护栏固化（非"触发时人工扩展列表"）
- **判定（历史，2026-12-12）**：维护风险（非当前缺陷）。`core/models.py` 的 `delete()` 方法 `update_fields` 为硬编码固定列表。**当前行为正确，真正缺陷是"人工同步扩展"无机制保证被执行、无机制检测漏做——属"假债务"。**
- **收口定性**：固定列表不是待扩展的清单，而是**必须封闭的写集**。收口 = 把该不变量从"人记忆"变成"代码常量 + 自动护栏 + 回归测试 + 账本翻牌"。
- **落地（2026-12-16）**：
  - **单一真源**：`core/models.py` 模块级 `SOFT_DELETE_UPDATE_FIELDS: Final[tuple[str, ...]] = ("is_deleted", "updated_at")`，三诫 docstring（封闭写集 / 禁 is_active / 合法变更走 §5.2 审批并同步护栏·测试·账本）；`delete()` 改引常量（`update_fields=list(SOFT_DELETE_UPDATE_FIELDS)`），新增 `# [HALT]` 软删除统一写集注释。
  - **重复实现收敛（DR-1）**：`asset_lifecycle_mixin.py` 四处（delete_repair/broken/lost/found_asset）由"本地 `is_deleted=True` 赋值 + 裸 `save(update_fields=[...])`"收敛为 `obj.delete()`，行为逐字节等价（同一赋值 + 同一写集 + using=None）；全仓 `save(update_fields=[...is_deleted...])` 字面量由 5 份归零。
  - **护栏**：`scripts/check_soft_delete_invariants.py`（A1 封闭性 / A2 显式红线 fail-closed / B 单一真源 AST 结构白名单 / C is_active 正交红线 / D 覆写探测 / G-0 fail-closed 复用 line_metrics 单源），ci.yml:backend-lint 直跑 step + check_ci_orchestration 断言五第 6 真仓绿锚固化（`scripts/tests/test_soft_delete_invariants.py`）。
  - **回归测试**：`core/tests/test_soft_delete_write_set.py`（写集精确性 / is_active 参数化四模型 / 常量封闭性 / T6 `apps.get_models()` 枚举守卫）+ `test_asset_version_lock.py:71` 扩断言（软删后业务字段/is_active/version 库值不变）。双红链各自取证（Django 侧 + 护栏侧）。
- **禁止项（红线，永久）**：不得追加 `is_active`（`is_active` 为独立业务开关，与 `is_deleted` 软删除语义正交；混用会翻转业务状态，违反单一职责）。护栏 A2 fail-closed 固化此红线。
- **验证命令（2026-12-16 整组替换；原 `rg -n "update_fields=\[\"is_deleted\"" core/models.py` 在收敛后归零失效，不得保留）**：
  - 护栏直跑：`python scripts/check_soft_delete_invariants.py`（预期 exit 0）
  - 双红链回归：`python -m pytest asset_management_backend/core/tests/test_soft_delete_write_set.py asset_management_backend/apps/assetmanagement/tests/test_asset_version_lock.py --ds=config.settings.test -q`（预期全绿）
  - 常量单源：`grep -c "SOFT_DELETE_UPDATE_FIELDS" asset_management_backend/core/models.py`（预期 **2**：定义行 + delete() 引用行；docstring 刻意不重复标识符名保证稳定，落笔前实跑以实际值入账）
  - 字面量回潮：`grep -rnE 'update_fields\s*=\s*\[[^]]*"is_deleted"' asset_management_backend --include="*.py"`（预期 **0**；tests/migrations 由护栏 is_test/is_migration 排除，此处手工核 production 源）
  - 覆写面：`grep -rn "def delete(self" asset_management_backend --include="*.py"`（预期 **3**：BaseModel + AuditLog + AssetOperationLog；后两者继承 models.Model 非 BaseModel 链）
- **四条已知边界（留痕，防后人误读）**：
  - ① 种子命令 `seed_grouped_assets.py:300` 批量 `.update(is_deleted=True)`——dev/ops 专用、刻意不刷 updated_at，登记豁免、护栏不拦。
  - ② `role_service.py:170`（UserRole）/`:225`（RolePermission，带 [HALT] C1 理由：唯一约束覆盖软删行）为 queryset 级**物理删除**（走 SQL，绕过 BaseModel.delete()）——语义不属软删写集不变量，护栏不拦，登记为已知边界。
  - ③ `AssetStateLog` docstring 声称"不可删"但继承软删——既有边界，不在本批范围。
  - ④ **封闭写集 ≠ 全写路径封闭**：护栏只覆盖实例 `save()` 路径，`objects.filter(...).update(is_deleted=True)` / `bulk_update(..., ["is_deleted"])` 不在规则 B/C 范围（当前生产仅种子命令 1 处）——防后人误读护栏覆盖面。
- **触发条件重写（2026-12-16）**：旧"子类新增字段 → 人工扩展列表"作废。新"子类新增字段 → **不扩展软删写集**；验收动作 = 跑护栏 + 跑 T6 枚举守卫，确认新字段未进写集、delete() 未新增覆写。仅当出现'该字段必须在软删时落库'这一新业务诉求，才走 §5.2 审批并同步常量、测试、护栏、账本。"——"人工同步"从"必做但不可验证"变为"发生变更时的可验证门禁"。
- **未来护栏候选（登记不实施）**：静态护栏 backend test 化（换取 mutmut 可见性）；`bulk_update(..., ["is_deleted"])` / `update(is_deleted=...)`（seed 外）规则（当前 0 命中）。
- **关联**：阶段6 R3 / `core/models.py` delete() / `BaseModel.save()` recordcode 重试路径 / 护栏 `scripts/check_soft_delete_invariants.py` / 变更记录 v2.9.84。

---

## B-19. 【执行顺序清单】Bug 修复优先级排序（按复杂度分级）

> **登记日期**：2026-09-09 | **来源**：用户提供的 Bug 修复顺序清单（按复杂度分级）
> **判定**：执行路线图，非独立 Bug 条目。各条目已在 A/B/C/D 区登记，此处仅标注执行顺序与前置条件。

### 优先级一：低复杂度（单人单文件，≤30 分钟，无契约风险）— 两项均已闭环（2026-09-09），无需 PR

- **D-3 ✅ 已修复（2026-09-09）**：`vite.config.ts` L93-115 visualizer/compression 注释态配置块（死配置，误导维护者）
  - ~~修复建议：直接删除 3 个注释块（git 历史可追溯），删后跑一次 `vite build`~~ 已实施——删除整块注释态副本；注意在用 production 块仍引用 `rollup-plugin-visualizer`/`vite-plugin-compression` 导入，**导入必须保留**（曾误删后立即恢复，已复核）
  - 状态：✅ 已修复（2026-09-09，变更日志 v2.9.6）——明细见 D 区主条目（:1295），主条目已自标已修复，本排期块翻牌即闭合
- **B-13 ✅ 已修复（2026-09-09）**：`UserBatchImport.vue:300` 第 9 处内联 ExcelJS 模板导出
  - ~~修复建议：前置将 `userBatchImport.config.ts:260` 的 `排序: 100` 数值改字符串；然后换 `downloadExcelTemplate`、删 `import ExcelJS`~~ 已实施——String() 前置已被类型拓宽取代：`templateExport.ts` `TemplateCellValue = string | number`，非字符串单元格（排序: 100）原样直通，无需数据规范化
  - 状态：✅ 已修复（2026-09-09，变更日志 v2.9.6）——明细见 B 区主条目（:571），主条目已自标已修复，本排期块翻牌即闭合
  - ~~**两者都碰批导入域，互不冲突，合并为一个小 PR 一次清掉**~~ 两项均已闭环（2026-09-09），无需 PR

### 优先级二：中复杂度（跨文件/需设计，需排期）

- **面包屑 UI**：✅ 已完成（2026-09-09，commits `466d683` UI + `43fb2d8` 字典漂移根治 + `40816d1` 菜单文案对齐）——`AppBreadcrumb.vue` 已建（消费 appStore.breadcrumbs + usePageHeader 共享 computed），generateBreadcrumbs 改从 route.matched meta 派生（routeMap 字典删除，新增路由自动生效），菜单/页头/面包屑三处文案已统一
  - ~~修复建议：新建全局 `AppBreadcrumb.vue` 消费 `appStore.breadcrumbs`，挂 `MainView` 页头下方~~ 已实施并验证（4 用例 spec + 全量 1456 通过）
- **C-10 专项（第一阶段）**：✅ 已完成（2026-09-10，commits `eb73f17`/`03f5630`；MainView 残余随批次 A1 `06653d6` 令牌化收口）——63 处 `!important` 覆盖战争已消解，`--table-*` 令牌单源落地，mixin 已全量落地（13 详情页均 `@include table-container`）
  - 分布（历史基线，2026-09-09 审计快照）：6 个详情页样式文件各 8 处（48）+ `CommonList.vue` 8 + `common-forms.scss` 6 + `MainView.vue` 1
  - ~~修复建议：先消解 `common-forms.scss` 6 处与 `CommonList` `:deep` 的冗余（确定单一事实层），再从 6 个详情页中选 2 个试点换共享 mixin；每批需样式回归（明/暗双主题）~~ 已实施：63→0，mixin 全量落地，6 变量覆盖页外层令牌覆盖
  - 风险：已消解。批次 7（2026-12-14，C 诊断模式）初判 mixin 内层 th/td/tr 无 `:deep` 致 6 覆盖页运行时死规则，**运行时裁决推翻该初判**——走查实测（report.json + EP 默认 left=0 vs :root 默认 left=12px 双基线对照）证明 `--table-*` 变量经 `.table-container` 根覆盖块跨 scoped 边界继承至内层 th/td **真实生效**（padding/word-break 收口有效，C-10 无需 A/B 修复）；唯一真实缺口 `rowHoverBg`（tr:hover 背景未应用覆盖值，三页含 baseline 一致 diff）归独立小批评估。详见 `docs/compose/reports/batch7/walkthrough/TABLE-DIAGNOSTIC-REPORT.md`

### 优先级三：高复杂度 / 需单独评估确认（动契约或架构，未获批不动）

- **D-1 ✅ 已关闭（2026-09-10）**：`unregisteredasset` 手写 `batch_create` 已收敛至 `batch_execute`
  - 结果：core `batch_mixins.py` 补齐 DRF `ValidationError` 分支；新增 Service 方法；View 收缩；Service 内 pop `row_number` 保契约逐字节一致（test_b5 断言零改动）
  - 回归：unregisteredasset 76 passed + 全部消费方 694 passed + 护栏 PASS + Service 覆盖率 90.48%
  - 明细见 D 区条目
- **D-4 ✅ 已关闭（2026-09-10，方案 B）**：API 详细文档双份维护
  - 裁定：后端 `docs/API详细文档0608.md` 为唯一事实源（随 OpenAPI 契约快照），前端副本已删除；4 份「同名不同物」文档加 `FRONTEND_` 前缀去歧义
  - 验证：全仓 `API详细文档*` 仅 1 命中且在后端侧（2026-09-29 实测）；`docs/README.md` 文档索引段指向后端
  - 明细见 D 区条目 + 变更日志 v2.9.16
- **D-5 ✅ 已关闭（2026-09-10 修复；批次 2-1 复核零代码残留）**：后端 `getassetbyrecordcode` 纯路径调用必 400（路径参数被 L184 query 读取遮蔽）
  - 证据：你已决策 Q4=a：只登记不动后端，等后端排期；且前端 0 调用方、无实际影响面
  - 修复建议（供后端排期）：后端改为优先路径参数、query 兜底；补纯路径集成测试
  - 风险：低（无前端影响面）
  - **状态：✅ 已关闭（2026-09-10 已修复，Q4=a 冻结经用户解除）——批次 2-1 复核零代码残留**：`asset_view.py:207-208` 已路径优先+query 兜底；`test_asset_view_api.py` 纯路径用例 `test_get_asset_by_recordcode_path_only` 在场；明细见 D 区 :1311-1319 主条目（:1317 已 ✅，本排期块翻牌即闭合两处矛盾）。验证：`pytest apps/assetmanagement/tests/test_asset_view_api.py::TestAssetViewSet::test_get_asset_by_recordcode_path_only -q`（passed）
- **路由直连 API ✅ 已关闭（2026-09-22，FE-01 全部迁移完成）**：39 个 `.vue` 直接 `import @/api/*` 绕过 Pinia Store
  - 原始判定：45 行 import / 39 唯一文件 = 24 components + 15 views；其中 3 文件属 infra 导入（BasicAssetDetails→`@/api/config`、ScanAssetView→`@/api/request`、AssetBatchImport→`@/api/index`）
  - 关闭依据：本条目自定义的关闭条件为「`legacy-direct-api-files` 清单清空即关闭」。`eslint.config.ts:109` 记「FE-01 全部迁移完成，`legacy-direct-api-files` 豁免清单已清空并移除」，条件已满足
  - 验证：`rg -c "@/api/" src --glob "*.vue"` → 0 命中（2026-09-29 实测）；`app/store-layer-no-direct-api` 规则保留在 `eslint.config.ts`，作为防回退的长期护栏（约束新代码，不依赖豁免清单）
  - 风险：已消解。原「专项评估批准」前置条件作废——迁移已由 FE-01 批次实际完成，无需再走独立评估

### 冻结项（用户已决策不重构，列出仅为完整性）

- **C-5**（双标题结构）、**C-6**（列表页骨架无底座）、**C-7**（form-actions 浮层模式）、**C-4** 的 `.upload-tip` 8 处——均为 09-08 决策“仅登记不重构”，除非未来 `ListPageShell` 底座立项。

### 建议执行顺序

> 1. ~~**两个小活合并一个 PR**（D-3 + B-13，随时可做）~~ 两项均已闭环（2026-09-09，D-3 见 D 区 :1295 / B-13 见 B 区 :571），无需 PR
> 2. **面包屑 UI**（独立小特性，纯新增组件）
> 3. ~~**C-10 试点**（需专项排期，明/暗双主题回归）~~ ✅ 已收口（2026-09-10 消解 + 批次 7 诊断，明/暗双主题走查已排）
> 4. **四项待逐一拍板**（D-1 最急，因其证据链最弱，先 diff 再决策）

---

## 附：回归护栏（可验证不变量）

由 `scripts/check_duplicate_invariants.py` 守护，CI job `duplicate-guard.yml` 触发：

| ID | 不变量 | 守护方式 |
|:--|:--|:--|
| G-0 | 护栏自身不得静默跳过（解码失败/语法错误 fail-closed） | `check_duplicate_invariants.py` `_source()`/`_iter_ast_trees()`：零字节文件跳过（合法空文件），非空解码失败或 `ast.parse` SyntaxError → BLOCKING（G-0）；BOM/不可解码文件不得绕过 G-1~G-8（B-31 缺陷族，2026-11-07） |
| G-1 | 已关闭模式的函数名不得复现 | 关键词黑名单（validate_asset_status、filter_assets、AssetQueryManager 等）全仓 grep |
| G-2 | 操作日志查询唯一实现 | `operation_log_service.py` 必须 import `OperationLogSelector`，且 `AssetOperationLogManager` 不得重新出现 |
| G-3 | 前端资产状态映射单一来源 | `Format.ts` 不得包含资产状态标签字面量表（已改为派生）；`statusMapping.ts` 为唯一字面量来源 |
| G-4 | 新错误码无需注册 | 服务层 `error_code` 字符串独立于 `BusinessCode`，仅用于批量操作 `fail_items` 日志，不进入响应体 `code` 字段，无需注册 |
| G-5 | 影子死文件不得复现 | 包（含 `__init__.py`）与同级同名 `.py` 不得并存（包优先解析使 `.py` 成死代码），`apps/` 全递归扫描 |
| G-6 | 手写端点表/端点路径不得与 schema 基线分叉 | `scripts/check_api_doc_consistency.py`（**独立脚本**，CI job `ci.yml::api-doc-guard`）：V-1 路径须带 `/api/v1`、V-2 路径须逐字命中 `api-schema-baseline.json`、V-3 禁止「方法\|URL」端点清单表回归、V-4 请求参数表不得重复 schema 列；先跑 `--self-test` 证明规则自身会红 |
| G-7 | 字段/枚举层不得手写漂移 | `scripts/generate_api_field_reference.py --check`（CI job `ci.yml::api-doc-generate`）：枚举表须逐字等于 Django `choices`（值+中文标签）、表头字段名须命中真实 choices 字段、参数表字段集须与 `api-schema-baseline.json` 对账（`文档缺字段`/`文档多字段`）；**不校验说明列**（人工维护）；`--write` 为写作工具只写可解析部分，`--check` 才 fail-closed |
| G-8 | role/employee_status 枚举字面量不得回潮 | `check_g8_enum_literals_absent()`：AST 收窄仅两类节点（关键字实参 `role=<str>`/`employee_status=<str>` + 赋值/注解赋值右值为字面量），白名单 = {dept_manager, active, left, retirement}；范围 = apps/**.py，migrations/（CT-6）与 tests/ 范围外（v3.7.4 登记，M-08 收编；本行补录系表内遗漏，AGENTS §1.8 早已收录 G-8） |
| G-9 | 批删 service 的 user 必须 kw-only 必填 | `check_g9_batch_delete_user_kwonly_required()`：user 落在位置参数形态即红，落在 kw-only 但带默认值（可选形态）即红，`user` 缺失不判红（交 G-6 判红）；范围谓词与 AST 遍历抽为 `_iter_service_batch_delete_defs()` 供 G-6/G-9 共用（DR-1），豁免名单复用 `G6_G7_EXEMPT` 单源；B-47 收口纪律回归拦截（v3.8.0 登记，A-52 先例 + B-47 收口；本行系表内补录，AGENTS §1.8 同批收录 G-9） |

> **编号冲突提示（2026-12-18 登记）**：本表内的 **G-6 / G-7 与 `check_duplicate_invariants.py` 脚本内的 G-6 / G-7 不是同一组不变量**——表内 G-6/G-7 实为 API 文档护栏（`check_api_doc_consistency.py` 手写端点表防分叉、`generate_api_field_reference.py` 字段/枚举层防手写漂移），而脚本内 G-6/G-7 为**重复代码治理**语义的批量删除护栏（service 层批删必须携带 user / view 层批删必须接线 `batch_delete_passes_user = True`）。**重复代码语义的 G-6 / G-7 登记位置见 A-51**（账本 A 区，2026-11-01 随 G-6/G-7 落地同批登记），根级 AGENTS.md §1.8 与 v3.7.3 变更日志所述亦为后者；本表 G-6/G-7 两行自 v2.9.x 起沿用 API 文档语义，本次仅作提示，不回溯改写历史行。
> G-4 为提示型检查：`error_code` 字符串仅用于 `fail_items` 日志，前端不消费，无需与 `BusinessCode` 对齐。
> **2026-10-13 订正**：G-4 为**定性结论而非可执行检查**——护栏 `check_duplicate_invariants.py` 无 G-4 实现函数（语义级检查不可自动化，账本 `:1700` 已留痕）；根级 AGENTS.md §1.8 同步由「G-4 仅报告」订正为「已定案无需注册，护栏不实现自动化」（v3.7.1）。
> G-6 守护的是**双源**（人工端点副本 vs 自动生成 schema），与 G-1~G-5 的重复实现治理同源，
> 故同表登记；但实现与 CI 归属不同（`ci.yml` 而非 `duplicate-guard.yml`），不可混为一谈。

## 变更记录
- **v2.9.90 (2026-12-18)**：**批次 4 表格样式专项两点收口（C-24 登记）——mixin th/td 死规则统一化（G1-1）+ 暗色整表白底行底桥接（G2-4 案 B / G2-2）**——收口 C-22 批次 9「另批边界」点名两点（用户批 0-4 拍板）。**G1-1**：删 `common-forms.scss` 原 :375-389 内层 `.el-table__header-wrapper th` / `.el-table__body-wrapper td` 死规则（scoped 编译后 scope id 落 EP 内部元素永不匹配；16 @include 页与 31 直渲染页交集为空，删除零视觉变化），否决统一 `:deep` 化扩散（F12 + 批次 9 方案 A 四硬伤 + DR-2 31 份复制）；th/td padding/word-break/header-bg 唯一生效源 = CommonList `:deep`（:427-440）+ `--table-*` 变量跨 scoped 继承。**G2-4 案 B**：暗色整表白底根因 = 项目暗色块未覆盖 `--el-fill-color-blank`（EP 亮色 #fff）且 EP 官方暗色 css-vars 未加载（main.ts 仅引亮色）→ 桥行底进 `--table-*` 体系（不覆盖 EP 全局 blank，G2-3 波及面锁表格）——`variables.css` :root 增 `--table-tr-bg: var(--el-fill-color-blank)`（亮色 #fff 零回归）+ html.dark 增 `--table-tr-bg: #1d1e1f`，`element-variables.scss` 追加 `body .el-table { --el-table-tr-bg-color / --el-table-bg-color: var(--table-tr-bg, var(--el-fill-color-blank)); }`（与批次 9 hover 桥同构）。**G2-2 色阶定稿（先算对比度再落色，WCAG 公式）**：暗色 hover 实际 = #2b2b2c（项目暗色块 :279 覆盖 `--el-fill-color-light`，非 EP 官方 #262727）；暗色行底 #1d1e1f vs hover 对比度 **1.180:1**（对标亮色 #fff vs #f5f7fa = 1.073:1 微差量级，hover 方向与亮色一致：暗行底 + 略亮 hover，杜绝「深色块压深行」）；文本可读性 #1d1e1f vs text-regular #cfd3dc = 11.13:1（远超 AA）。**代码落地（子模块 vue-assetmanagement，4 文件）**：common-forms.scss 删死规则 / element-variables.scss 行底桥 / variables.css 亮暗 `--table-tr-bg` 派生 / tableTokens.spec.ts 扩 E-6 + E-1/E-2 口径重定。**护栏（tableTokens.spec.ts，20 用例）**：新增 E-6（G1-1 死规则清零 + G2-4 行底桥接单源 + G2-5 暗色派生恰一次 + G2-3 blank 零定义防回潮）；E-1 `TABLE_TOKENS` 扩 `--table-tr-bg`（8→9）+ 暗色块放行 `--table-tr-bg` 一处主题派生（非第二真源）；E-2 三维度随 G1-1 重定（mixin 仅余 `--table-layout`、th/td 六令牌 + width 唯一源 CommonList、hover/tr-bg 仅桥接、body-padding 唯一源 CommonList 6px 8px——2026-12-14 入账的「mixin 12px / CommonList 6px 有意差异」随死规则删除消解）；:281/:317 两条「th/td 归另批不锁」陈旧注释同步改写。**先红后绿（实测）**：E-6 七条样式未改前全红（7 failed/13 passed）→ 落地 + 口径重定后 20/20 绿。**验证（2026-12-18，产物级口径，沿用批次 9 降级声明）**：`npx vitest run src/styles/__tests__/tableTokens.spec.ts`（20 passed）；全量 `test:coverage` 303 文件 / 3249 passed 零 threshold 违规；type-check / lint:ci / format:check / build 全 exit 0；产物级 `dist/assets/css/index-*.css` 直证——桥接 `el-table-tr-bg-color` + `el-table-bg-color` 各 1、:root `--table-tr-bg:var(--el-fill-color-blank)` 1、html.dark `--table-tr-bg:#1d1e1f` 1、mixin 死规则 0 残留。**运行时验证移交声明（诚实标注）**：明暗双主题全量视觉走查 + 真实 hover 读数复跑移交本地全栈环境（本环境无浏览器 e2e、无 docker、happy-dom 仅 DOM 仿真无真实排版，不可执行、不伪造）；对比度经 WCAG 公式计算定稿，产物级桥接/派生/清零已直证。**§1.8 核查**：无新增重复模式入账——行底桥与批次 9 hover 桥同构复用（DR-1 正向收敛）、`--table-tr-bg` 令牌单源、blank 项目侧零定义（G2-3 防回潮）；`python scripts/check_duplicate_invariants.py` 未改动护栏面（零 G 护栏文件改动）。**关联**：C-24（登记条目）、C-22（批次 9 hover 桥先例 + 另批边界来源）、C-10（变量覆盖体系）、遗留问题清单20261217.md 批 4；DR-1/DR-2/DR-5；F12/E-3。零后端改动、零迁移、跨端契约不动。
- **v2.9.89 (2026-12-18)**：**G-9 护栏上线（批删 service 的 user 必须 kw-only 必填）**——新增回归护栏 G-9（`check_g9_batch_delete_user_kwonly_required()`）：位置参数形态红、kw-only 带默认值红、`user` 缺失不判红（交 G-6）；范围谓词与 AST 遍历抽为 `_iter_service_batch_delete_defs()` 供 G-6/G-9 共用（DR-1），豁免名单复用 `G6_G7_EXEMPT` 单源，G-6 的 `user` 检测同步补齐 `posonlyargs`；护栏自测 +4 用例（单文件 33→37、scripts/tests 243→247）；根级 AGENTS.md §1.8 枚举与阻断范围更新（v3.8.0）、ci.yml 护栏自测注释同步；附表新增 G-9 行 + **编号冲突提示**（表内 G-6/G-7 实为 API 文档护栏，与脚本内重复代码语义 G-6/G-7 不同号，重复代码语义登记位置见 A-51）；B-47 条目 G-9 段翻牌 + **规范缺口登记**（签名纪律待补入 `backend-business-rules.md`——B14 仅规定运行时逐条校验行为、未规定签名形式）。证据链：真仓 G-9 谓词实测 8 合规 / 5 豁免 / 0 红 / 0 缺 user；变异敏感性直证（改真仓一处签名 → 判红 → 还原即绿）。§5.4 判定：不触发沙盒期（落地前实测真仓 0 违规，属护栏覆盖面扩展而非红线收紧，依 v3.5.1/v3.7.3/v3.7.4 先例）；§5.2 审批依据：2026-12-18 用户结构化拍板「路径 A」。零业务代码改动、零迁移、跨端契约不动。
- **v2.9.88 (2026-12-18)**：**B-47 批删签名收口批次（4 处 `batch_delete_*` 的 user 改 kw-only 必填）**——本条为版本戳补录：账本版本戳于 2026-12-18 随 B-47 收口批次提至 v2.9.88，但当时未追加对应变更记录条目（版本戳与变更记录脱节，AGENTS.md v3.7.7 条目已记载同类「头部版本漂移」先例，本次一并补齐）。本版本内容 = B-47 批次全部落地（4 处签名改 `*, user: Any` kw-only 必填 + 13 处测试直调点中 8 处补 `user=full_scope_user` + unregistered 跳过分支收敛 + 新增红测 `test_batch_delete_user_signature_closure.py` 16 用例先红后绿），详见 B-47 条目「修复内容」段与镜像登记 BF-232。
- **v2.9.87 (2026-12-17)**：D-13 / D-15 / C-16 收口翻牌与 §1.8 留痕订正（纯文档批，零代码、零测试/门禁变更，§5.4 不触发沙盒期——沿用 v2.9.77/81 纯文档批惯例）——**翻牌三处（条目正文历史段一律保留不改写，仅标题追加 ✅ 与追加收口注记）**：① **D-13**（:1476）标题追加「✅ 已收口（2026-11-26，零 Bug 收口 A3，后端 48d9aaf）」+ 收口注记三条证据（health_probe.py:32-39 PG 分支 set_config('statement_timeout', %s, true) 会话级兜底 / docker-compose.yml:56 urlopen timeout=3 / production.py:115-117 空 REDIS_URL fail-closed 文档化，另 check_deploy_invariants 规则⑤文本护栏防回潮 v2.9.72 已登记）+ 验证命令整组替换三条（原「statement_timeout 预期 0 命中」收口后失效不得保留，对齐 D-16 v2.9.84 整组替换先例）；② **D-15**（:1489）标题追加「✅ 已收口（2026-11-26，前端 69505d6）」+ 收口注记（15 处回调式 validate 全部具备内层守卫；全仓守卫 17 处形态分解 submitting.value 8 / submittingLocal.value 8 / submitState.submitting.value 1〔RecycleAssetForm.vue:355〕；回调外 2 处 ChangePasswordDialog.vue:110 / AssetTypeDetails.vue:353 第二提交面；历史「13 处缺口」保留不回写）+ 核验组验证命令四条（2026-12-17 实测 17/8/8/1；submitState 注明裸匹配 3 行含模板 :loading 绑定，判守卫须带 return 尾）；③ **C-16**（:972）就地补状态行「✅ 已收口（批次 4b，2026-12-13 翻牌核验）」不搬区不改编号（同 C-22 :1036 / D-10 :1451 先例）+ 收口证据（五 map 单源 statusMapping.ts:73/82/88/113/126；四消费文件接线明细含 StorageBatchImport 3 行命中注记；收口提交 4950538/dae983a/d9c92f1）+ 验证命令两条（定义面预期 10 行命中；消费面按文件命中判断不按行数）。**账实一致性定性**：D-13/D-15 的代码收口与变更记录早已在位（v2.9.72 2026-11-26 已记「D-15 关闭 / D-13①②③ 收口」），但条目正文从未翻牌——属账本自登记的「变更日志已记、条目未收口」系统性漂移（v2.9.55 教训第 N 例）之本批订正，非新决策；C-16 收口事实经 D-10 :1454 侧注（2026-12-13 翻牌核验）与三收口提交直证。**验证（2026-12-17 实测）**：D-13 三条 rg 2/1/含:117 命中；D-15 四条 rg 17/8/8/1 命中；C-16 定义面 10 行、消费面四文件各按其形态命中；`python scripts/check_duplicate_invariants.py` PASS（该护栏不解析本账本正文，纯文档批天然绿）；`git diff --stat` 仅本文件变化。**M-CACHE-1 留痕（gitignored 本地计划，不进提交）**：`.codebuddy/plans/` 下 M-CACHE-1 计划文件 todos 翻 completed 并去「(未完成)」后缀（代码早已落地：assetCache.ts:83 invalidateSubResourceCache + 7 子资源模块 14 处接入 + subResourceCache.spec.ts 在场 + BF-164 已关闭 + merge-audit-20261116.md:171 已标「已闭合」，历史报告不改写）。
- **v2.9.86 (2026-12-17)**：BF-230 收口批——unregisteredasset.discovery_person 悬空引用风险三层闭合（Route A 六批次零结构改动）+ **A-74** 关闭登记 + **C-23** 降级保留登记（§1.8 新发现义务）+ 活账本 BF-230【已关闭】/ BF-231【待修复】+ 遗留文档 :83 口径订正指针。**口径订正（推翻性）**：旧表述「DB 因 DO_NOTHING 不报错」不成立——0001_initial.py:42 未设 db_constraint=False → Django 默认约束真实存在，PG 侧 DEFERRABLE INITIALLY DEFERRED，应用内硬删在事务提交期抛 IntegrityError 整事务回滚不产生悬空行；风险真实形态为「守卫覆盖不对称」（软删守卫缺位 + 写侧 TOCTOU），快照层系纵深保险非主修复。**代码落地（子模块 asset_management_backend）**：批次 1 快照层 `apps/usermanagement/employee_snapshot.py` 微纯函数 `employee_name_jobcode`（DR-1 跨域共用）+ UnregisteredAsset 2 快照列 + save() 派生（门控 update_fields 含 discovery_person；except ObjectDoesNotExist 跳过派生保留旧快照）+ 迁移 0004 幂等回填（照 0027 范式，attname `discovery_person_id` 查表）；批次 2 guard `UnregisteredAssetSelector.referenced_employee_recordcodes` + `_ensure_no_related_assets` 两域并集（延迟 import 防加载环；D1 文案改「员工存在关联资产或未登记资产记录」error_code=HAS_RELATED_ASSETS 不变，§5.2 用户拍板放行；D3 死形参 related 清理）；批次 3 并发 create 内 `lock_employees_for_attach` 弱锁锁内复检（缺失抛 EMPLOYEE_NOT_FOUND，D2 补 error_code 统一顺序/竞态场景）；批次 4 读侧兜底（详情捕 ObjectDoesNotExist 快照兜底 + 列表 SerializerMethodField 末级 ""，help_text 保真 schema 零漂移）；批次 5 测试白盒 fallback 自证（patch Employee.objects.get_queryset 引擎无关防假绿）。**C-23 登记**：EMPLOYEE_NOT_FOUND 错误码语义两域各自抛出（assetmanagement 侧 employee_fk_guard.py wrapper vs unregisteredasset 侧内联复检，字符串逐字一致、文案领域措辞分叉）——锁原语已单源 `selector_locks.py::lock_employees_for_attach`，DR-1 在锁原语层已满足，剩余分叉仅领域措辞非业务规则重复，刻意接受不合并（D6=B：不破坏 assetmanagement 私有 guard 边界）。**硬约束 12 条全遵守**：不改 nullability/on_delete（禁 SET_NULL）；不改查询层（select_related/N+1 锚/detail ≤5）；不触 Asset 已加锁写路径；approver 不并入；不改 core/excel_export；不自写行锁/不复用私有 guard；不改软删写集；不动 api-schema-baseline.json 字节；不用 wc -l 判行数；不用 migrate zero --dry-run；不动 selector_locks 锁原语排序键。**残留边界六条留痕不扩批**：员工被引用时无法软删（运维先软删/改派）/ 行级可见性不追溯历史 / 硬删快照兜底仅详情生效（列表 INNER JOIN 机制性约束）/ 导出发现人列落空串（D4）/ get_approver 等 3 字段同款 500 另立 **BF-231【待修复】** / approver SET_NULL 静默清空按裁定单独留痕。**验证（2026-12-17，本地中间量，权威以 CI $GITHUB_STEP_SUMMARY 为准 CT-7）**：定向 pytest 2 文件 20 passed；CT-4 先红后绿（临时摘守卫 union → 两用例红 → 恢复转绿）；CT-6 三步（makemigrations --dry-run 无变化 / migrate --plan 仅 0004 / 破坏性操作零命中）；schema 重导出语义 diff=0（OS-6）；ruff 双口径 + mypy --strict（243 文件 0 错）+ C90 + check_soft_delete_invariants / check_duplicate_invariants / check_file_length_guard --print 全 PASS（最大 487 行 ≤500）；N+1 恒定 + 详情 ≤5 三断言回归绿。**契约影响（冻结）**：API 响应根结构不变；fail_items[].error_code 新增取值 EMPLOYEE_NOT_FOUND（既有跨域码非新枚举不触 §1.3，前端泛型 string 零改动）；列表 discovery_person_name schema 逐字节不变；§5.4 不触发沙盒期（既有执行面收口 + 登记，落地即 0 违规）。
- **v2.9.85 (2026-12-17)**：批次 9 C-22 收口——表格 tr:hover 背景缺口方案 B+（EP 官方变量桥接完整形态，用户裁决；方案 A mixin 加 `:deep` 否决：覆盖不全/打不过 EP/涂错面/架构倒退四条硬伤）**核心决策**：改「值」不「规则」——桥接 EP 官方 hover 变量 `--el-table-row-hover-bg-color`（EP 2.13.7 `var.scss:990` 派生 `fill-color/light`，产物 hover 规则 `table.scss:402-403/:580-581` 涂 `td.el-table__cell` 消费该变量），绕开与 EP 自带 hover 规则的特异度并列 (0,4,2)（胜负靠样式表顺序的确定性缺陷），全局单点 100% 覆盖（含 fixed 列 `table.scss:337-339` background:inherit 随 EP 自身级联统一、弹窗内表格、直渲染页），令牌链断裂时 fallback 回 EP 官方默认派生优雅降级。**代码落地（子模块 vue-assetmanagement，4 文件）**：`src/styles/variables.css` 令牌派生 `--table-row-hover-bg` 改 `var(--el-fill-color-light)`（亮色 #f5f7fa 零视觉变化，暗色 #2b2b2c 可见——旧派生 `var(--background-color)` 暗色 #141414 与 EP 官方脱钩）；`src/assets/styles/element-variables.scss` 追加 `body .el-table { --el-table-row-hover-bg-color: var(--table-row-hover-bg, var(--el-fill-color-light)); }`（(0,1,1) > EP 变量声明处 `.el-table` (0,1,0)，与导入顺序无关；prettier 字节级预检 exit 0）；删 `src/assets/styles/common-forms.scss` 原 :384-386 死规则（scoped 编译后 scope id 落 EP 内部 `tr` 永不匹配）与 `src/components/commoncomponents/CommonList.vue` 原 :442-444 并列规则（特异度平 EP 元凶），CommonList :427-440 `:deep` th/td 规则保留（padding/word-break 唯一生效来源，误删即回归）。**三缺陷定性**：(a) mixin tr:hover 死规则；(b) CommonList 自有 hover 规则与 EP (0,4,2) 并列、prod 构建顺序可能翻转；(c) 令牌暗色派生与 EP 官方脱钩。**护栏（tableTokens.spec.ts，13 用例）**：E-1 派生断言改锁新值；E-2 维度一 hover 计数迁移（mixin 0/CommonList 0/桥接 1，扩读 element-variables.scss 第三消费文件——删两处后全 src 该令牌唯一消费点即桥接）、维度二一致清单 6→5 项（hover 项移出：旧 fallback 字面量 `var(--background-color)` 已不存在于生产文件无从断言，新单源一致性由 E-5 承接）；新增 E-5（tr:hover 零命中 + 桥接全串计数 1 且 fallback 逐字==令牌派生源 + 全 src 唯一消费点=桥接；扫描复用 collectFiles 的 SKIP_DIRS+`*.spec.*` 排除防 spec 自身字面量自命中 :119/:161/:197；注释明写 th/td 内层死规则统一化归另批不锁）；陈旧注释同步订正（:22-23/:263-265「运行时死规则」旧口径→精确机制表述，文件头 E-2 两文件→三文件）。**先红后绿双 mutation 闭环（实测 2026-12-17）**：变异体 1 临时删桥接块→E-5 两条断言精确红（其余 11 条不受扰）；变异体 2 令牌回退旧派生→E-1+E-5 fallback 两条红；两变异体还原后 13/13 绿、`git diff` 零临时残留。**订正口径四处（账本不回溯改写，状态翻牌+追加注记）**：① 批次 7「rowHoverBg diff（token #f5f7fa vs applied 白色 rgb(255,255,255)）」系测量伪影——静态 `getComputedStyle` 观测不到 `:hover`，applied 值恰为 tr 静态底色 = EP `--el-table-tr-bg-color` 亮色解析值 #fff（`var.scss:995` `tr-bg-color = fill-color/blank`，产物直证），只证明探针测错对象不证明 hover 未生效；探针正确口径 = 真实 hover 后只读 `td.el-table__cell` computed backgroundColor；② 缺陷 (c) 成立性改述——EP 2.13.7 行/根底色 = `var(--el-fill-color-blank)`，项目暗色块未覆盖（全 src 仅 NotificationBell.vue:204 一处消费零定义）→ 暗色下整表（根+行）为 EP 亮色默认 #fff，暗色 hover 可见性靠 #2b2b2c 与行底色差值成立，原「暗色 hover 与行底色同值 #141414 不可见」作废；③ 影响面计数——`@include table-container` = 16 文件（13 .vue + 3 外链 .scss，原估 ~17 作废）、直接渲染 `<el-table>` = 31 文件（复核正则 `rg -l --glob '*.vue' '<el-table($|[^-])' src`）、16∩31 = 空集（16 个 include 文件均经 CommonList/GroupedAssetTable 等子组件托管，el-table 至少隔一层→scope id 到不了 EP 内部元素→删 mixin 死规则对 16 页运行时零影响）；④ C-10/v2.9.80「mixin 内层 th/td/tr 运行时死规则」措辞精确化——padding/word-break 生效源 = CommonList `:deep` 规则+`--table-*` 变量跨 scoped 继承（非 mixin 内层规则），C-10 条目与 v2.9.80 正文保留史实、各追加批次 9 指针注记。**已知副作用归属（写死防日后当新 bug 重复排查）**：暗色下 tr 底色 #fff（fill-blank 未覆盖）而 hover #2b2b2c→暗色悬停是「深色块压白行」与亮色「#f5f7fa 浅灰压白行」方向相反；本批只保证 hover 可见且顺序无关；亮暗方向统一归另批覆盖暗色 `--el-fill-color-blank`。**另批边界（本批不混入）**：① mixin 内层 th/td 死规则统一化（common-forms.scss:375-393 剩余部分，影响面按 31 直接渲染文件集盘点，修法二选一：统一 `:deep` 化 or 全收进 CommonList/全局，需全量明暗视觉回归）；② 暗色整表白底（`--el-fill-color-blank` 暗色覆盖，与上述副作用同源合批）。**验证命令（实测 2026-12-17，产物级口径）**：`cd vue-assetmanagement && npx vitest run src/styles/__tests__/tableTokens.spec.ts` 13 passed；门禁 type-check/lint:ci/format:check 全绿（format 一处 E-5 超长行按 prettier 折行修正后复查绿）；`npm run test:unit` 293 files/3091 tests passed（4 个 worker 超时系 vitest-pool-runner 环境性超时，v2.9.79 先例同型，与本批改动面无关——本批零并发敏感代码）；`npm run test:coverage` exit 0（棘轮阈值判定通过）；`npm run build` exit 0（含 type-check+postbuild）后产物 grep：`dist/assets/css/index-*.css` 桥接声明=1+令牌新值=1（项目分包）、`dist/assets/css/element-plus-*.css` EP hover 规则=1+EP 默认变量链=2（EP 分包）——两分包共存=桥接改变量值、EP 规则消费变量值，顺序翻转风险产物结构层面闭合；暗色链 `grep -o -- '--el-fill-color-light:#[0-9a-f]*' dist/assets/css/*.css`：EP 分包 #f5f7fa（亮）/项目分包 html.dark 块 #2b2b2c（暗覆盖胜出，声明顺序同源码序保留）。**运行时验证移交声明（诚实标注，用户拍板降级口径）**：playwright 不在依赖中、4 类矩阵页全部 requiresAuth+角色门槛（guards.ts:45-51）、暗色验证依赖 refresh 令牌签发链——真实 hover 读数（亮色期望 rgb(245,247,250)/暗色期望 rgb(43,43,44)）移交本地全栈环境复跑（Django runserver + npm run dev + 浏览器真实 hover 读 td.el-table__cell；矩阵：CommonList 托管页 outassetdetails/damagedassetdetails + 直渲染页 auditlogdetails + fixed 列页 RoleManage.vue:63/AuthUserManage.vue:75 + 弹窗内 DepartmentBatchAddDialog；dev 与 build 双口径），复跑命令全文见 C-22 条目批次 9 注记。**遗留需修复问题20261212.md 翻牌两处**：:134 7-2 行状态翻牌+批次 9 注记追加、:136 依赖行「再定方案 A/B」追加已裁决 B+ 注记（原文保留）；:178 分类索引不动（仅列 C-10）。**不新增 BF 条目**：C-22 隶属 complete-patterns.md 活账本，翻牌即满足退出判据。**EP 版本取证**：package.json 声明 `^2.10.5`→package-lock 锁定→node_modules 安装态 2.13.7 三方吻合（CT-7 结论取自声明版本；用户复核引用的 `var(--el-bg-color)` 旧读法出自更早版本产物，不适用 2.13.7 作废）。**test:mutate N/A**：仅样式文件+静态 spec 断言改动，零 store/composable 生产代码变异体面（对齐 v2.9.80/v2.9.82 先例）。权威门禁数字以 CI `$GITHUB_STEP_SUMMARY` 为准（CT-7），上述为本地中间量。零迁移、零 API schema 变更（CT-6 不适用）、无 HALT、§5.4 不触发沙盒期（缺陷修复非红线变更）。
- **v2.9.84 (2026-12-16)**：D-16/W-3 软删写集封闭不变量收口（单一常量 + 双红链测试 + fail-closed 护栏 + 账本翻牌，A 案同批收敛 mixin）——**核心决策**：把 `BaseModel.delete()` 的 `update_fields` 固定列表从"触发时人工扩展的技术债"反转为"必须封闭的软删写集不变量"；`is_active` 禁追加为显式红线。**D-16 翻牌**：:1444 标题「（待核查，不阻断）」→「——✅ 已关闭（写集固化为封闭不变量，2026-12-16）」；判定段保留 2026-12-12 史实＋追加"假债务"定性（当前行为正确，真正缺陷是人工同步无机制保证）；技术债内容段替换为收口定性（固定列表不是待扩展清单而是必须封闭的写集）；验证命令整组替换五条（旧 `rg update_fields=["is_deleted"` 收敛后归零失效不得保留）；新增四条已知边界（种子 .update() / role_service queryset 物理删除 / AssetStateLog / 封闭写集≠全写路径封闭）；触发条件重写（旧"人工扩展列表"作废→新"不扩展写集+跑护栏+跑 T6 枚举守卫"）；未来护栏候选登记不实施。**代码落地**：`core/models.py` 模块级 `SOFT_DELETE_UPDATE_FIELDS: Final[tuple[str,...]] = ("is_deleted","updated_at")` + 三诫 docstring（刻意不重复标识符名，rg 命中稳定 2）+ delete() 引常量 + 新增 [HALT]；`asset_lifecycle_mixin.py` 四处（delete_repair/broken/lost/found_asset）收敛为 `obj.delete()`（DR-1，全仓字面量 5 份归零，行为逐字节等价）。**护栏**：`scripts/check_soft_delete_invariants.py`（A1 封闭性 / A2 显式红线 fail-closed 消息区分 / B 单一真源 AST 结构白名单禁行号 / C is_active 正交红线 / D 覆写探测静态仅直接继承+T6 运行时兜底 / G-0 复用 line_metrics 五助手 DR-1，零字节豁免+不可解码/SyntaxError BLOCKING+BOM-only 只登记不修码依 v2.9.83 先例）；`scripts/tests/test_soft_delete_invariants.py` 逐规则红绿夹具 + decode/SyntaxError 夹具 + 真仓绿锚；ci.yml:backend-lint 增直跑 step；check_ci_orchestration 断言五四处同步（SOFT_DELETE_RUN_MARKER + 第 6 真仓绿锚 + FAIL 文本 5→6 + docstring）。**回归测试**：`core/tests/test_soft_delete_write_set.py` 4 用例（写集精确性 / is_active 参数化四模型 / 常量封闭性 / T6 `apps.get_models()` 枚举守卫，updated_at 用 >= 防同微秒 flaky，造数走 factories 先例）+ `test_asset_version_lock.py:71` 扩断言（软删后业务字段/is_active/version 库值不变）。**双红链取证**：红链①临时加 is_active 入常量→Django 6 红+A1/A2 双红→还原双绿；红链②临时改常量值→A1 红+A2 绿（信号隔离）→还原 PASS。**mutmut（A 案）**：同批收敛 mixin，source_paths 仅 apps/assetmanagement/services，mixin 删除含字面量两行→变异体数只减不增，相对基线 83.25676365492598 实跑为准（红分支则 §5.2 审批后下调基线全精度，environment 写本地 WSL 实跑、CI run 号记本账本待回填）。**验证命令（实测 2026-12-16）**：护栏直跑 exit 0；`pytest scripts/tests -q` 243 passed；`pytest core/tests/test_soft_delete_write_set.py + test_asset_version_lock.py --ds=config.settings.test` 全绿；check_ci_orchestration PASS；`grep -c SOFT_DELETE_UPDATE_FIELDS core/models.py` = 2。**分区不迁移声明**：条目留 D 区原地翻牌，对齐 D-9/D-10/D-11 已关闭/已裁决先例。**不新增 BF 条目**：退出判据第 5 条为"complete-patterns.md 或 Bug 活账本"，D-16 隶属前者，翻牌即满足；check_ledger_consistency 只扫 Bug 活账本，仅作附带确认。权威门禁数字以 CI `$GITHUB_STEP_SUMMARY` 为准（CT-7），上述为本地中间量。
- **v2.9.83 (2026-12-15)**：B-31 留尾④ 账实一致性收口 + `--print` fail-closed 加固（纯文档翻牌 + 护栏分支加固批，零业务代码）——**B-31 翻牌**：:717 状态「☐ 待修复（④ 留尾）」→「✅ 已关闭（MA-26 / BF-198，commit `0398228`，2026-11-18）」（代码早已落地，本条为账实一致性订正）；:723 ④ 留尾面追加收编注记（分述：BR-4/BR-6 = 零字节豁免 + 不可解码 BLOCKING + SyntaxError BLOCKING；FR ⑤ = 零字节豁免 + 不可解码 BLOCKING，无 AST 面）；BOM-only 已知边界留痕登记（st_size=3 解成空串归「不可解码」红，文案不精确但 fail-closed 不漏放行，只登记不修码）；:726 验证命令追加 --print 定向用例。**分区不迁移声明**：条目留 B 区原地翻牌，对齐 B-30/B-32/B-33 已关闭条目先例，后续盘点不得据「状态已关、条目在待修复区」再立项。**遗留需修复问题20261212.md 翻牌三处**：:14 批次地图批次 1 行（1a/1b 均收口）/:60 批次 1b 行/:159 分类索引第 2 项。**陈旧注释订正**：test_scripts_length_guard.py docstring 删已不存在的 BR-6 `:86-88` WARN+skip 引用，改述 G-0 fail-closed 同口径。**--print 三护栏加固（唯一行为变化）**：check_function_length_guard.py / check_file_length_guard.py / check_frontend_invariants.py 的 `if args.print:` 块首插入 BLOCKING 早退（非空 → 打印「[FAIL] 扫描存在 fail-closed 阻断项（--print 输出不完整）」→ return 1）——LT-3 定 --print 为台账权威查数入口，被拦截文件不进 scanned 会静默缺行；CI 仅调普通模式（ci.yml:50/:56），exit 0→1 无 CI 冲击；三护栏 docstring 退出码段同步补 --print 口径（S1）。**新夹具 5 例**：BR-4/BR-6 各 --print 红例+绿锚（test_function_length_guard.py / test_file_length_guard.py 尾部），FR 仅 --print 红例（test_frontend_invariants.py，复用 VUE_RELPATH，绿锚由既有 test_bom_composable_count_no_drift 覆盖不重复）。**S2 指针**：Bug修复活账本.md :11250「缺陷族 #4 留尾面…另批处置」追加「已收口 0398228 / BF-198」指针（纯文本追加，check_ledger_consistency 四类断言零命中，test_ledger_consistency 真仓绿锚回归确认）。**验证命令（实测 2026-12-15）**：先红演示（临时注释三处早退块）→ `python -m pytest scripts/tests/test_function_length_guard.py scripts/tests/test_file_length_guard.py scripts/tests/test_frontend_invariants.py -q` 恰好 **3 failed**（三护栏各一 --print 红例）→ 还原后 `git diff` 确认零临时残留 → 同命令 **46 passed** → `python -m pytest scripts/tests/ -q` **215 passed**（含 test_ledger_consistency 回归）→ 真仓 `check_function_length_guard.py` / `check_file_length_guard.py` / `check_duplicate_invariants.py` / `check_frontend_invariants.py` 全 PASS。权威门禁数字以 CI `$GITHUB_STEP_SUMMARY` 为准（CT-7），上述为本地中间量。
- **v2.9.82 (2026-12-15)**：P6-3/W-4 收口（D 家族 ×6 归并 + E 家族 ×2 核查维持，D-9 翻牌，纯样式 + 静态 spec 批）——**D-9 翻牌**：:1382 标题尾部「待核查」→「已核查（2026-12-15）」；:1387 保留 2026-12-12 史实＋追加 2026-12-15 复核结论；:1390 D 家族行「待核查不阻断」→「核查处置完成（5 归并 + 1 例外登记）」；:1391 E 家族行补「已核查：必要消费，维持」；:1392 验证命令段 B1-B4 → B1-B6。**代码落地**：`common-forms.scss` `@mixin card-header` 内 `span {}` 后追加 `span.section-title { margin-left: 4px; }` 单源（D 家族 5 文件本地块归并：DamagedAssetBasicDetails / HardDiskSNBasicDetails / OperationLogDetail / WasteAssetBasicDetails / UnregisteredAssetBasicDetails.scss）；**ContractOfDetails.vue 例外**保留本地块（手写 header :282-292 未用 mixin，改用会视觉变化，:293 上方注释登记）。**E 家族维持**：DashboardAlertsSection / DashboardDistributionSection 为 `_dashboard-sections.scss:20` mixin 唯一消费方（标题 + `.section-title-dot` 圆点），删除即丢样式，禁改。**护栏**：`batch4DryInvariants.spec.ts` 扩 B5（E 家族必要消费锁定，`hasDashboardTitleInclude` 带分号匹配防 `-block` 误命中）/ B6（D 家族 5 文件本地块归零 + card-header mixin 含 `span.section-title` 单源 + ContractOfDetails 例外保留，mixin 体切片复用 A2 防呆守卫）/ F7（D 家族回潮，共用 `hasLocalTitleIndent`）/ F8（E 家族误删，共用 `hasDashboardTitleInclude`，`-block` 诱饵验证带分号匹配）；文件头计数 11+4 → 17+8（现状陈旧订正：实测 A1-A11 + B1-B4 + F1-F6 = 21 it，+B5/B6+F7/F8 = 25）。**证据**：`grep -rl "margin-left: 4px" src/components/componentsdetails/detils` 仅 ContractOfDetails.vue（1 例外）；`grep -rn "@include section-title;" src` 恰 2（DashboardAlertsSection:74 / DashboardDistributionSection:66）；`grep -rn "@include section-title-block;" src` 恰 5（B-26 消费方）；`grep -rn "@include card-header" src` 恰 6（common-forms.scss:87 + 5 D 文件）。**门禁**：type-check / lint:ci / format:check / test:coverage 全绿（CT-7 权威以 CI $GITHUB_STEP_SUMMARY 为准）；test:mutate N/A（仅样式 + 静态 spec 断言，无 store/composable 业务代码变异体，T16 不适用）。**目视移交留痕（4.4）**：5 详情页 × 明/暗双主题人工验收移交用户（DamagedAssetBasicDetails / HardDiskSNBasicDetails / OperationLogDetail / UnregisteredAssetBasicDetails / WasteAssetBasicDetails，确认 4px 缩进与图标间距不变）＋ 1 表单页 card-header 负向对照（DamagedAssetForm，确认无 4px 缩进误伤）；代码侧编译与特异性直证在位（`span.section-title` 标签限定，scoped 编译后特异性严格高于本地 `.section-title`，mixin 规则优先、无冲突）。**不随本批关闭（正文留痕）**：ContractOfDetails.vue 例外为有意差异（仿 info-card 手写 header），非待办。
- **v2.9.81 (2026-12-14)**：D-11 裁决收口（W-2 产品拍板，纯文档批零代码）——contract/storage 读面行级权限取舍裁决「维持现状」：不加 scope，仓储读面保持开放＋登记豁免。**D-11 翻牌**：:1402 标题追加「——✅ 已裁决：维持现状（2026-12-14）」（D-10 :1396 同式）；:1404/:1405 行内订正（合同侧已由 BF-127 收至 system_admin、仓储侧无金额，不替换原文）；:1406 整行划线＋「已裁决：不新增 scope」四条理由；:1407 定向划线（仅过期从句）＋状态注记；:1407 后新增裁决段（含 O-7 storage 半边归属与 asset_type 半边留尾）。**backend-business-rules §4.2.1 新增 #10/#11**（storage retrieve 三消费方＋statistics 零消费豁免登记，v1.31 三点同步 :4/:7/日志顶）。**遗留需修复问题20261212.md 翻牌**：:28 决策等待区行/:140 W-2 行/:164 分类索引 #5（W-2 → 已裁决）。**证据**：StorageSerializer 7 字段（base_model_serializers.py:38-49，未序列化 manager/capacity/location/sort_order/version）；retrieve 消费方 StorageForm.vue:147/RecycleAssetBasicDetails.vue:181/DamagedAssetForm.vue:371；statistics 前端零消费（storage_view.py:119-129 仅 Count，api/storage.ts 无 statistics 函数）；合同 5 读 action 收口（contract_view.py:44-50，后端子模块 d48b283 2026-10-21）；BF-170 D4/R4（test_contract_brief_scope.py:105-116）；O-7（Bug 活账本 :8659/:8669/:8689）。**验证命令**：`rg -n "\bD-11\b" --glob "*.md"`（实测文件集 3、共 8 行命中（`rg -n` 逐行输出口径）：本账本 :1402/:1533＋遗留需修复问题20261212.md :28/:140/:164＋backend-business-rules.md :208/:209/:392；命中集合 ⊆ 本批变更面、面外零外泄。订正留痕：原计划按阶段 1/2 预测「文件集 2／预期 5 命中」，执行补记阶段 3 的交叉引用 3 处，属判据预测遗漏而非正文缺陷）；七护栏照跑（.md 不在 file_length 扫描面、ledger 护栏仅扫 Bug 活账本、duplicate 护栏不解析本账本正文——天然绿）。**不随本批关闭（正文留痕）**：asset_type 读面（O-7 另一半，asset_type_view.py:44/:77-79）留后续批次；三处陈旧文档残留（FRONTEND_API.md:143/后端API.md §6.1/asset-management-api.json.legacy）本批不修、不动前端子仓。
- **v2.9.80 (2026-12-14)**：批次 7 样式专项收口（C 诊断模式，零生产样式改动，遗留需修复问题20261212.md 批次 7）——**状态订正三处**：① 遗留需修复问题20261212.md 批次 7 行 + 分类索引 :174 翻牌（63 处基线为 2026-09-09 审计快照，消解已于 2026-09-10 `eb73f17`/`03f5630` 完成）；② 设计审计核验.md :140 状态列翻牌（:64/:102 仅加内联注记，不改写审计正文）；③ 本账本 C-10 验证命令预期改"0 处活规则"+ MainView 残余归因订正（实际随批次 A1 `06653d6` 令牌化收口，现为 :208 `--el-main-padding: 8px`，非 C-10 三 commit 亦无独立专项）+ B-19 清单/分类索引翻牌（措辞"mixin 已全量落地"，mixin 13 详情页均 @include）。**静态护栏新增**：`vue-assetmanagement/src/styles/__tests__/tableTokens.spec.ts`（唯一新增代码）——E-1 真源（variables.css :root 8 个 `--table-*`，两颜色令牌 var() 引用关系，禁 html.dark 重复定义）/ E-2 三维度（① 消费映射：7 令牌 mixin 消费 + `--table-width` 仅 CommonList.vue:420；② 共有 6 令牌 fallback 逐字一致；③ body-padding 现状锁定）/ E-3 fail-closed 零回潮（stripComments 后全 src 无 !important、componentsdetails 无 :deep(.el-table）/ E-4 全量 6 变量覆盖页源码锁（.table-container + @include table-container + 4 变量名三要素，不断言像素值；**口径注记：源码级锁声明存在，运行时生效由走查判定，二者不互替**）。**body-padding 差异定性（入账）**：mixin fallback `12px 12px` vs CommonList fallback `6px 8px` 为**有意设计**——mixin 提供通用宽松默认值，CommonList 针对列表页高密度信息展示紧凑化覆写；后续若需统一，应通过 CSS 变量注入而非修改 fallback。fallback 维持 `var(--card-background-light)` 不回退 `#f5f7fa`（兼容 scrollbarTokens.spec.ts:57 负向断言，文件/断言对象零交集）。**C 诊断模式裁决（运行时推翻"死规则"初判，本批仅取证不修复）**：初判详情页 6 覆盖页 `--table-*` 覆盖运行时死规则（mixin 内层 th/td/tr:hover 无 `:deep`，scoped 编译后 `[data-v]` 落 EP 内部渲染元素），**运行时裁决推翻该初判**——批次 7 走查（batch7/walkthrough，PAGES+3 含 brokenassetdetails 零覆盖 baseline）mode=diagnostic 实测：EP 默认 th/td padding left=0 vs :root 默认 `--table-*` left=12px 双基线对照，baseline 09-broken 实测 td/th left=**12px**=:root 默认≠EP 默认 → `--table-*` 变量经 `.table-container` 根覆盖块跨 scoped 边界继承至内层 th/td **真实生效**（padding/word-break 收口有效，C-10 无需 A/B 修复）；覆盖页 07-outasset 实测 applied=覆盖值（16px/12px）同证。唯一真实缺口 `rowHoverBg`（tr:hover 背景未应用覆盖值，三页含 baseline 一致 diff：token #f5f7fa vs applied 白色）归独立小批评估。裁决详情 `docs/compose/reports/batch7/walkthrough/TABLE-DIAGNOSTIC-REPORT.md`。**门禁**：type-check/lint:ci/format:check/test:coverage（CT-7 权威以 CI $GITHUB_STEP_SUMMARY 为准）；test:mutate N/A（仅新增 .ts spec，无 store/composable 生产改动）。零迁移、零 API schema 变更（CT-6 不适用）、无 HALT、§5.4 不触发沙盒期。
- **v2.9.79 (2026-12-12)**：批次 4 补测与护栏批（G5~G8，BF-223 留尾收口，遗留需修复问题20261212.md 批次 4 批准执行）——**G5** 硬盘 PATCH 守卫 DR-1 去重：hard_disk_sn_service.py 抽 `_normalize_asset_ref`（getattr 形态归一）+ `_reject_foreign_asset`（等值即 return，否则抛 ASSET_MISMATCH，detail 调用方传入）双私有静态方法单源，三处接线（create 可见性归一 / _validate_asset_rebind 步骤 3+5 / _resolve_targets 归属校验），五步语义零变化（步骤 4 同资产早退保持在 _resolve_asset 解析前、ref is None 仍抛 ASSET_MISMATCH、batch_save 文案原样）；登记 **A-71** 关闭。**G6** test_hard_disk_sn_view_api.py 新增 `TestHardDiskSNPatchAPI` 9 用例（200 信封落库 / user 透传 spy / 403 / 404 / 跨部门写门禁 403 边界留痕 / 跨资产 400+ASSET_MISMATCH+DB 未变 / 清空资产序列化器层 400 / 可见目标改挂 ASSET_MISMATCH 边界留痕 / PUT 同路由）；分层契约实测锁定（序列化器管 null/格式、Service 管跨资产语义）；两条 RBAC 用例经实测订正为边界留痕（写门禁先于行级 404、system_admin 行级无限制 → PATCH 端点结构性不可构造行级 404/ASSET_NOT_FOUND）。**G7** 新建 test_asset_type_view_api.py `TestAssetTypeViewSetAPI` 33 用例覆盖 8 端点；护栏落实（batch-delete 造数按 type_code、G6_G7_EXEMPT 豁免不断言 operator、create 锁 201）；实测订正（parent_type_code 只读、fail_items 键 index + B-8 input_data 回写、type_name default=""）。**G8** 新建 scripts/cache_invariant.py FR-C1~C6 七规则 + src/api 缺失存在性门控，check_frontend_invariants.py main() 薄接线并入 BLOCKING；**不登记 check_ci_orchestration.py 锚点**（GUARD_REAL_REPO_ANCHORS 只装自测文件且强制 test_real_repo_default_root_green；cache_invariant.py 由 test_scripts_length_guard.py glob 自动受检 ≤500 逻辑行）；test_frontend_invariants.py 加 7 夹具（4 红自建完整 8 模块树 + 1 绿 + 门控跳过 + 真仓绿锚）；subResourceCache.spec.ts 增量 3 条薄壳→clearCacheByPattern 调用序列契约断言；登记 **A-72** 关闭。实测订正三处（C2b 窗口收窄箭头函数方法级 / C5 仅约束批删调用 / damaged 禁逐条正则排除 batch-delete URL 子串）；enableCache 重启用边界不纳入（[待确认] 留痕）。门禁（本地中间量 CT-7 权威以 CI 为准）：G5/G6 硬盘域 4 文件 56 passed、G7 新文件 33 passed + 三既有文件回归 58 passed、G8 scripts/tests 210 passed + check_frontend_invariants/check_ci_orchestration 双 [PASS] + subResourceCache.spec.ts 27 passed + 前端 type-check/lint:ci/format:check/test:coverage 全绿（coverage exit 0，3189 passed；primaryTokens/AssetForm 两条超时经单独复跑 36 passed 判定为全量并发环境性超时，与 G8 改动面无关）。零迁移、零 API schema 变更（CT-6 不适用）。
- **v2.9.78 (2026-12-12)**：批次 2 后端补漏（D-5 账本翻牌 + G3/G4 员工删除域，BF-223 留痕实修，遗留需修复问题20261212.md 批次 2）——**D-5** 排期块 :1464 状态 ⏳→✅ 翻牌（闭合与 D 区 :1317 主条目矛盾；代码与纯路径用例 2026-09-10 已落地，本批仅账本订正零代码）。**G3** 员工 DELETE 端点 API 层测试补齐：`test_employee_view_api.py` 新增 `TestEmployeeDeleteApi`（5 用例：view→Service 接线锚 / 200 信封软删审计 / 403 门禁 / 404 / 批删 operator 透传），单删 operator 断言对齐 destroy 实际口径 `(auth_username, str(user)`（employee_view.py:270-271，不走 resolve_operator）。**G4** 批删审计 operator 不对称修复：`employee_view.py:341` `batch_delete_passes_operator` False→True（Mixin 解析并下传 `resolve_operator`）；`employee_service.py:438` `batch_delete_employee` 签名加 kw-only `operator_jobcode/operator_name`（复刻 department_service.py:589-594 同构形态，兼容既有位置参数调用方）；`:473` 审计 `log_delete` 补传 operator（对齐单删四参形态）；`batch_mixins.py:391` 注释删过期 `(employee = False)`。先红后绿：G4 批删用例红灯 3 次稳定（View 层审计 operator=None / Service 层 TypeError 签名未接 operator），G3 单删 4 用例绿-first（characterization）；补丁后 6 用例全绿。回归：既有批删 24 passed（test_department_delete + test_batch_delete_view_mixin）+ D-5/rbac 16 passed。范围外留痕：destroy `(auth_username, str(user))` 与批删 `resolve_operator` 在「Employee 绑定且工号≠auth_username」场景可能异值，本批按验收「对齐单删」只要求批删落 operator，不扩张改 destroy。
- **v2.9.77 (2026-12-12)**：批次 1a B-38 子项收口（BF-227，遗留需修复问题20261212.md 批次 1a 冻结方案 v3 终版批准执行）——**B-38 子项**关闭：4 站点 / 7 处内联 `AUDIT_WRITE_FAILED.labels(...).inc()` 收敛 `core/audit_failure.record_audit_failure()` 单源（DR-1）：`audit.py::_safe_log`（capture=not strict，strict 上抛不双报，raise/return False 控制流保留）、`audit_service.py`（generic_audit_log）、`audit_adapter.py`×4（unregistered_adapter 创建/更新/审批/删除）、`services.py::_safe_call_audit`（unregistered_safe_call，context=operation + detail trace_id + WARNING）。helper 增四个 keyword-only 可选参数（message/level/capture=False/detail ""，", key=value" 约定，空串输出逐字节等价——存量 3 调用方零行为变化，capture 默认 False 防静默新增 Sentry）。**D-14** 翻牌（泄露面 BF-208 已收 + 子项本条收口，:1402 验证预期订正归零）。死导入清理四文件（audit.py 保留 exception_type 供 __exit__）。删除 `core/error_reporting.log_channel_failure`（迁移后零调用点死代码，同步删 import logging；模块 docstring 追迁移指针；EXC_MSG_ALLOWLIST 5 项不动）。护栏：test_log_hygiene 三处 patch 目标改 `core.audit_failure.capture_exception_safe` + `__exit__` 零泄露用例（redis 敏感串夹具）+ AST 防回潮护栏（Attribute 链匹配，排除单源本体，红绿双夹具）；先红实证临时删 .inc() → 8 条计数断言红 → 恢复全绿 41 passed。验证：`rg "AUDIT_WRITE_FAILED\.labels" 四源文件` 0 命中 / `rg "log_channel_failure" 后端` 仅存迁移指针文档行。§5.4 不触发沙盒期（DR-1 既有执行面收口 + 护栏覆盖面扩展，落地即 0 违规）。
- **v2.9.76 (2026-12-12)**：阶段 6 收口（测试补齐 + 技术债，P6-1~P6-4 三批次 A→B→C）——**批次 A**：**R4** 删 `core/pagination.py` 死码（:10 陈旧注释行 + :52-57 `_full_path` 赋值块，全链无读者，get_next_link 走 get_full_path() 惰性，删除零行为变更；CT-4 新建 `core/tests/test_pagination.py` (a) 死码不回潮守卫 + (b) 行为保留断言，2 passed）；**R2** `test_recordcode_retry.py` 追加三条静态守卫（issubclass(RecycleAsset,BaseModel) ∧ save is BaseModel.save ∧ RECORDCODE_PREFIX=="RECYCLE"，零 fixture 覆盖 DR-1 继承路径，14 passed）；**R3** 登记 **D-16**（BaseModel.delete() update_fields 固定列表技术债，子类新增字段须同步扩展、不得追加 is_active）；**P6-1** 四条加固——NotificationList 静态锁（:page 正向在场，负断言不可用因 :page="currentPage" 是 v-model:page-size 子串 + 注释含 v-model:page）+ 同页关键词清空（stub el-input 复刻 EP 真实 clear 时序：先 update:modelValue '' 再 emit clear）+ GroupedAssetTable `?raw` 静态锁（:current-page 正向）+ 新建 `usePagedList.spec.ts`（changePage 保留筛选/同页守卫/search 省略参数清空旧词回第 1 页，捕获型 mock）；门禁：后端 16 passed + 分页集成回归 2 passed，前端 4 spec 39 passed。**批次 B**：**P6-3** `.section-title` 变体家族收敛——`common-forms.scss` 新增 `@mixin form-section-title`（B 家族 ×3：--text-primary/20px/bold/margin:20px 0 16px 0/padding-bottom:8px/下边框 2px）与 `@mixin batch-preview-section-title`（C 家族 ×9：16px/600/margin-bottom:12px/同下边框）；12 文件保留 `.section-title {}` 包装器仅替换内部六声明为 @include（B 3 VUE + C 4 SCSS + 5 VUE）；8 文件补 `@use '@/assets/styles/common-forms.scss' as *;`（UserBatchImport.scss 已有）；扩 `batch4DryInvariants.spec.ts` B1-B4 不变量（两 mixin 各恰 1/12 文件 @include 在场/本地块 token 归零：B 用 margin: 20px 0 16px 0、C 用 margin-bottom:12px 邻接 padding-bottom:8px——font-size:20px/16px 不可作 token 因 .el-icon 等干扰项）+ F5/F6 红态夹具；门禁：build/type-check/lint/format 全绿 + vitest 21 passed + 目视验收移交。**账本订正**：D-9 实测订正（C 家族 ×6→×9、class="section-title" 30→38 文件、@include form-container 3→5、font-size:18px=0、@mixin section-title 定义仅 dashboard；B/C 已收敛标注，D/E 待核查不阻断）。**批次 C（§5.2 签批）**：**R5** 错误码归位——`core/mixins.py` 新增 `from django.db import IntegrityError` + `_handle_service_error` 统一出口（恒 500）；五方法 except 统一形态：PermissionError/IntegrityError 裸 raise 至全局 handler（403/400，不再本地吞为 500，修复前端无意义重试），其余兜底 _handle_service_error；update 新增 except Http404→404 本地分支（get_object 资源不存在，置于通用 except 前）；create 维持现状不新增 Http404（创建路径无资源不存在语义）；响应根结构与 code 含义不变、不重导 schema。`test_exception_handler.py` +1（IntegrityError 唯一约束→400「数据已存在,请勿重复提交」）；新建 `test_response_wrapper_mixin.py`（层 1：五方法×PermissionError/IntegrityError 裸 raise 且 capture 不调用、×RuntimeError→500+逐方法 resp_msg+capture 恰一次+log_msg 关键字；_handle_service_error 恒 500；update Http404 本地 404；层 2a/2b：DefaultRouter+APIClient 端到端 403/400/404 全等响应）。夹具教训：initialize_request 依赖 action_map 仅 as_view 注入 → 直接 new 的探针回退 Request(raw, parsers=[JSONParser()]) 构造；空 queryset 的 get_object 抛 Http404 走本地 404 分支 → 探针返回哑对象使 perform_* 为第一失败点；裸 Serializer 的 create 触发 ModelMixin model 断言 → 哑对象序列化器（is_valid 恒真+data 空）。门禁：ruff/mypy --strict 全绿 + 联合回归 50 passed。零迁移、API 契约不变。
- **v2.9.75 (2026-12-10)**：第6批（性能收尾与测试补齐，F+G 类）——关闭 **A-66**（部门子树求和双实现 → `utils/departmentTree.ts::sumSubtreeEmployees` 单源，DepartmentTree/InfoCard 两消费方）/ **A-67**（部门编码收集双实现 → `collectSubtreeCodes` 单源，DepartmentEmployeeList 本地 extractAllDepartmentCodes 删除）/ **A-68**（G-④ 四插槽×2 → `AssetListCell.vue` 四 kind 单源，getContractCode 迁入，源码锁恰 8 次/内联各 0）/ **A-69**（受控选中全页回写双组件 → `utils/tableSelection.ts::syncTableSelection` 差集单源，CommonList/GACT 拆 watch + syncSeq + lastAppliedKeys）。新建 utils 四件：`concurrency.ts`（runBatches 单源分批 + mapWithConcurrency/settleWithConcurrency + DEFAULT_CONCURRENCY=5，消除 SubmitBatch.ts:119-133 第二份循环）/ `requestSequence.ts`（createRequestSequence 新增代码唯一范式）/ `tableSelection.ts` / `departmentTree.ts::sumSubtreeEmployees`。登记 **C-21**（§5.2 批准：9 处内联请求序号存量豁免——6 composable + 3 store，取证 rg 14 命中分类留档，域外 blurSeq/batchRowSeq 2 处不列，迁移触发条件 = 各文件下次功能改动顺带迁移；usePagedList 不切换）。观察项「CommonList $slots 无差别转发」作废 → **已收口（P3/D-4）**（matchedColumnSlots 选择性转发实证）。性能面：DepartmentEmployeeList 根部门并发限流 ≤5 + 请求序号守卫（fail-fast=现状显式记录）；DepartmentTree 结构共享（数组级复用 + 根引用稳定，根因修复：processNodes map 恒产新数组致逐层 reusable 连锁失效）+ initialized 哨兵展开态 nodesMap 重放。门禁：前端 type-check/lint:ci/format:check **0 错**；vitest **296 files / 3108 tests passed**（coverage 三层棘轮全过，exit 0）；test:mutate 本地仅参考、变异分以 CI $GITHUB_STEP_SUMMARY 为准（CT-7）。schema baseline 重导**零漂移**（`spectacular --format openapi-json --validate` exit 0，`git diff` 空——batch4 已在 8146252 重导出，本批零端点行为变更）。零迁移、零跨端契约变更、唯一剩余 HALT = 覆盖率棘轮上调（CI 出数后单独提审，本批不动 vitest.config.ts）。验证命令：`npx vitest run src/utils/__tests__/concurrency.spec.ts src/utils/__tests__/requestSequence.spec.ts src/utils/__tests__/tableSelection.spec.ts src/utils/__tests__/departmentTree.spec.ts src/utils/__tests__/SubmitBatch.spec.ts`（65 passed）/ `npx vitest run src/components/componentsdetails/components/__tests__/DepartmentEmployeeList.load.spec.ts`（7）/ `npx vitest run src/components/commoncomponents/__tests__/AssetListCell.spec.ts src/components/componentsdetails/__tests__/AssetContentDetails.enableGrouping.spec.ts`（8+34）/ `rg -n "let .*[Ss]eq" src`（C-21 取证 14 命中）。
- **v2.9.74 (2026-12-09)**：第4批（同型收口与健壮性，定稿计划步骤 1~6）——登记 **A-65** 关闭（未登记资产更新白名单双定义漂移收敛 constants 单源，DR-1：constants.py 12 字段死定义 vs services.py 9 字段活版漂移 → 收敛 9 字段权威，services/UpdateSerializer 改引用单源，CreateSerializer 12 创建字段不动；行为零变更、杜绝「统一引用 12 字段」扩权陷阱）。§1.8 义务性交叉登记（非重复代码类，本批同型收口）：**M1/M6** 部门与资产类型 PUT-PATCH 下沉 Service 单源——原走基类序列化器可直写 parent/path/level 绕过环检测/层级/物化路径/审计（M12 同型缺陷合并修复，DR-1）；新增 DepartmentUpdateSerializer/AssetTypeUpdateSerializer（继承基类携带 declared 字段——裸 ModelSerializer 对 Meta.fields 中 declared 字段名抛 ImproperlyConfigured，实测教训）补集推导只读 + DepartmentSelector/AssetTypeSelector.lock_row_for_update（M-27 裸锁口径；部门隐式排软删/资产类型显式 is_deleted 冗余防御，机制等价）+ update_department/update_asset_type（白名单交集/空 PATCH 无锁早退/锁内 before 快照/内层 atomic save+updated_at/重名 re_raise_or_map_integrity_error 单规则映射/审计 on_commit robust）+ move_department 加 operator 两关键字（向后兼容）+ 两真实出口审计（两 no-op 不记）；**M7** dashboard _parse_int_param 增 lower=1 下界钳位（负切片 Django QuerySet 构造即抛 ValueError→500，视图层主修复；选择器不加死守卫防死分支）；**M9** 员工绑定 _lock_employee_for_binding DoesNotExist→AppValidationError(EMPLOYEE_NOT_FOUND, 400)（原裸抛→500，镜像 _resolve_auth_user_target 先例；全仓 404 推广另立批次）；审计 days 收敛 parse_days 单源（DAYS_MIN/MAX=1-365 文案逐字，列表/导出/Recent 三口径归一，_parse_time_range default=None 双语义）；轻微项：登出审计 record_code 改 auth_id 反查 auth_username（原 token.get("username") 恒空）/ RegisterAPIView system_admin 豁免死分支删除（authentication_classes=[] 生产不可达，管理员建号统一 /auth/users/，标轻微项）/ 前端 canManageSystem 收口纯 isAdmin（M12 权限码双轨归零，与路由守卫 requiredMinRole='system_admin' 同口径；permissionCodes.ts 经核为 M-6 同步 gate 夹具非孤儿，保留）/ AssetTypeForm 编辑态仅禁 parent_type_code+level（type_name 属白名单不禁）。门禁：后端 pytest 全量 **2788 passed + 1 xfailed** / 整体 cov **91.50%≥80**（CI 口径重跑中）/ mypy --strict 全仓 **0 错（240 文件）** / ruff 全仓双口径 + C90 绿 / BR-6+G+FR 护栏绿；前端 type-check/lint:ci/format:check **0 错** / vitest **2995 passed**（coverage 阈值过；唯一失败 DamagedAssetForm.spec:174 经红绿直证为**既有他人 WIP**——暂存本批改动后 HEAD 仍红，changelog v2.9.73 已载该 WIP，非本批引入，修复属 WIP 责任方）；mutmut/test:mutate 本地 Windows 不可跑按 **CT-7 标「本地环境漂移」**归 CI $GITHUB_STEP_SUMMARY；四 Service 90% 本地未逐条跑（4× 全量不切实际）按 CT-7 归 CI 权威。schema baseline 重导随批（`--format openapi-json`，operations 266→266 零增删、无 removed paths，diff +242/-90 全为 M1/M6 read-only 化预期结构变化：PatchedAssetTypeRequest→AssetTypeUpdate 等受保护字段 readOnly:true）。行为变更声明：① /auth/register/ 开关关闭时 system_admin 由 201→403（生产不可达，仅 force_authenticate 下可达）；② dashboard limit=0 空集→1 条、days=0 零宽→1 天；③ 审计列表/导出 days>365 或负数由接受/空集→400、Recent days="" 由 400→200（默认 7 天，口径归一预期副作用）。零迁移（CT-6 不适用）、零 [HALT]、permission-code 值零变更（M-6 gate 不触发）。验证命令：`pytest apps/usermanagement/tests/test_department_update_api.py apps/assetmanagement/tests/test_asset_type_update_api.py -q`（30 passed）/ `pytest apps/unregisteredasset/tests/test_services.py -k create_time`（2）/ `rg -n "UNREGISTERED_UPDATE_ALLOWED_FIELDS = " apps/unregisteredasset`（仅 constants.py 1 处）/ `npx vitest run src/composables/__tests__/usePermission.spec.ts`（38 passed）。
- **v2.9.73 (2026-12-09)**：批次 2（数据正确性止血，方案 v2.5 定稿）——活账本 **BF-218** 登记（非重复代码类，§1.8 义务性交叉登记）：M1 useFormLinkage transform 丢原始字段致 getCodeValue 取不到编码（数据挂错资产 name=B+code=A）——transform 改 `{...(item as object), value}` 保留原始字段 + selectFlag/selectedDisplay/blurSeq 三态（手改非空即清码/选中回显保留/连续 blur 竞态丢弃/多零命中清码告警）+ FormLinkageReturn<T> 收紧 T & {value}（先红 5 判别件→绿 16/16，1 既有断言 toEqual→toMatchObject 契约更新）；M2 前端 useRecyclePersonLinkage 删 employees[0] 兜底 + watch 反查链路——handleSelect 精确写选中工号 + setName 双参（传 code 回显不推断/单参手改清码）+ selectPending 回显守卫 + transform value 工号→姓名（RecycleAssetForm 调用点 :289-292/:386 同步；先红 3→绿 9/9）；M5 后端 asset_type_service _resolve_parent_asset_type isinstance 实例归一（SlugRelatedField 实例 vs 编码——先红落空→绿 25/25 批量回归屏障零损）；M2 后端单删守卫 _ensure_no_related_assets helper + delete_employee 单源（对齐批量 HAS_RELATED_ASSETS 拦截；先红 4 AttributeError→绿 29/29）+ 人员快照 4 列 derive-both（models/asset.py save 单点派生 + 迁移 0026 幂等回填 + DetailSerializer +4 只读 + 前端 fallback 嵌套空兜底；Projection/AST 旁路护栏绿）；M8 hard_disk_sn update `*, user` 必填 + _validate_asset_rebind B2 五步（仅跨资产校验对齐 batch_save 口径、同资产零收紧——先红 4 TypeError→绿 33/33 + 波及面 20/20；11 调用点全补 user）。门禁：后端 pytest 全量 2187 passed + 1 xfailed / cov 86.79%≥80 / ruff 全仓双口径绿（批次1 v9.3.4 教训——3 文件格式漂移全仓口径捕获定向修复）/ mypy 本批 0 错 / BR-4+BR-6 护栏绿 / 四 Service CI 口径重跑中（assetmanagement 98.32/authuser 100 已出）；前端三项 0 / coverage 290 files/2992 tests 三层棘轮全过（DamagedAssetForm.spec 他人 WIP 排除后口径）/ invariants+contract 护栏绿 / mutate 本地不可跑（工作树口径被他人 WIP 阻断 dry-run；mutate 范围与批次2 零交集，判定归 CI frontend-mutation 提交态）。零依赖文件变更（security-scan 探测不触发）。活账本 BF-218（现象根因/修复/验证/已知边界 6 条含 derive-both 并发 CAS 兜底留痕/关联/工程教训 4 条）+ backend CHANGELOG Fixed 条目 + 4.4 停点 schema baseline 重导随批（用户拍板 A：docstring 回退仅 4 快照字段纯预期 diff）。验证命令：`pytest apps/assetmanagement/tests/test_asset_service.py -k TestAssetEmployeeSnapshots`（6 断言）/ `pytest apps/assetmanagement/tests/test_hard_disk_sn_service.py -k TestHardDiskSNUpdateRebind`（4 判别件）/ `vitest run src/composables/__tests__/useFormLinkage.spec.ts src/composables/__tests__/useRecyclePersonLinkage.spec.ts src/composables/__tests__/useAssetExtendedInfoCards.spec.ts`（31 passed）/ `ruff format --check .`（全仓 489 formatted）。
- **v2.9.72 (2026-11-26)**：零 Bug 收口批（方案 vFinal 四项拍板）——**D-15** 关闭（14 处提交面双击守卫：validate 回调内首个 await 前同步守卫+置位，submittingLocal 紧贴 try 防提前 return 跳过 finally 锁死表单；Recycle 复用 submitState 零新 ref；AssetTypeDetails.submit.spec 双提交面同 tick 并发双击各仅 1 次）；**BF-209** 收口（test_asset_selector.py 补 _apply_exact_filters 双尝试/category 展开与 combine_search AND 组合 8 例，asset_selector 单文件 86%→89%〔2026-12-15 口径复核注记：此为本地中间量，selector 非 CI 90% 门禁〕）；**D-13** ①②③ 收口（probe_database PG 分支 set_config statement_timeout + healthcheck urlopen timeout=3 + check_deploy_invariants 规则⑤ 文本护栏 + 空 REDIS_URL fail-closed 文档化）；**BF-214** 关闭（usermanagement/models.py mypy --strict 2 错：:104 str() 收窄 + :135 recordcode 守卫与既有 path 守卫并存，mypy --strict 全仓 0 错）；**BF-169** 提前加固（gate_recheck 四态 evaluate_summary「CI 汇总」check-run 存在性校验 + 编排护栏断言八作业名一致性 + ci-cd security-gate 补 checks: read）。同批补交 merge-audit 批次 1~5 子模块遗留 WIP（BF-208 / M-PERF-04 / M-CONC-01/02 / M-LAY-01~04 / M-FE-01/02 配套文件）。验证：ruff 全绿、mypy --strict 0 错、选择器整组 131 passed、health 15 passed、部署护栏 18 passed、gate_recheck 11 passed、编排护栏 26 passed、type-check 0 错、受影响前端 spec 8 文件 26 passed；后端全量 pytest 见活账本 BF-214/收口回执。
- **v2.9.71 (2026-11-26)**：批次 6（P3 卫生打包）登记 **A-64**（JSON 往返深拷贝 ×5 收敛 `utils/deepClone.ts` 单源，DR-4）——3 表单快照 + outAssetFormEditLoader + frontendLogSink（保留 try/catch），新建 deepClone.spec 锁定 JSON 语义（期望值字面量，防 rg 假红）；不用 structuredClone（避免改变 Date/Map 既有语义）。同批 M-HYG-01 单例对称 cleanup / M-HYG-02 死注释清理 / M-HYG-03 页容量 DEFAULT_PAGE_SIZE 单源（03a~03d）/ M-HYG-04 保留 Date.now() key 补注释 / M-HYG-06 base.py DRF logger INFO / M-HYG-08 urls docstring 规范指针。验证：定向 vitest 11 文件 113 passed、type-check/lint:ci/format:check 0、rg 零残留、FR-5/6/8 PASS、后端 pytest 2592 passed。
- **v2.9.70 (2026-11-25)**：批次 5（前端正确性，codegraph-audit FE-01/FE-02）收尾——关闭 **A-62**（lazyLoadDirective 观察者泄漏 + 旧 src 闭包回写竞态，M-FE-01：Image.ts 重写双 WeakMap 单源，先红 5 failed（含竞态实证 `received old.jpg`）→ 绿 9 passed）与 **A-63**（实体批删三套重复实现收敛 useEntityBatchDelete 单源 + 连点守卫，M-FE-02：**17 个批删入口 + 2 个组件防重点**口径锁定，原「16+2」表述作废；ContractDetails 连点先红（confirm 2 次 vs 断言 1 次）→ 重构后绿，CT-4 回归屏障）。M-FE-03 已于批次 0 收口（v2.9.68）不在本批。验证：定向 vitest 全绿（含 useEntityBatchDelete 16 / lifecycle+integration 22 / department 18 / 组件级 22）、type-check/lint:ci/format:check 0、test:coverage exit 0（.vue 棘轮 T14 未回退）、FR 护栏 PASS（新 composable 82 逻辑行 ≤200）。
- **v2.9.69 (2026-11-25)**：批次 4（后端分层治理）登记 **A-59/A-60/A-61**（View 层 17 处内联过滤下沉 Selector 单源 / Department.save 缓存失效抽 utils 消 Model→Service 倒置 / audit 顶层导入环切断）——本行为头部版本已升而日志缺失的补记（账本状态漂移「日志已记条目未收口」的反向型：条目已记日志漏记）。
- **v2.9.68 (2026-11-24)**：批次 0（A+ 方案，11 物理文件）收尾登记 **D-15**（前端回调式 validate 内层提交守卫缺口 13 处，本批不修，后续单独立 M-FE-xx）——全仓 15 处回调式 validate，本批前仅 `AssetForm.vue:350` 有内层守卫，本批补 `ContractPaymentRecord.vue:233` 后为 2 处，余 13 处登记待核查；重点 `useAssetOperationForm.ts:108` 经 8 个资产操作页间接触发。同步收口 M-CONC-03（付款端点非幂等口径 docstring 固化 + 特征化用例 + 3 文档 5 行订正，B1 请求级幂等键已否决）与 M-FE-03（报废白名单收敛 `canScrap` 单源，`repairing` 维持排除零语义变化）。零契约变化、零迁移、零 schema 变更、零 [HALT]；文档订正属描述与实现对齐，§5.4 不触发沙盒期。事实校订：逻辑行护栏实测 `contract_service.py` 为 **491**（HEAD 484 → 工作树 491，+7）；文件级口径仅剔除模块 docstring，方法 docstring 计入（`scripts/line_metrics.py`），故新增 8 个物理行扣除 1 个空行后净增 7。仍 <500（余量 9），未触 BR-6 红线。
- **v2.9.67 (2026-11-15)**：C 区新增 **C-20**（设计签字观察项，状态同步非重复面变更）——hover 上限 ≈3.5:1（亮 4.19/暗 1.31）与登录渐变浅端 ≈2.19:1（现值 4.83）两项结构性遗留，经 2026-11-15 设计签字确认接受现状（`primary-scale-table.md` 签字栏三项勾选），§3.3 防扩散条款不含达标承诺，重开条件「深一档文字或加深 hover 底色」需产品拍板。同步收口：M-07 设计签字落账（BF-192 外部依赖线闭环，`merge-audit-112.md` M-07/C-9 → 已关闭/已签关闭）。零代码改动，护栏不涉及，不触发沙盒期（观察项登记 + 状态同步）。

- **v2.9.66 (2026-11-13)**：批次 4（前端 DRY 重构，merge-audit-112.md 批次 4：M-14→M-13→M-16→M-08→M-11→M-15，方案 v5.2）收尾——关闭 **B-39/B-40/B-41**（→ 归档 A-56/A-57/A-58）：M-14 搜索表单三份拷贝收敛 `types/assetSearch.ts` + `useAssetSearchForm.ts` 单源（`rg "interface SearchForm"` → 0）；M-16 EP 输入框 focus 配色链 ×3 收敛 `@mixin form-input-overrides`（LogIn:401 布局语义降级 C-18）；M-15 分页块 ×4 收敛 `CommonPagination.vue`（底座不接评估降级 C-19）。M-13（四类型迁 `src/types/`，`rg "export (type|interface)" src/components` → 0 + A7 护栏）/ M-08（`resetAppState` 收敛走 setter 单源）/ M-11（`_rowId` 稳定 id，静态两处降级 C-17）属 Vue 反模式与机械迁移，不落 DRY 账本。棘轮上调 [PATCH-FE]（vitest.config.ts .vue 层 40.8/25.9/24.9/41.5 → 42.6/27.8/27.0/43.7，v8 直证基线，[HALT] 经用户批准 2026-11-13）。终态门禁：coverage 274 files / 2697 tests exit 0（整体 62.46%）、mutate 85.75 ≥80、type-check/lint/format 绿、护栏 batch4DryInvariants 15 passed（11 断言 + 4 夹具，零正则）。§5.4 不触发沙盒期（DRY 收敛为既有 DR-1/DR-2 执行，棘轮仅阈值上移）。**B-39/B-40/B-41 登记来源：本批执行对象在账本原 0 命中，依 §1.8 新发现义务登记即关闭；BF-191 见 Bug 修复活账本。**

- **v2.9.65 (2026-11-12)**：批次 2（BF-189，merge-audit-112.md M-01~M-04）——关闭 **B-38**（审计适配器宽吞 + 内联计数重复面：新建 `core/audit_failure.py` 唯一收口，装饰器接 `asset_audit_decorator`、auth 三方法与 audit_helper 薄委托接 `generic_audit_dispatch` 渠道，与写失败渠道互斥、单次失败只计一处；子项「既有 4 处内联计数」留待阶段 B）；新登记 **D-12**（audit_operation 装饰器零调用点 + 渠道恒 0，保留 + 补指标 + 禁按渠道名挂告警）、**D-13**（DB 探测 statement_timeout + 编排侧 urlopen() 无 timeout + REDIS_URL dev 空值存量行为，另立批次）、**D-14**（审计链三处同型异常泄露面 `audit.py:81,105` / `audit_service.py:70`，范围外不修，阶段 B 与 B-38 子项一并收敛）。M-03/M-04（health_probe 配置化 + 脱敏 + WARNING + 结构化五字段）落 §1.3+§1.4，同族 AR-3 疑点归档 D-13。§5.4 不适用（护栏覆盖面扩展 + 口径登记，落地即 0 违规）。
- **v2.9.64 (2026-11-11)**：批次 4 收尾（BF-188，merge-audit-20261107 M-32/M-13/M-21）——C-14 两行保持 ⏳ 降级态，补记「竞态面/评估面已完成」证据与验证命令（新增契约快照 `src/__tests__/notificationDualImpl.contract.spec.ts` 4 用例；全量 coverage 267 文件/2644 用例、stores 96.84/97.18/91.18/97.22 ≥90；变异 85.15 ≥80）并指向 **B-32**；**S12 由口头挂账转正式立项 B-32**（B 区，☐ 待修复，含触发条件、契约快照同步改写义务、验证命令）。M-13 维持 D13「不启用规则、不新增红线」，commit 1 的 ESLint diff 中 `no-floating-promises` 零命中留证；§5.4 适用性判定（既有 F11 执行面闭合 + 存量清零后落地零违规、CI 阻断行为不变，不触发沙盒期）见 BF-188。零新增重复模式入账：4 个收敛点复用 `@/utils/errorHandler::isApiError` 单一入口，`requestErrors.ts` 等 6 个 infra 文件维持豁免，`no-restricted-imports` 新块为既有正则的复用（非新增 regex）。
- **v2.9.63 (2026-11-10)**：登记 **C-16**（批次 4b 阶段 0 口径固化，§1.8）——前端内联状态语义映射全量盘点：命令 A/B 固化可复现口径，真实收编面 **6 处**（NotificationBell ×2 / NotificationList ×2 / ContractPaymentRecord paymentMethodMap / StorageBatchImport 仓库名映射）；此前「13/14 处」系 `statusMap|getStatusType` 粗扫把 19 个 statusMapping import 点误计入（import 点即已合规）。types 层（auditlog/operationlog）5 个 *Mapping 为各域单源导出、Format.ts 为 G-3 子集，均排除留档。头部版本对齐（v2.9.59→v2.9.63，补记批次 5 C-15 未随 commit 对齐的脱节）。通知域值冲突（Bell vs List）待裁决门 ③。
- **v2.9.62 (2026-11-07)**：登记 **B-31**（缺陷族「解码序/静默跳过」，§1.8 新发现义务）——护栏自实现 read_text 解码序缺失 + except/空文本 continue 静默跳过双缺陷四实例（① line_metrics 已关闭基线 ② G 护栏 M-02 本批关 ③ FR 护栏 M-17 收窄本批关 ④ BR-4/BR-6 不可解码面留尾另批）；附：回归护栏表新增 **G-0**（护栏自身不得静默跳过，fail-closed）并补录 **G-8** 行（v3.7.4 表内遗漏，与 AGENTS §1.8 对齐）。②③ 关闭与 G-0 实现属 BF-183 批次 1（执行方案 v3.1，4+2 补丁闭环）。
- **v2.9.61 (2026-11-05)**：关闭 **B-26**（批次 10 Stage 3，前端 `34ee807`）——`common-forms.scss` 新增 `@mixin section-title-block`（依 D-9 命名警示异名）+ form-container `.section-title` 改 include + 4 组件 `@use`/`@include` 收敛；B-26-①（SelectedRecordsTable `margin: 0` 显式保留）、B-26-②（背景改 `var(--gradient-card-highlight)` 恢复暗色跟随）均落地；验证矩阵（5 include / 旧 margin .vue 0 / mixin 定义仅 dashboard）+ build/tc/lint/fmt 全 0 见条目内。B 区 9 项自此全关。
- **v2.9.60 (2026-11-05)**：批次 10 状态复核（M-14~M-17 销项/立项前置）——对 D-2/D-5/B 区做状态复核（复核结论与证据直附 merge-audit-20261101 M-15/M-16/M-17 行，非新修复），新增 **D-9**（D 区编号重号消歧 D-4a/D-4b/D-5a/D-5b + `.section-title` 非 B-26 家族待核查 + `@mixin section-title` 命名冲突警示 + B-26 事实订正「亮色平涂恒生效 / 暗色跟随」，B-26-② 改 `var(--gradient-card-highlight)` 验收口径改为 5 页双主题目视），无其他新增条目。
- **v2.9.59 (2026-10-29)**：关闭 **D-8**（DR-4 判据来源分叉，发现来源 merge-audit M-RC-17 待确认项转正）——`AsideMenu.vue` 四菜单判据权限码双实现（`hasPermission(PERMISSION_CODES.*)` 读种子态）与 `usePermission.ts:105-117` 同名层级判据并存，菜单（码口径）与路由守卫（roleWhitelist 层级口径）分叉：有码无级→可见被拦、有级无级→隐藏可直达（auditlog:read 全角色有码为最宽分叉）。**收敛**：AsideMenu 解构复用层级判据删本地实现（DR-4），菜单/守卫/后端 permission_classes 三方同口径；**方向订正**——原「权限码为唯一事实来源」反转（后端无码校验，层级为唯一可达同口径，merge-audit §3.1.8 留痕①）；**行为变更锁定**：canViewAuditLog 对持码 regular_user 由可见转隐藏。防回归三层（角色矩阵 / 有码低角色 false 锁定 ×3 / ?raw 源码守卫）。验证：全量 vitest **179 files / 2337 passed**（+9）、vue-tsc / eslint / prettier / FR 护栏全 0；活账本 BF-163、merge-audit §3.1.8 同步。
- **v2.9.58 (2026-10-08)**：关闭 **A-49**（DR-1 测试侧，§1.8 新发现义务）——分组两 spec 同名 `expandGroup` helper 双份实现且共载与真实 element-plus@2.13.7 不符的载荷 `true`（真实载荷为 `[row]`），随 **BF-078** 需求2（`onExpandChange` 归一化，用户裁定「不应连带展开」为 Bug）同批统一为 `[row]` 并注释实证留痕。BF-078 整批登记（四需求：汇总列序勾选前置 / 不连带展开 / 返回状态恢复 AC-67j / 单条组取消自动展开 AC-67e 反向修订），活账本 BF-078 条目、方案书 §3.12.12 落地证据、验收标准 AC-67e/AC-67j 同步。验证：全量 vitest **152 files / 2075 passed** exit 0（较 BF-077 同日基线 2052 净增 23）、覆盖率 statements 93.01% / stores 97.84%（双阈值过）、type-check / lint / format:check 全 0、双护栏 PASS。
- **v2.9.57 (2026-10-08)**：关闭 **A-48**（DR-2 样式值级重复，§1.8 新发现义务）——详情页本地样式块冗余覆写 `detail-container` mixin `min-height` 同值 ×7 + 无 mixin 复刻块 ×1 收敛为 mixin 单源（`common-forms.scss:127 → min-height:100%`，8 处 include 统一生效），修复后 detils/ 下 `100vh` 残留 0；同步登记 **BF-075**（四模块同批：16 列表页 el-table 横向滚动条埋底 / 分组汇总与子表同型 / 详情页双滚动条 / RoleManage+AuthUserManage 视口 100vh）与 `style-optimization-proposal.md` §4.7 新增 + §6.3 重写 + 优先级表标注。计划偏差两处已留痕（M4 `height:100%` → flex 等价形、孤儿 spec 方案 A 修复）。验证：全量 vitest 150 files / **2049 passed** exit 0、覆盖率四指标 ≥80、build（SCSS 真编译）成功、type-check / lint / format 全 0；变异测试经用户拍板豁免（改动仅 template/styles/specs，与 stryker 范围零交集）。
- **v2.9.56 (2026-10-06)**：关闭 **A-47**（DR-1；前端 B 批 9 键筛选）——搜索栏下拉选项加载抽离 + 资产类型双值空间单源派生。**收敛落地**：新建 `vue-assetmanagement/src/composables/useAssetSearchOptions.ts`（71 逻辑行），平铺/分组两套字段集共用的选项加载**唯一数据源**；`useAssetListConfig` 删除内联资产类型加载、改注入 `enableGrouping` 并消费两套类型值空间 + 门控仓库加载（onMounted 仅分组模式拉仓库，平铺零额外请求）。**双值空间单源**：同一 `getAssetTypes` 响应派生 `type_code`（平铺 `asset_type_category`）与 `recordcode`（分组 `asset_type_recordcode`）两套下拉 value；仓库选项 value 取 `Storage.recordcode`（非 `storage_code`，后端 FK `to_field="recordcode"`）。**键集单一事实源**：`constants/assetGroupedFilters.ts` 的 `GROUPED_PASS_THROUGH_KEYS`（9 键）为筛选白名单唯一事实源，`useGroupChildrenCache` 白名单 3→9 键并改为引常量（消解键集第二份字面量）；`GROUPED_FIELD_DROP_KEYS=['asset_type_category']`＋`isGroupedFieldDropped` 为 UI 展示剔除点（键仍保留透传白名单，恒等式 I-1 不断）。**规模事实订正**：对照组 `git show HEAD:src/composables/useAssetListConfig.ts` 经护栏口径实测 **160** 逻辑行（未超限），此前方案稿「内联超 FR-6 红线」描述不精确——真实情况是**草案内联**阶段触发 ≥200（草案未提交不可复现），抽离后 71/174/120 全 < FR-6 200；方案书 §3.12.10 对应表述已同步改为可复现口径。验证：vitest 144 files / **1978 passed**、覆盖率 Stmts 92.99% / stores 97.73%、type-check / lint / format:check 均 0、本批文件 complexity 命中 0（个仓 52 条存量）、`check_frontend_invariants.py --print` 71/174/120、`check_duplicate_invariants.py` PASS（G-1~G-5 未受扰）。**遗留登记 L-1/L-2/L-3**（§3.12.10）随 B 批回填，其中 L-1（分组入口无调用方）、L-3（使用性质未实现）属产品决策项，L-2（`no_contract` 无 UI）维持常量测试锚定。
- **v2.9.55 (2026-09-29)**：**账本状态漂移订正**——关闭 **D-4**（API 详细文档双份维护）与 **路由直连 API**（39 个 `.vue` 绕过 Store）两条**实际早已消解、状态却仍挂「待决策/待批准」**的条目（§1.8 活账本唯一事实来源义务）。两条均为**状态回填**，零代码改动。**D-4**：修复早在 v2.9.16（2026-09-10，方案 B 用户拍板）已落地，但 D 区条目**从未补 `状态` 行**、索引区仍写「前置条件：用户决策唯一事实源」——即修复事实只存在于变更日志，条目本身未收口，本次补齐并交叉核对（v2.9.16 记「两份逐字节相同（纯 CRLF 镜像）→ 前端版删除」）。**路由直连 API**：本条目自定义关闭条件为「`legacy-direct-api-files` 豁免清单清空即关闭」，而 `eslint.config.ts:109` 已记「FE-01 全部迁移完成，豁免清单已清空并移除」——条件早已满足，索引区却仍挂「前置条件：专项评估批准（现仍待批准）」。**订正一处过度归因**：该条原记风险「高」、修复建议「涉及 39 文件的行为面重构，需专项评估批准」，但迁移已由 FE-01 批次分批实际完成（BF-014 等），**「待专项评估」这一前置条件属历史残留、从未真正需要**；不据此抹掉风险评估记录，仅在关闭行注明条件已消解。**护栏不撤**：`app/store-layer-no-direct-api`（`no-restricted-imports` 正则拦业务模块、infra 三入口放行）作为防回退的长期约束**保留在 `eslint.config.ts`**——它不依赖豁免清单，清单移除后规则对**新代码**依然生效，故关闭本条目不等于放弃护栏。验证：`Get-ChildItem -Recurse -Filter "API详细文档*"` → 仅 1 命中且在 `asset_management_backend\docs\`（前端侧 0）；`rg -c "@/api/" src --glob "*.vue"` → 0 命中；`python scripts/check_duplicate_invariants.py` PASS（G-1~G-5 未受扰）；`npx eslint .` 0 error。**教训留档**：本项目活账本存在「**变更日志已记、条目未收口**」的系统性漂移（条目与索引双处状态需手工同步，缺护栏）——本次为第 1 例（另 D-1 曾在 v2.9.15 出现同类「早稿表述作废」）。不新建 G 不变量：`complete-patterns.md` 自身的状态一致性无法用 grep 式不变量可靠判定（条目/索引/日志三处措辞各异），宜随下轮账本重构处理。
- **v2.9.54 (2026-09-29)**：关闭 **A-46**（DR-1；BF-057）——OpenAPI 声明失真的**第三个独立机制**：显式 `responses` 与分页推断的优先级。`EmployeeViewSet.batch_sort` 运行时返裸数组（`success_response` 包装 `serializer.data`、不经过 `paginate_queryset`），基线却声明为单个 `Employee` 对象。**A-44 登记的两条机制均不适用**——机制 ① 是 `_is_list_view()` **门控**（解法「强制打开筛选参数发现」，方向相反），机制 ② 是「同名覆盖不校正」；本条是 `_is_list_view()` **判 True 之后的分支走向**：补上正确的 `EmployeeSerializer(many=True)` 会被 ViewSet 的分页推断**二次覆盖**成 `PaginatedEmployeeList`（`openapi.py:1486` → `:1492-1518` → `_get_paginator()`），即「显式 `responses` 不敌分页推断」。**解法用库内建旁路**：`responses` 传 **raw dict** 命中 `openapi.py:1471-1475` 的 `isinstance(serializer, dict)` 分支，该分支显式 `serializer = None` → `:1486` 的 `_is_list_view(None)` 恒判 False → 整条「数组+分页」推断分支一并跳过。**`core/schema.py` 零改动**（对比 A-44 需新增 `ForceFilterDiscoverySchema`）。**连带规避的 OS-5 反向失真**：`many=True` 还会翻转 `_is_list_view()` 打开 `get_filter_backends()`，给该 PUT 端点（直接调 Selector、**全程不跑 `filter_queryset`**）凭空加 5 条运行时从不消费的查询参数（`department_code` / `employee_department__department_code` / `employee_status` / `ordering` / `search`），raw dict 旁路同时跳过该分支故副作用不产生。**新增护栏 3 条**（`test_employee_openapi_contract.py`，追加不新建文件 DR-1）：`test_sort_response_is_bare_array`（**完整 ref 路径**断言——raw dict 是字面量、组件名拼错时 spectacular **不报错**（实测 `EmployeeTYPO` 照常生成、退出码 0），子串匹配会漏过前缀撞名，故**额外断言组件存在**）、`test_sort_declares_no_runtime_unused_params`（反向护栏）、`test_sort_change_does_not_affect_list`。**先红后绿已实测**：`git checkout` 还原后 `test_sort_response_is_bare_array` FAILED（1 failed, 8 passed），恢复后 9 passed；**错误解法反向验证**——改用 `many=True` 实测得 `PaginatedEmployeeList` + 7 条参数，证明两条护栏非摆设。基线逐叶子 diff **仅 3 处**、全在 sort 端点（`schema/$ref` 删 / `schema/items/$ref` 增 / `schema/type` 增），其余端点 / components / parameters **零漂移**；与代码改动**同 commit**（本地无 oasdiff，CI `api-schema-check` 比对「仓库内基线 vs 现场重生成」，同 commit 即一致）。验证：`apps/usermanagement` **185 passed**、search 契约 **16 passed** 无回归、ruff check/format + C90 全过、`mypy --strict` 27 errors / 12 files 与存量一致（改动文件零错误）、`spectacular --validate` 23 warnings (17 unique) / 23 errors (6 unique) 与存量一致、`check_duplicate_invariants` PASS、`check_api_doc_consistency` V-1~V-4 全通过。**前序误登记订正**：前序会话把现象误记为「基线为 `PaginatedEmployeeList`」并在代码注释中留痕，实测基线为 `{"$ref": "#/components/schemas/Employee"}`（**单对象**）；真实成因是**两个失败模式叠加**——无声明时判 False 跳过数组分支产出单对象、补 `many=True` 时判 True 被包成分页对象，**两条路都不是裸数组**；错误注释已随修复删除。**规则留痕**：本条**不新增业务规则条文**，既有 OS-5 / OS-7 已覆盖所需防线，同类端点增多时再考虑增补 §4.8 条款。
- **v2.9.53 (2026-09-28)**
：关闭 **B-25**（DR-1；BF-053 / BF-054 / BF-055）+ **参数层 58 条清零**（承接 v2.9.52 遗留，§1.8 新发现义务）——**B-25 修复**：① 合同支付金额三处分叉收敛为 `contract_service.py` 单一重算实现 `_recalc_paid_amounts`（含 `_parse_paid_record` / `_sum_active_paid`，脏 JSON 三段容忍：金额非数字、数组型纯文本、缺 payments 键），`add`/`delete`/`approve` 三处共用；② 新增批量回填 `add_payment_record_batch` + `POST /contracts/{recordcode}/payment_record/batch/` 端点（内部 add→approve 收敛为一次请求，`status` 不开放）；③ 创建时 `amount_paid` 规范化为一条 `approved` 期初付款记录（`payment_method="opening_balance"`），创建后无条件重算——**无 DB 迁移**；④ 序列化器/视图接通（Create `amount_paid` 可写、`paid_record`/`amount_unpaid` 只读；Update 三字段全只读；批量创建 item 补字段；单条付款端点接受 `payment_date`/`payment_method`；`perform_create` 改道 Service 修复 REST 绕过）；⑤ 前端接通（`ContractForm.vue` Create `submitData` 补 `amount_paid` + Edit 禁用提示、批量导入后端接收）。**参数层 105 条清零**：注释层（`docs/api_field_annotations.json`）补 130 项 / 裁 89 项覆盖 98 条文档侧差异（说明列采自 Model `help_text`，13 个无 help_text 字段显式撰写；历史遗留 3 个枚举表全量重填——`asset_current_status` +3、`storage_type` +1、`contract_type` 6 键因 `v2.9.52` 期初书写与 choices 演进残留而逐条订正）；2 处代码侧缺口以 `@extend_schema` 显式补齐（`asset_view.py::combined_details` 必填 `asset_code` 路径参数、`out_asset_view.py::recyclable` 15 个运行时真读的查询参数），`api-schema-baseline.json` 重导出。**生成器接管口径**：v2.9.52 登记时误记为「30 张表生成器未接管需扩展扫码」，实测与 `double-check.py` 复核——**生成器早已全量接管 105/105 区域（11 枚举表 + 94 参数表）**，剩余差异全在**参数表说明列**（人工维护层），非枚举区未接管；**无需改动生成器代码**，靠注释层数据补全即可，本轮据此执行（用户在"扩展生成器"与"补数据"间已确认补数据方案）。**CI 接线**：`ci.yml` 新增 `api-doc-generate` job（`generate_api_field_reference.py --check`，fail-closed，需 `backend-lint` 先行）。验证：后端 `pytest apps/assetmanagement -q` **955 passed**、合同 Service/API 定向 **80 passed**、`makemigrations --check --dry-run` 零变化、ruff / C90 通过；生成器 `--write` 105/105、`--check` exit 0、护栏 V-1~V-4 全绿（参数表违规 0）；前端 **1898 passed**、整体覆盖率 **92.8%**、type-check / lint / format:check 三项 0；基线重导出后 `drf-spectacular` 报 23 errors（6 unique）为存量 APIView serializer 猜测失败（public_scan_view / RBACTokenRefreshView / notification / unregisteredasset），非本轮引入。前端 `Format.ts` 按引用扫描清理 **3 个零调用方死映射**（`assetStatusMapping` 纯别名 / `contractSettlementStatusMapping` 已弃用 / `assetTypeMapping` A-9 虚构分类——原估 4 个，`userStatusMapping` 有内部真值链 `getStatusDisplay` 活引用故保留，据实订正）；`wasteasset.ts::WasteAssetStats` 与后端统计端点真值对齐（`total_waste` / `current_year_count` / `monthly_distribution`，原 `total_waste_assets`/`this_year_waste`/`monthly_waste[]` 为虚构）。
- **v2.9.52 (2026-09-28)**：新增 **G-7** 字段/枚举层护栏（§1.8 新发现义务）+ 枚举层 11 表全量代码化——`API详细文档0608.md` 的枚举表原为纯手写，是「schema 基线的第二份副本」在**字段取值层**的残留（G-6 只覆盖路径层）。新增 `scripts/generate_api_field_reference.py`（CLI `--bootstrap`/`--check`/`--write`）+ `scripts/api_field_reference/`（`codesource.py` / `docparser.py` / `annotations.py` / `render.py`）：枚举值与中文标签取自 Django `TextChoices.choices`（**28/28 字段均有 label，经 `manage.py shell` 内省实证，无需数据库**），参数表字段集取自 `api-schema-baseline.json`，说明列归人工 `docs/api_field_annotations.json` 三层分工。**枚举层分诊结论**：14 张表 → 9 张按代码重生成 + 2 张改字段名（`scene_type`→`scenario_type`、`handling_method`→`handle_type`）+ 3 张删除并定性：① `outasset_current_status` 是 `OutAssetSerializer` 的只读投影 `source="asset_recordcode.asset_current_status"`，**不是筛选或独立枚举**（原表 4 值恰为资产状态子集，掩盖了投影性质）；② `contract_settlment_status`（拼写错误）与 ③ `asset_type_category` 在全仓 choices / schema 基线 / 序列化器中均零命中，属虚构表。代码侧新增 14 个枚举值已同步（`asset_current_status` +3、`storage_type` +1、`contract_type` `purchase`→`tender_procurement`、`outasset_type` +1、`operation_type` +8）。**生成器自检抓出 5 类自身缺陷**（均已修，非文档问题）：① 角色标记只认四类（`查询参数|请求体|路径参数|返回字段`），导致 `**items 子项**:` 这类**同端点第二张表**继承前一角色 → 两表合并互相渲染，实测 `PUT /users/departments/sort` 产出 **4 行伪 `| field | note |`**——修法为**以整行粗体标签本身为角色**（`sub:*` 角色不做对账、只按注释渲染），并要求标签行不得带正文（`**权限**: IsAdminUser` 不误判）；② annotations 以 `(端点, role)` 为键，该二元组**不唯一**，子表与父表撞键——随①一并解决；③ 留白探测取自分隔线，但本文档约定与分隔线不一致（数据行 `| x | y |` 配 `|----|----|`），只看向隔线会把留白表全部误判为紧凑表——改用**表头/数据行**探测；④ `current_role` 遇空行不重置，跨小节串味；⑤ query/body 撞键与 path 参数未提取。**最终 diff 仅 25 增 / 41 删**，逐行核对与 Django 内省结果吻合、零附带损伤（首版曾达 441 行排版噪音 + 伪字段污染，均由上述自检暴露）。生成范围显式排除并留痕：全文 110 个 `参数/字段` 表中覆盖 94，排除 §3 两个手写响应示例与 **14 张数据模型表**——后者经用户拍板排除，理由为**人工策展子集**（排除 `id`/`created_at`/Django auth/M2M 字段，同时含 serializer 计算字段与查询别名），与 `_meta.get_fields()` 无对应关系，强生成即失真。验证：`--write` 同步 105/105 区域、`--check` 枚举层阻断清零（参数层余 105 条：98 文档侧 + 7 代码侧，**尚未处置**）。参数层结论与 8 个 `@extend_schema` 缺陷端点留待 v2.9.53 登记。
- **v2.9.51 (2026-09-28)**：手写 API 端点表退役（双源治理，§1.8 新发现义务）+ 新增 **G-6** 护栏——`asset_management_backend/docs/API详细文档0608.md`（§4「资源端点列表」+ §5 请求参数表的 `类型/必填/约束/默认值` 列）与 `docs/API.md`（186 行端点表）均为 `api-schema-baseline.json` 的人工副本，差异实测集中在四类可机械修正的写法（缺 `/v1` 前缀、路径参数名过时、action 名过时、模块挂载前缀），**无一「端点不存在」**——故定性为**维护成本**而非内容失真，退役理由据此写准（此前误记为「内容失真/另一版本系统」，已订正）。执行：`0608` 删 §4（与 §4.1~§4.x 路径完全重合，零信息损失）、后续章节重排（§5~§10 → §4~§9，目录锚点同步修正）、请求参数表与数据模型表收敛为 `字段|说明`、全部路径补 `/v1` 前缀并对齐基线真值、`/api/v1/auth/token/` 标注已退役并指向 `/api/v1/auth/login/`；`API.md` 保留运维端点表与字段参考。**新增 `scripts/check_api_doc_consistency.py`**（V-1~V-4，计数全部由提取器运行时枚举，文档与脚本不留魔法数字）+ `--self-test`（7 个内存负样本证明规则必红 + 正样本不误报，CI 先跑自检再跑护栏），接线 `ci.yml::api-doc-guard`。**自检抓出两处守卫自身缺陷**：① `MODULE_PREFIX_RE = ^/api/v1/[a-z-]+/$` 豁免范围宽于真实模块，`/api/v1/ghost/` 这类写错端点会静默通过——改为从基线派生挂载段（`module_segments()`），新增模块自动跟随；② V-3 原只查非 v1 路径，「已补 v1 前缀的端点清单」会整个溜过——改用全路径提取器。转换脚本首版另产出 139 处表头重复（`slim_tables` 重复追加已输出表头）且退役块只换标题未删原正文，均由恢复备份重写函数修正（表头判定改为「本行是表头且下一行是分隔行」整表消费；退役块须跳到下一个 `---` 收尾）。**A-45 降级入 C 区**（前端 composable 分层与命名不统一，用户拍板「仅留痕不迁移」）。契约零变化（纯文档 + 护栏 + docstring），`api-schema-baseline.json` 无需重导出。验证：`--self-test` 7/7 通过、护栏 V-1~V-4 全绿（V-1 违规 0 / 端点清单表 0 / 请求参数表违规 0）、`test_employee_search_contract.py` 16 passed、`BF-052` 全仓残留 0、`ci.yml` YAML 解析通过（14 jobs）。
- **v2.9.50 (2026-09-26)**：**订正 v2.9.49 / A-44 遗留① 的事实错误并关闭该遗留**（BF-051，后端 commit `5ed31d6`）——原文写「`securitySchemes` 空但全局 `SECURITY` 引用 `BearerAuth`（HEAD 即如此，存量）」，两处均不准确：**① 现象**不是「空对象 `{}`」而是 `securitySchemes` **键整体缺失**；**② 定性**不是无关的存量，而是**本项目认证声明链路整体缺失**——根因是 `config/settings/base.py` 的 `"SECURITY_SCHEMES"` 属 drf-spectacular 0.29 **不存在的设置项**、被**静默忽略**（库 `settings.py` 中 security 相关只有 `'SECURITY': []`），而 `components.securitySchemes` 的条目**只**由匹配到的 `OpenApiAuthenticationExtension` 注册（`openapi.py:352-360`）、`"SECURITY"` 仅注入裸引用不物化（`openapi.py:362`），故 **267 个 operation（面 = 100% 端点）全部悬空引用 `BearerAuth`**，且全仓认证扩展数为 0。修法：新增 `apps/authusermanagement/schema.py::JWTCookieAuthenticationExtension`（`name = ["BearerAuth", "cookieJWT"]`——**必须沿用 `BearerAuth` 原名**，改名等于制造 267 处新悬空；cookie 名读 `settings.JWT_AUTH_COOKIE_ACCESS` 不硬编码），并**显式覆写 `get_security_requirement` 返回 `None`**（基类默认对多 name 返回 AND 语义字典，与运行时「Bearer 优先、Cookie 兜底任一即可」相反）；`apps.py::ready()` 显式 import（扩展靠 `__init_subclass__` 入 `_registry` 但库**不做模块自动发现**，漏 import 即静默失效）；删除 `base.py` 的自造配置块。**护栏 7 用例**（`test_openapi_security_schema.py`），核心 `test_no_dangling_security_references` 遍历全量 operation 逐个校验 scheme 引用可解析；**先红后绿已实测**（移除 `ready()` → 3 条转红并逐条列出全部悬空 operation）。门禁：全量 **1608 passed**；ruff/format、C90 通过；改动文件 `mypy --strict` 零错误（3 处定向 ignore 均有注释说明第三方类型契约缺口；余 3 条在 `models.py` 为存量）；基线 diff **仅 +13 行 / 0 删除**、`operation` 层**零变化**；`could not resolve authenticator` **0 命中**、warnings 287 → 23、errors 24（6 unique）不变。运行时行为零变化，未触 §1.3。**同时留档一条方法论订正**：BF-051 初次登记把「问题大小」与「修复成本」混为一谈（因误判修法会改动 267 个 operation 而延后），实际二者独立——问题比预想更严重，而修法可做到 operation 数组零变化。
- **v2.9.49 (2026-09-26)**：关闭 **A-44**（DR-1；BF-049 / BF-050）——OpenAPI 声明失真的**两条独立**机制在多端点重复发生：① `AutoSchema.get_filter_backends()` 的 `_is_list_view()` 门控（非 list 响应**整体关闭**筛选参数发现，重复面 = 员工 `export` + `statistics` 同一 ViewSet 2 处）；② `@extend_schema` 手工声明「同名覆盖、不校正」（重复面 = `statistics` 幽灵响应/参数 + `global_search` 削平 enum 共 3 处）。**订正 BF-049 原登记的根因误判**——把机制 ② 当成 BF-049 根因，实测不成立（同 ViewSet `list` 端点同带 `parameters` 却参数完好，且 `operation-logs/export/` 手工 `parameters=` 正常产出）。修法：机制 ① 收敛为通用件 `core/schema.py::ForceFilterDiscoverySchema` + ViewSet 显式 opt-in `frozenset({"export_excel", "statistics"})`（**禁改全局启发式**；OS-2 记录「名单取 action **方法名**、写错静默不生效」这一最易复发坑，首版即踩中）；机制 ② 的共享声明收敛为 `core/excel_export/schema.py::EXPORT_ACTION_SCHEMA`；`EmployeeStatisticsDataSchema`（`inline_serializer`）替换错误响应组件，删 `PaginatedEmployeeDetailList`（唯一引用点）与 3 条幽灵参数。**DR-5/BR-6 强制拆分**：`employee_view.py` 505 行 → `EmployeeQueryActionsMixin`（260 行）+ 主类 376 行（拆分是修复的**前置条件**，非顺手重构）。**新增护栏** `test_employee_openapi_contract.py` 6 用例——含**反向护栏**（10 个裸资产导出端点不得被过度声明，「文档超前于运行时」同属失真，OS-5 双向红线）；断言值取自 `EmployeeStatus.choices` 权威源不硬编码（首版硬编码臆造成 `on_leave`/`resigned`，被自己的测试抓出实测为 `left`/`retirement`）。BF-049 标注**部分修复**：其余 10 个资产导出端点运行时不跑 `filter_queryset`，只声明 `limit`/`offset` 属**如实**。规则留痕：backend-business-rules.md 新增 **§4.8**「OpenAPI 契约声明细则」OS-1~OS-7，v1.17（并订正 v1.16 只改 changelog 未升头部版本的失真）。门禁：全量 **1601 passed**；ruff check/format、C90、BR-4 全过；改动文件 `mypy --strict` 零错误（全量 **27 errors / 12 文件**为存量，未新增）；基线 diff **仅 2 个目标端点** + 组件 ±2，`/list` `/search` 及 11 个导出端点零变化；`spectacular --validate` 退出 0。**遗留**：① ~~`securitySchemes` 空但全局 `SECURITY` 引用 `BearerAuth`~~ **已于 2026-09-26 由 BF-051 关闭**——订正：并非「空对象 `{}`」，而是 `securitySchemes` **键整体缺失**，根因是 `base.py` 的 `"SECURITY_SCHEMES"` 属 drf-spectacular 0.29 **不存在的设置项**、被静默忽略，导致 267 个 operation 全部悬空引用 `BearerAuth`（面 = 100% 端点）。修法为 `apps/authusermanagement/schema.py::JWTCookieAuthenticationExtension`（`name = ["BearerAuth", "cookieJWT"]`，`get_security_requirement` 返回 `None` 使 operation 数组零变化），基线 diff 仅 +13 行；② `?search=` 与 `?keyword=` 匹配语义不一致，未处理。**〔2026-10-13 订正：已于次日 `c1ff7dd`（2026-09-27）消解——双语义定性为既定设计并护栏化（`employee_search.py` + 16 条合同测试），前端 keyword-only，不做参数统一；本条为登记时点（2026-09-26）留痕〕**。`oasdiff breaking` 判定仍待 CI `api-schema-check` job（本地无该工具）。
- **v2.9.48 (2026-09-26)**：关闭 **A-42**（DR-1 / DR-3，BF-047）——员工域「当前可见员工集合」四处分叉收敛为 `EmployeeViewSet._filtered_employee_queryset()` 单一入口，`list` / `global_search` / `statistics` / `export` 四条路径共用；新增 `apps/usermanagement/employee_filters.py`（本项目首个 FilterSet 类）以显式 `field_name` 修复 `department_code` 业务名在列表/搜索两分支的**静默失效**（前端零改动，别名保留不删以免触发 §1.3 参数删除审批）；`ExportExcelMixin` 新增 `get_export_queryset()` 钩子而非直接 `filter_queryset`（后者会连带改变 10 个资产导出端点行序/搜索，越界），11 个未覆写端点行为字节级不变；`employee_status` 保留 `ChoiceFilter`（初版误用 `CharFilter` 导致 OpenAPI enum 静默消失，重导出时发现即回退并注释留痕）；`search_employees(keyword, base=None)` / `get_employee_statistics(queryset=None)` 支持在调用方 queryset 上叠加。前端配套：`usePaginationSearchState` 新增可选 `onSearchStateChange`（含 `clearSearch` 出口，否则清空后关键词残留）、`userStore` 模块级 `currentKeyword`（trim 归一化）、`useUserExcelExport` 转发 `params`。验证：后端先红后绿 15 failed → 37 passed、全量 1581 passed / 85.86%、ruff + C90 0、mypy strict 216 files 0、schema components 零漂移且参数仅 `+department_code` ×3、护栏 G-1~G-5 PASS；前端先红后绿 3 failed → 14 passed、全量 138 files / 1893 tests passed、statements 92.72% / `userStore.ts` 98.46%、三项检查全 0。**新登记 B-24**（员工域无行级 RBAC，B12 模式，BF-048）——编号跳过已退役的 B-22 / B-23（已归档为 A-25 / A-24），避免同号二义。契约纯增量未触发 §1.3，`api-schema-baseline.json` 已重导出。**收尾复查修正**：`global_search` 原手工声明的 `employee_status` / `department_code` 已删除——前者曾覆盖 FilterSet 自动注入的 enum/title（基线削平为裸 string），属 `@extend_schema` 同名覆盖机制，与 BF-049、BF-050 同源；重导出后 `employee_status` 与 HEAD 逐字一致，基线 13 处删除全为 description 字符串。**新登记 BF-050**（statistics 200 响应误声明为 `PaginatedEmployeeDetailList` + 多余 `name` path 参数 + 虚假分页参数，全仓唯一 path 参数不匹配处）。告警归因：287 warnings / 24 errors 全为存量且与本次零交集（6 unique error 均为非 GenericAPIView 的 serializer 猜测失败，分布在 public_scan_view / authusermanagement / notification），dev 与 production settings 计数一致，exit code = 0。`check_function_length_guard.py` FAIL 为存量（`recycle_asset_service.py` 两函数 53 / 52 行未登记台账，该文件本次零改动）。
- **v2.9.47 (2026-09-26)**：关闭 **A-41**（BF-046，DR-1/DR-4 三重同型，承接 A-40 遗留）——①后端 `ExportExcelMixin` 由 `apps/assetmanagement/views/_export_mixin.py` 迁至 `core/excel_export/`（员工导出因跨 app 依赖无法复用，原会形成第二份实现），11 个 ViewSet 统一引用，`build_excel_export_response(params=...)` 统一 `limit`/`offset` 语义；②前端 `excelExporter.ts` 与 `batchImport/templateExport.ts` 的两套 Blob 下载收敛至 `src/utils/fileDownload.ts::downloadBlobFile()`（含 `Content-Disposition` 文件名解析），`useExcelExport.ts` 通用流程不动；③`OperationLogDetails.vue::buildQueryParams()` 与后端 `operation_log_filters.py::parse_operation_log_filters` 各自成为列表/导出参数解析单一入口。验证：后端 `pytest apps/assetmanagement apps/usermanagement core` **1229 passed**、`core.excel_export` 各模块 89%–100% 覆盖 / 整体 **97.37%**、`ruff`(含 C90) 0、`mypy . --strict` 27 errors 全在 12 个未触碰文件（零新增）、`check_duplicate_invariants.py` PASS；前端 `npx vitest run` **138 files / 1878 tests passed**、type-check/lint/format:check 全 0。契约：Mixin 首挂 `@extend_schema` 使 10 个既有资产导出端点 200 响应声明由错误的 `application/json` 更正为 xlsx 二进制（运行时零变化），`oasdiff breaking` 10 × `response-media-type-removed` 经用户 2026-09-26 人工拍板批准。遗留：员工导出未接列表筛选 → **BF-047**。A-40「遗留」行同步更新为本条已关闭。`api-schema-baseline.json` 已重导（2 端点新增、0 删除、components 零漂移）。
- **v2.9.46 (2026-09-25)**：关闭 **A-37**（审查报告 Q-02，DR-1/FR-3）——`GET /users/employees/search/` 端点在 API 层三处独立 `request.get`（`api/user.ts:66` `getFuzzySearch` + `api/user.ts:98` `getUserByName` + `api/authusers.ts:111` `searchEmployees`）收敛为前者单一实现；连带修正两处契约缺陷：①`searchEmployees` 把 DRF 分页对象当数组返回，改为取 `.results`（后端 `employee_view.py:301` 经 `paginate_queryset`/`get_paginated_response` 返回 `{count,next,previous,results}`）；②`auth_user_username` 为前端虚构字段（后端全仓含 schema 基线零命中），删除虚构类型 `EmployeeBrief`、新增对齐 `EmployeeDetailSerializer`（`fields="__all__"`）的 `BoundEmployee`，`BindAuthUserDialog.vue:34` 改用 `props.authUser?.username`。验证：端点 `request.get` 生产实现 grep = 1 处（另 3 处命中均在测试断言）；type-check/lint/format:check 全 0；整改面 5 files/67 tests、全量 136 files/1860 tests passed；`check_duplicate_invariants.py` PASS（G-1~G-5 未受扰）。契约零变化（未增删改端点与响应结构），`api-schema-baseline.json` 无需重导出。
- **v2.9.46 (2026-09-25)**：关闭 **A-38**（Q-01 迁移触发复杂度门禁，§1.8 新发现义务）——`CommonList.getRowKey` 内"取值→判空→判标量→返回"四步判定完整复制两遍（`props.rowKey` 指定字段 + 14 个回落候选字段），致圈复杂度 11（超 `complexity: 10`）；提取模块级 `ROW_KEY_FALLBACK_FIELDS` 与纯函数 `asRowKey`，主函数降为单循环、复杂度 11→4，语义等价（`rowKey` 空串或值非标量仍回落候选链）。验证：`npx eslint <两组件> --rule "complexity: ['error', 10]"` = 0；`CommonList.spec.ts` 15 passed（3 个 `getRowKey` 用例守护等价性）；type-check = 0。
- **v2.9.46 (2026-09-25)**：Q-01 落地联动——`CommonList.vue` / `SmartListContainer.vue` 由 Options API 迁至 `<script setup lang="ts" generic="T extends object">`（props→类型化 `defineProps`+`withDefaults`、emits→类型化 `defineEmits`、`expose`→`defineExpose`），行类型经泛型 `T` 贯通至 10 个 `*Details.vue` 消费方（`types/common.ts` 的 `SmartListContainerExpose<T = unknown>` 以默认参数保持消费方零改动）；迁移使 vue-tsc 暴露 11 处既有类型漏洞（`selectedRows: object[]` 传入各实体数组，原被 Options API 的 `any` 插槽推断掩盖），经泛型化合法消解。全仓 117 个 `.vue` 的 `export default defineComponent` / `methods:` / `<script lang="ts">` 三标记均归零。验证：type-check/lint/format:check 全 0；全量 136 files/1860 tests passed（较基线净增 3 files/29 tests）；触及文件 complexity 门禁 = 0；`npx vitest run --coverage` = 0（整体 93.15% stmts/87.54% branch/93.93% lines ≥80%，Store 97.89%/92.17%/94.55% ≥90%）；`check_frontend_invariants.py` PASS（FR-6 composables 46 文件 0 孤儿、FR-8 stores 30 文件 0 超限）。两组件迁移前**零测试覆盖**（284 处引用），已补 27 个测试锚（CT-1/CT-4）。
- **v2.9.45 (2026-09-23)**：关闭 **A-35**（DR-2）——`common-forms.scss` form-container 内嵌 `.card-header` 块（原 :35-58）与独立 `@mixin card-header`（原 :647-670）同体样式双写收敛：内嵌 24 行替换为 `.card-header { @include card-header; }`（3 行，净 -21 行），保留外层包裹防子选择器（`.el-icon`/`span`）作用域污染；第三处 `info-card` 简化头部判定保留。验证：`build-only`/`type-check`/`lint`/`format:check` 全绿 + 编译 CSS 抽查值一致（DamagedAssetForm/UserBatchImport/DamagedAssetBasicDetails）。

- **v2.9.43 (2026-09-23)**：关闭 A-33（DR-1，BR-4 拆分核查连带）——`update_outasset` 使用地点落库三段手工逻辑（原 out_asset_service.py:215-217）与既有公共 helper `_build_asset_people_update`（:135-147，create/update 两写路径共用）语义重复，判定「业务逻辑唯一实现」违反（§1.8 新发现义务登记）。修复：`update_outasset` 改传 `update_data.get("outasset_using_location")` 复用 helper、删除手工三段（净删 3 行）；同类 nowrap 审计快照内联（before/after 组装）一并抽出为 `_build_update_audit_snapshot`（26 行）。联动效果：`update_outasset` 53 → 37 逻辑行，BR-4 护栏由 FAIL（唯一未登记超长函数）转 PASS（0 未登记 / 0 超限台账）；`_build_asset_people_update` 全仓收敛为 def :135 + 消费 :161/:227 三引用。验证：`check_function_length_guard.py` exit=0、`test_out_asset_service.py` + `test_out_asset_view_api.py` 定向回归（含 `test_update_out_asset_using_location` 双表同步与 `test_update_out_asset_with_people_and_location` 快照不重写断言）、ruff 0 新增、mypy scoped 0 新增。契约零变化，`api-schema-baseline.json` 无需重导出。
- **v2.9.42 (2026-09-22)**：批次③ 批量删除视图层手写 action ×13 → `BatchDeleteViewMixin`（关闭 A-32，#10 三批修复计划最后一笔；A-21/A-15/A-31 的 view 面）——`core/batch_mixins.py` 新增唯一 `batch_delete` action 骨架（4 差异类属性 serializer/service/passes_operator/passes_user + 2 差异钩子 prefilter/invoke），`batch_delete_invoke` 对类属性普通函数 `__func__` 解绑（防实例绑定 ViewSet 致使 Service 多收 self）；12 框架 ViewSet + unregistered 13 处手写 action 全部删除改类属性声明（damaged/repair/lifecycle/asset +passes_user；department/employee +passes_operator=False；asset 覆写 prefilter；lifecycle 覆写 invoke 注入 delete_service_method；repair 专属 @extend_schema 移入 extend_schema_view 逐字保留）；unregistered 收编（新 `UnregisteredAssetBatchDeleteSerializer(BaseBatchDeleteSerializer)`，弃手写 `if not ids` 400 → 200 noop 对齐全仓）；新增 core Mixin 4 用例。唯一行为漂移=unregistered 空 ids 400→200 0/0（前端双层禁用态防护已核实）；schema 14 处 batch-delete description 由旧 docstring 统一为骨架文案（旧文案描述已删除实现，失真；M-3 非破坏性漂移，已重导出随 PR 提交）。验证：`rg "def batch_delete\(self" apps` = 0（core=1）、定向 batch 140 passed、全量 1053 passed、ruff scoped 0 新增、mypy scoped 22 = HEAD 存量 0 新增、`manage.py check` no issues、护栏 G-1~G-5 PASS、schema 重导出已提交。
- **v2.9.40 (2026-09-22)**：批次②a broken/lost/found destroy 硬删→软删对齐批量语义并承接批次①的 user 透传（A-31 边界声明闭环）——`_lifecycle_base.py::AssetLifecycleViewSetBase` 新增 `destroy` 覆写（镜像 repair_asset_view.destroy:136-145：`get_object()`（作用域 404 兜底）→ `getattr(AssetLifecycleMixin, delete_service_method)(..., user=request.user)` → `success_response(data={"recordcode": obj.recordcode}, message="删除成功")`），替换 `core/mixins.py::ResponseWrapperMixin.destroy`（:193-215，此前为 `perform_destroy` → `instance.delete()` 物理删除）；三视图集 destroy 由此与批量删除同语义（软删 + 审计 + `[HALT]` 已在 Service 层）。响应体 `data` 由 `{}` 变 `{recordcode}`——前端 `brokenAsset.ts:57` 仅 `unwrapResponse(request.delete<void>(...))` 消费 `code==0`，跨端契约未破坏。测试三处 destroy 断言改软删语义（`all_objects.filter(is_deleted=True)` + data.recordcode + 审计 DELETE 落库），repair 两用例不动。验证：view+snapshot 定向 48 passed + ruff 0 + mypy scoped 0 + `manage.py check` no issues。契约零变化，`api-schema-baseline.json` 无需重导出。
- **v2.9.39 (2026-09-22)**：批次① 生命周期销毁删除写路径部门作用域收口（关闭 A-31，B12 模式，#10 三批修复计划第一笔）——四单删方法（`delete_repair/broken/lost/found_asset`，asset_lifecycle_mixin.py:193/:227/:250/:290）加 `user: Any | None = None` 尾参并插行级校验（`if user is not None and obj.asset_recordcode is not None: AssetSelector.ensure_asset_visible(...)`，越权抛 `ASSET_NOT_VISIBLE`）；两批量方法（:344/:368）加 user 闭包逐条透传（Option B，不经 ids 预筛，success+fail==total 契约保持）；四单删补 `# [HALT]`；View 三处透传 `user=request.user`（_lifecycle_base.batch_delete / repair_asset_view.destroy/batch_delete）。新增 `TestDeleteServiceUserScope` 5 用例（部门 A/B 夹具镜像 A-29；软删断言经 `all_objects`——默认 manager 隐过滤软删行）。单独删/批量跨部门拒绝语义齐全，越权误删零发生。修复 `is_deleted` 断言初版走默认 manager 落空。验证：定向 52 passed + 生命周期 view 41 passed + b5 快照 8 passed + selector/rbac 32 passed + `manage.py check` no issues + ruff 0 + mypy-scoped 0 新增（37 存量均在他文件或测试既有 no-untyped-def 风格）+ 护栏 PASS。契约零变化，`api-schema-baseline.json` 无需重导出。
- **v2.9.38 (2026-09-22)**：关闭 B-21（DR-1 IntegrityError 兜底收敛）——`core/exceptions.py` 新增 `re_raise_or_map_integrity_error(exc, column_token, error_code, detail) -> NoReturn`（命中 token → `AppValidationError from exc`，未命中裸 `raise` 原样重抛）；4 调用点收敛（hard_disk_sn ×3：create/update/batch_save + damaged ×1：create_damaged_asset，各删 6-8 行内联改 1-4 行委托）。台账低估订正：hard_disk 内部实为 3 份同构拷贝非 1 份。落点零新增依赖（AppValidationError 同文件，两 service 已 import）；不复用 `exception_handler._parse_integrity_error`（handler 私有/泛化关键字/返回文案，与业务层职责不同层）。helper 裸 raise 重抛经 `python -c` 实证。门禁口径修正：`except IntegrityError` 子句按 Python 语法保留调用点（4 处），收敛的是 token 映射逻辑（全仓 `in str(exc)` 仅 core/exceptions.py:141、apps 服务层 token 映射归零）。验证：三套件 69 passed（语义锁）、ruff 3 改动文件 0 错、mypy scoped 3 文件 0 错（5 存量错误均在他文件：models/selectors）、`manage.py check` no issues。契约零变化，`api-schema-baseline.json` 无需重导出。
- **v2.9.37 (2026-09-22)**：G-5 通用护栏落地 + A-30 影子死文件治理（§1.8 新发现义务登记，A-30 条目见 A 区）——存量扫描实证两处 B-11/B-14 同型残留：`apps/assetmanagement/admin.py`（201 行、admin/ 包遮蔽、`asset_admin.py` 注册 16 模型为超集，整文件死代码）与 `apps/authusermanagement/tests.py`（1 行占位、tests/ 包遮蔽）；删除前先跑 admin 注册冒烟基数（registry 21 模型），删除后复跑逐字节一致 + `manage.py check` no issues，再整文件删除两处含 pyc；护栏新增 `check_g5_no_shadow_modules()`（rglob `__init__.py` 递归断言同名 `.py` 不得并存，覆盖 B-11 全部 5 路径 + B-14 + 深层嵌套），A-23 附带建议的窄化 services.py 检查由此通用检查取代；docstring 退出码注明 G-1~G-3、G-5 阻断。验证：先红后绿（touch services.py → 1 BLOCK → 补 admin.py → 2 BLOCK → 双删 → PASS exit=0）、`pytest apps/authusermanagement apps/assetmanagement -q` 824 passed、`python -m ruff check scripts/check_duplicate_invariants.py` 0 错、全仓护栏 PASS。契约零变化，`api-schema-baseline.json` 无需重导出。
- **v2.9.36 (2026-09-22)**：A-29 例外项加固落地（跨部门越权安全修复）——Service 写路径 approve/reject/update/cancel/batch 全加 `user=None` 透传 + Selector `get_asset_recordcode_for_update`/`get_for_update` 部门作用域收口（B12 模式，越界≡不存在）；View 六动作传 `user=request.user`；两锁查询改 `select_for_update(of=("self",))` 规避可空外连接 NotSupportedError（`of=("self",)` 由可选增强升级为启用技术）；跨部门批量取消返回 `DAMAGED_ASSET_NOT_FOUND` fail_item，success+fail==total 契约保持（不经 ids 预筛）；`TestWritePathDeptScope` 5 用例先红后绿；BatchDeleteSerializer.ids help_text 修正（schema 逐字节无 diff）。验证：定向 54 passed、全量 1048 passed（+5）、整体 81.12%、Service 96.44%、ruff 0、mypy 4 生产文件 0 错、护栏 PASS。Bug 活账本 BF-034 登记。
- **v2.9.35 (2026-09-22)**：A-29 观察项收口（用户复核，doc-only）——① 未预取关联定性为性能取舍非问题，`select_for_update(of=("self",))` 登记可选增强未排期；② 行级隔离实证修正：背底为 View 层 `get_queryset_for_user` + `RecordcodeLookupMixin.get_object()` 404 兜底 + create 路径 ensure_asset_visible(:46-47)，非「Asset 主表兜底」（:172 仅行锁且属 approve 家族）；③ **新登记例外面**：`batch-delete`（damaged_asset_view.py:211-225）直传 ids 零部门作用域，跨部门可取消他人部门待报废记录并连带恢复资产状态（角色门控 IsDeptManagerOrAbove，预先存量于批量删除框架时代）——独立加固项暂不排期，最小形态=ids 预筛或 Service 加 user 参数（B12 模式）。
- **v2.9.34 (2026-09-22)**：关闭 A-29（DR-3 全清，§1.8 新发现义务）——Service 层 5 处裸 `OutAsset/DamagedAsset.objects` 查询下沉 Selector 共 5 新方法（`has_active_outasset`/`get_active_outasset`/`get_outasset_for_update`/`has_active_record`/`get_for_update`，逐字保留查询形态，零行为变化）；归属修正（`:215/:219` 系 A-21 收编残留、`recycle:319` 系扫描新发现，原「审查 #10」指控张冠李戴）；决策反转（A-21「HTML 快照未改写」定案按用户拍板反转，`batch-create-optimization-plan.html` :832/:899 旧码同步 `ASSET_HAS_OUTASSET` 并加注记）；编号冲突规避（A-23 已被 #11 影子死文件占用，顺延登记 A-29）。验证：定向 110 passed、全量 1043 passed、整体 81.11%、Service 96.44%、ruff 0、mypy 0 新增、护栏 PASS、双 grep 0 残留。
- **v2.9.33 (2026-09-22)**：关闭 B-15（审计归一化双实现收敛，DR-1）——删除 `asset_service.update_asset` 内嵌 `_normalize` 局部函数（原 :192-200），before_data/after_data 改传原值，归一化由 `log_operation` :134-135 已落库的 `_to_json_safe` 幂等收口（唯一实现）；删除 `_normalize` 唯一消费的三个孤儿 import（datetime/Decimal/UUID），保留模块级 `import uuid`；docstring 改指写入收口。测试：`test_update_asset_fk_instance` 扩展 FK 实例 + Decimal 快照断言（CT-4 新增锚点），三套件 97 passed、rg 残留零命中、ruff 0、mypy `asset_service.py` 零新增（其余为 dateutil stubs/var-annotated 存量）。否决替代案：utils/ 公共函数（与写入收口方针相悖）、跨模块 import 私有 `_to_json_safe`（破坏封装）。零行为变化、无契约/迁移。<br>
- **v2.9.32 (2026-09-21)**：关闭 A-28（审查报告 #26，DR-1/FR-2）——Excel 导出流程三归一并：两专用 composable（`useOperationLogExcelExport` 112 物理→46 逻辑 / `useUserExcelExport` 168 物理→62 逻辑）重写为「列配置 + 组装」薄壳，流程收敛至通用 `useExcelExport.exportList`（唯一实现），通用版零改动。事实纠偏：方案初稿「User 版在用 additionalData」不成立（`excelExporter.ts:39` 声明但 `exportToExcel` 函数体从不读取，部门映射靠 formatter 闭包），故不新增透传并移除 User 死透传与 spec 断言。行为差异四类按用户拍板统一并留痕（文件名去 page / 错误处理统一 / 弹窗未知异常吞→重抛 / 文案统一）。验证：双 spec 先红 11 failed → 17 passed，`useExcelExport.spec.ts` 8 passed，全量 `npm test` 1912 passed，type-check/lint/format 全绿，`check_duplicate_invariants.py` + `check_frontend_invariants.py` PASS。契约零变化，`api-schema-baseline.json` 无需重导出。另立任务：`ExcelExportConfig.additionalData` 死字段清理。
- **v2.9.31 (2026-09-21)**：关闭 A-27（审查报告 #25，DR-1）——前端双分页响应类型并存收敛：`stores/entityStoreTypes.ts` 的 `ListResponse<T>` 由独立 interface 改为 `types/common.ts` 的 `PaginatedResponse<T>` 派生别名（`Pick` count/results 必填 + `Partial` next/previous/total_pages/page/page_size），5 处领域手写接口（assettype/contract/department/user/storage）同步别名化，删除 18 个 store 的 `next`/`previous` 冗余映射（36 行）与 3 处旧兼容死类型（`ContractListResponseOld` + 注释版 `EmployeeListResponseOld`/`DepartmentListResponseOld`）。纯类型层，零运行时变更（被删键全仓无读取方）；`tsconfig.app.json` 测试目录豁免使 spec fixture 不参与类型检查（既有设计）。验证：`npm run type-check` 0、`npm run lint` 0、`npm run format:check` 全绿、`npx vitest run src/stores/__tests__` 495 passed、全量 `npm test` 1912 passed、`check_duplicate_invariants.py` PASS、`check_frontend_invariants.py` PASS（FR-8 stores 30 文件 / 0 超限）。附带 `prettier --write` 修正 #24 遗留的 brokenasset/recycleasset 格式漂移。契约零变化，`api-schema-baseline.json` 无需重导出。
- **v2.9.30 (2026-09-21)**：B-22（unregisteredasset 审计留痕 try/except×4）经 C10 收尾①收敛为 `_safe_call_audit`（唯一 try/except + getattr 分派），转「已关闭」归档为 A-25，B-21 遗留孤立验证行清理；B 区清空。
- **v2.9.29 (2026-09-21)**：B-23（broken/lost 双胞胎）随 BR-4 B3 完结（guard 0/0）转「已关闭」归档为 A-24，C10 落地证据与验证命令留档；B 区只余 B-22 待修复。
- **v2.9.28 (2026-09-21)**：BR-4 B2 批次登记（审查报告 #21 联动）——新增 B-22（unregisteredasset 审计留痕 try/except×4，C4 已部分收敛为 `_log_create/_update/_approve_audit` 三 helper，delete 内联待收，状态待修复）与 B-23（`mark_asset_broken`/`mark_asset_lost` 状态流转双胞胎，C10 同步统一排程中，六处差异留档）；两者均系 §1.8 新发现义务登记（B2 拆分过程中暴露/沉淀），非新增重复实现，不触发 G-1~G-4 不变量。同批审查报告 #21 追加 B2 拆分修复追踪行与 B2 验证结果。台账由 B2 移除后 4 行（B3 全为 mark_asset_lost 等）→ 保持不变；C10 统一后本条目转亮闭合并移除台账行。
- **v2.9.27 (2026-09-20)**：SC-1 空密钥签名修复（审查报告 #20，安全红线）+ base 抽象基类守卫——① `config/settings/base.py:212` 删除 `SIMPLE_JWT["SIGNING_KEY"] = SECRET_KEY` 物化键：base 加载时快照 `config("SECRET_KEY", default="")` 为空串，simplejwt `api_settings` 命中用户键后永不回落，导致 development/正常部署 JWT 均用空密钥 HMAC 签名（实证空密钥可 decode 任意 token）；删除后 simplejwt `__getattr__` 回落 `DEFAULTS["SIGNING_KEY"] = settings.SECRET_KEY`（运行时、各环境已覆写真实密钥），三环境实证回落正确。② `base.py:34-41` 新增守卫：`DJANGO_SETTINGS_MODULE == config.settings.base` 时 raise ImproperlyConfigured（base 为抽象基类禁止直接部署，模块加载 fail-fast）。③ 修正 :24 不实注释（原称直接部署会抛异常，实为空密钥静默可用）。新增 `config/tests/test_base_settings_guard.py` 4 条（守卫 2 + 回落 2），先红 4 FAILED → 后绿 4 PASSED。非重复代码治理项（SC-1 安全修复），不触发 G 不变量。验证：config/tests 19 + auth 80 + assetmanagement 724 + 其他 211 = 1034 passed；`manage.py check` no issues；ruff 0；mypy `git stash` 前后 23 errors in 10 files 完全一致（零新增，base.py 零 error）。契约零变化，`api-schema-baseline.json` 无需重导出。
- **v2.9.26 (2026-09-20)**：B9 枚举约束收敛（审查报告 #19，BR-3 落地）+ 双枚举豁免留档——生产态字面量归零：`damaged_asset_service.py:80` `to_state="damaged"`→`Asset.AssetStatus.DAMAGED`、`out_asset_serializers.py:208` queryset `"in_store"`→`IN_STORE`、`asset_selector.py:116` 可用资产 Q 两处→`IN_STORE`/`RECYCLED_PENDING`、`dashboard_selector.py:346` `"in_use"`→`IN_USE`；测试侧仅 `test_damaged_asset_service.py` 16 处收敛（构造 7 + 断言 9，用户裁断最小收敛，其余 29 测试文件维持字面量）。靶点修正：报告 `asset_crud_serializers.py:302` 指控不成立（:302 = asset_purchase_number default，该文件零状态字面量）；报告 `:68` 过时实为 `:80`。**豁免留档（新发现义务 §1.8）**：`state_machine/constants.py::AssetState` 为与 `Asset.AssetStatus` 值完全平行的第二套枚举（从字符面环绕 `AssetState.from_string(asset.asset_current_status)` 反解），属 DR-1 更大矛盾面——非字符串字面量，超出 B9 规则射程，建议另立架构任务（state_machine 改消费 `Asset.AssetStatus`，`from_string` 值等价可互换），本次不动；`batch_serializers.py:100` 仓库类型 choices、`operation_log_service.py:306` 记录类型字段、`operation_log_views.py:65` API enum 参数均非资产状态语义。验证：定向 6 套件 145 passed、assetmanagement 全模块 724 passed、ruff 0 错、mypy 4 源文件零新增（20 errors 全为 dateutil stubs/var-annotated 存量，pre-fix 比对确认）；`to_state="<状态>"` 与 `asset_current_status="<状态>"` 生产字面量全仓归零。契约零变化（TextChoices 成员值等价），无迁移，无 G 不变量触发（B9 系 BR-3 规范收敛，非重复模式新增/关闭）。
- **v2.9.25 (2026-09-20)**：D-5 条目联动更新（B2 URL 命名一致性整改，审查报告 #18，跨端契约）——`getassetbyrecordcode` 端点随整体 URL 整改更名为 `get_asset_by_recordcode`（`asset_view.py:190` url_path 变更），证据文本旧路径/旧行号（`:182-187`）同步更新；同批整改关联资产/合同两端点（`getassetbyname`→`get_asset_by_name`、`getcontractByname`→`get_contract_by_name`），方法名与 reverse 名不变，D-5 语义（路径参数优先、query 兜底）不受影响。验证命令保持 `test_get_asset_by_recordcode_path_only`（用例名未变）。非重复代码治理项，账本侧仅做 D-5 路径与行号归档修正；本项非新增/关闭条目，不触发 G 不变量。验证：后端三测试文件 69 passed、assetmanagement 全模块 724 passed；前端 api 2 spec 28 passed、相关套件 104 passed、type-check/lint 干净。

- **v2.9.24 (2026-09-20)**：关闭 A-23（审查报告 #11，DR-1）——`apps/usermanagement/services.py`（277 行）与同名 `services/` 包并存，包优先解析使 `.py` 版为影子死代码（B-11 应用级同型），删除 `services.py` + `__pycache__/services.cpython-313.pyc`，包内 4 文件与既有未提交改动不动。靶点修正：影子可正常导入（`BusinessLogicError`@core/exceptions.py:72、`ValidationError` 为其别名 :119），死因纯系包优先；旧审查文档 `services.py:527/182` 行号属更老 527 行版本快照。验证：`pytest apps/usermanagement -q` 99 passed（基线 99，净变化 0）；`ruff` 0→0；`mypy` 仅存量 `models.py:122` 零新增；`manage.py check` no issues；符号冒烟 `usermanagement.services.__file__` = `services\__init__.py`。附带登记建议项（未实施）：护栏脚本 `scripts/check_duplicate_invariants.py` 补 `if (BACKEND/"apps"/"usermanagement"/"services.py").exists(): BLOCK`（仿 G-2，约 5 行）防同名死文件复现。**【2026-09-22 追注：该窄化建议已由 v2.9.37 G-5 通用检查取代（A-30），不实施。】**

- **v2.9.23 (2026-09-18)**：AC-61 审计断链修复（用户审计项 B7，独立小批次）——关闭 A-20：`recycle_asset_service.py::create_recycle_asset` broken/lost 分支补齐第二次 FSM 转换审计（`log_state_change`，from RECYCLED_PENDING，to BROKEN/LOST，trigger `recycle_mark_broken`/`recycle_mark_lost`，operator 回退与 `_do_recycle_asset_update` 一致）；该路径此前零测试覆盖，新增 `TestRecycleWithBrokenLostMarks` 3 条（broken/lost 审计断言 + normal 反向回归护栏防过度审计泄漏）。编号冲突规避：既有 B-7（throttles）占用，登记为 A-20。验证：定向 19 passed、回收向 32 passed、全量 1165 passed、整体覆盖率 81.73%、app 级 mypy 26 存量不变零新增、ruff 0 错误。

- **v2.9.22 (2026-09-18)**：B-20 关闭（第 4 处裸查询收敛，独立小批次）——新增 `AssetSelector.referenced_employee_recordcodes`（豁免 #10，docstring 7 项拆分规范化使 inline #7/8/9 与条目一一对应 + 新增 10）；employee_service 预检查块委托收敛、保留闭包注入机制；新增 6 条 selector 单测 + 1 条保管人端到端（申请人路径既有用例自动回归）。全量 1162 passed、整体 81.62%、usermanagement Service 91.60%、mypy 双 app 零新增、护栏 PASS。
- **v2.9.21 (2026-09-18)**：B12 收尾（残留裸查询治理）——关闭 A-19（三处删除守卫收敛至 `AssetSelector.exists_by_*` 新增豁免 #7/8/9 + 删除 waste/damaged selector 各 1 个死方法及 4 个测试；三守卫零孤儿 import；行为逐字节等价，HAS_RELATED_ASSETS 不变）；登记 B-20（第 4 处裸查询 `employee_service.py:348-357` 员工删除守卫直查 Asset，跨 App、返回值 recordcode 集合，收敛需用户批准，待决策）；G-1 黑名单追加 `def get_asset_recordcode_by_asset_code`（A-10 同型死方法防复现）。全量回归：pytest 1155 passed + Service 覆盖率 93.06% + 整体 81.61% + ruff 存量 7 基线不变 + mypy 改动文件零新增。
- **v2.9.19 (2026-09-10)**：登记 B-14 并关闭（R6-03，usermanagement 同型死文件）——`apps/usermanagement/views.py`（894 行）为包遮蔽死文件（B-11 应用级同型：包优先解析），全仓零模块级引用（唯一入向 `urls.py:13` 与包内 `views/employee_view.py:27` 均解析到 `views/` 包，其余命中为历史文档；无 importlib 路径加载），整文件删除。同时修正 C-8 条目过时路径 `usermanagement/views.py:61` → `views/department_view.py:64`（与活实现一致，原路径实为死文件）。验证：`python manage.py check` no issues + 全量 pytest 1074 passed。
- **v2.9.18 (2026-09-10)**：路由直连 API 条目治理落地（自选主判断通过后用户批准实施方案）——eslint.config.ts 新增两个 flat-config 块：① `app/store-layer-no-direct-api` 对 `src/components/**`、`src/views/**` 启用 `no-restricted-imports`（**ESLint v10 实证：`patterns[].group` 仅支持 glob，斜杠正则已废弃，须走独立 `regex` 字段**——初版 group 不触发，print-config + 读 node_modules 规则源码定位后改 `regex`）；正则 `@\/api\/(?!config$|request$|index$)[a-zA-Z0-9_-]+$` 拦业务模块、放行 infra 三入口（config/request/index）；② `app/legacy-direct-api-files` 登记存量 36 文件豁免（24 components 去 2 infra + 15 views 去 1 infra），迁移一个移除一个。验证五步：正向临时文件 `@/api/department` 必报错、infra 三导入不报错（负向）、`npx eslint .` 0 error、type-check 0 错、format:check 通过——五项全绿；临时文件已删。不新增 G 不变量（ESLint 规则即护栏，grep 式不变量会重标 36 存量，与增量语义冲突）。
- **v2.9.17 (2026-09-10)**：D-5 修复完成（Q4=a 冻结经用户解除）——`asset_view.py:185` 路径参数优先、query 兜底（纯路径调用不再必 400，query-only 行为不变，双传路径优先）；补纯路径集成测试 `test_get_asset_by_recordcode_path_only`。对抗审核：400 分支经证为防御性代码（url_path 捕获组 `[^/.]+` 非空约束，路由层无法产生空参数请求——曾试的空串 reverse 用例被 Django 拒绝，改注释说明不设用例）；全仓无第二处 query-only 读取；错误文案未动。回归：test_asset_view_api + rbac 共 42 passed。后端仓随本批提交。
- **v2.9.16 (2026-09-10)**：D-4 修复完成（方案 B 落地，用户拍板）——实测推翻"双份副本"口径：`API详细文档0608.md` 两份逐字节相同（纯 CRLF 镜像）→ 前端版删除；`API.md`/`SECURITY.md`/`TESTING.md`/`WORKFLOW.md` 四份经内容定性为**同名不同物**（后端 27 章端点契约 vs 前端 16 章 api/*.ts 消费文档；服务端安全 vs casl UI 管控；pytest vs Vitest；后端流程 vs GitHub Flow）→ 前端四份加 `FRONTEND_` 前缀去歧义（git mv，内容零改动）；前端内部错拼双份 `ARCHITECUTRE.md` 经定性为独立文档（系统架构设计/依赖红线）→ 改名 `ARCHITECTURE_OVERVIEW.md` 保留；`docs/README.md` 新增"文档索引"段（API 契约权威指向后端 + 六文档对照表）；全仓引用清查零断链。决策 2（文档托管出口 GitBook/Docusaurus）登记为待办，待 D-4 收敛后出方案。D-1 状态见其条目与 v2.9.15 记录（并行会话已完成关闭，本条目早稿中"待实施"表述作废）。
- **v2.9.15 (2026-09-10)**：D-1 关闭——`unregisteredasset` 手写 `batch_create` 收敛至 `BatchOperationMixin.batch_execute`。core `batch_mixins.py` 补齐 `except serializers.ValidationError` 分支（原 DRF `ValidationError` 落 `except Exception` 被吞为 INTERNAL_ERROR，现路由 VALIDATION_ERROR；复用 L30 已导入的 serializers 零新依赖；完整复刻 row_number/input_data 组装；core 变更跨 10 消费方，已声明）；新增 `UnregisteredAssetService.batch_create_unregistered`（services.py，闭包内 serializer 校验 + create）；View 收缩（空/超限 400 原样保留、`resolve_operator` 循环外一次、委托 Service、`BatchResponseHelper.create_response(request_items)` 回写原始 input_data）；Service 内 `pop("row_number", None)` 保证 fail_items 契约与手写版逐字节一致（test_b5 逐键锁定断言零改动，剔除仅本方法生效）。回归：unregisteredasset 76 passed + 消费方 694 passed + 护栏 PASS + ruff/mypy 干净 + Service 覆盖率 90.48%。前序登记见 D 区条目。
- **v2.9.14 (2026-09-10)**：C-10 账本条目状态同步——条目补 ✅ 已修复状态行（63→1 实测收口，附 `eb73f17`/`03f5630` commit 链与残余 1 处 MainView.vue:205 另立专项说明），验证命令更新为新预期值；修复主体见 v2.9.11/v2.9.12 记录。至此 B-13/D-3 待办外，C 区仅余 C-10 残余 1 处（独立专项）与冻结项。
- **v2.9.13 (2026-09-10)**：首页 Row 4 不显示 + 无滚动条修复——根因：App 壳重构（cb7b48f）后 `.common-main` 为 height:100%+flex column+overflow:hidden 裁剪壳，16+ 列表/详情页均经 list-container mixin 入列壳契约，唯 DashboardPage 根容器仍为旧范式 `height:100%`——内容超高被裁剪且无处滚动（与 AssetDetails 断链 bb71ff4 同型，壳契约第三例）。修复：`.dashboard-page-content` 改壳契约三件套 `flex:1 + min-height:0 + overflow-y:auto`（单文件 3 行）。对抗审核：复核者原方案单一 `flex:1` 不充分（flex 子项 min-height:auto 默认为内容高，无 overflow 仍被撑爆裁剪）——三件套缺一不可；卡片内滚 `el-card__body overflow-y:auto`（L253）经查父链无确定高度基准、处于休眠态，与新页面级滚动无冲突，保留；旧范式残留登记：AssetForm.vue / RecycleAssetDetails.vue（表单页嫌疑，待报告另立专项）、AsideMenu.vue（非路由页不适用）。壳契约模式沉淀：新增路由页根容器必须三件套入列。验证：vue-tsc 0 错、lint 干净、全量 vitest 106 文件、vite build 13.97s。
- **v2.9.12 (2026-09-10)**：C-10 收尾修复——表头截断 Bug（thead th 显示不全、有横滚条也无法完整展示）根因实证：C-10 重构把 mixin 的 `min-width: 1200px` 净新增到 CommonList 根规则，EP（2.13.7，table-layout.mjs:90）以 `.el-table` 根 `clientWidth` 计算全部列宽，根被 min-width 撑开后 EP 布局与可视宽度脱节，表头 wrapper（EP 自带 overflow:hidden、不可滚）与主体滚动位移失步 → th 截断。修复：删除 mixin 与 CommonList 两处 `.el-table` 根的 min-width 与 overflow:hidden（后者系 EP 自带同值重复，删除属清理非修复）；`--table-min-width` 令牌退役（消费点清零，宽度下限需求改走 EP 列定义 min-width prop）。对抗审核：`--table-min-width` 残留仅剩退役注释；其余 8 令牌消费点与定义点一一对应；两处根块终态一致。事实更正：EP 实装版本 2.13.7（此前记 2.10.5 系 package.json ^ 范围误读）；`table-layout` 声明在根 div 上为 no-op（仅对 table 元素生效），本次保留属最小 diff。验证：vue-tsc 0 错、全量 vitest 106 文件、lint 干净、vite build 14.33s。详情页视觉有意变化：删 1200px 下限后窄容器下先收缩列宽再出滚动条（历史行为归一）。
- **v2.9.11 (2026-09-10)**：C-10 第一阶段整改完成——`--table-*` 令牌体系（9 变量，variables.css :root）收敛三层表格覆盖战争：common-forms.scss mixin 内层 6 处 `!important` 与死规则 text-align/white-space 清除，CommonList.vue 8 处 `!important` 变量化（删 2 处冗余 text-align——内联 `:cell-style`/`:header-cell-style` 已居中；删 1 处无效力 nowrap），6 详情页 48 处 `:deep !important` 副本收敛为外层 `.table-container` 变量覆盖（统一值：th 16px 12px / td 12px 8px / word-break break-word，CSS 变量跨 scoped 边界继承至内层 th/td）。对抗审核实证：mixin 全部 19 个消费方 style 块均 scoped（含 4 个外链 scss 引入方）→ th/td 规则全为死代码、容器级规则经 scope-id 继承生效，table-layout fixed→auto 翻转安全；EP `.cell` 自有 `white-space:normal` + `overflow-wrap:break-word` 声明 → th/td 层 white-space 无效力（不设令牌），word-break EP 零声明可继承（设令牌）。全仓 `!important` 63→1（仅 MainView.vue:205 移动端菜单，另立专项）。验证：vue-tsc 0 错、全量 vitest 106 文件通过、lint 0 error、vite build 11.47s 成功。视觉回归需用户明/暗双主题人工比对（长数字列换行为敏感点）。
- **v2.9.10 (2026-09-09)**：账本状态标记规范化（用户要求：已完成的修复在账本中标记，免后续不清）——C-9 补 ✅ 已修复状态行（裸引用清零/ECharts 主题化实证，遗留暗色色相决策项注明）；C-11 补 ✅ 已修复状态行（附 cb7b48f/4cddc43/bb71ff4/09d5bc5 四 commit 链）；B-19 执行清单"面包屑 UI"回填 ✅ 已完成（附 466d683/43fb2d8/40816d1 三 commit）。经全账本扫描，其余条目状态标记已齐备（A 区历史关闭项、B-2/B-10/B-11/B-12 已带 commit、D-5 有 ⏳ 标记、C-2~C-8 冻结项维持原判）。
- **v2.9.9 (2026-09-09)**：菜单/meta 双源文案漂移修复 + 菜单结构调整——userdetails 与 departmentmanagement 的左侧菜单文案（AsideMenu 硬编码）与页头/面包屑文案（路由 meta.title）不一致（员工管理 vs 用户管理、通讯录管理 vs 部门-人员管理），以菜单名为准统一：两路由 meta.title 改为 '员工管理'/'通讯录管理'，guards.spec 断言同步（4 处）；通讯录管理菜单项从"员工信息"子菜单（v2.9.8 修复时仍在子菜单内）提升为顶级项——位置在仓库管理之后、员工信息之前，自带 v-if="canManageSystem"（原继承子菜单门控）+ Postcard 图标。明确不改：RolePermDialog '用户管理' 权限标签（绑定后端权限语义）、8 处文件头注释、/org/contacts 独立通讯录页（命名相近易混淆，留档提示）。验证：vue-tsc 0 错、guards 58/58、全量 vitest 1456/1456、lint 干净。
- **v2.9.8 (2026-09-09)**：面包屑 routeMap 字典双写漂移根治——`generateBreadcrumbs` 改为遍历 `route.matched` 派生 `meta.title`（单一事实源，DR-1），彻底删除 31 键局部字典（不留档，git 可溯）；新增路由（roledetails/authusermanage 等）此后自动生效，无需同步字典。实施事实：vue-router 5 在 addRoute 时将相对子路径归一化为绝对路径（dist addRoute L1167-1172），`record.path` 可直接作 crumb 链接——"matched.path 是相对路径"的判断不成立；跳过 `/main` 与含 `:` 参数级，title 缺失跳级；`matched ?? []` 防御裸路由对象。对抗审核（全表 72 路由比对）：3 处文案以 meta.title 为准发生变化（assettypedetails→资产分类类型管理、repairassetdetails→维修记录、auditlogdetails→其它操作日志），属修正字典时代陈旧文案。验证：vue-tsc 0 错、guards 58/58（11 面包屑用例含 6 场景回归防线）、全量 vitest 1456/1456、lint 干净。
- **v2.9.7 (2026-09-09)**：面包屑 UI 专项完成——新建 `AppBreadcrumb.vue`（消费 appStore.breadcrumbs，el-breadcrumb 首次引入）+ `composables/usePageHeader.ts`（MainView L99-108 页头逻辑抽取为唯一实现，DR-1）+ 同目录 `__tests__/AppBreadcrumb.spec.ts` 4 用例（双条件显隐/末项纯文本/非末项链接/空数组不渲染空壳）；MainView 挂载于 .page-header 与 router-view 之间（keep-alive/transition 不受影响）。实施要点：末项按索引判定纯文本（guards 每项均带 path，"有 path 即可点"会让末项可点）；显示条件三重（showPageHeader && settings.showBreadcrumbs && breadcrumbs.length）；组件自带 flex-shrink:0 适配 C-11 flex 链。对抗审核：EP 经 unplugin-vue-components/ElementPlusResolver 按需注册（components.d.ts 佐证），测试需显式注册组件（生产无需）；EP :to 项渲染 .is-link span 而非 <a>（断言按此修正）。验证：vue-tsc 0 错、定向 4/4、全量 vitest 1450/1450、lint 干净。
- **v2.9.6 (2026-09-09)**：任务清单 ①（两个小活合并单 PR）落地——关闭 B-13（UserBatchImport 第 9 处内联导出迁移至 `downloadExcelTemplate`，工具类型拓宽 `TemplateCellValue = string | number`，新增 4 条单元测试）；关闭 D-3（删除 vite.config.ts 注释态 visualizer/compression 副本，**记录"在用 production 块持续引用，导入必须保留"**，防止后续误删）。前端三项检查 + 全量 vitest（105 files / 1446 tests）通过。
- **v2.9.5 (2026-09-09)**：新增 B-19 执行顺序清单（按复杂度分级：低/中/高/冻结四项，含执行顺序建议与前置条件标记），登记用户提供的 Bug 修复顺序清单作为活账本条目。
- **v2.9.4 (2026-09-09)**：全账本状态复核——B-2 确认已修复（`bbccfbe` M-7 删除死副本，原"未执行"标记过时）；C-2 证据同步（types/outasset.ts 副本已删，仅剩 Format.ts）；B-13 复核确认仍待修复（`new ExcelJS.Workbook` 1 命中）；D-3 复核确认仍待修复（vite.config.ts L94-110 注释块仍在）；D-4 复核确认仍待决策（两份 API 文档并存）；C-9/C-10/D-6/C-11 及 Phase 1/2 执行结果复核全部与代码一致（裸引用 0、!important 63 未变属预期、ECharts 硬编码 0、useChartTheme 含 isDark 依赖）。另同步核验文档：修正 Phase 1.3"重建实例"过时表述（与 §2.4 修正一致）、更新后续专项表（层级令牌/表单按钮/分页配置已完成，61 文件归属已决断）。
- **v2.9.3 (2026-09-09)**：登记 C-11（bottom-buttons sticky 悬浮遮盖内容 → App 壳式布局根治，已修复）——共享层 8 处改动（list-container/table-container/bottom-buttons 三 mixin + responsive 两处残留 + MainView/CommonList/SmartListContainer/SearchBar flex 链），16 个列表页零模板改动自动生效；--z-sticky-bar 令牌退役；对抗审核确认例外页（UserDetails/DamagedAssetDetails/OperationLogDetails）经外链 .scss 同样走共享 mixin、无断链；Dashboard/子路由详情/全屏遮罩边界不受影响。同日 D-6 条目追加 sticky-bar 退役说明。
- **v2.9.2 (2026-09-09)**：B 状态同步核实——B-11 确认已修复（后端 `c64675c` 删除 5 个被包遮蔽的死文件）；B-12 确认已修复（前端 `2ced9dd` userStatusMapping 派生化，dismissed 未补系枚举仅三态、派生源为本地图而非 statusMapping 表，两点偏差均记录为合理）；B-13 保持待修复不动。
- **v2.9.1 (2026-09-09)**：D-6 二次核验修正——z-index 实为 4 文件 8 处（初版漏 MainView:165=2000）；"子路由遮罩各页手写无共享 mixin"不实（实为 common-forms.scss 三个 mixin 经 @include 被 13 个详情页复用，仅 AuditLogDetails 游离）；补充"common-list/bottom-buttons 非层叠问题勿误治"边界说明。
- **v2.9 (2026-09-09)**：前端设计审计修复落地——关闭 A-17（handleExportTemplate×8 → downloadExcelTemplate，含删除重复工具 exportImportTemplate.ts）、A-18（page-sizes 字面量×5 → PAGE_SIZE_OPTIONS）；C-4 局部收敛（Damaged/Department 手写 import-guide-card → BatchImportGuideCard，upload-tip 按 09-08 决策保留）；登记 B-13（UserBatchImport 第 9 处内联模板导出残留，待数据规范化后迁移）。
- **v2.8.1 (2026-09-09)**：C-9 精化——dark.css 与 variables.css 的暗色主色（#4a90e2）实为同步（同值），"三源不同步"修正为"SCSS 编译期固化亮色值不随暗色切换"（真正的缺陷是裸引用，非三源值漂移）；修正 v2.8 记录中"LoginDialog.vue 不存在"的误判（该文件存在于 src/components/LoginDialog.vue:75，初核查错路径）。
- **v2.8 (2026-09-09)**：前端设计审计核验——登记 C-9（主色令牌三源不同步：CSS 变量/SCSS 编译期/dark.css EP 变量，暗色修复前置阻塞）、C-10（63 处 !important 覆盖战争 + :deep(.el-table) 重复，登记不立即重构）、D-6（z-index 并列 1000 无层级令牌）。同时核验外部审计报告：大方向属实但多项数字不实（字体违规 25→15、rgba 8→24、400-485 行文件 20→26、LoginDialog.vue 不存在）。
- **v2.6 (2026-09-09)**：ID-2 资产域双约定实证——新增 C-8（detail 路由=recordcode / batch-delete=asset_code 双约定契约特性，含前端防线与防回归断言）；登记 D-5（后端 getassetbyrecordcode 路径参数失效，只登记不动后端）。
- **v2.5 (2026-09-08)**：前端展示页专项登记 C-4~C-7（批量导入上传提示/导入指南区块、详情页双标题结构、列表页骨架组装、底部操作栏浮层），用户决策仅登记不重构（P3 排期外）。
- **v2.4 (2026-08-26)**：H-1 整改落地——新增 A-16（Python 依赖清单双份维护，已收敛单一事实源）；登记 D-3（vite.config.ts 注释态配置副本）、D-4（API 文档双份维护）。
- **v2.3 (2026-08-24)**：登记 D-2（init_production_data 管理命令 3 个字段名 bug，测试发现并修复）。
- **v2.2 (2026-08-24)**：关闭 F-1~F-4/F-6/F-7 共 6 项（A-10~A-15）；B-1 标记已关闭；登记 D-1（F-5 暂不收敛）。
- **v2.1 (2026-08-13)**：落地 C-1 决策（未知状态回退=原始值），新增 A-9；B-1/B-2 确认排入独立 PR。
- **v2.0 (2026-08-13)**：由静态清单重构为四区活账本。关闭原 A-1~F-1 全部 11 条（含证据）；登记本次 2 项修复（A-7/A-8）、2 项待修复（B-1/B-2）、3 项降级/决策门（C-1/C-2/C-3）；新增回归护栏不变量（G-1~G-4）。
