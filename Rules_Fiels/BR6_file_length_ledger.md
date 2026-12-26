# BR-6 文件长度台账（豁免登记表）

> **性质**：BR-6 唯一事实来源。`scripts/check_file_length_guard.py` 以本表判定豁免。
> **创建日期**：2026-09-29（随 D3「建 BR-6 护栏」批次落地）

## 口径定义

逻辑行数 = 物理跨度行数 **- 空行 - 纯 `#` 注释行 - 本文件模块 docstring**

实现见 `scripts/line_metrics.py`（BR-4 / BR-6 共用唯一实现，DR-1）。计算方式为
`len(text.splitlines())` 的物理口径再按上述三类剔除。

**不纳入扫描**：测试文件（文件名含 `test`/`conftest`，或路径含 `tests/`、`test/` 段）、
`migrations/` 目录。用户 2026-09-29 拍板。

**扫描范围**：`apps/`、`core/`、`config/`、`utils/`，以及后端根级 `.py`。

> ⚠️ **勿用 PowerShell `Measure-Object -Line` 速查行数**——它跳过空行，
> 同一文件可低估约 12%（例：`operation_log_service.py` 真实 508 行，它报 447）。
> 本项目已因「`wc -l`（含空行）」与「逻辑行」两种口径混用导致两次误判
> （D3 误指 `contract_service.py`、误判 `operation_log_service.py` 违规）。
> 一律以本护栏输出为准。

## 红线阈值

**500 行**（DR-5 / BR-6）。

## 活跃台账（Active）

> 唯一活跃分区：护栏仅解析本标题起的行（见 `line_metrics.active_ledger_lines`），
> 标题后的「变更日志」等不参与断言。

当前**无活跃豁免**——全仓后端业务 `.py` 均 ≤500。`contract_service.py` 曾于 v1.1
登记 504 逻辑行豁免（BF-242 WIP 越界），BF-246 批已将其压回 500（抽 `_log_contract_status_update`
为模块级 helper 并压缩 docstring），按 :41-43 纪律移除本行，护栏自动校验已达标条目报红。
本护栏**上线即阻断**纪律不变。

> 台账为空时护栏仍应为 `[PASS]`。一旦新增超限文件，须：① 先登记本表再合入，
> ② 同步给出拆分目标与回归测试锚，③ 拆分完成后**移除**本行（护栏会自动校验
> 「台账含已达标条目」并报红，防止台账腐烂）。

| 文件（后端相对路径） | 登记逻辑行 | 拆分目标与回归锚 |
|:--|:--|:--|
| apps/assetmanagement/services/asset_lifecycle_mixin.py | 509 | **BF-260 6-3/4-4 批净增 +16**（HEAD 493→509）：四处 `delete_*` 软删审计补 `before_data`/`after_data`/`related_record_*` 快照字段（BF-254 裁定写侧明文，功能必需不可删）+ 模块 docstring 压缩已尽力。口径直证（`line_metrics.py:94-112`）：模块级计数剔模块 docstring/空行/`#` 注释，函数内 docstring 与代码行均计入；行合并被 `ruff format` 展开证伪、helper 化因函数 docstring 计入反而恶化（+25 实证）。**拆分目标**：四处 `delete_*` 审计调用块（高度同构）抽至新模块 `asset_lifecycle_delete_service.py`（DR-1 单源，与 `_create_transition_record_and_audit` 先例同构），mixin 仅留委托调用——归 BF-260 后续批次。**回归锚**：`apps/assetmanagement/tests/test_asset_lifecycle_service.py`（四 delete 成功/NOT_FOUND/REPAIR_IN_PROGRESS/越权全链）+ `test_asset_lifecycle.py::test_repair_*`。**拆分完成后须移除本行**（护栏「台账含已达标条目」反向断言防腐烂）。 |

## 变更日志

- **v1.2（2026-12-22）**：移除 `contract_service.py` 504 逻辑行豁免条目（BF-246 批收尾）。
  - 起因：BF-246 批在 `contract_service.py` 新增模块级 `_log_contract_status_update` helper
    （合同状态审计单一实现，供 `update_settlement_status` 与新建 `contract_update_service.py`
    共用，依赖单向零成环），逻辑行 487→504 越线。
  - 处置：压缩 helper docstring（依赖单向理由已在模块/视图 docstring 有载）+ 改调点注释压行，
    逻辑行 504→500（恰好贴线，`over_limit = c > 500` 不触阻断）。按 :41-43 纪律移除活跃条目，
    护栏「台账含已达标条目」反向断言随之消除。回归：三合同测试文件 128 passed。
  - 余量提示：500 贴线零余量，后续任何对该文件 +1 逻辑行即越线，须先拆分或再登记。

- **v1.1（2026-12-22）**：登记 `contract_service.py` 504 逻辑行豁免（BF-242 WIP 越界，用户拍板）。
  - 起因：BF-243/244/245 批父仓提交被 pre-commit 文件长度护栏阻断——`contract_service.py`
    工作树含 BF-242 未提交 WIP（`_parse_paid_record` 归一加固 +36/-14 行）推过 500 红线
    （BF-242 登记时点为 487 安全，:12440 追记）。本批零触碰该文件。
  - 处置：用户拍板「登记 BR-6 台账豁免（WIP 越界，非本批）」——登记活跃豁免一条，
    拆分目标归 BF-242 批次自行收口；BF-242 拆分完成后须移除本行（护栏自动校验已达标条目报红）。
  - 同步：「零豁免」表述更新为「一条活跃豁免」；台账空表占位行替换为实条目。

- **v1.0（2026-09-29）**：随 D3 批次创建。
  - 起因：D3 原计划拆分 `contract_service.py`（489 行 / `wc -l` 口径），
    核实后改为 `operation_log_service.py`（508 行）；**再按逻辑行口径复核，
    两者均不违规**（399 / 432 行），**故取消全部拆分动作**。
  - 结论：无违规即无需拆分。本批次交付物转为「护栏 + 口径定义」，
    防止同类违规再靠人工数行发现（人工数行此前已连续出错两次）。
