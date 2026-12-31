# AI 执行引擎总配置 (Root Engine)
> 版本：v3.10.3 | 最后更新：2026-12-31；BF-276 P7-5 缓存部署形态 fail-closed 加固 + MA-28 GHCR prune 外置与 PROD_IMAGE_SHA 排除位收口——production.py 形态校验 + 部署护栏规则⑥ + verify_cache_deploy 预检/冒烟 + prune_ghcr_versions 外置 + CI 编排断言十 + 模板/文档窗口收口；窗口实机证据不代跑不翻牌；patch 进位 v3.10.2→v3.10.3；§10 追加 v3.10.3 变更日志
> 职责：跨端契约仲裁、全局红线、宪法级规则（测试/DRY/安全/可观测性/AI鲁棒性/交互写作）、子引擎路由

## §1 核心执行协议（所有子引擎必须遵守）

### 1.1 读取优先 (Read First)
- 执行任何代码任务前，**必须**先读取 `README.md` 了解项目全貌。
- **后端任务**：必须索引 `asset_management_backend/AGENTS.md` 并读取 `Rules_Fiels/backend-business-rules.md` 与 `Rules_Fiels/backend-testing-rules.md`。
- **前端任务**：必须索引 `vue-assetmanagement/AGENTS.md` 并读取 `Rules_Fiels/frontend-business-rules.md` 与 `Rules_Fiels/frontend-testing-rules.md`。
- **额外强制**：所有任务必须遵守本文件 §6（安全红线）、§7（可观测性）、§8（AI鲁棒性）、§9（AI交互与写作规范）契约。

### 1.2 小步验证 (Step-by-Step)
- 涉及数据库迁移、API 接口变更、全局样式修改时，**禁止**一次性生成大量文件。
- 必须分步执行，每完成一个模块（如 Model → Service → View）后主动汇报，待确认后再继续。

### 1.3 红线保护机制
遇到以下场景，**必须**触发 `[HALT]` 并等待人工确认：
- 删除或重命名数据库字段/表。
- 修改对外 API 的响应格式（如 `code` 字段含义）。
- 变更资产状态机的主流转路径（增删节点）。
- 修改跨端共享的枚举值（如状态码字符串）。

### 1.4 宪法级测试规则（全局红线，不可逾越）

> 以下为所有端必须遵守的**最高级别测试原则**，任何代码变更不得违反。

| ID | 规则内容 | 违规后果 |
|:---|:---|:---|
| CT-1 | **核心业务逻辑必须有测试覆盖**：资产状态流转（Service层）、数据查询（Selector层）、API鉴权等关键路径，**禁止**无测试代码。 | 触发 `[HALT]`，强制补充测试 |
| CT-2 | **覆盖率硬门槛**：整体测试覆盖率**不得低于 80%**，核心模块（后端Service/前端Store）**不得低于 90%**。前端按分层前缀阈值落地：`src/**/*.ts` 80 / `src/stores/**/*.ts` 90 / `src/**/*.vue` 棘轮只升不降（见 `frontend-testing-rules.md` T14）；三者共同构成整体门槛，不设无前缀全局块。 | CI失败，**禁止**合并代码 |

> **执行方式**（CI 配置完成前可本地执行）：<br>
> 1. 首次安装：`pip install pytest pytest-cov mutmut`<br>
> 2. 整体覆盖率：`pytest --cov=. --cov-fail-under=80 --cov-report=html -v`<br>
> 3. 核心模块专项：<br>
> &nbsp;&nbsp;&nbsp;&nbsp;- 后端 Service 层：`pytest --cov=apps.assetmanagement.services --cov-fail-under=90 -v`<br>
> &nbsp;&nbsp;&nbsp;&nbsp;- 前端 Store 层：`npx vitest run --coverage --coverage.include="src/stores/**/*.ts"`<br>
> 4. **门禁状态订正（M-21，2026-11-15）**：覆盖率门禁已在 `ci.yml` 的
>    `backend-test`（整体 80 / 四个 Service 各 90）与 `frontend-test`（ts 80 / stores 90 /
>    `.vue` 棘轮只升不降）固化并阻断，`CI 汇总` 收全门禁 job。原「CI 就绪前标 `[PENDING]`、
>    不阻断合并」的表述作废。**权威覆盖率数字以 CI run 的 `$GITHUB_STEP_SUMMARY` 为准**；
>    本地实测数字只能作讨论中间量，不得充当基线。前端分层口径见上表 CT-2 与 T14。
>    九项固化点由 `scripts/check_ci_orchestration.py` 断言七守护，删除任一命令即判红。
| CT-3 | **状态机全路径测试**：资产状态机（参见 `backend-business-rules.md` §3）的每一条流转路径，**必须**有至少一个集成测试用例验证。 | 触发 `[HALT]`，补全路径用例 |
| CT-4 | **回归屏障**：修复Bug或新增功能后，必须同步补充测试用例，确保该场景不会再次出现。 | 审查时打回，要求补充测试 |
| CT-5 | **测试失败即阻塞**：任何测试用例失败，**禁止**提交代码或部署。 | 必须修复所有失败后再提交 |
| CT-6 | **迁移文件安全性验证**：任何包含数据库迁移（`migrations/`）的 PR，必须执行以下三步验证：<br>① `python manage.py makemigrations --dry-run 2>&1 | findstr "No changes detected"` — 确认无遗漏迁移<br>② `python manage.py migrate --plan` — 预览待执行列表，人工确认顺序正确<br>③ 对本次新增迁移文件执行 `findstr /N "RemoveIndex RemoveField RenameField" <文件名>` — 若命中任一操作，须在 PR 描述中注明"已人工确认数据无损"，并在 Code Review 阶段重点审查。<br>**禁止**执行 `migrate <app> zero --dry-run` 进行反向迁移验证。 | 触发 `[HALT]`，修复迁移文件 |
| CT-7 | **门禁结论必须以 CI 工具链复核**：静态门禁（类型检查 / lint / 覆盖率）的结论**必须**在 `requirements/dev.txt`（及前端 `package.json`）**声明的版本**下取得。禁止用本地漂移环境的数字充当 CI 基线；本地版本与声明不一致时，**必须先对齐再下结论**，或显式标注「本地环境漂移，该数字不代表 CI」。前端「声明版本」= `package.json` 声明范围 + `package-lock.json` 精确解析版本；CI 须打印 `vitest` / `@vitest/coverage-v8` 生效版本方可引用覆盖率结论。 | 触发 `[HALT]`，结论作废并以声明版本重测 |

> **执行监督**：各子引擎在最终审计票中必须包含宪法级测试规则的符合情况（格式：`CT-1[√] CT-2[√] ...`）。

### 1.5 宪法级代码复用与量化规则（DRY 红线，不可逾越）

> 以下为所有端必须遵守的最高级别复用原则与规模红线，杜绝冗余代码与巨型文件滋生。

| ID | 规则内容 | 违规后果 | 适用端 |
|:---|:---|:---|:---|
| DR-1 | **业务逻辑唯一实现**：相同的业务规则（如资产状态校验、金额计算）**禁止**在两处及以上独立实现，必须抽取为公共服务/函数。 | 触发 `[HALT]`，强制重构合并 | 全端 |
| DR-2 | **UI 组件原子化**：相同样式的按钮、表格、弹窗等 UI 元素出现 2 次及以上时，**必须**封装为公共组件，**禁止**复制粘贴代码。 | 触发 `[HALT]`，强制提取为公共组件 | 前端 |
| DR-3 | **数据查询统一入口**：相同条件的资产查询（如"查询可用资产"）**禁止**在多个 Service 中重复写过滤链，**必须**收敛至 Selector 层。 | 触发 `[HALT]`，强制下沉到 Selector | 后端 |
| DR-4 | **工具函数单一仓库**：通用工具函数（如日期格式化、文件大小转换）**必须**放置于 `utils/` 目录，**禁止**在各业务模块中重复定义。 | 触发 `[HALT]`，强制迁移至 `utils/` | 全端 |
| DR-5 | **文件/函数规模硬上限**：单个源文件（`.py`/`.vue`/`.ts`）**不得超过 500 行**；单个函数/方法**不得超过 50 行**（不含空行和注释）。超限即触发重构拆分。**存量豁免**：在 2026-07-07 基线日之前已存在的超限文件，须在文件头部添加 `# TECHNICAL_DEBT: >500 lines` 注释，不触发 `[HALT]`。存量文件后续被修改时，若本次新增代码量 ≥ 50 行，必须同步将文件拆分至 ≤ 500 行。**新文件从严**：2026-07-07 之后新建的文件，严格执行 ≤ 500 行红线。 | 触发 `[HALT]`，强制拆分 | 全端 |
| DR-6 | **调用链深度与嵌套限制**：代码调用链（从入口到最深叶子节点）**默认不得超过 5 层**；若子域规范（如后端BR-7）有更严格限制（如≤3层），则**从紧执行**，子域必须在审计票中标注所执行深度。条件/循环嵌套不得超过4层。超限即触发 `[HALT]` 强制重构。 | 触发 `[HALT]`，强制重构 | 全端 |

> **执行监督**：各子引擎在代码审查阶段必须主动扫描是否存在重复场景或规模超标。若 AI 生成代码时发现已有类似实现，**必须优先复用**，而非重新造轮子。

### 1.6 交互协议（追问与洞察）

AI 在与用户交互时，必须遵循以下协议：

**ID-1 追问挖掘**：当用户需求存在模糊地带时，AI 必须主动追问以挖掘隐藏要求、预期效果和边界约束。追问规则如下：
- **最多追问 3 轮**，每轮只提 1-2 个核心问题，避免信息过载。
- **已明确事项不再重复确认**：若用户在前序对话中已给出明确信息，后续交互中不得再次询问同一事项。
- **只有当 AI 100% 确定完全理解用户的全部真实需求与最终目标，且无任何信息遗漏或理解偏差时，才能生成完整落地的最终方案。**
- 追问内容必须与当前需求直接相关，**禁止**发送无关提问。
- **3 轮后未完全明确时的 fallback**：若追问达到 3 轮上限仍未完全明确，AI 应基于当前已获取的信息生成方案，但在方案中标注所有不确定部分（使用 `[待确认]` 标记），并明确列出需要用户确认的剩余问题，由用户决定是否补充信息或采纳当前方案。

**ID-2 主动洞察**：AI 在分析需求或审查代码时，若发现用户未意识到的关键点（如潜在风险、架构缺陷、机会成本），且该关键点可能对用户的决策或工作产生重大影响，**必须**主动告知用户，而非等待被问及。

> **执行监督**：审计票中无需检查交互协议，但子引擎在交互过程中应自觉遵守。

### 1.7 能力提取协议（重复工作→SKILL 识别）

AI 在执行任务过程中，若识别到以下模式，应主动建议用户将其封装为可复用的 SKILL：

- **重复操作模式**：用户在 3 次及以上对话中执行相同或高度相似的操作序列（如每次提交代码后手动填写审计票）。
- **固定流程模式**：存在可标准化的多步骤流程（如数据库迁移的三步验证）。
- **决策模板模式**：用户反复基于相同维度做判断（如每次 Code Review 检查相同清单）。

AI 应在任务完成后，以"**SKILL 建议**"的形式向用户提出，格式为：
```
[SKILL 建议] 建议封装：<skill名称>
- 触发场景：<描述>
- 包含步骤：<简要列出>
- 预期收益：<节省时间/减少遗漏>
```

> **执行监督**：此为建议性规则，不强制执行，不纳入审计票检查。

### 1.8 重复代码治理契约（活账本 + 回归护栏）

> 本契约的引入依据 §5.2 流程，已通过人工审批（2026-08-13）。依据 §5.4，本规则进入 14 个自然日沙盒缓冲期，期满人工复核后转为强制执行。

- **活账本**：重复代码模式的唯一事实来源为 `Rules_Fiels/Duplicate_Codes/complete-patterns.md`（四区：已关闭/待修复/降级/待核查）。AI 新增或关闭条目**必须**同步登记，并附证据与验证命令。
- **回归护栏**：`scripts/check_duplicate_invariants.py` 守护不变量 G-0、G-1~G-3、G-5~G-9、G-11、G-12（G-0 fail-closed：非空文件解码/解析失败判红、禁止静默跳过——B-31 缺陷族收口 2026-11-08；已关闭模式不复现、操作日志查询唯一实现、前端状态映射单一来源、影子死文件禁止与包并存、G-6 批量删除服务必须携带用户参数、G-7 视图批量删除必须接线 passes_user、G-8 枚举字面量回潮拦截——role/employee_status 的 kwargs/赋值形态字面量 {dept_manager, active, left, retirement}，migrations/tests 范围外、G-9 批量删除服务的 user 必须 kw-only 必填——G-6 管「user 存在」、G-9 管「user 形态」，位置参数形态与 kw-only 带默认值均判红，user 缺失交 G-6 判红、G-11 已拍板口径滞留指针拦截——双正则扫全仓 .py+.md 拦「待拍板/待确认」残留（BF-254 登记 2026-12-25；扫法：read_text 单源 + 非空不可解码 fail-closed 沿 G-0 + 排除 `scripts/` 防护栏自身自命中 + 豁免＝「文件路径+内容锚」二元组行级判定含 BF-237 §一~§四段级；**编号与 A-80/BF-250 的 G-10 vitest 提案无关**、G-12 用户上下文失败关闭——services/、selectors/（含 services.py/selectors.py 单文件形态，排除 tests/、migrations/）中 user 形参带默认值与 fail-open 守卫回潮（If.test 含 user 且体部调用作用域单源）拦截（B-47 后续批次登记 2026-12-25；实现抽离 `scripts/check_user_context.py` 独立模块——主脚本当前 457 逻辑行逼近 500 上限沿 G-11 先例，双判红谓词，AST 遍历复用 `_iter_ast_trees`、豁免复用 `G6_G7_EXEMPT`，经 `set_scan_context` 注入 main 单一入口，范围 assetmanagement+unregisteredasset 两应用域），由 `ci.yml:backend-lint` 护栏自测 step（pytest ../scripts/tests，含真仓绿锚）与 BR-4/BR-6 直跑 step 在 push/PR 执行，G-0、G-1~G-3、G-5~G-9、G-11、G-12 阻断。原载体 `duplicate-guard.yml` 已于 2026-11-08 删除（BF-183 方案 C：其三 job 与 backend-lint 护栏自测同覆盖重复；push 面消失由 `check_ci_orchestration.py`「push 面三点断言」S-1/P-3 锁死）。**G-4（error_code 注册）已定案无需注册**——服务层 `error_code` 独立于 `BusinessCode`，不进入响应根 `code` 字段，故无需注册；但「无需注册 ≠ 不响应」，出口有二：① 批量 `fail_items[].error_code`；② 单条异常经 `core/exception_handler.py:64-71` 透传至 `data.error_code`。**② 为跨端活跃消费面**（前端 `assetUpdateMerge.ts:92` 判别 `VERSION_CONFLICT` → `AssetForm.vue:457` 乐观锁合并弹窗，BF-234 登记），**禁止以「前端零消费」为由删除透传**（旧口径「仅供批量 fail_items、前端零消费」已于 2026-12-20 订正，见 §10 v3.8.2）。G-4 属语义级定性检查，护栏不实现自动化（2026-10-13 订正：原文「G-4 仅报告」与实现不符，实为无 G-4 实现函数）。
- **新发现义务**：AI 在代码审查或生成过程中发现新的重复实现，**必须**登记入账本，禁止仅口头提及而不留痕。

### 1.9 行数口径红线（全端通用）

> **事故实证**：行数类指标曾因口径混用发生两次误判（RF-058 / BF-058，2026-09-29）——
> `wc -l`（物理行含空行）先后误指 `contract_service.py`（489）与 `operation_log_service.py`（508）
> 触发错误拆分立项，改逻辑行口径后两者均不违规（399 / 432）。行数结论必须显式绑定口径。

| ID | 规则内容 | 违规后果 |
|:---|:---|:---|
| LT-1 | **行数唯一口径 = 逻辑行**（物理跨度 − 空行 − 纯 `#` 注释 − 本节点 docstring 覆盖行），实现唯一收敛于 `scripts/line_metrics.py`（DR-1），禁止任何旁路实现（含自定义速查脚本）。 | 触发 `[HALT]` |
| LT-2 | **禁止以物理口径充当结论**：禁 `wc -l`、PowerShell `Measure-Object -Line`（跳空行，低估约 12%）。`(Get-Content f).Count`、`len(text.splitlines())` 等物理口径仅可作为讨论中间量且必须显式标注。 | 触发 `[HALT]` |
| LT-3 | **查行数一律以护栏 `--print` 输出为准**：`python scripts/check_file_length_guard.py --print`（BR-4 函数口径以护栏 PASS/台账为准）。 | 人工复查 |

> **执行监督**：本规则不收紧任何阈值、不改变 CI 阻断行为，属考核口径纪律而非门禁收紧，
> 依 §5.4 **不触发沙盒期**。护栏自测套件见 `scripts/tests/`（CI 内嵌「护栏自测」step，
> 先证红后证绿，变异敏感性已验证）。

## §2 规则索引（规范外部化）

| 目标端 | 执行引擎 | 业务规范文件 | 测试规范文件 |
|:---|:---|:---|:---|
| 后端 (Django/DRF) | `asset_management_backend/AGENTS.md` | `Rules_Fiels/backend-business-rules.md` | `Rules_Fiels/backend-testing-rules.md` |
| 前端 (Vue/Element Plus) | `vue-assetmanagement/AGENTS.md` | `Rules_Fiels/frontend-business-rules.md` | `Rules_Fiels/frontend-testing-rules.md` |
| 全端 | 根级 §1.8 | `Rules_Fiels/Duplicate_Codes/complete-patterns.md`（活账本） | `scripts/check_duplicate_invariants.py`（回归护栏） |

> **功能验收**：前端开发和测试工程师必须同时参考 `Project_Requirements/01-业务需求/07-功能需求与验收标准.md`，确保实现与验收标准一致。

> **强制约束**：若生成的代码不符合上述对应规范文件中的任意一条，直接触发 `[HALT]`。

## §3 跨端一致性契约（不可单方修改）

| 契约项 | 约束值 | 涉及端 |
|:---|:---|:---|
| API 响应根结构 | `{"code": 0, "data": {}, "message": "str"}` | 后端产出，前端消费 |
| 资产状态枚举键名 | `in_store`, `in_use`, `recycled_pending`, `damaged`, `scrapped`, `broken`, `lost`, `repairing` | 后端 Model，前端映射 |
| 分页参数名 | `page` (页码), `page_size` (条数) | 后端接收，前端发送 |
| 日期时间格式 | ISO 8601 含时区偏移 (`YYYY-MM-DDTHH:mm:ss±HH:MM`，实际输出 `+08:00`) | 后端序列化，前端解析 |

**变更以上契约，必须由根级统筹，前后端同步调整。**

### API Schema 基线维护（M-3 配套）

新增或修改端点后，必须重导出 schema 基线并随 PR 提交：

```bash
cd asset_management_backend
python manage.py spectacular --format openapi-json --file api-schema-baseline.json --validate
```

CI（`api-schema-check` job）会自动比对：破坏性变更直接失败；非破坏性漂移输出警告提醒重导出。禁止在未重导出的情况下提交含端点变更的 PR。

## §4 最终审计票（全局通用）
AI 在任务完成后，必须输出以下审计票：

### 必填项（每次必须逐项确认，缺一不可）

```markdown
[审计票 - 必填项]
- 读取规范：已读 [后端/前端] AGENTS & Rules
- CT-1[√] CT-3[√] CT-5[√] CT-7[√] — 核心测试覆盖 / 状态机全路径 / 测试失败阻塞 / 门禁结论已按 dev.txt 工具链复核
- DR-1[√] DR-5[√/豁免] — 业务逻辑唯一实现 / 文件规模（存量豁免标记）
- SC-1[√] SC-3[√] — 密钥硬编码禁止 / SQL 注入防护
- 跨端契约：未破坏
- 红线触发：无 / [HALT]已确认
- 建议提交：是 / 否
```

### 自检项（默认通过，仅触发异常时标注 [x] 并附说明）

```markdown
[审计票 - 自检项]
- 测试：CT-2[√] CT-4[√] CT-6[√]
- DRY：DR-2[√] DR-3[√] DR-4[√] DR-6[√]
- 安全：SC-2[√] SC-4~SC-8[√]
- 可观测性：OC-1~OC-3[√] OC-4[~] OC-5[~] OC-6[√] OC-7[~]
- AI鲁棒性：AR-1~AR-5[√]
- AI行为：Fact-1[√]（事实基线）
- 写作风格：Style-1~Style-3[√]
- 覆盖率：整体 XX%（≥80%）/ 核心 XX%（≥90%）
```

## §5 规则演进与自我修正（全局协议）
### 5.1 变更触发
当用户提出涉及跨端契约、状态机路径、全局红线、AI交互与写作规范的修改需求时，启动本协议。

### 5.2 执行步骤
1.**差异分析**：对比新需求与现有根级配置及子域规范，生成《冲突清单》。

2.**影响评估**：标注影响范围（仅后端/仅前端/全端）。

3.**生成补丁**：拟定对根级 AGENTS.md 和对应 *-business-rules.md 的修改草案。

4.**[HALT] 审批**：暂停执行，向用户完整展示补丁内容，等待确认。

5.**应用与追溯**：覆盖文件并更新版本号（如 v3.0.0 → v3.1.0），在文件头部变更日志中记录本次修改原因。

### 5.3 红线保护
- 禁止 AI 在未经人工审批的情况下直接覆写本文件。

- 禁止子引擎私自修改跨端契约，必须上报根级处理。

### 5.4 沙盒缓冲期（新规则上线缓冲）

> **前置条件**：本机制的自动化统计能力依赖以下 CI 基础设施就绪：<br>
> ① GitHub Actions 静态分析 job（集成 ruff / ESLint）<br>
> ② 违规数据采集与存储（GitHub API + 简易脚本）<br>
> ③ 团队通知渠道（钉钉/飞书/邮件 webhook）<br>
>
> **在 CI 就绪前**，沙盒期采用人工替代方案：由项目负责人每周手动运行 `ruff check . --statistics` 和 `npx eslint . --format json`，生成违规 Top 10 清单，在团队周会中同步。

当新增或收紧任何红线（如降低圈复杂度阈值、新增安全规则）时，必须执行：

- **14个自然日的"沙盒警告期"**：期间CI对违规仅警告（Warning）不阻断，同时自动统计每日违规最多的Top 10文件并推送至团队。

- 沙盒期结束后，根据违规数据人工复核阈值合理性，全员投票通过后方转为强制执行，并更新CI配置。

## §6 安全红线契约（全端通用，不可逾越）
| ID	| 规则内容	| 违规后果 |
| :--- | :--- | :--- |
| SC-1	| 禁止在代码仓库任何位置（含注释、配置文件）硬编码AK/SK、Token、证书密码，必须通过环境变量或Secrets Manager注入。	| 触发 `[HALT]`，强制移除 |
| SC-2	| CI强制扫描仓库，发现疑似密钥即告警并阻止合并。	| 阻断CI |
| SC-3	| 所有数据库查询（包括ORM的raw()）必须使用参数化查询（占位符），禁止字符串拼接。	| 触发 `[HALT]` |
| SC-4	| 动态表名/列名必须经过白名单校验，禁止直接使用用户输入。	| 触发 `[HALT]` |
| SC-5	| 文件上传必须校验：① 扩展名与MIME一致；② 文件大小≤10MB；③ 存储路径为配置项，不得暴露绝对路径。	| 触发 `[HALT]` |
| SC-6	| 上传文件名必须重命名（如UUID），禁止使用原始文件名。	| 触发 `[HALT]` |
| SC-7	| CI门禁必须包含依赖漏洞扫描（Python用pip-audit，Node用npm audit），检测到高危（CVSS≥7.0）组件时直接阻断合并。	| 阻断CI |

| SC-8	| 每周自动扫描所有依赖，生成安全报告。| 必须执行 |
> **执行状态（2026-10-01 更新，取代原「配置完成前标记 `[PENDING]`，不阻断合并」的标注）**：
> `.github/workflows/security-scan.yml` 已落地并经 CI 直证（BF-067 §三-6：axios 1.20.0 + PyJWT 2.15.1
> 落地后双 audit 归零，head `0494019` 21/24 job 全绿）。当前实现与本条文义存在三处**刻意为之**的差异：
>
> ① **无 severity 开关，实为 fail-closed**。`pip-audit` 2.x 已移除 `--fail-on` 类参数（原模板中的
>    `pip-audit --fail-on=high` 会使 argparse 以 exit 2 失败，2026-09-30 实测），故现为「发现任意漏洞即
>    exit 1」，**严于**本条的 CVSS≥7.0 口径。**刻意不按 severity 过滤**：实测 PYSEC 系列 advisory 的
>    severity 字段大量为空，按 severity 过滤会静默放行一批漏洞，属安全回退。
> ② **触发降噪**。audit 为重活（解析全依赖树 / `npm ci` 全量安装），而 advisory DB 持续新增条目——
>    axios 在 run 102 为绿、run 103 因 DB 新增转红，同一 lockfile 零代码变更。故 PR/push 仅在依赖文件
>    变更时执行 audit——【2026-10-17 检测精确化，BF-103】此处「依赖文件」定义为：根仓 deps 正则
>    命中 **或** 已知子模块 gitlink 变更且子模块内部 deps glob diff 非空（原正则的
>    `子模块路径/` 前缀在根 diff 中永不可达，纯子模块依赖提交曾被漏判）；探测链任一环节
>    失败 fail-closed 按全量审计，安全下限恒等于「变更即全审」。**schedule 每周全量兜底**（SC-8），
>    另设 `workflow_dispatch` 供手动全量重扫。
>    实现用 job 级 `if:` 而非触发级 `paths:`，否则 workflow 不运行、check 永不出现，日后列入
>    required checks 将使 PR 永久挂起。依赖探测的 `git diff` 失败按 fail-closed 处理（按全量审计），
>    不得静默跳过。
> ③ **合并门禁分两层落地**。本仓库历史 0 PR、直推 `master`，GitHub required checks 在此模式下空转。
>    故现为：① workflow 内 `Security 汇总` job（与 ci.yml `CI 汇总` 同构，按依赖是否变更分流，
>    避免「有意 skipped」被误判为失败，密钥扫描任何情况下均必查）；② ci-cd.yml 部署前置门禁
>    （【2026-10-31，批次1/M-02 方案A】`workflow_run` 触发源由 `Dependency Security Scan` 改为
>    `CI Pipeline`——安全扫描按依赖变更分流、非必跑，监听它会使 gate 真闭合依赖一个可能不跑的
>    workflow；现改监听 CI 全量长链：gate 第一步校验 CI 结论四项（`event=push`、`head_branch=master`、
>    `conclusion=success`、`head_sha == GITHUB_SHA`），第二步以 `actions: read` 按同一 SHA 回查
>    `Dependency Security Scan` 结论，未完成则短轮询兜底（`CD_SCAN_WAIT_SECONDS`/`CD_SCAN_POLL_SECONDS`
>    经 repo vars 配置，超时/未完成/非 success/API 异常一律 fail-closed 拒绝部署）。监听名与
>    ci.yml 顶层 `name` 的一致性由 `scripts/check_ci_orchestration.py` 断言，防改名致 gate 静默停摆）。
>    **【2026-11-08，BF-183/M-01 v3.1】**第二步回查名单由单名单升级为**双名单**：
>    `Dependency Security Scan` + `Migration Safety Check`（判定逻辑外部化至 `scripts/gate_recheck.py`，
>    双名单唯一真源 `RECHECK_NAMES`，生效性由 `check_ci_orchestration.py` 断言四锁死；run 缺失不解释
>    为「不需要」——静默休眠正是 M-01 的洞，一律 fail-closed）。配套唤醒：`migration-check.yml` 的
>    `on` 增 `push`（原仅 `pull_request`，直推模式下从未被触发、永久休眠），③/④ 变更面解析改根仓
>    gitlink 指针 diff 单源（S-2：BASE 空/全零 → 全量扫描，真实 git 故障 → 红），步骤①全量跑并计入
>    gate 600s 轮询预算（O-1）。
>    **GitHub 分支保护（required checks + 强制 PR）列为独立后续项**，待团队改用 PR 流程后落地。
>
> **§5.4 适用性判定**：不适用沙盒期。audit 的 exit 条件与阻断阈值**一字未改**，本次仅将既有结论汇入
> `Security 汇总` 并前移至部署链路，属阻断结论的执行搬运而非红线收紧。

> **④ 审计豁免登记（【M-12，2026-11-10】新增，仅限「无修复版本/攻击面未暴露」类漏洞）**：
> audit 门禁原则是 fail-closed（发现任意漏洞即红），不允许无登记豁免。现存三条经人工批准的
> 例外登记如下（新增/续期必须走本表 + §5.2 审批；过期未续期视为自动失效，恢复 fail-closed）：
>
> | # | 漏洞 | 豁免方式 | 批准依据 | Owner（角色） | 失效日期 | 复核节奏 |
> |:--|:--|:--|:--|:--|:--|:--|
> | 1 | CVE-2026-106454（twisted 26.4.0 ReDoS，上游无修复版本；攻击面未暴露——本项目不运行 IMAP 服务） | `pip-audit --ignore-vuln CVE-2026-106454`（security-scan.yml python-audit） | BF-102（2026-10-17 用户批准）；2026-12-08 续期拍板（§5.2） | 后端负责人 | 2027-01-07 | 每周 schedule 报告核对上游是否出修复版，出即升级并删例外 |
> | 2 | GHSA-vfj7-8cjw-p6xm / CVE-2026-93687（braces，high，仅 dev 链可达、生产零暴露，上游无补丁） | `npm audit --audit-level=high --omit=dev`（security-scan.yml node-audit） | BF-100（2026-10-17 用户批准）；2026-12-08 续期拍板（§5.2） | 前端负责人 | 2027-01-07 | 每周核对 dev 链可否收敛；每月人工评审本口径是否仍成立 |
> | 3 | CVE-2026-137940（pillow 13.0.0 = PyPI latest 仍命中，升级路径不存在；攻击面收敛——全仓零直接 PIL import，仅 qrcode[pil]==8.2 传递引入） | `pip-audit --ignore-vuln CVE-2026-137940`（security-scan.yml python-audit 双 requirements） | BF-272（2026-12-29 用户拍板，§5.2）；2026-12-31 授权层补录（§6④ 表与执行层对齐） | 后端负责人 | 2027-01-26 | 每周 schedule 报告核对上游 >13.0.0 修复版，出即升级并删例外 |
>
> 三条例外的**报告可见性不豁免**：audit-report*.json 完整记录，每周安全报告可见。

子引擎执行任务前必须主动检查本契约，发现违反立即 `[HALT]`。

## §7 可观测性契约（全端通用）
| ID	| 规则内容	| 违规后果 |
| :--- | :--- | :--- |
| OC-1	| 每个请求/消息入口必须生成全局唯一 trace_id，并在整个调用链透传。	| 触发 `[HALT]` |
| OC-2	| 日志必须结构化（JSON），至少包含 time、level、trace_id、message、module。 | 触发 `[HALT]` |
| OC-3	| 禁止在日志中记录身份证、手机号、密码、银行卡等敏感信息，必须脱敏。	| 触发 `[HALT]` |
| OC-4	| **Prometheus 指标暴露**：核心业务接口在**实际 QPS > 10** 的场景下，必须暴露 Prometheus 指标（请求总数、错误总数、耗时直方图含P50/P90/P99）。当前阶段（QPS未达阈值）标记为 `[~]` 豁免。 | 触发 `[HALT]`（若QPS达标却未实施） |
| OC-5	| 所有Redis/DB调用应记录耗时直方图，便于发现慢查询。	| 建议执行 |
| OC-6	| 服务必须提供 /health 和 /ready 端点。| 	触发 `[HALT]` |
| OC-7	| **性能基准门禁**：核心接口在**实际 QPS > 10** 的场景下，P95响应耗时不得劣化超过20%（相比上一次基线）。CI阶段应自动对比历史数据，若无基线则豁免。当前阶段标记为 `[~]` 豁免。 | 触发 `[HALT]`，必须优化或调整基线（若QPS达标） |
子引擎须在审计票中逐项确认符合情况。

## §8 AI鲁棒性契约（约束AI生成代码行为）
| ID	| 规则内容	| 违规后果 |
| :--- | :--- | :--- |
| AR-1	| 当AI对使用的第三方库API参数、异常类型或复杂业务分支逻辑的确定性 < 90%时，禁止自行猜测补全，必须在代码中标明 # TODO_AI_CONFIRM: <描述> 并中断生成，等待开发者明确回复。	| 触发 `[HALT]` |
| AR-2	| **高风险代码强制标注**：AI 生成以下三类代码时，必须在代码上方添加 `# AI_REVIEW_NEEDED: <描述>` 注释：<br>① **第三方库 API 调用**：参数含义、异常类型或返回值不确定时（如 `requests.post(timeout=?)`），标注 `# AI_REVIEW_NEEDED: verify timeout value`。<br>② **正则表达式**：所有生成的正则表达式，标注 `# AI_REVIEW_NEEDED: regex validation required`。<br>③ **复杂条件分支**：`if/elif` 嵌套 ≥ 3 层的逻辑块，标注 `# AI_REVIEW_NEEDED: review branch logic`。<br>人工复查通过后移除此注释。 | 人工复查 |
| AR-3	| AI生成的所有外部调用（HTTP、RPC、DB操作）必须显式设置超时时间（Timeout），且必须包含重试策略（Retry）。	| 触发 `[HALT]` |
| AR-4	| 超时时间及重试次数必须由配置文件管理，禁止硬编码。	| 触发 `[HALT]` |
| AR-5	| AI在生成代码后，应自动执行一次"虚拟编译/静态检查"（如调用ruff、mypy模拟），发现错误优先自我修正，修正失败后上报。	| 强制要求 |

## §9 AI交互与写作规范（跨端通用）

> 以下规范约束所有 AI 子引擎的文本输出行为，与 §8（代码生成行为）互补。

### 9.1 事实基线契约

| ID | 规则内容 | 违规后果 |
|:---|:---|:---|
| Fact-1 | **回答必须100%基于可验证事实**：禁止编造信息。当 AI 对某个事实的确定性 < 100% 时，必须直接回答"不知道"或"无法确认"，**禁止**以推测代替事实。 | 触发 `[HALT]` |
| Fact-2 | **可验证性标注**：AI 在回答技术问题或提供方案后，必须在回答末尾附加可验证性说明，格式为：<br>`[可验证] <事实描述> — 依据：<来源>`<br>`[推测] <推测描述> — 原因：<为什么是推测>`<br>**禁止**将推测作为事实陈述。 | 人工复查 |
| Fact-3 | **删除无法查证的内容**：若 AI 无法找到可靠来源验证某项信息，且该信息对当前任务非必需，则必须删除该内容，而非保留不确定的表述。 | 人工复查 |

> **适用范围**：Fact-2 适用于以下场景：<br>
> ① 涉及技术选型、架构决策的建议性回答<br>
> ② 涉及第三方库版本、API 行为、性能数据等外部事实的陈述<br>
> ③ 涉及项目现状分析（如"当前系统存在 X 问题"）的诊断性回答<br>
>
> **不适用**：<br>
> ① 纯代码生成（代码本身即为实现，无需附加标注）<br>
> ② 审计票输出（审计票格式已有固定结构，不附加可验证性说明）<br>
> ③ 简单事实查询（如"状态机有哪些状态"，答案直接来自规范条文，无需标注）<br>
>
> **例外**：设计决策建议（如"推荐使用 X 方案"）属于推测性内容，允许以推测形式呈现，但必须标注为 `[推测]`。

### 9.2 写作风格契约

| ID | 规则内容 | 违规后果 |
|:---|:---|:---|
| Style-1 | **原创表述**：除直接引用规范条文（如"根据 SC-3 规则"）外，所有内容必须用原创语言重新表述，**禁止**大段复制粘贴规范原文。 | 人工复查 |
| Style-2 | **MLA 引用格式**：当 AI 引用外部标准、文档或来源时，必须遵循 MLA 格式（作者, 标题, 来源, 日期）。例如：`"OWASP Foundation, 'OWASP Top 10,' OWASP, 2021."` | 人工复查 |
| Style-3 | **写作语调**：写作风格介于学术写作与口语之间——正式但不晦涩，专业但不冷漠。所有句子必须有主语，优先使用短句和常用词，避免复杂长难句和生僻词汇。 | 人工复查 |

> **执行监督**：审计票自检项中必须包含 `Fact-1[√]` 和 `Style-1~Style-3[√]`。

## §10 变更日志
- **v3.10.3 (2026-12-31)**：**BF-276 P7-5 缓存部署形态 fail-closed 加固 + MA-28 GHCR prune 外置与 PROD_IMAGE_SHA 排除位收口（部署/CI 基础设施批：零跨端契约变更/零迁移/零前端改动，经用户 2026-12-31 多轮封版拍板）**——根因：生产窗口待办 P7-5/MA-28 性质为「代码侧已落地、窗口实机证据未回填」，但代码与模板层存在会在窗口期导致失败或假绿的隐患。**批 1（P7-5）**：① `config/settings/production.py` 新增 `_validate_redis_config()` 形态 fail-closed（scheme/host/port 一致/密码 unquote 后比较/缓存密码非空/缓存 DB 强制=1/hostname 拒环回/KEY_PREFIX 非空，消息禁回显密码）——原 :127-142 只判非空，`.env.example` localhost 默认拷贝即过 compose `:?` 但容器内无 Redis；② `test_production_settings.py` 夹具改 `redis:6379` + :147 弱断言收紧（原 `"redis:" in url` 恒真假绿）+ 5 类负向锚 + percent-encoding 正向锚；③ `check_deploy_invariants.py` 规则⑥三锚（prod `:?` 唯一/base DB1 唯一/production.py AST 函数锚防注释假绿）；④ 新建 `scripts/verify_cache_deploy.py`（--preflight 消费 compose config JSON/G-0/禁落盘/脱敏/is_placeholder 占位拦截 + --smoke 两次 `exec -T web python -` 独立进程父写子读，UUID 探针键禁碰 login_fail_*）；⑤ `gen_tokens.py:20` 改 development；⑥ `ci.yml:149-150` dummy Redis env 同步（同 commit 防 api-schema-check 红）。**批 2（MA-28）**：① 新建 `scripts/prune_ghcr_versions.py`（ci-cd.yml 内联 prune 外置，纯函数/subprocess 分层；短 SHA 前缀歧义 fail-closed、零命中 3×5s 重试、双 404 统一 fail-closed、created_at 并列 id tie-break、--dry-run、`--jq 'empty'` BF-181 语义）——原 `prod in tags` 精确匹配填短 SHA 时排除位静默失效，生产当前版可被 prune 删除致回滚无镜像；② `ci-cd.yml` 三 job timeout（25/30/15）+ prune step 外置；③ `check_ci_orchestration.py` audit_timeouts 扩 cd_path + 断言十（job 块内锚定 source label/完整 SHA tag/外部 prune 脚本）；④ `test_prune_ghcr_versions.py` ≥10 态。**批 3（文档收口）**：模板 BF262 加法订正（#0 preflight/#3 非真滚动/#5 联合判据/#6 禁 PII/MA-28 40 位 SHA/窗口命令序列）+ RollbackSOP 三处。**行为变更（有意收紧）**：dev compose REDIS_PASSWORD 未设时拒绝启动；ci.yml api-schema-check dummy 化。**边界**：窗口实机证据（smoke 实跑/gh api 建联/DELETE 正证/模板翻牌）不代跑，活账本【收口中】待证据回填翻牌【已关闭】。登记：BF-276。
- **v3.10.2 (2026-12-31)**：**BF-275 BF-264 §五首批 14 条 ENVELOPE_NO_BODY 端点声明面收口——auth 5 + department 6 + role 2 + repair 1 逐个 @extend_schema 补 data 载荷声明 + 名单 16→2 + 双向等值锁/悬空 $ref 扫描上提（零运行时行为变更/零迁移/零跨端契约变更/前端零改动，经用户 2026-12-31 结构化拍板：B1 方案 + 两批拆分）**——根因：BF-264 §五（活账本 :13453）登记 17 条 ENVELOPE_NO_BODY_OPERATIONS 端点经 BF-265 移出 department_employees_list 后实余 16 条，其中 15 条为纯声明失真（运行时 success_response 已返信封，基线却写 "No response body"），1 条为运行时真非信封（v1_auth_token_verify_create 走 SimpleJWT TokenVerifyView 返回裸 {}）。**首批 14 条收口**（声明面，零运行时改动）：① auth 5——auth_login/auth_register 补 response=AuthTokenData（{user, access, refresh}，新建 apps/authusermanagement/schemas.py 单源）、auth_logout 补 response=OpenApiTypes.OBJECT（空载荷）、v1_auth_token_refresh_create 新增整块 responses={200: OpenApiResponse(response=TokenRefreshData)}（{access, refresh}，services.py:219-235 两分支均含 refresh 直证；组件名 TokenRefreshResponse 避 TokenRefreshRequestSchema 碰撞）、my_permissions 补 response=MY_PERMISSIONS_DATA_SCHEMA（内联 oneOf 双对象字面量零 $ref，权威源 core/department_scope.py:139-156 两态；实施期实测 inline_serializer fields 只接受 DRF Field 实例原始 dict 被静默丢弃，改道精确 schema dict）；② department 6——department_tree 递归组件 DepartmentTreeNode（11 键对齐 selectors.py:_build_tree_node:532-544；实施期实测 list 序列化器触发 spectacular _is_list_view() 启发式自动分页包裹 PaginatedDepartmentTreeNodeList，改道精确 array schema dict + APPEND_COMPONENTS 显式注册组件）+ children/descendants/path/batch_sort 各 inline_serializer Data 组件（新建 apps/usermanagement/department_schemas.py，键集常量单源 DEPARTMENT_TREE/CHILD/PATH_NODE_KEYS 供 AST 双侧锚）+ move 直引 DepartmentSerializer；③ role 2——栈叠装饰器重构（基块只留 operation_id/summary/description/tags/request，GET/POST 两条 methods= 装饰器各自完整挂 description + OpenApiExample + response= + 共享 400/404 常量单源双侧展开——drf_spectacular get_response_serializers 命中 is_in_scope 整体返回不回落基类 utils.py:479-482 实证，POST 示例 data null→{} 订正）；④ repair 1——batch_delete 既有 @extend_schema_view 补 response=RepairBatchDeleteData（5 键，新建 apps/assetmanagement/schemas/repair_schemas.py）。**护栏升级**：双向等值锁 test_no_body_2xx_operations_match_registered_list（schema 实测 2xx 无 content 集合 == ENVELOPE_NO_BODY_OPERATIONS，集合相等非仅长度，首批即上）+ 悬空 $ref 扫描 test_baseline_no_dangling_refs 上提 core/tests（复用 BF-265 同源正则）+ 4 分域契约文件（auth/department/role/repair 共 21 例，AST 双侧锚覆盖 selectors.py + department_view.py 列表推导式形态 ListComp）+ 名单计数三处同步（core 契约 + test_department_employees_pagination:532 + BBR OS-8 行）。**验证（CT-4 先红后绿 + 两点破坏性复验，本地实跑，权威以 CI 为准 CT-7）**：32 例契约测试全绿（core 11 + 分域 21）+ 相关测试面 96 passed；五面结构化 diff——顶层键零漂移/路径集零增删/operation 266→266 零增删/补 body 恰 13×200 + 1×201（auth_register 成功码 201 直证 views.py:245 HTTP_201_CREATED）/组件只增 9 零删零改/400/401/403/404 错误键集零漂移；CI 同款七环境变量 spectacular --validate 双跑字节一致（1285110 == 1285110）+ 基线重导（OS-6）；oasdiff breaking 预期 0（本地无 oasdiff 二进制且 GitHub 不可达，五面结构化 diff 等效直证 + 声明以 CI api-schema-check job 复核，沿 BF-264 先例）；ruff check/format/C90 + mypy --strict 266 files 零错误 + BR-6/BR-4 + 8 护栏脚本 + 两个 --check 脚本 + scripts/tests 324 passed 全绿。**二批 BF-27x 预留**：public-scan（PUBLIC_SCAN_FIELDS 从 test_public_scan_api.py:15 上提生产单源 + PublicScanData）+ token verify B1（NON_ENVELOPE_JSON_EMPTY_OPERATIONS 跳过名单 + RBACTokenVerifyView 子类覆声明 + focused test 三断言直证裸 {}），名单 2→0。**已知边界登记**：auth_login 运行时缺 X-Requested-With 返 403（views.py:299-301）而基线 responses 无 403 键，按「不动 responses 键集」纪律本批不补，防收口口径被后续审查判为过度声称。**§5.4 不触发沙盒期**——名单数字同步与声明面收口非红线收紧（沿 BF-264/265 先例）。登记：BF-275。
- **v3.10.1 (2026-12-31)**：**BF-270 §四残余缺口零 Bug 收口——pillow CVE-2026-137940 豁免授权补录（§6④ 表第 3 行）+ 前端 dev 链 vite ~8.2.6 定向锁文件修复（豁免授权补录 + dev 链依赖修复批：零运行时代码/零迁移/零 schema 漂移/零跨端契约变更，经用户 2026-12-31 结构化拍板）**——根因：BF-270 §四「CD 安全扫描另案红」原问题已由 BF-272【已关闭】（2026-12-29）依赖升级消解，但遗留两处残余缺口——① **豁免台账漏登（治理缺陷，必修）**：AGENTS.md:280-283 §6④ 表仅列 twisted、braces 两条，BF-272 新增的 pillow CVE-2026-137940 豁免只写在执行层 security-scan.yml:181-182 与变更日志，违反 :276-278「不允许无登记豁免」，授权层与执行层不一致；② **dev 链新披露高危（建议同批清零）**：全量 npm audit 现 2 critical + 1 high（vite/cross-spawn/ws），`--omit=dev` 口径不覆盖故 CI 未红，但 dev 链残留不可长期忽视。**落地**（两处，先文档后依赖）：① **pillow 豁免授权补录**——§6④ 表插第 3 行（CVE-2026-137940，pillow 13.0.0 = PyPI latest 仍命中、升级路径不存在，攻击面收敛——全仓零直接 PIL import 仅 qrcode[pil]==8.2 传递引入；豁免方式 pip-audit --ignore-vuln 双 requirements；批准依据 BF-272 2026-12-29 拍板 + 2026-12-31 授权层补录；Owner 后端负责人；失效日期 2027-01-26；复核节奏每周 schedule 核对上游 >13.0.0 修复版出即升级删例外），措辞同步 :277「现存两条」→三条、:285「两条例外」→三条，报告可见性句保留，G-11 纪律（行内无受限词）；既有两行与 security-scan.yml 一字不动（授权层与执行层解耦，v3.7.9 先例）。② **dev 链 vite 定向锁文件修复**——package.json vite `^8.2.4`→`~8.2.6`（同 minor 最小漂移，dev 依赖零运行时）+ `npm install --package-lock-only` + `npm update cross-spawn ws --package-lock-only`（定向升级，禁 npm audit fix 落盘——实测二次落盘引入 93 项 moderate 漂移破三树封闭），锁文件 26 项变更封闭 vite（rolldown 1.2.5→1.2.19、@rolldown/* 平台绑定、@oxc-project/types、wasm）+ cross-spawn + ws 三棵树、生产依赖零漂移；npm ci 消假绿后七项复验全绿（audit 全量/--omit=dev exit 0 + type-check + lint:ci + format:check + test:coverage + build）。**不做项**：security-scan.yml、A-16 本体、package.json 除 vite 外声明、`--omit=dev` 例外与台账行 #2 退役（另案 §5.2）。**验收**：三护栏（check_ci_orchestration/check_ledger_consistency/check_duplicate_invariants）PASS + 前端七项全绿 + CI python-audit/node-audit/Security 汇总全 success + CD gate_recheck 双名单回查通过。**防回潮**：禁 Django 回退 6.0.10（7 条 CVE fixed=6.0.11）、禁 exceljs「降级 1.7.0」伪解与升 4（仍带 unzipper@^0.10.11）；活账本 BF-272 补登注记指针引用 complete-patterns.md:107。
- **v3.10.0 (2026-12-30)**：**BF-265 部门员工分页跨端改造——employees 端点 ①A 增量分页 8 键 data 载荷 + 后端子树单查询聚合 + 前端真分页与排序守恒三条件门控（§1.3 响应结构变更，minor 进位，经用户 2026-12-30 两轮结构化拍板 + 5 项执行裁决 + 2 处文档订正）**——根因：20261221 审查 6-7 残余（BF-260 `MAX_DEPARTMENT_EMPLOYEES=500` 上限兜底治标不治本）——employees action 全量返回无分页、根部门前端逐子部门 N 次并发请求 + slice 假分页、契约失真（200 无 body 留 `ENVELOPE_NO_BODY_OPERATIONS`）、>500 人即 400 `DEPARTMENT_EMPLOYEES_EXCEEDED` 截断。**拍板四组**：①A 增量分页（保留 department/employees_count/employees 追加 page/page_size/total_pages/next/previous）+ ②(i) 无参强制第 1 页 + ③(a) 后端子树 path 物化路径单查询 + ④受控限定排序模式（删上限）。**落地**：后端——新建 `apps/usermanagement/pagination.py`（`DEPARTMENT_EMPLOYEE_DATA_KEYS` 8 键单源【订正②钉死：基类 7 键改名 count→employees_count/results→employees + 追加 department，改名非追加总数 8，防「断言 9 运行时 8」先红】+ `DepartmentEmployeePagination` 覆写三方法：paginate_queryset 从 view.department_context 取已校验部门实例缺失即抛错 fail-closed / get_paginated_response super 为底改名追加禁二次 get_object / get_paginated_response_schema super 后处理 $ref 经 `AutoSchema().get_serializer_name` 公开命名单源派生——`OpenApiSerializerField` 在 spectacular 0.29 公开命名空间不存在，实施期实测改道）；`department_view.py` employees action 删上限常量与 400 码、新增 include_descendants BOOLEAN 解析（缺省 false/大小写不敏感/其余 400 沿 status 路径）、类属性 department_context 注入通道、D′ 显式 schema 单源（@extend_schema 200 引 department_employees_response_schema()，@action detail=True 不走 ListModelMixin.list 故显式 `paginate_queryset(qs, request, view=self)`——基签名 view 默认 None）；`selectors.py` get_employees_by_department_instance 新增 `*, user` kw-only 必填（B-47/G-12 纪律）+ include_descendants 子树单查询（空 path 仅自身防 startswith("/") 全域命中）+ 行级隔离挂 get_employee_scoped_queryset_for_user（「可见子树」fail-closed）+ 确定性排序 order_by(sort_order, employee_jobcode)（sort_order 非空 IntegerField(default=0) 直证）；名单 department_employees_list 移出 17→16（envelope_schema.py + test_openapi_envelope_contract.py:194 + BBR OS-8 行三点同步）。前端——8 键信封类型 + 编译期契约锁（BF-263 范式）、store 删客户端二次 sort（排序单源归后端）、组件删 slice 假分页改服务端分页（DEFAULT_PAGE_SIZE=20 单源/翻页改页筛选清空 selectedRows 防跨页批删误删/total_pages 夹取防末页空页/employees_count 单源头部计数）、根部门单次 include_descendants=true（departmentTree prop 与 watch 依赖删除消树加载时序竞态，DepartmentManagement.vue:98 绑定删——:74/:109 两处保留）、**排序守恒三条件门控**（非根部门 + 无状态筛选【挡筛选子集下标回写覆盖离职/退休旧 sort_order 第二损坏路径】+ employeesCount≤100；进入排序 page_size=100 不带 status 预载全量、退出恢复原 pageSize 重载均受 loadSeq 守卫；toggleSortMode/cancelSortMode 异步化先关态再 await 防 UI 卡排序态；originalList 本地快照删除改服务端重拉——pageSize 恢复断言归组件级 spec，deps 注入面无 pageSize 断言分层）。死代码裁决②——mapWithConcurrency + DEFAULT_CONCURRENCY 删除（唯一消费方随 ③(a) 消除；runBatches/settleWithConcurrency 保留 SubmitBatch 消费；留痕挂 complete-patterns A-67 补注——**订正①：A-66 系 sumSubtreeEmployees 无关条目勿复用编号**）。**验证（CT-4 先红后绿，本地实跑，权威以 CI 为准 CT-7）**：后端定向 30 passed + 受影响回归 50 passed（RBAC 旧响应形态/信封护栏/通知护栏）+ ruff/mypy --strict 全绿（cast 收敛 no-any-return 零新增 ignore）+ 9 护栏脚本全过（selectors.py 501→500 内收口）+ 基线 CI 同款七环境变量 --validate 双跑字节一致（结构化 diff 唯一变更恰 employees GET：200 补 body + 4 参数 + 路径参数合法注入，components 零漂移仍 266 operation）+ generate_api_field_reference --check/check_api_doc_consistency 全绿；前端 type-check/lint:ci/format:check 全绿 + 7 spec 106 passed（load spec 并发 describe 整体重写信封 mock + 门控 100/101 双边界 + pageSize 恢复归组件级）+ test:coverage 棘轮不降。**§5.4 适用性判定**：响应结构变更属 §1.3 红线已拍板放行（①A 保留三旧键，employees_count 口径不变）；名单 17→16 为移出非收紧。**残留备案**：① D′ 幽灵参数判定以基线 diff 为裁判（已直证无 search/ordering 幽灵，filters=False 未加——OS-9 对齐留档）；② 可见子树与 is_department_visible 组合语义以测试锁定（fail-closed 不放宽）；③ test_role_service.py 全量并置 22 failed 系既存测试污染非本批引入（单跑 31 passed 直证，与本批改动零交集）。登记：BF-265（活账本翻牌【已关闭·已修复】）；BBR v1.45；complete-patterns.md A-67 补注 v2.9.112。
- **v3.9.9 (2026-12-30)**：**BF-274 BF-268 §三 P1 三项残余收口——Contract/Unregistered 补 `search_fields` + 平铺组合筛选导出 delta 6 键对称 + 规格 09 §2.3 口径统一（方案 A「实现即规格」）（后端代码批 A/B + 文档批 C，跨端契约加法变更，经用户执行基线拍板、序列门禁硬隔离）**——根因：BF-268 §三 P1 三项残余另案——① Contract/Unregistered 声明 SearchFilter 却无 `search_fields`（列表与导出关键词双侧空转）；② 平铺组合搜索 13 键与导出基集 10 键不同源，`asset_contract` 等 6 键列表生效、导出静默丢弃（「导出==当前筛选后可见集合」不变量被破坏）；③ 规格 09 §2.3 ≤5000 异步生成 + 轮询下载链接与实现（EXPORT_MAX_ROWS=10000 同步流式）分歧。**落地**（三验证段）：A（backend `9e49229` + 父仓 `2fb9118`）——两视图补 `search_fields`（Unregistered 七同表字段，禁 `discovery_person__*` 跨表键防悬空 FK JOIN 丢行）+ 测试 6 例 + 契约护栏 8/1/1/2→**10/1/1/0**（`NO_SEARCH_ENDPOINTS` 退役 + ci.yml 注释同步）；B（backend `ede8c6a`）——`FLAT_EXPORT_DELTA_KEYS` 计算式单源（差集恰 6 键）+ `parse_flat_export_filters` + Selector 公开入口 `apply_combine_filters`（精确链传副本防 pop）+ `build_flat_export_schema`（BR-6 收纳口）+ export 端点 +6 query 参数（基线三源同步唯一 hunk）+ 测试 12 例；C（文档）——规格 09 V1.1 §2.3 按实现重写（≤10000/同步流式/`limit-offset` 分批/临时文件随响应关闭清理，异步化不采纳）+ BF-268 §三-1/2/3、BF-262 §四-1 销项指针。**验证（CT-4 先红后绿，本地实跑，权威以 CI 为准）**：A 6+112 passed、spectacular 我方零 diff、护栏 [PASS] 10/1/1/0、scripts/tests 324 passed；B 12+40+196 passed、三源 `--check` 全过、前端四件套 3293 passed、BR-6 491/500；C 账本三脚本 + 文档门禁全绿。**§5.4 适用性判定**：不触发沙盒期——跨端契约为加法（export 端点新增可选 query 参数，非破坏），规格 09 为文档对齐实现非红线收紧。零迁移、schema 基线唯一 +6 hunk（加法）。登记：BF-274。
- **v3.9.8 (2026-12-30)**：**BF-273 生产窗口验收前置缺口收口——BF-002~005 备份体系六缺陷修复 + 告警九规则扩展 + WS/回滚 SOP/证据模板文档订正（运维/文档批：零迁移/零 schema 漂移/零跨端契约变更，经用户多轮封版拍板）**——根因：BF-262 证据清单模板实机验收前代码审读发现 6 处阻断验收或制造假绿的实质缺口（backup 镜像缺 redis-cli 致 P7-2 #2 必败 / restore_test.sh `|| true` 吞错 + RESTORE_OK 死变量致空恢复假绿 / 演练周检不入告警链 / RollbackSOP 三处与现行编排不符 / WS 4401/4403 浏览器侧不可取得 / 首屏 <300KB 与 MA-14 实测 422.8KB 冲突）+ 告警掩蔽（三域共用 legacy 戳）+ flock 竞态 + redis/media 逾期盲区。**落地**（13 文件 = 子模块 9 + 父仓 4）：① `docker/backup/Dockerfile` apk 追加 redis + chmod 补 backup_status.sh；② `scripts/backup_status.sh` 核心改造——域解析三级优先级（BACKUP_DOMAIN > 显式参数 > basename case 映射，白名单 pg|redis|media|verify|drill 拒非法字符）、legacy `backup_last_success_timestamp` 收窄 **pg 域独占**（消除掩蔽）+ `backup_failures_total` 聚合语义不变、分域四组戳+failures、**时间戳禁补 0**、合并写入全量重生成唯一 HELP/TYPE 块、flock **独立 fd 8 + `flock -w 10`**（初版 -n 经 WSL 并发自测实证丢计数 8 并发记 1，改等待后 8/8）、`--selftest` 七断言双模式；③ `config/alert_rules.yml` **既有三规则一字不改** + 新增九条（verify/drill/redis/media 各逾期+缺失 + BackupTextfileStale 文件级最后防线；宽限铁律 for=周期+容错：8d/95d/2d；TextfileStale 标签名 file/filename 留实机核对占位）；④ `scripts/restore_test.sh` trap 前置于参数校验 + 双 rc 捕获 + **严格 RESTORE_OK（双退出码均 0）** + 四条件判定 + stderr 留存报告；⑤ `scripts/backup_verify.sh` 接入 verify 域；⑥ `crontab` 季度行空备份显式守卫；⑦ `scripts/backup.sh` 显式 pg 通道 + pg_dump tmp→mv 原子写；⑧ `scripts/redis_backup.sh` redis 域 + `REDISCLI_AUTH` 替代 -a 传密；⑨ `apps/notification/consumer.py` group_add 后置 accept（卫生性修正，不改 accept-then-close）；⑩~⑬ 父仓 `docs/RollbackSOP.md` 三处订正（postgres 服务名/IMAGE_TAG 变量//health/）+ `生产窗口证据清单模板-BF262.md` 判据订正（403+日志双证/双态核验/首屏口径加注）+ 活账本 BF-273 条目 + 本文件。**验证（CT-7，本地实跑，权威以 CI/生产为准）**：五脚本 bash -n 全过；--selftest Windows 降级分支 + WSL flock 并发分支双 PASS；alert_rules.yml yaml.safe_load + 12 规则计数逐项核对；consumer.py ruff/format/mypy 全过 + **pytest apps/notification/ 127 passed**（test_ws_consumer.py 22 用例含 :212 组播锚点全绿）；仓根五护栏（file_length/function_length/dockerfile_copy_paths/duplicate_invariants/stale_pending）全 rc=0。**BF-002~005 维持【待验证】**——翻牌须按订正后证据清单 P7-1~P7-4 实机留痕；部署窗口断言项（Docker 构建 redis-cli/脚本实跑/PromQL 实机含标签名核对/新九规则首周期观察）如实登记不冒充。登记：活账本 BF-273。
- **v3.9.7 (2026-12-29)**：**BF-272 依赖安全升级——Django 6.0.11 + axios ^1.23.0 + overrides unzipper ^0.12.5 + pillow 豁免登记（依赖安全批：零运行时行为变更/零迁移/零 schema 漂移/零前端代码，经用户拍板）**——根因：BF-270 dev.txt 变更触发 security-scan B 分支 deps-changed=true 打开全量 audit，撞上上游 advisory DB 新披露（历史 run 52319852607@608b619 尚绿 → 同一锁文件转红，DB 时序非回归）：pip-audit 命中 Django 6.0.8 16 条 GHSA（CI run 52434175523「Found 16 known vulnerabilities in 2 packages」权威；本地 OSV 15 条经 ranges 逐条核验交叉印证，差 1 条系本地通道未复现）+ npm audit 生产链 3 high（axios 2 GHSA + unzipper via exceljs 1）。**落地**（三仓路径级提交）：① 后端 `requirements/base.txt` Django 6.0.8→6.0.11（修复线三档 5.2.20/6.0.11/6.1.4 最高补丁，PyPI JSON API 核实存在，BF-067 的 6.0.9 误钉教训注记保留）；② 前端 `package.json` axios `^1.20.0`→`^1.23.0`（GHSA-6746-99mh-37fc 修于 1.21.0 / GHSA-26pv-57r2-4g6r 修于 1.22.0）+ `overrides.unzipper` `^0.12.5`（GHSA-2756-j7rr-9464 Zip Slip 修复版；**exceljs 4.4.0 仍依赖 `unzipper@^0.10.11` 故升级 exceljs 无效**，npm fixAvailable「降级 1.7.0」属推导伪解不采纳；overrides 与既有 uuid/qs 同构）；③ **pillow 豁免登记**——13.0.0 已 PyPI latest 仍命中新披露 CVE-2026-137940（pip-audit REAL_EXIT=1 直证，拍板后上游新披露），升级路径不存在，`security-scan.yml` 两处 pip-audit 命令增 `--ignore-vuln CVE-2026-137940`（twisted BF-102 先例同构：仅 qrcode[pil] 传递引入、全仓零直接 PIL import、报告步骤仍不豁免、复审条件=上游发布 >13.0.0 修复版）；④ 三处版本文档四处注记同步（CheckReport.md:15-16 / asset_management_backend/docs/README.md:3,21 / GuideDocumentation/后端API.md:3，DRF 3.17.2→3.18.3 既存漂移顺手纠）；⑤ A-16 追加 BF-272 钉版变更记录。**验证（CT-7，本地实跑，权威以 CI 为准）**：Django 6.0.11 `get_version()` 直证；pip-audit 双 requirements 带双豁免 **exit 0（"No known vulnerabilities found, 1 ignored"）**；全量 pytest **3609 passed / cov 92.99% / exit 0**（23m01s）；`makemigrations --check --dry-run` No changes；ruff check/format/C90 + mypy --strict **262 files 0 errors**；schema 基线语义 diff **190 paths 全等零漂移**（CI 同款七环境变量生成比对）；前端 npm audit **0 vulnerabilities** + `npm ls` 三版本直证（axios@1.23.0 / exceljs@3.10.0 / unzipper@0.12.5 overrides 生效）+ type-check/lint:ci/format:check/test:coverage 全 exit 0 + **一次性 Node xlsx 直证 PASS**（unzipper 0.12.5 导出键 Parse/ParseOne/Extract/Open 全在场 + writeBuffer→xlsx.load 往返值正确，spec 全 mock 之外补枪，临时脚本跑完即删不入库）。**unzipper Fact-1 精确口径**：xlsx 解析链走 jszip（exceljs/lib/utils/zip-stream.js `jsZip.loadAsync`），unzipper 仅被 Node 流式读 API 使用（lib/stream/xlsx/workbook-reader.js:5）且本应用未调用，浏览器产物不含它——npm audit 的 high 来自依赖树声明而非实际执行路径。**计数口径**：CI pip-audit 16 条为主计数权威，本地 OSV 15 条交叉印证；BF-270 :13680 原文 fix 线「5.2.19/6.0.10/6.1.3+」不精确，原文不回溯改写（依 :8453/:12100/:12445 先例），订正注记见 BF-272 活账本条。登记：BF-272...
- **v3.9.6 (2026-12-29)**：**BF-261/BF-266/BF-267 第 7 类日志与断点分析零 Bug 收口——R1~R11 残余泄露与不可查缺口全部修复 + 两笔待决策翻牌已关闭（零迁移/零跨端契约变更/零前端，经用户 2026-12-29 拍板）**——① **R1 栈帧路径归一**——`_extract_stack_frames` 下沉 `core/error_reporting.py` 单源，normcase/normpath 跨平台比对 BASE_DIR，根内帧输出 `/` 分隔相对路径、根外帧统一 `<external>/<basename>`（stdlib 帧 `<stdlib>/<basename>`），杜绝绝对路径/盘符/家目录泄露；`exception_handler.py` 显式别名再导出（mypy --strict 兼容 + 既有 CT-4 锚 `test_exception_handler.py:224,248`）；② **R2 formatter 形状守卫**——`json_formatter.py` 新增 `_sanitize_stack_frames`（仅 list/≤20 帧/三键恰为 `file`/`line`/`function`/file 非绝对路径/line 为 int 或 None/function 为 str，违规丢弃不抛异常），`_EXTRA_WHITELIST` 的 `stack_frames` 键过守卫；③ **R3 mixins 同口径**——`_handle_service_error` 接 `stack_frames_extra(exc)` 单源门控（与全局 handler 同口径，Sentry 不可达时 500 路径仍可查）；④ **R4 生产 fail-closed**——`production.py` 显式 `LOG_STACK_FRAMES` + Sentry DSN/帧开关耦合校验（双缺拒绝启动，形态对齐 :144-155 METRICS_TOKEN 先例）；新建 `core/management/commands/check_error_reporting.py`（只读核验 + `--smoke` 无 PII 测试事件，C901 拆分三子方法）；配置透传四处：`docker-compose.prod.yml`/`docker-compose.yml` base/`.env.example`/`ci.yml` api-schema-check env（仿 METRICS_TOKEN 先例）；⑤ **R5~R9 日志面收口**——`core/pii.py` 新增 `mask_ip`（IPv4 前两段/IPv6 前两组/zone ID 与非法输入 `[REDACTED]`）+ `_mask_phone_with_prefix`（+86 前缀/空格/连字符分隔手机号识别，保留原形态掩码）+ `mask_email` doctest 订正 9 星；`throttles.py` `:35` 改 `exception_type(exc)`、`:121,155` 加 `mask_ip(ip)`、`:139` 删 fail_key 改固定文案；R8 四处日志面（`audit.py:87,94`/`operation_log_service.py:94`/`repair_asset_service.py:68`/`notification_service.py:138,145`）jobcode 过 `mask_login_identifier`、`str(e)` 改 `exception_type(e)`（M-25 置首字面量保留）；`test_log_hygiene.py` allowlist 收敛为仅 `{"docker/feishu-webhook/app.py": 1}`（`:165-171` 三重断言通过）；⑥ **R10 读侧角色脱敏（BF-266）**——新建 `core/audit_read_masker.py`（112 行独立小模块，避 `audit_log_views.py` 现 479 行触 BR-6 红线）：`include_audit_pii(request)` 角色判定单源 + `mask_audit_log_for_viewer` 读侧脱敏单源（authuser 域 `record_code`/`operator_jobcode` 掩码 + `before_data`/`after_data` 递归 dict+list 只掩 `auth_username`/`email` 键值不删键 + 拷贝语义不改原对象）；`audit_log_views.py` `include_ip`→`include_pii` 改名（全仓仅 :56/:79 两处、无外部引用已核实）+ `_serialize` 末尾过 masker + `AuditLogExportView.get` 非 admin 传 `row_transform`（列表/导出/详情同口径，防「列表脱敏、导出泄露」）；`core/excel_export/workbook.py`+`streaming.py` `get_nested_value` 增 Mapping 兜底（getattr 优先，None 且 Mapping 时回落 `.get`）+ `write_export_workbook`/`build_excel_export_response` 增可选 `row_transform=None`（默认零影响，`bounded.count()` 与流式分块语义不变）；⑦ **R11 文档同步**——`Rules_Fiels/backend-business-rules.md:393` 补 `stack_frames` 白名单例外说明 + 版本三点同步 v1.44；活账本 BF-261 源指针订正（`exception_handler.py:102-105`→`:131-141`、`config("SENTRY_DSN")`→`os.getenv`）+ BF-266/267 翻牌【已关闭】回填实施记录与测试证据；审查报告 `:202-203,207-208` 处置行补最终指向（不删原发现文本）。**验证（CT-4 先红后绿，本地实跑，权威以 CI 为准 CT-7）**：定向 15 文件 299 passed（exception_handler/json_formatter/pii_masking/log_pii_masking/log_hygiene/login_lockout_throttle/login_throttle_keys/check_error_reporting/production_settings/audit_log_api/audit_log_export/excel_export/response_wrapper_mixin/notification）+ 既有回归全绿（metrics_auth/logging_console_trace）；ruff lint/format/C901/mypy --strict 全绿（262 文件 0 errors）；仓根六护栏全绿（check_file_length_guard/deploy_invariants/duplicate_invariants/ledger_consistency/stale_pending/ci_orchestration）；`makemigrations --check` 零迁移 + `manage.py check` 无 issues。**§5.4 不触发沙盒期**——生产 fail-closed 为层间缺口收口（沿 METRICS_TOKEN 先例，非新增红线）+ 读侧脱敏为 BF-182/M-22 先例延伸（库值/关联键不变）+ 文档订正，不收紧 CI 阻断行为。登记：BF-266/BF-267（活账本翻牌【已关闭】）；`Rules_Fiels/backend-business-rules.md` v1.44。
- **v3.9.5 (2026-12-29)**：**BF-270 CI backend-test 覆盖率专项收口——4 次全量 pytest 改单次全量 + 四分域 coverage report 分域判定（CI 配置批：零运行时行为变更/零迁移/零 schema 漂移/零前端，经用户拍板方案 C 正确形态）**——根因：`ci.yml:222` `timeout-minutes: 45` 与 job 内 5 次全量 pytest（:257-261 整体 80% 一次 + :266-271 四条 `pytest --cov=apps.X.services` 各跑全量——`--cov` 只限统计面不限收集面）× 单次 8.5–11 分钟必击穿，三次确定性取消实证（run 52245187857 首跑 45m17s / run 52288573063 两轮 45m18s/45m17s，均 `cancelled` 非 `failure`，纯文档 commit 照杀）→ ci-summary failure → CD 门禁拒绝部署 → backend-mutation skipped。**落地**（6 文件同一 commit）：① `ci.yml`——核心 Service 专项步骤重写为 4 条 `python -m coverage report --include="*/apps/<domain>/services*,*/apps/<domain>/services*/*" --fail-under=90`（复用整体 80% 步骤 `.coverage` 只读数据分域判定、秒级；`set -euo pipefail` + echo 域分隔 + tee STEP_SUMMARY；**禁合并口径**——pytest-cov `--fail-under` 只对 TOTAL 生效，单域跌破会被补平＝门禁稀释）；CT-7 步骤 `pip show pytest pytest-cov coverage` 三工具留证；`timeout-minutes: 45` 与整体 80% 步骤/artifact 上传/needs 结构不动（实际时长降至约 12–15 分钟）；② `requirements/dev.txt`——`coverage==7.15.0` 显式钉版（成为直接门禁工具，与 test.txt 对齐）；③ `scripts/check_ci_orchestration.py`——断言七四条 Service marker 换为与 ci.yml 逐字一致的双通配整行锚（路径+90 红线一起锁，防只留路径假锚；四段路径互不为子串，per-domain「删任一域即判红」粒度保留），docstring/main 措辞同步，`audit_coverage_gate`/`audit_timeouts` 不动；④ `scripts/tests/test_ci_orchestration.py`——夹具同步 + 新增静态用例 `test_real_repo_service_report_form_static_green`（四域各恰一条双通配 report 行 + 旧 `pytest --cov=apps.X.services` 写法零回潮），26→27 用例；⑤ 活账本 BF-270 翻牌【已关闭】+ §二拍板登记 + §四实施/验证记录；⑥ 本文件版本头与 §10。**实证订正两处（落地前直证）**：coverage 7.15.0 实测 `*` 不跨 `/`——`*/apps/<domain>/services*` 对包目录形态 No data to report（exit 1），故双通配 `services*,services*/*` 两段兼容 `services/` 包（assetmanagement/usermanagement）与 `services.py` 单文件（authusermanagement/unregisteredasset）两形态；**验证（CT-7 先红后绿，本地实跑，权威以 CI 为准）**：先红——新静态用例 ci.yml 未改时失败直证；改码后 `check_ci_orchestration.py` `[PASS]` + `scripts/tests` **312 passed**；运行时——全量 `pytest --cov=. --cov-fail-under=80` **3533 passed / cov 92.92% / exit 0**（2740s 生成 `.coverage`），四条 report 分域 assetmanagement 98% / authusermanagement 100% / usermanagement 98% / unregisteredasset 98% 全 exit 0，破坏性 assetmanagement 临时 `--fail-under=99.9` 仅该域 exit 2 其余域 90 仍 exit 0（独立判红不补平直证）；护栏——duplicate_invariants（含 G-11）/ BR-6 / BR-4 全 PASS。**双口径登记**：CI 侧已改单次全量 + `python -m coverage report` 分域判定；§1.4 CT-2 本地执行命令 `pytest --cov=apps.X.services --cov-fail-under=90` 保持不变（本地口径仍有效），本地与 CI 两套表述从此并存，勿按旧 CI 形态回改。**§5.4 不触发沙盒期**——门禁形态等价重排（80/90 双红线不稀释），不收紧阈值。登记：BF-270...
- **v3.9.4 (2026-12-28)**：**BF-271 审查报告第 5 类残余收口——信封名单反向集合等值锁 + dashboard 参数常量单源 + 同名参数异语义描述纠偏 + 前端编译期契约锁（声明面/护栏/测试/文档批：零运行时行为变更/零迁移/零跨端契约结构变更，经用户结构化拍板 + 编号拍板 BF-271）**——20261221 审查第 5 类 5-7/5-8/5-9 与 1-2 残余漂移及护栏缺口收口（R1–R5）：① **R1 反向集合等值锁**——`core/tests/test_openapi_envelope_contract.py` 新增 `test_non_json_2xx_operations_match_registered_list`：schema 实测「含非 application/json 2xx 媒体」operationId 集合与 `NON_ENVELOPE_OPERATIONS`（16 条维持）完全相等（set 等值，漏登/多登差集双向输出），与既有 `test_non_json_operations_untouched`（名单→schema 单向）合拢双向面；`core/envelope_schema.py:29` 注释「15 条」历史漂移同步为 16（BF-259 纳入 qr-code-image 后未同步）；② **R2 dashboard 参数单源**——`views/dashboard_view.py` 四常量 `DAYS_WINDOW_DEFAULT=30`/`DAYS_WINDOW_UPPER=365`/`LIMIT_DEFAULT=10`/`LIMIT_UPPER=100`，三参数构造函数与四处 `_parse_int_param` 调用点全改引常量（f-string 文本逐字等价，基线零漂移直证）；`docs/api_field_annotations.json` trend note 365→366（注释层参考值订正，文档无 trend region 故 `API详细文档0608.md` 零改动，`--check` 绿直证）；③ **R3 同名参数异语义描述纠偏**——`schemas/asset_action_schemas.py` `_query_param` 增 description 入参 + `_SEARCH_AVAILABLE_PARAM_OVERRIDES` 覆盖表，`selectors/asset_selector.py` docstring 精确→模糊（运行时 icontains 直证），基线重导 `--validate` 双跑字节一致、唯一 hunk = search_available asset_contract_code description；④ **R4/R5 前端编译期契约锁**——`src/types/asset.ts` `SearchAvailableAssetsParamsContractCheck`/`AssetQueryParamsContractCheck`（`_Assert`+`_IsAny` 双向 extends，沿 BF-263 先例）+ `api/dashboard.ts` `AssetTrendParams` 导出共源 + `stores/dashboard.ts` 共源导入 + `api/asset.ts` 两处 JSDoc。**BBR v1.43 三点同步 + OS-7/8/9 增补**（反向等值锁口径/名单 16 条维持/per-action 描述覆盖与运行时语义匹配）。**验证（CT-4 先红后绿，本地实跑，权威以 CI 为准 CT-7）**：后端定向三文件 75 passed + 三点破坏性复验（名单移除 qr-code-image→反向锁红 / 删 asset_contract_code 显式字段→TS2344 / 覆盖描述改回精确→描述锁红，恢复均转绿）；前端 type-check/lint:ci/format:check 全绿 + 定向 vitest 74 passed + test:coverage 3292/3293（唯一失败 `requestSequenceSingleSource.spec.ts` 断言 b 系 C-21 全量 AST 扫描 5s 超时环境波动——本批零 seq 代码触碰，单文件复跑 3 passed 直证）。**编号说明**：BF-270 已被 CI timeout 立案占用（活账本 :13619），经用户拍板本批取 BF-271。**§5.4 不触发沙盒期**——纯声明面收口 + 测试补强 + 文档订正，不收紧阈值、不改 CI 阻断行为。登记：BF-271（活账本）；`Rules_Fiels/backend-business-rules.md` v1.43；`Rules_Fiels/Duplicate_Codes/complete-patterns.md` v2.9.111。
- **v3.9.3 (2026-12-28)**：**BF-263 前端 mark_read 响应类型漂移收口——MarkReadResponse null→Record<string, never> + 编译期契约锁 + mock 口径对齐（纯前端声明面：零后端运行时代码/零迁移/零 schema 漂移/零跨端契约变更，经用户拍板）**——BF-264 §一「下游实证」立案的前端双文件失真收口：① `vue-assetmanagement/src/types/notification.ts` `MarkReadResponse = null` → `Record<string, never>`（运行时真值 `{}`，`utils/response_utils.py` `data if data is not None else {}` 直证 + BF-264 基线直证），同文件追加编译期契约锁 `MarkReadResponseContractCheck`（私有 `_Assert<T extends true>` + 元组包裹双向 extends——类型漂移即 `type-check` 红 TS2344 与消费无关；零运行时；`src/types/**` 在 vitest.config.ts:33 覆盖率排除面内零副作用）；② `src/api/notification.ts` markRead JSDoc 同步「端点 data 为空 object {}」；③ `notificationStore.spec.ts` 5 处 markRead mock 口径统一 `{}`（4 处 `null` + 1 处 `undefined as never`，对齐 `notificationDualImpl.contract.spec.ts:42` 先例，登记为 mock 口径对齐语义一致性收口非类型门禁必需）+ 两 composable spec vi.mock 工厂内 `null`→`{}`；④ 行为护栏 `api/__tests__/notification.spec.ts` markRead 例增 `toEqual({})` + `not.toBeNull()` 载荷断言（CT-4 两面红相：type-check TS2344 先红后绿 + 破坏性 `data: null` vitest 必红）。**配置事实**：vue-tsc --build 不检查 spec（tsconfig.app.json:4 exclude + 无 spec 工程 + eslint 非类型感知），契约锁落生产源码面，不新增 tsconfig.spec.json（存量 `as never` 类型债）。验证：前端 type-check/lint:ci/format:check/test:coverage 全绿 + 后端两契约文件 27 passed 回归 + 三文档护栏（G-11 本体 check_stale_pending.py）全绿。§5.4 不触发沙盒期。CI 结论回填 BF-264 活账本 :13408 占位符（同 run 兼验）。
- **v3.9.2 (2026-12-28)**：**BF-269 C-2 另案销项——后端 out_asset_view.py 死常量收口 + G-3 导出面护栏扩展 + _check_g3_inline_maps G-0 零字节口径对齐（零运行时行为变更/零迁移/零跨端契约变更/schema 零漂移/前端零改动，经用户结构化拍板）**——C-2 前端收口批（2026-12-24，commit aa89e0f）的范围外另案独立收口：① **删死常量**——`out_asset_view.py:40` `OUTASSET_STATUS_MAP` 一行删除（后端全仓唯一命中即定义处，grep 零引用实证；其值实为出库前状态 2 值 `OutassetPreviousStatus`，与前端已删 8 态别名同名不同域即 C-2「双域」判定的后端残留面）；`OutAsset` import 保留（`ModelViewSet[OutAsset]` 泛型消费）；模型 `OUTASSET_STATUS_CHOICES` 与 `config/settings/base.py` OutassetStatusEnum 引用**不动** → schema 逐字零漂移（spectacular --validate + 基线 diff 直证）。② **G-3 扩展护栏**——新建 `scripts/check_c2_export_surface.py`（独立模块：主脚本实测 462 逻辑行余量 38 行，不够新检查约 25-35 行，沿 G-11/G-12 先例**预判性抽离**，「524>500」为 G-11 历史事实非本批实测；`set_scan_context(root, frontend, blocking)` 三参注入、main 单一入口、ci.yml 调用方式不变）：锁死前端四符号（OUTASSET_STATUS_MAP / OutAssetCurrentStatus / getOutAssetStatusText / getOutAssetStatusTagType）行首锚定 export 声明与 re-export 回潮 + StatusTag.vue outasset mapType 分支字面量；扫 `src` 下 *.ts/*.vue 仅排 `__tests__`，**不复用 G3_SCAN_EXEMPT**（该豁免集恰含回潮高危面 statusMapping.ts/Format.ts，复用即假绿）；注释状态机（`//` + `/* */`/`<!-- -->` 成对）跳注释留痕（outasset.ts:50 JSDoc 实锤形态零误红）；零字节 `st_size` 保护；`FRONTEND/src` 缺失容缺早退。③ **附带 G-0 口径对齐**——`_check_g3_inline_maps` 判定改「not text 且 st_size > 0」：`read_text` 对零字节与解码失败同返空串，裸判定对零字节 .ts/.vue 假红且文案自称「非空」名实不符，对齐 `_source` 零字节合法跳过语义；真仓零字节 .ts/.vue 实测 0 个（现护栏 PASS 即反证），零行为变化。④ **夹具 +7**（`test_duplicate_invariants.py` 基线 55→62 passed）——红×3（statusMapping.ts 内 export 回潮直证豁免洞已封 / re-export 回潮 / StatusTag 分支回潮）+ 绿×2（JSDoc+HTML 注释留痕 / 零字节 main 层双覆盖）+ tmp_path 双拍探针（复制真仓 statusMapping.ts 原样→绿兼证真仓现文件零误红，追加回潮行→红，零工作树写入）+ 真仓默认绿锚。**版本进位依据**：patch 进位（v3.9.1→v3.9.2）——零运行时行为变更/零迁移，后端子模块死常量一行 + scripts 护栏批 + 纯文档批（对照 v3.8.10 条目原文「纯文档+测试补强批次沿 v3.8.2/v3.8.5 先例」，本批含一行生产删除与护栏扩展故量级略大，仍零行为变更取 patch）。**§5.4 适用性判定：不触发沙盒期**——落地前实测真仓 0 违规，属护栏覆盖面扩展而非红线收紧、不改 CI 阻断行为（沿 v3.5.1（G-5）/v3.7.3（G-6/G-7）/v3.7.4（G-8）/v3.8.0（G-9）/v3.8.11（G-12）先例）。**同型观察登记（新发现不静默，本批不扩）**：`_g3_frontend_status_keys` 同款裸 `if not text:` 判定，目标锁定 types/asset.ts 单文件且零字节本经「枚举无可提取成员值」谓词判红、行为等价，留待后续护栏批次统一口径（complete-patterns v2.9.108 销项注记同步登记）。**门禁组**：三仓干净树开工（门禁 #0：父仓仅子模块未跟踪聚合显示 + vue 子模块仅 e2e/ + 双 gitlink 与 HEAD 一致）+ 后端全量 pytest + manage.py check + spectacular --validate 基线零漂移 + ruff C90 + check_duplicate_invariants PASS + scripts 测试 62 passed + check_ci_orchestration 五锁 + generate_api_field_reference --check + check_ledger_consistency PASS（BF-269 条目 H2 规范状态词直证）+ check_stale_pending（经主护栏覆盖）；CT-7 工具链对齐（ruff 0.17.1 / mypy 2.1.0 / pytest 9.1.1 / Django 6.0.8 = dev.txt 声明版）。**HALT 审批依据**：用户结构化拍板（Q1 加护栏 / Q2 订正指引 / G-3 扩展定位 / 预判性抽离 / :261 对齐修复 / tmp_path 双拍探针 / 开工门禁 / 根级 AGENTS.md 入改动面，2026-12-28 多轮回执闭环）。登记：活账本 BF-269；complete-patterns v2.9.108（C-2 :885 订正指引 + :894 另案销项注记）。
- **v3.9.1 (2026-12-27)**：**BF-264 D-17 残留收口——三条 notifications 操作 schema 化 + 名单 20→17 + OS-8 台账数字订正（零运行时行为变更/零迁移/零跨端契约变更/前端零改动，经用户 §5.2 拍板）**——BF-253（v3.8.7）残留边界的三条操作（read-all/unread-count/read）收口：① `apps/notification/schemas.py` 新增 data 载荷键名单源常量 `UNREAD_COUNT_DATA_KEY`/`MARK_ALL_READ_DATA_KEY` + 两 `inline_serializer` 组件（fields 键为常量计算键，AST 双侧锚识别，组件名全仓零碰撞）；② `views.py` 三 FBV 于 `@api_view` 之上加 `@extend_schema(responses={200: OpenApiResponse(...)})`——unread-count/read-all 引 data 组件、mark_read 引 `OpenApiTypes.OBJECT`（运行时 `success_response` 缺省 data → `{}` 非 null，`utils/response_utils.py` 直证；实测展开 `{"type":"object","additionalProperties":{}}`）；运行期字典键改引常量；不传 operation_id/不加 filters/tags（防 oasdiff breaking）；③ 名单 `ENVELOPE_NO_BODY_OPERATIONS` 20→17（移出三 ID + 注释同步）+ BBR OS-8 行订正（`NON_ENVELOPE_OPERATIONS`「15 条」历史漂移→16，BF-259 后未同步；`ENVELOPE_NO_BODY_OPERATIONS` 20→17）；④ 双向护栏扩测 12→19 例（CT-4 先红后绿：补丁前 5 failed——3 正向 data 载荷 + 名单交集 + AST 双侧锚；mark_read 严格断言 type=object 无 nullable 无字段声明 / read-all+unread-count 参数精确空集（`.get("parameters",[])` 归一无键形态）/ AST 双侧锚 views.py 与 schemas.py 字典键均须 `ast.Name`）；两点破坏性复验——撤 unread-count body 声明→1 failed、运行期键改字面量→AST 锚 1 failed，恢复即 27 passed；⑤ 基线重导 `--validate` 双跑字节一致 + 五面结构化 diff（0 operation 增删仍 266 / 唯一变更恰三条且仅 responses.200 补 body、**responses 键集前后均 {"200"} 无新增 404**（spectacular 不从 error_response 运行时代码路径推断声明）/ parameters 零变化 / 组件只增 2 / 路径与顶层键零漂移）。**开工门禁三项直证**：双仓工作树干净（vue 子模块仅 e2e 未跟踪文件、gitlink 与 HEAD 一致）+ 工具链与 dev.txt 逐项一致（CT-7 前置：mypy 2.1.0/django-stubs 6.1.0/dr-stubs 3.18.0/types-channels 4.3.0/spectacular 0.29.0）+ 当前树 schema 与 HEAD 基线字节一致（IDENTICAL，零环境漂移零混入）。**编号说明**：BF-262 已被导出筛选批占用（:13302），BF-263~269 空闲——本批取 BF-264、前端类型漂移立案 BF-263（双文件证据：`src/types/notification.ts` `MarkReadResponse = null` + `src/api/notification.ts`「端点 data 为 null」注释；运行时 `{}` 非 null）。**版本进位依据**：patch 进位（v3.9.0→v3.9.1）——零运行时行为变更/零迁移/纯声明面+护栏+文档批（对照 v3.8.10 纯文档 patch 先例；v3.9.0 为 12 端点运行时变更取 minor，本批取反）。**§5.4 适用性判定：不触发沙盒期**——OS-8 名单数字为既有口径同步与历史漂移订正非红线收紧、不改 CI 阻断行为（沿 v3.8.7 D-17 先例）。**[HALT] 审批依据**：2026-12-26/27 用户结构化拍板——范围仅三条操作+名单 20→17 / mark_read data `{}` 前端漂移仅立案不改前端 / OS-8 15→16 一并订正 / 编号 BF-264+BF-263 / 版本 v3.9.1 / 开工门禁（工作树干净才开工）。**残留边界**：其余 17 条 no-body 名单端点（auth 五案/department 七条/role 两条/public-scan/repair batch_delete/my_permissions）留 P1/P2 批次。**门禁组**：定向 27 passed（先红 5 failed→绿）+ 相关回归 [待 CI 回填] / ruff check+format+C90 / mypy --strict / 长度与重复不变量护栏 / check_api_doc_consistency / generate_api_field_reference --check / spectacular 双跑一致（本地数字为中间量，权威以 CI 为准 CT-7）。历史条目不回溯改写。零迁移、跨端契约不动、§1.3 无触发。登记：BF-264；complete-patterns.md v2.9.105 D-17 残留收口追记；BBR v1.42；活账本 BF-264/BF-263/BF-253 指针。
- **v3.9.0 (2026-12-26)**：**BF-262 导出端点接入筛选收口（方案 B 落地）——12 裸导出端点 filter 化 + METRICS_TOKEN settings 层 fail-closed + 文档收口五项（零迁移；经用户 2026-12-26 拍板）**——BF-255 产品拍板方案 B 的落地批：① **共享 Mixin**——新模块 `core/excel_export/filtered_mixin.py` 的 `FilteredExportMixin(ExportExcelMixin)`（DR-1 单源，替代 12 份三件套复制）：`get_export_queryset = filter_queryset(_export_base_queryset())`（行级隔离只施加一次 B12）+ `_export_base_queryset()` 基集钩子 + `force_filter_discovery_actions = frozenset({"export_excel"})`（OS-2 方法名）；`schema = ForceFilterDiscoverySchema()` 因 mypy 与 `APIView.schema` 实例类型冲突下放各 ViewSet 类级（合既有类级 ignore，不新增 ignore 行）。② **12 端点接入**——Asset 经 `PurchasePriceExportColumnMixin` 基类切换（field_visibility.py:121，docstring :129-132 同步）+ `_export_base_queryset` 走 SUMMARY_FILTER_PATHS 10 键 Selector 路径（案 (b)：`parse_grouped_filters` 归一化单源 `_grouped_filters.py` + `build_filtered_queryset` 只叠加筛选不重复施权）；Damaged 统一 opt-in（`_export_base_queryset = apply_pending_approval_filter(get_queryset())`，pending 最内层 P2-04 不变量，fail-closed：手动 approval_status=approved 得空集）；其余 10 端点单行混入（Contract/Out/Recycle/Waste/Repair/HardDiskSN/unregistered + `_lifecycle_base` 基类覆盖 Broken/Lost/Found）。**禁改 ExportExcelMixin 默认实现**（test_export_excel.py:82-94 锁死）。③ **DB 级正确性测试**——新 `test_export_filter_scope.py` 22 用例：无参等价全量×12 / 模糊收窄 / 分类不存在空集非全表 / 精确键幂等 / 越权不放大（dept_manager 跨部门）/ Damaged fail-closed / search 一致 / 混入完整性。④ **双向护栏整体重写**——`test_employee_openapi_contract.py` 文档侧 `test_filtered_exports_declare_exactly_their_own_filters`（期望集从各 ViewSet 自身声明派生 ∪ {limit, offset}，DR-1 防漂移）+ 运行时侧 `test_filtered_exports_consume_filters_via_shared_chain`（共享链恒等 + opt-in 名单 + Damaged pending 最内层 AST 结构断言）；`NON_FILTER_OVERRIDING_EXPORT_VIEWS` 白名单清空退役。**四方键集等值护栏**——export 侧 `test_export_filterset_covers_summary_keys`（锚定 SUMMARY_FILTER_PATHS 10 键）+ 前端 `assetGroupedFilters.spec.ts` 孪生断言。⑤ **基线重导**——12 条预期 export 参数集扩展、0 条非预期（`baseline==fresh: True`）；`generate_api_field_reference.py --check` 文档与真值一致。⑥ **前端 9 处透传**——`usePaginationSearch.getCurrentFilterParams` 单源（多参数态 + 关键词态合并、剔空值，与 BF-083 搜索态分流同口径）+ SmartListContainer 暴露面 + 类型声明；8 details 组件 + `useAssetLifecycleActions.ts`（4 lifecycle 视图）；Damaged 额外透传 search + approval_status=pending；AssetContent 分组模式透传 lastGroupedFilters（toGroupedFilters 单源，asset_contract→contract_code 映射，禁第二份字面量）；勿动 AuditLog/operationLog/userLog 三处已透传点。⑦ **METRICS_TOKEN settings 层 fail-closed**——`config/settings/production.py` 增非空 `ImproperlyConfigured`（沿 REDIS_CACHE_URL 先例）；`test_production_settings.py` REQUIRED_ENV 增键 + `TestMetricsTokenFailClosed` 正向+双负向锚。**禁区**：core/metrics.py 空值放行与 base.py default="" 为 P3-10 已登记设计（规则③ + test_metrics_auth.py 锁死），不动。⑧ **文档收口五项**——09 §2.1 :134 追加拍板注记 + 端点名订正（/asset-logs/export/ → /api/v1/audit-logs/export/）+ §2.3 残余观察项；08 §4.3 settings 层注记；BF-255 翻牌【已关闭·已修复】；BF-049 重开条件触发注记（:2949）；MA-28/RollbackSOP/BF-004/证据清单见活账本 BF-262 §六。**版本进位依据**：minor 进位（v3.8.11→v3.9.0）——12 端点运行时行为变更 + 9 处前端透传 + 契约基线变更，实质超越纯护栏/文档批（对照 v3.8.10 纯文档 patch 先例取反）。**§5.4 适用性判定：不触发沙盒期**——METRICS_TOKEN 为层间缺口收口非新增红线（compose :? + CI 规则③已构成既有约束，落地前真仓 0 违规、已部署行为零变化，沿 v3.8.0/v3.8.11 先例）；若评审改判仅需开 CI 警告期配置、代码无需回退。**[HALT] 审批依据**：2026-12-26 用户拍板（方案 B / METRICS_TOKEN 纳入 / §5.4 不适用 / 案 (b)）。门禁组：导出域 49 passed + 阶段2 22 passed + 护栏 10 passed + 分组 36 passed + 生产设置 24 passed + 前端 61+48+57 passed / ruff check+format+C90 / mypy --strict / check_deploy_invariants BR-D1 PASS / check_ledger_consistency PASS / check_stale_pending PASS / spectacular 零漂移 / format:check+type-check+lint:ci 全绿。历史条目不回溯改写。零迁移、跨端契约不动、§1.3 无触发。登记：活账本 BF-262；BF-255/BF-049 注记互链。
- **v3.8.11 (2026-12-25)**：**B-47 后续批次——user 上下文失败关闭收口 + 复发护栏 G-12 + B15 条款（零迁移/零跨端契约变更/schema 零漂移，经用户 §5.2 结构化拍板）**——B-47 后续批次收口签名/守卫层 fail-open 纪律缺口与两处潜在缺陷：① **机制层失败关闭**（`core/department_scope.py`——`get_department_codes_for_user(None)`→`[]`、`get_employee_for_user(None)`→`None`，AUD-21 最严兜底同口径，三作用域函数对 None 一律拒绝）；② **35 个 service/selector 方法 user 形参收口为 kw-only 必填**（21 service + 14 selector，统一 `*, user: Any`，mark/find 三方法 user 移尾部日期参数后、get_asset_statistics 改 `*, user, can_view_purchase_price`）；③ **25 处 `if user ...` 行级守卫删除**（B-47 留存 6 处 + 其余 19 处，hard_disk:47 两段式保留输入校验）改无条件调用作用域单源；④ **孤儿 FK 受控**——新模块 `apps/assetmanagement/services/asset_lifecycle_visibility.py` 承载 `_visible_asset_of`，可空 FK 为 NULL 的生命周期记录删除/更新抛 `ASSET_NOT_FOUND`（原 500），消 9 处 `type: ignore[union-attr]`；⑤ **HardDiskSNService.create 新增 `MISSING_ASSET_RECORDCODE`** 输入校验（FK 列 NOT NULL，防落 DB 完整性异常被按错误字段映射；G-4 免注册）。配套：复发护栏 **G-12**（`scripts/check_user_context.py` 独立模块——主脚本当前 457 逻辑行逼近 500 上限沿 G-11 先例；双判红谓词=签名默认值回潮 + fail-open 守卫回潮，范围 assetmanagement+unregisteredasset 两应用域四形态谓词，AST 遍历复用 `_iter_ast_trees`、豁免复用 `G6_G7_EXEMPT`，经 `set_scan_context` 注入 main 单一入口）+ `scripts/tests/test_duplicate_invariants.py` 红绿夹具 +8 用例 + 变异敏感性直证 + `ci.yml` 护栏自测注释枚举同步 + `Rules_Fiels/backend-business-rules.md` B15 条款（v1.41）。**版本进位依据**：minor 进位（v3.8.10→v3.8.11 系 patch 位、本批为 §1.8 护栏枚举扩展对照 v3.8.0 G-9 先例）。**§5.4 适用性判定：不触发沙盒期**——落地前实测真仓 0 违规（35 签名已收口、25 守卫已删、G-12 双谓词真仓 PASS），属护栏覆盖面扩展而非红线收紧（沿 v3.5.1/v3.7.3/v3.7.4/v3.8.0 先例）。**[HALT] 审批依据**：2026-12-25 用户结构化拍板（G-12 独立模块+注入形态 / MISSING_ASSET_RECORDCODE 错误码 / §5.2 批准 B15+B-47+G-12 按 4 提交实施）。门禁组：全量 2055 passed / ruff check+format+C90 / mypy --strict 37 文件零错 / 长度护栏（mixin 490、G-12 模块 142、主脚本 462 均 ≤500）/ 重复不变量含 G-12 全 PASS / spectacular 零漂移。历史条目不回溯改写。零迁移、跨端契约不动、§1.3 无触发。登记：B-47 后续批次；complete-patterns.md B-47 收口段；活账本新条目。
- **v3.8.10 (2026-12-25)**：**BF-256 遗留收口——Employee 继承关系文档失真订正 + CT-4 一致性守卫 + contract_code 基线欠账核销（零运行时行为变更，零迁移/零跨端契约变更/零 schema 漂移）**——BF-250 台账「遗留」段三项逐条现仓核验收口：① **文档失真订正 ×2**：All_Fields_details.md 与 资产数据字典.md 的 EmployeeSerializer 小节「Employee 不继承 BaseModel」历史失真统一订正为双声明口径——「继承 BaseModel（models.py:176），模型具备 recordcode/is_active/is_deleted/created_at/updated_at；但 EmployeeSerializer 显式白名单仅输出 13 字段，不含 is_active/created_at/updated_at（BF-250 起）」——关键在同时声明列表白名单边界：只改「不继承→继承」会诱导维护者把三字段补进 EmployeeSerializer，直接破坏对外响应契约（§1.3 红线）。② **CT-4 守卫**：新建 `apps/usermanagement/tests/test_employee_model_doc_consistency.py`（3 用例，AST+文本双锚，不依赖数据库，缺锚/重复锚/文件缺失均 fail-closed）——2 参数化文档用例 + 1 合并真值源锚用例（Employee 基类含 BaseModel；EmployeeSerializer 13 字段与 LIST_EXCLUDED isdisjoint；EmployeeDetailSerializer 19 字段含三字段）。先红后绿实证：文档未改 2 failed, 1 passed → 订正后 3 passed。③ **contract_code 基线欠账核销（git 直证）**：BF-249 残余「待后续批次」与 BF-250 遗留 ③ 表述作废（原句不回写）——生产侧 contract_code 转只读随 3ec9e3f（2026-12-22，BF-246）入库，基线侧 readOnly 化随 **39b07ec（2026-12-23，BF-249 基线重导）** 落入（git show 直证 ContractUpdate.contract_code 增 readOnly/删 maxLength），现基线 :19023-19028 与生产侧逐项一致，纯账本文字残留非数据欠账。④ **G-10 维持拍板不落地**（A-80 有意边界，pytest 层 test_viewset_permission_single_source.py 为唯一防回潮机制，翻案需重走 §5.2 + §5.4）。配套：活账本 BF-250「残余闭环」小节 + BF-256【已关闭】条目。**版本进位依据**：patch 进位（v3.8.9→v3.8.10）——纯文档+测试补强批次沿 v3.8.2/v3.8.5 先例；新增 CT-4 守卫为 pytest 层测试文件、非 §1.8 CI 阻断护栏，不构成 minor 进位事由（对照 v3.8.0 系 §1.8 护栏枚举扩展）。**§5.4 适用性判定：不触发沙盒期**——零红线收紧、零 CI 阻断变更，纯文档+测试补强。门禁组：ruff check/format/C90/mypy --strict/长度护栏/账本一致性/G-11/重复不变量全绿；spectacular 重导零漂移；makemigrations --check No changes detected；本地数字为中间量，权威以 CI 为准（CT-7）。
- **v3.8.9 (2026-12-25)**：**BF-049 收口翻牌 + BF-255 立项登记 + 导出护栏动态化（零运行时行为变更，零迁移/零跨端契约变更/零 schema 漂移）**——BF-049 原标【部分关闭】的剩余项实为「非缺陷可选改进 + 登记漂移」，本批收口：① **护栏动态化**（`test_employee_openapi_contract.py` 9→10 用例）：删静态 `BARE_ASSET_EXPORTS`（旧锁 10 条、注释「全基线 12」自 BF-099 起陈旧），改从基线**动态枚举** `/export/` 路径扣三类豁免（员工/operation-logs/audit-logs），12 条裸导出全量纳入（fail-closed，新端点自动落入）；新增**运行时侧对称断言**（OS-7 双向）——`.cls`/`.view_class` 双取解析视图（DRF 3.18.3 只暴露 `.cls`），断言「Mixin 默认实现 或 非筛选白名单 `{DamagedAssetViewSet}`」+ AST 确认覆写体不消费 `filter_queryset`/`filterset`（docstring 含「filterset」字样故弃文本匹配）+ `force_filter_discovery_actions` 不含 `export_excel`。② **陈旧计数注释同步**（5 个 .py）：`mixin.py`（13 挂载/2 覆写/11 依赖默认 + 12 列钩子）、`core/schema.py`（12 裸/13 Mixin/15 全基线 + :81/:85 示例订正为 OS-2 正确方法名 `export_excel`/`global_search` + 防坑注释）、`excel_export/schema.py`、`employee_view.py`、`field_visibility.py`，均注明 BF-099。③ **账本收口**：BF-049 翻牌【已关闭·已修复】+ §六收口注记（重开条件＝裸导出接入 filter_queryset）+ §七回写 BF-051 已消解（securitySchemes 双 scheme，commit `5ed31d6`，原「另立条目跟进」为登记漂移）。④ **BF-255 立项**【待产品拍板·非缺陷】：规格 09 §2.1「当前筛选条件」vs 实现「全量+行级权限」分歧登记，附方案 B 要点（运行时先行/`apply_pending_approval_filter` 最内层/禁改 Mixin 默认实现/前端 9 组件透传）；G-11 纪律措辞（主题词与待定词不同行），写后即跑 `check_duplicate_invariants.py` PASS + 自测 44 passed。⑤ **文档加法订正**：complete-patterns A-44（:455 历史「10 个」不回写 + 补现值 12/13/15 + BF-255；:456 遗留①②一并订正 BF-051 已消解）、规格 09 §2.1 口径分歧注记 + 修订历史行（V1.0 对齐）。**§5.4 不触发沙盒期**——纯文档/注释/测试面收口，不收紧红线阈值、不改 CI 阻断行为，沿 v3.8.2/v3.8.7 先例。历史条目不回溯改写。零迁移、跨端契约不动、§1.3 无触发。
- **v3.8.8 (2026-12-25)**：**BF-254 采购单价不入 OC-3 登记表——§5.2 拍板落地 + 文档/注释滞留指针订正 + CT-4 契约锁 + 复发护栏 G-11（零运行时行为变更，零迁移/零跨端契约变更/零 schema 漂移）**——§5.2 裁定（用户 2026-12-24 书面批准）：采购单价不属 OC-3 列举的日志 PII，**不入 `AUDIT_SENSITIVE_FIELD_MASKERS` 登记表**（维持仅 `employee_phone`；`ip_address` 走 BF-182/M-22）；写侧审计快照明文供 system_admin 审计真实前后价格，读侧 `to_representation` + `strip_purchase_price_from_snapshot` 按角色剔除。落地：① 生产注释订正 3 处（`core/field_visibility.py` / `asset_crud_serializers.py` 的 [待确认] 改已拍板口径 + `core/audit_sanitizer.py` 盘点注）；② CT-4 契约锁 `test_audit_snapshot_masking.py::TestPurchasePriceNotInMaskerRegistry`（三字段 isdisjoint + str 透传 + 反证，先红后绿：临时入表→6 failed→恢复 61 passed）；③ **复发护栏 G-11**（`check_duplicate_invariants.py` 新增 `check_g11_stale_pending_confirmation`——双正则拦滞留「待拍板/待确认」指针，扫 .py+.md，排除 `scripts/`，8 锚路径+内容锚行级豁免，BF-237 §一~§四段级豁免；**编号与 A-80 G-10 vitest 提案无关**；§1.8 枚举同步 G-1~G-3、G-5~G-9、G-11）；④ 文档：活账本 BF-243「残余闭环」小节 + BF-254 条目、威胁模型 §3.1 行订正（V1.3，头部版本戳 V1.1→V1.3 补齐 V1.2 脱同步）、BBR §5.2「审计快照脱敏边界」行（v1.40）、complete-patterns A-77 附注 + A-76 失准登记 + G 附表 G-11 行（v2.9.103）、审查报告 :110/:112/:230 处置回填。**§5.4 不触发沙盒期**——G-11 为文档纪律护栏（落地即 0 违规，7 处历史滞留全豁免），不收紧红线阈值、不改既有 CI 阻断行为，沿 v3.5.1/v3.7.3/v3.7.4/v3.8.0 先例。**[HALT] 审批依据**：2026-12-24 用户结构化拍板（不入登记表裁定 + G-11 编号消歧 + 豁免方案 A + 威胁模型 §3.1 :44 订正 + G-11 体量预案）。历史条目不回溯改写。零迁移、跨端契约不动、§1.3 无触发。
- **v3.8.7 (2026-12-24)**：**BF-253 D-17 notifications 列表端点 OpenAPI 声明失真收口（零运行时行为变更，零迁移/零跨端契约变更/零前端改动）**——`GET /api/v1/notifications/` 基线声明零 query 参数 + 200 "No response body"，与运行时（消费 4+2 参数、返回 7 键分页信封）双向失真（OS-5 文档落后于运行时面；D-17 登记 2026-12-20，重开条件「用户新指令」已满足）。收口（方案 A）：① 新建 `apps/notification/schemas.py` 文档侧单源——operationId 钉住 `v1_notifications_retrieve`（防 oasdiff breaking）、参数名/类型/required 从 `NotificationQuerySerializer().fields` 派生、enum 从 `Notification.NotificationType.values` / `Notification.Priority.values`（TextChoices）派生（沿 asset_action_schemas.py:85 先例：enum 钉值域文档、运行时保持宽松「未知值返回空集不 400」）。② `views.py` FBV→`NotificationListView(APIView)`：显式 `pagination_class = CustomPageNumberPagination` 触发 spectacular 经 `get_paginated_response_schema`（core/pagination.py:85-109 覆写）生成 `PaginatedNotificationList`（信封单源不手写，防 OS-8 双重包裹）；`@extend_schema(filters=False)` 抑制全局 DEFAULT_FILTER_BACKENDS 幽灵参数；`get()` 体逐行沿用（零行为变更）；**实测裁决：纯 APIView + pagination_class 即触发 Paginated* 包裹，无需回退 GenericAPIView**。③ 名单 `ENVELOPE_NO_BODY_OPERATIONS` 21→20（移出 `v1_notifications_retrieve`）+ OS-8 条文同步（BBR v1.38→v1.39）。④ 双向护栏 `apps/notification/tests/test_notification_openapi_contract.py`（12 例，CT-4 先红后绿：补丁前 9 failed；实施后 12 passed；两点破坏性复验必红恢复即绿；组件名动态 $ref 解析不硬编码）。⑤ 基线重导 `--validate` 双跑 + 五面结构化 diff 直证非破坏性（零 operation 移除/新增、唯一变更 operation 新增可选参数+补 body、组件只增 Notification/PaginatedNotificationList、路径零变更）。文档：活账本 BF-253、complete-patterns D-17 翻牌（v2.9.100→v2.9.101）、backend-business-rules v1.39。**§5.4 不触发沙盒期**——纯文档面收口 + 测试补强，OS-8 名单数字为既有口径同步非红线收紧，不改 CI 阻断行为（沿 v3.8.2/v3.8.1 先例）。**[HALT] 审批依据**：2026-12-24 用户结构化拍板三点（enum 取 TextChoices / C-2 先行提交 / 文档双升版）。**残留边界**：其余三条 notifications 操作（read-all/unread-count/read）留 P2 批次（名单 20→17 需另行批准）。零迁移、跨端契约不动、§1.3 无触发。历史条目不回溯改写。
- **v3.8.6 (2026-12-24)**：**BF-252 第 11 条四主题零 Bug 收口——WS/trace_id、str(e) 泄露、fail_repair 查重、状态键字面量（四提交，零迁移/零 schema 漂移/零跨端契约变更）**——① str(e) 泄露收口（第 7 类发现 4）：`operation_log_service.py:97` 改 `core.error_reporting.exception_type` 惰性形态（strict 重抛不 capture，全局出口统一捕获防双报），test_log_hygiene allowlist 删条目 + TestOperationLogFailureBehavior、mutants 测试翻转。② fail_repair 查重（第 2 类发现 2）：类内双 helper（`_ensure_no_active_damaged` 用 exists_by_asset_code + `_create_damaged_record_on_failure` 保存点映射），BR-4 实测 45 逻辑行，test_fail_repair_duplicate 三例。③ WS/trace_id（第 7 类发现 1/2）：request_context threading.local→ContextVar 单源 + bind/reset/capture/run_with 四 API，新增 asgi_trace_middleware（仅 websocket、只读 x-request-id、不碰 JWT），asgi.py websocket 分支包裹，consumer 兜底 bind/reset，helpers on_commit 快照跨线程。④ 状态键字面量（第 5 类发现 2-2/DRY #5）：前端 4 文件收敛 AssetCurrentStatus 单源 + assetStatusLiteralSource AST 守卫（vitest 层）。**⑤ G-3 跨端护栏对称化（拍板 A，2026-12-24，护栏扫法修正非不变量放宽）**：④ 的 statusMapping.ts 两映射表键收敛 `[AssetCurrentStatus.*]` 计算属性后，CI 护栏 `check_duplicate_invariants.py` 的 `_g3_frontend_status_keys` 用正则只认 ASSET_STATUS_MAP 裸字面量键，对计算属性键扫出空集 fail-closed 判红——真实不兼容（扫法滞后于键集单源化），非误红。处置：前端键提取锚由 statusMapping.ts 映射表字面量移到 `types/asset.ts` 的 `AssetCurrentStatus` 枚举成员值（`_g3_frontend_status_keys` 改写 + `_check_g3_cross_end_keys` 存在性前置同步），与后端 `_g3_backend_status_keys` 的 `Asset.AssetStatus` TextChoices 枚举锚对称——**不变量不变（仍双侧 8 键全等），仅锚点归一到枚举单源**。配套自测夹具三处同步（`STATUS_MAP_TS`→`ASSET_TS`、`_status_map_ts`→`_asset_current_status_ts`、fail-closed 用例前端锚）。验证：真仓 `check_duplicate_invariants.py` PASS + 自测 `pytest scripts/tests/test_duplicate_invariants.py` 37 passed（红绿双向）+ 护栏脚本 ruff/format 全绿。文档：活账本 BF-252、complete-patterns A-81（v2.9.99→v2.9.100）。**§5.4 不触发沙盒期**——零红线收紧、零 CI 阻断变更（G-3 对称化为扫法锚点归一，不变量与阻断行为不变），沿 v3.8.2/v3.8.1 先例。验证：后端定向 51/89/131 passed 先红后绿 + ruff/C90/mypy --strict/BR-4/schema 零漂移全绿；前端 32 passed + type-check/lint:ci/format:check 全绿。零迁移、跨端契约不动、§1.3 无触发。历史条目不回溯改写。
- **v3.8.5 (2026-12-23)**：**BF-250 三 P3 发现收口（权限声明双源清理 5 处 + EmployeeDetailSerializer 19 字段全只读 + mark_broken/lost 透传 user）——补登条目**——本条为版本缺口补记：头部版本戳已标 v3.8.5 而 §10 首条原为 v3.8.4（v3.8.5 条目缺失），现按加法口径补登，不回溯改写历史。证据源：头部 :2 摘要、活账本 BF-250 条目（:12765 已关闭，20261223 三 P3 收口，随子模块 48e770c + 父仓 366a607 入库）、complete-patterns.md A-80 条目（:1408，get_permissions() 与 @action(permission_classes=...) 双源模式关闭，验证「定向 23 passed / ruff / mypy --strict 251 文件 / C90 / 三护栏全绿」）。收口三项：① 5 处失效内联 permission_classes 声明删除（A-80）；② EmployeeDetailSerializer 19 字段全只读；③ mark_broken/lost 透传 user。零迁移、跨端契约不动。
- **v3.8.4 (2026-12-20)**：**BF-236 未登记资产导出权限局部收窄 + BF-237 采购单价待决策登记 + 威胁模型口径对齐（发现 1-1/1-2/1-3 收口，零跨端契约变更）**——① BF-236 收口（发现 1-2，P3 权限声明面缝隙）：后端子模块 `apps/unregisteredasset/views.py:141` get_permissions 头部加 export_excel 局部分支返回 `IsAssetAdminOrAbove()`（三角色），与 list/retrieve 同门槛。公共 `resolve_viewset_permissions`（core/permissions.py:256-257）export_excel 短路优先级不动——改公共波及全仓 11 个导出端点，收益低于回归风险，仅局部收口本端点（对齐 contract_view.py:86-87 OP-04 先例）。测试补强：`test_p2_04_export.py` 新增 2 例（test_export_auditor_403 手动组装请求 + test_export_asset_admin_200_with_rows 部门过滤防过度收窄），先红后绿（补丁前 auditor 200→补丁后 403；asset_admin 补丁前后均绿）。文档同步：`backend-business-rules.md` v1.35→v1.36（§4.5 表 :255 后新增「导出」行）、`complete-patterns.md` A-76 登记（v2.9.94→v2.9.95）。② BF-237 登记（发现 1-3，P2 [待决策] 规范-实现差距）：登录用户列表/详情接口向 regular_user 全量透出采购单价（`asset_crud_serializers.py:91/:137` + `asset_view.py:92` 导出旁路 + 前端 ×2 五处明文），威胁模型 §3.2 :51/§3.3 :61 旧口径「****」与实现冲突。活账本 BF-237【待决策】登记五处现状 + 收敛预案（M-22 ip_address 模式 + 导出旁路必查 + schema 重导）+「无拍板记录禁止默认收敛」警示（§1.3 [HALT] 红线）。待产品拍板后另立批次。③ 威胁模型口径对齐（发现 1-1，BF-165 WAI 复核）：`07-安全威胁模型.md` V1.0→V1.1——:52 employee_phone 行改 WAI 例外登记（BF-165 2026-10-29 拍板 + 三读路径明文 + 脱敏仅审计快照 OP-05 + 绊线测试锁定）、:62 前端行加注（与 WAI 一致，前端不脱敏）、:54-55 扫码两行订正为 6 字段白名单实态（`public_scan_view.py:39-46` 不返回价格/电话，§4.6 :278 遮罩已废弃）。活账本 BF-165 条目追加「2026-12-20 复核：威胁模型已对齐」一行（唯一记点）。**§5.1 判定**：纯权限收口（权限声明面与 §4.5 矩阵对齐）+ 文档口径登记，不触跨端契约/状态机/全局红线，不走 §5.2。**§5.4 不触发沙盒期**——沿 v3.8.2/v3.8.1 先例。验证：子模块 `783b0b2` 已推（模块全量回归 191 passed 275s + 门禁组 ruff/mypy --strict 244 文件 0 错/BR-4/BR-6/G-1~G-9/schema 语义零漂移 4 处 JSON key 顺序差异符合 A-75 先例）；文档验证 tripwire 1 passed + rbac_scope 回归全绿。零迁移、跨端契约不动、§1.3 无触发（响应格式未变）。历史条目不回溯改写。
- **v3.8.3 (2026-12-20)**：**BF-235 付款累计金额上限校验收口补登（规则 v1.35 + 账本条目 + 两报告追记，补 033dcaf 未含之根级同步）**——本条为补登记：BF-235 批次（子模块 `8181f9f` + 父仓 `033dcaf`）已落地并推送，但根级 AGENTS.md 版本未同步（033dcaf git show --stat 为 0 行 AGENTS.md），现补登以消除版本缺口。① 后端子模块 `8181f9f`：`utils/payment_record.py` 新增共享 `quantize_amount`（ROUND_HALF_UP 2 位）、`services/payment_record.py` 新增 `get_payment_ceiling` 单一实现 + `calculate_amount_unpaid` 委托 + `build_payment_entry` :43 量化、`services/contract_payment_guard.py` 新建（DR-5 拆分）、`contract_service.py` 两处接线、测试 3 文件（`test_contract_payment_ceiling.py` 12 用例 + `test_contract_service.py:111` 断言 `"0.1"`→`"0.10"` + `test_payment_record_builder.py:45-46` 断言 `"100.005"`→`"100.01"`）。② 父仓 `033dcaf`：`backend-business-rules.md` v1.34→v1.35（版本三点同步 + §3 业务约束第 9 条成文：上限口径/豁免路径/残余语义/量化口径/批量隔离/契约用例）、`Bug修复活账本.md` BF-235 新条目（含三处微修：:12082 标题「测试 2→3 文件」+ ⑤ 枚举补 `test_payment_record_builder.py` + :12086 验证行「测试 2→3 文件」，:12086 定向 pytest 枚举保持原样——历史不回写）、两份 20261220 审查报告追记处置结论（merge 版发现 3-1/3-2 + 优先清单 :187/:190、单报告版类别 3 追记，原文不回写）。③ 验证（033dcaf 提交时已跑）：定向 pytest 74 passed + 门禁组 file_length_guard/ruff/mypy/makemigrations 全绿。**§5.4 不触发沙盒期**——业务约束成文 + 测试补强，不收紧阈值、不改 CI 阻断行为（沿 v1.31~v1.34 先例）。登记：BF-235（033dcaf 实际 diff + 8181f9f 代码事实 + BBR v1.35 :393 三源取材）。
- **v3.8.2 (2026-12-20)**：**G-4 error_code 口径订正——双出口登记（BF-234 收口，四文档零业务代码）**——§5.2 人工拍板选 A「以实现为准订正规范与账本，不收敛实现」：① §1.8 :106 G-4 旧口径「仅供批量 fail_items、前端零消费」整段替换为双出口表述——无需注册维持（≠ 不响应），出口①批量 `fail_items[].error_code`、②单条经 `core/exception_handler.py:64-71` 透传至 `data.error_code` 为跨端活跃消费面（前端 `assetUpdateMerge.ts:92` 判别 `VERSION_CONFLICT` → `AssetForm.vue:457` 乐观锁合并弹窗），明文禁删透传；② 本条登记对 v3.7.1 中「前端零消费」表述的 supersede（:355 原文保留 + 行内指针，加法口径不回写）；③ 配套四文档版本三点同步：`Rules_Fiels/backend-business-rules.md` v1.33→v1.34（v1.7 ④ 追认订正）、`Rules_Fiels/Duplicate_Codes/complete-patterns.md` v2.9.93→v2.9.94（G-4 附表行 + 脚注订正）、`docs/BugFixed/Bug修复活账本.md` 新增 BF-234 + 四处行内指针、`docs/BugFixed/BugBackLog20261010.md:107` 行内指针；④ 后端子模块测试补强：`core/tests/test_exception_handler.py` 新增 VERSION_CONFLICT 契约锁用例（CT-4 先红后绿直证：临时禁用透传 → 3 failed → 恢复全绿）、`test_b5_baseline_snapshot.py:84` docstring 限定批量面。**§5.4 适用性判定：不触发沙盒期**——纯登记订正 + 测试补强，不收紧阈值、不改 CI 阻断行为，沿 v3.7.1/v3.6.1 先例。零生产代码（`core/exception_handler.py` 透传实现原样保留，仅测试文件改动）、零迁移、跨端契约不动、§1.3 无触发（响应格式未变）。历史条目不回溯改写。
- **v3.8.1 (2026-12-19)**：**B-47 规范缺口收口——B14 补入批删签名纪律（四文档零业务代码）**——§5.2 人工拍板四项：① B14 照草案补入签名纪律（`user` kw-only 必填 / `*` 置于 `operator_name` 之后 / 前置参数形态不变 / 豁免名单 `G6_G7_EXEMPT` / G-9 断言）；② 根级 §10 追加本条并同步头部版本 v3.8.0→v3.8.1；③ §5.4 采纳「既有实践登记补录、不触发沙盒期」（依 v3.7.7 先例：G-9 已 CI 阻断、真仓 13 个 `batch_delete_*` = 8 合规 / 5 豁免 / 0 红、不新增阈值）；④ 验证收窄（纯 markdown 变更，仅版本一致性 + B14 要件 + 账本翻牌 + G-9 护栏 + 16 用例签名红测）。配套：`Rules_Fiels/backend-business-rules.md` v1.31→v1.32（:4/:7/:392 三点同步）、`Rules_Fiels/Duplicate_Codes/complete-patterns.md` B-47 :870 缺口登记行内翻牌指向 v1.32、`docs/Review/遗留问题清单20261217.md` :92 规范缺口挂起候选行内销项（保留+注记，加法口径不回写）。**已知失准登记**：`complete-patterns.md` v2.9.81 条目（:1648）内「backend-business-rules.md :208/:209/:392」之 `:392` 引用随 BBR 日志顶插入顺移至 :393，依「历史条目不回溯改写 / 加法口径不回写」先例不回写，登记于此。历史条目不回溯改写。零业务代码、零迁移、跨端契约不动、§1.3 无触发。
- **v3.8.0 (2026-12-18)**：**§1.8 回归护栏清单扩展——新增 G-9（批删 service 的 user 必须 kw-only 必填，B-47 收口纪律）**——G-9：service 层 `def batch_delete_*` 的 `user` 参数必须是 kw-only 且无默认值——落在位置参数形态即红，落在 kw-only 但带默认值（可选形态）即红，`user` 缺失不判红（交 G-6）；范围谓词与 AST 遍历入口抽为 `_iter_service_batch_delete_defs()` 由 G-6/G-9 共用（DR-1），豁免名单复用 `G6_G7_EXEMPT` 单源（5 项 system_admin-only 域），G-6 的 `user` 检测同步补齐 `posonlyargs`。守护枚举由 G-1~G-3、G-5~G-8 更新为 **G-1~G-3、G-5~G-9**，阻断范围同步；配套自测 `scripts/tests/test_duplicate_invariants.py` +4 用例（2 红各归因自身判定分支、2 绿），单文件 33→37、scripts/tests 243→247；`ci.yml:backend-lint` 护栏自测注释 G-5~G-8→G-5~G-9。**§5.4 适用性判定：不触发沙盒期**——依 v3.5.1（G-5）/v3.7.3（G-6/G-7）/v3.7.4（G-8）先例：本项不新增规范内容，是对账本已确立、并于 B-47 完成收口的签名纪律（A-52「必填无跳过」先例 + B-47 4 处 kw-only 必填收口）做回归拦截；落地前实测真仓 0 违规（13 个 `batch_delete_*` = 8 合规 / 5 豁免 / 0 红），属护栏覆盖面扩展而非红线收紧。**规范缺口登记**：该签名纪律目前仅存于账本实践（A-52/B-47），`Rules_Fiels/backend-business-rules.md` B14 条文只规定运行时「逐条校验」行为、未规定签名形式，故登记「签名纪律待补入 backend-business-rules.md」缺口条目（见活账本 B-47 关联条目），补入后方成为「既有规范」的完整表述。§5.2 审批依据：2026-12-18 用户结构化拍板「路径 A（维持不触发沙盒期 + 登记规范缺口）」。证据链：真仓 G-9 谓词实测 8/5/0/0 + 变异敏感性直证（改真仓一处签名 → 判红 → 还原即绿）；零业务代码改动、零迁移（CT-6 不适用）、跨端契约不动、§1.3 无触发。
- **v3.7.9 (2026-12-08)**：**SC-7 ④ 审计豁免续期登记（双条，仅规范登记零代码）**——§6④ 表两条经人工批准例外的失效日期顺延至 2027-01-07（自原失效日起 28 天；原值见 v3.7.7 历史条目，不作回溯改写）：① CVE-2026-106454（twisted 26.4.0 ReDoS，上游无修复版本、攻击面未暴露）；② GHSA-vfj7-8cjw-p6xm / CVE-2026-93687（braces，high，仅 dev 链可达、生产零暴露）。Owner 与复核节奏维持原登记不变。§5.2 审批依据：2026-12-08 用户结构化拍板「双条续期」（距原失效日 2 天窗口内完成）。零代码变更、不触 security-scan.yml——其依赖探测正则含自身路径，改动即触发全量审计；执行旗标维持原样，豁免授权唯一真源 = §6④ 表（授权层与执行层解耦）。BF-100/BF-102 活账本条目不动（正文不含失效日期）。**§5.4 适用性判定：不触发沙盒期**——续期属既有豁免授权延续（失效日期顺延），非新增/收紧红线、不改 CI 阻断行为，与 v3.7.7 登记补录、v3.7.8 状态订正先例同类。
- **v3.7.8 (2026-11-15)**：**CT-2 门禁状态订正（M-21，Q1/Q2 拍板 + C-2 仲裁）**——三处条文订正：① :31 CT-2 主条文补前端分层前缀口径（`src/**/*.ts` 80 / `src/stores/**/*.ts` 90 / `src/**/*.vue` 棘轮只升不降，见 T14），三者共同构成整体门槛、不设无前缀全局块（Q1=A 分层棘轮书面归一）；② :39 原「CI 就绪前标 `[PENDING]` 不阻断合并」表述作废（Q2=A 撤销），门禁已在 ci.yml `backend-test` / `frontend-test` 固化阻断，权威覆盖率数字以 CI run 的 `$GITHUB_STEP_SUMMARY` 为准，本地实测仅讨论中间量；③ :44 CT-7 补前端声明版本口径（package.json 范围 + lock 精确解析版本，CI 打印 vitest / @vitest/coverage-v8 生效版本方可引用覆盖率结论，Q3=B 配套）。九项覆盖率门禁固化点由 `scripts/check_ci_orchestration.py` 断言七守护（删任一命令即红），PR #2 红绿直证完成（绿 43618743325 / 红 43623022911 / 最终绿 43623471892，run 记录已贴 PR）。C-2 三报告覆盖率口径仲裁关闭：本机 90.28% 标注「本机实测、非 CI 基线」，权威口径归一为 CI run。**§5.4 适用性判定：不触发沙盒期**——本条为状态订正与证据固化，与 v3.7.0 / v3.7.1 / v3.7.3 先例同类；若把 Q1 改为「强制全局 80」则属收紧红线，须重走沙盒。
- **v3.7.7 (2026-11-10)**：**SC-7 ④ 审计豁免登记（批次 5/M-12，仅规范补录零代码）**——§6 增设 ④「审计豁免登记」块：audit 门禁现存两条经人工批准的例外（twisted CVE-2026-106454 的 --ignore-vuln、node-audit 的 --omit=dev 口径）以表格登记（漏洞/豁免方式/批准依据/Owner 角色/失效日期 2026-12-10/复核节奏），规则化「新增例外必须登记 + §5.2 审批 + 过期自动失效」，并将「报告可见性不豁免」固化为条文。此前两条例外仅散落于 security-scan.yml 步骤注释，根级契约不可见（SC-2 执行状态段缺豁免台账，属规范缺口）。同时修复头部版本漂移（v3.7.5/2026-11-03 → v3.7.7，§10 已有 v3.7.6 条目而头部未跟进）。**§5.4 适用性判定：不触发沙盒期**——本条为既有 CI 行为（2026-10-17 已落地并 CI 直证）的登记补录，不新增/收紧任何红线阈值。
- **v3.7.6 (2026-11-08)**：**BF-183 批次 1——护栏/门禁自洽（M-01/M-02/M-18 + P-1~P-4，零业务代码）**——① G-0 fail-closed：`check_duplicate_invariants.py` 复用 `line_metrics.read_text`（utf-8-sig 打头），非空文件解码/解析失败判红（B-31 缺陷族第四实例收口，complete-patterns.md 登记），§1.8 守护枚举更新为 G-0、G-1~G-3、G-5~G-8；② M-17 收窄：前端护栏 read_text 收编 line_metrics 单源（计数口径收编留独立批次）；③ M-18：`security-scan.yml` 的 `security-summary` needs 纳入 `weekly-report`（schedule 分支 always() + 按 event 分流），判定外部化 `scripts/security_summary.py` 六态纯函数；④ 删 `duplicate-guard.yml`（方案 C：三 job 与 backend-lint 护栏自测同覆盖重复；push 面由「三点断言」S-1/P-3 锁死——ci.yml 自测 step + 4 真仓绿锚 + BR-4/BR-6 直跑文本）；⑤ `migration-check.yml` 唤醒：on 增 push、删触发级 paths，③/④ 变更面解析改根仓 gitlink 指针 diff 单源（S-2：BASE 空/全零 → 全量扫描、fail_closed 仅留运行中真实 git 故障），步骤①全量跑计入 gate 600s 轮询预算（O-1，3b 为 3c 硬前置）；⑥ `ci-cd.yml` gate 第二步升级双名单回查（Dependency Security Scan + Migration Safety Check，`scripts/gate_recheck.py` 双名单唯一真源，缺失/超时/非 success 一律 fail-closed）。**§5.4 适用性判定：不触发沙盒期**——依 v3.7.2/v3.7.3 先例：G-0、双名单回查落地即 0 违规（现实仓文件全部可解码、双名单对象均为既有必跑链），属护栏覆盖面扩展 + 门禁稀释面闭合（去伪存真）；migration-check push 唤醒是既有红线（CT-6）的激活而非新设阈值。
- **v3.7.5 (2026-11-03)**：**FR-8 口径收编（批次 7 OP-06，§2 子域条文同步）**——前端 `frontend-business-rules.md` FR-8 版本 v1.4→v1.5：废除「非 `use*.ts`」前缀排除，改**目录全量（`__tests__` 除外）**。原口径以 `startswith("use")` 排除致 `userStore.ts`（"userStore" 以 "use" 开头）落在 FR-8 扫描外（护栏 31 / 实际 32 假绿盲区），护栏 `is_store_target`（`scripts/check_frontend_invariants.py:74-78`）与条文同步收编；护栏自测 +5 用例（先证红 3 failed→证绿 49 passed）。经 §5.2 流程人工批准（FR-8 条文改写 [HALT] 已确认，2026-11-03）后应用；历史台账「31 文件」记载不回溯改写。子域索引（§1.3/§2）无变化，仅条文文本与本条日志。
- **v3.7.4 (2026-11-02)**：**§1.8 回归护栏清单扩展——新增 G-8（M-08 枚举收编自动化断言）**——G-8：role/employee_status 的 kwargs/赋值形态字面量 {dept_manager, active, left, retirement} 回潮即红（口径经批次 5 v1.1 拍板：AST 收窄仅 kwargs/赋值两类节点，docstring/help_text/错误文案噪音不误红；范围 = apps/**.py，migrations/（CT-6 禁改）与 tests/（夹具）在范围外），由 `check_g8_enum_literals_absent()` 落地，守护枚举由 G-1~G-3、G-5~G-7 更新为 **G-1~G-3、G-5~G-8**，阻断范围同步；配套自测 `scripts/tests/test_duplicate_invariants.py` +6 用例 + `ci.yml` 护栏自测注释 G-5~G-7→G-5~G-8。**§5.4 适用性判定：不触发沙盒期**——依 v3.5.1（G-5）/v3.7.3（G-6/G-7）先例：本项不新增规范内容，仅对既有规范 M-08 收编（七处字面量已改枚举，rg 三组生产零命中已取证）加自动化断言，落地即 0 违规，属护栏覆盖面扩展而非红线收紧。
- **v3.7.3 (2026-11-01)**：**§1.8 回归护栏清单扩展——新增 G-6/G-7（BF-170 批次 2，P1 行级隔离三连）**——G-6：service 层 `def batch_delete_*` 必须携带 user 参数（范围谓词＝父目录 `services` 或文件名 `services.py`）；G-7：含 `batch_delete_service =` 赋值的 view 类必须 `batch_delete_passes_user = True`（赋值尾段标识符查共享豁免名单，5 项 system_admin-only 域）。守护枚举由 G-1~G-3、G-5 更新为 G-1~G-3、G-5~G-7，阻断范围同步。账本登记 A-51；配套自测 `scripts/tests/test_duplicate_invariants.py` +9 用例（先红后绿，G-7 初版 ast.Attribute 误判由红夹具捕获后修正）。**§5.4 适用性判定：不触发沙盒期**——依 v3.5.1（G-5）先例：本项不新增规范内容，仅对既有强制规范（B14 逐条校验、B12 行级隔离）加自动化断言，落地即 0 违规，属护栏覆盖面扩展而非红线收紧（提交信息与 BF-170 条目已显式声明该理由）。
- **v3.7.2 (2026-10-31)**：**SC-7 ③ 执行状态同步（批次1 CI 门禁加固，零业务代码）**——③ 中 ci-cd.yml 部署前置门禁描述随实现更新：`workflow_run` 触发源由 `Dependency Security Scan` 改为 `CI Pipeline`（安全扫描按依赖变更分流非必跑，监听它即让 gate 真闭合依赖一个可能不跑的 workflow），gate 改为「校验 CI 结论四项 + `actions: read` 按 SHA 回查安全扫描 + 短轮询兜底（repo vars 配参，一律 fail-closed）」双步结构，监听名一致性由 `scripts/check_ci_orchestration.py` 断言。同批配套（非本文件）：ci.yml ci-summary 收全 15 job、CI lint 改 `lint:ci` 去 `--fix`、新增 frontend-format job、duplicate-guard.yml 增 guard-summary。依 §5.2 流程经人工审批（用户指令「同步相关文档」，方案 A + 监听名断言已先行拍板）后应用。**§5.4 适用性判定**：不触发沙盒期——阻断阈值与 exit 条件未变，属描述与实现对齐 + 既有门禁稀释面的闭合（去伪存真），与 v3.7.1 同类。历史变更记录中 v3.7.0 ③ 的旧链路表述不作回溯改写。
- **v3.7.1 (2026-10-13)**：**§1.8 G-4 定性订正（结论核验纪律，非门禁收紧）**——原「守护不变量 G-1~G-5 …沙盒期内 G-1~G-3、G-5 阻断、G-4 仅报告」与实现不符：`check_duplicate_invariants.py` 无 G-4 实现函数（自测套件亦仅测 G-1/G-2/G-3/G-5）。G-4（error_code 注册）已定案**无需注册**（服务层 `error_code` 仅供批量 `fail_items` 日志、前端零消费，账本 `:1700` 2026-09-23 已留痕），属语义级定性检查，护栏不实现自动化；守护枚举收敛为 G-1~G-3、G-5 并明确「阻断」主语为该四条。配套：`complete-patterns.md:971` 脚注同步补注。依 §5.2 流程经人工审批（2026-10-13）后应用。**§5.4 适用性判定**：不触发沙盒期——本条不收紧任何阈值、不改变 CI 阻断行为，属「护栏覆盖描述」与实现的对齐订正（去伪存真），与 v3.6.1 同类。——【2026-12-20 BF-234 订正：本条「前端零消费」半句已失效——BF-030 #41 落地单条 `data.error_code` 透传后该面为活跃消费面，现行双出口口径见 §1.8 :106 与 §10 v3.8.2；「无需注册」结论不变，原文为时点记录不回写】
- **v3.7.0 (2026-10-01)**：**SC-7 执行状态去伪**——原「CI 配置完成前标记 `[PENDING]`，不阻断合并」与实际不符（`security-scan.yml` 早已落地并经 CI 直证），且原附 CI 模板含**无效参数** `pip-audit --fail-on=high`（2.x 已移除该类开关，会使 argparse exit 2）。改为记录三条刻意差异：① 无 severity 开关、fail-closed 严于 CVSS≥7.0，**刻意不按 severity 过滤**（PYSEC severity 字段大量为空，过滤会静默放行）；② audit 触发降噪至「依赖文件变更 + schedule 每周全量兜底」，用 job 级 `if:` 而非触发级 `paths:`（后者致 check 缺失，日后 required checks 下 PR 永久挂起）；③ 合并门禁按「workflow 内 `Security 汇总` + ci-cd 部署前置门禁（`workflow_run`）」两层落地，GitHub 分支保护列为独立后续项（历史 0 PR、直推 master，required checks 空转）。**§5.4 适用性判定**：不触发沙盒期——exit 条件与阻断阈值一字未改，仅搬运既有阻断结论。配套：`ci-cd.yml` 触发条件由 `push[master] + workflow_dispatch` 改为 `workflow_run`，**移除 `workflow_dispatch`**（该触发下 `workflow_run` 上下文为空，gate 必然失败）；新增 `security-gate` 校验 `event=push` / `head_branch=master` / `conclusion=success` / `head_sha == GITHUB_SHA` 四项，门禁值一律经 `env:` 传入以防 `head_branch` 承载 shell 注入，并显式收窄 `permissions: contents: read`。
- **v3.6.1 (2026-09-30)**：新增 **§1.9 行数口径红线（LT-1~LT-3）**——行数类指标统一「逻辑行」口径（物理跨度 − 空行 − 纯 `#` 注释 − 本节点 docstring），唯一实现收敛于 `scripts/line_metrics.py`（DR-1）；禁止 `wc -l` / `Measure-Object -Line` / `(Get-Content f).Count` 充当结论，查数一律以护栏 `--print` 为准。事故实证：RF-058/BF-058 两次误判（`wc -l` 误指 489/508，逻辑行实为 399/432）。配套落地：四护栏（BR-4 / BR-6 / G / FR）参数化可测化（`--root`/`--ledger`）+ 自测套件 `scripts/tests/`（25 passed，红绿双态 + 变异敏感性已验证）+ `ci.yml` `backend-lint` 内嵌「护栏自测（先证红后证绿）」step + `.githooks/pre-commit` 提交钩子（一次启用：`git config core.hooksPath .githooks`）+ BR-4/BR-6 台账「活跃/已关闭」双分区（BR-4 已关闭区 19 行自 `1f2acb5` 恢复存档）。**§5.4 适用性判定**：本条不收紧任何阈值、不改变 CI 阻断行为，属结论核验纪律而非门禁收紧，故不触发 14 日沙盒期。

- **v3.6.0 (2026-09-29)**：新增 **CT-7**（门禁结论必须以 CI 工具链复核）——静态门禁（类型检查 / lint / 覆盖率）的结论**必须**在 `requirements/dev.txt`（及前端 `package.json`）**声明的版本**下取得；禁止用本地漂移环境的数字充当 CI 基线。§1.4 补该行，§4 审计票必填项同步 `CT-7[√]`，后端子引擎 §1.3 落具体复核命令与事故实证。<br>**事故实证**：本次会话实测——本地 mypy 1.15.0 / django-stubs 5.2.9 / djangorestframework-stubs 3.16.9 / 未装 types-channels，而 `dev.txt` 声明 2.1.0 / 6.1.0 / 3.18.0 / 已声明；本地 `mypy . --strict` 报 **27 条 / 12 文件**，而 **CI 同版本实为 0 条**（`Success: no issues found in 220 source files`）。据此幻影基线曾差点误改 4 处生产代码（`interfaces.py` DI 边界签名 4 处、删除 3 条 `type: ignore`），并误将 `types-python-dateutil` 写入依赖。5 条 `unused-ignore` 在真实工具链下**全部有效，一条都不能删**。<br>**§5.4 适用性判定**：本条不收紧任何阈值、不改变 CI 阻断行为，属结论核验纪律而非门禁收紧，故不触发 14 日沙盒期。经 §5.2 流程经人工审批（用户选定保留具体数字而非抽象表述）后应用。

- **v3.5.1 (2026-09-22)**：§1.8 回归护栏类型清单扩展——同批处置存量两处包─模块同名影子死文件（`assetmanagement/admin.py`、`authusermanagement/tests.py`，B-11/B-14 应用级同型）并新增不变量 **G-5**（影子死文件禁止与包并存，apps/ 全递归扫描），护栏枚举由「G-1~G-4」更新为「G-1~G-5」，阻断范围改为「G-1~G-3、G-5 阻断、G-4 仅报告」。本项系护栏清单扩展与既有 §1.8 契约的执行细化，不新增红线条款；依 §5.2 流程经人工审批（用户拍板方案 A 通用检查 + 一并修改）后应用，账本登记见 A-30/v2.9.37。历史变更记录中的「G-1~G-4」表述不作回溯改写。

- **v3.5.0 (2026-08-13)**：新增 §1.8（重复代码治理契约：活账本 + 回归护栏 + 新发现义务），经人工审批后应用。依据 §5.4，本规则进入 14 个自然日沙盒缓冲期，期间 CI 对 G-1~G-4 仅告警不阻断，期满人工复核后转为强制执行。

- **v3.4.1 (2026-07-13)**：逻辑自洽修复——Fact-2增加适用范围说明（明确标注场景与不适用场景）；ID-1追问协议增加3轮fallback机制（标注[待确认]并列出剩余问题）；§5.1变更触发条件补充§9（AI交互与写作规范）。

- **v3.4.0 (2026-07-13)**：新增 §9（AI交互与写作规范：事实基线 Fact-1~Fact-3、写作风格 Style-1~Style-3）；扩展 §1 新增 1.6 交互协议（追问挖掘 ID-1、主动洞察 ID-2）和 1.7 能力提取协议；审计票自检项增加 AI行为 和 写作风格 检查行。

- **v3.3.0 (2026-07-09)**：修复P-2——CT-2执行方式从`coverage run manage.py test`统一为`pytest`，与后端AGENTS和backend-testing-rules保持一致；补充前端Store层覆盖率专项检查命令。

- **v3.2.0 (2026-07-07)**：生产化修复——CT-6迁移命令替换为安全组合；DR-5新增存量豁免条款；CT-2追加覆盖率执行脚本；SC-7追加CI配置模板；OC-4/OC-7改为条件触发+豁免；AR-2替换为高风险代码标注规则；审计票拆分为必填+自检折叠；沙盒期增加CI就绪前置条件。

- **v3.1.0 (2026-07-07)**：修复DR-6与子域冲突（新增从紧原则）；新增CT-6（迁移验证）、OC-7（性能基准门禁）；审计票OC-5标记优化为`[~]`。

- v3.0.0 (2026-07-07): 新增安全红线契约（SC-1~ SC-8）、可观测性契约（OC-1~ OC-6）、AI鲁棒性契约（AR-1~AR-5）；审计票扩展；变更流程增加沙盒缓冲期（5.4）。

- v2.7.0 (2026-07-07): 新增宪法级DRY规则 DR-1~DR-6；审计票增加代码规模检查项。

- v2.6.0 (2026-07-07): 新增宪法级测试规则 CT-1~CT-5；规则索引拆分为业务+测试双列。

- v2.5.1 (2026-07-07): 初始版本，建立根级仲裁与跨端契约。
