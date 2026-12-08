
---

### 📄 文档 7：前端测试细则 `/Rules_Fiels/frontend-testing-rules.md` (v1.12)

# 前端测试细则 (Frontend Testing Rules)
> 版本：v1.12 | 最后更新：2026-12-08
> 适用范围：Vitest + Vue Test Utils + Vue 3.5 + @stryker-mutator/vitest-runner（变异测试）

## 一、测试文件位置 [T9]
- 组件测试文件（`*.spec.ts`）与组件同目录存放（推荐），或统一放置在 `src/__tests__/`。
- 命名：`<ComponentName>.spec.ts`，如 `AssetTable.spec.ts`。

## 二、Store 层必测（宪法 CT-1/CT-2 落地）[T10]
针对每个 Pinia Store 的 `actions`（如 `fetchAssets`、`createAsset`），必须覆盖：
- **成功场景**：请求正常返回数据，断言状态（`assets`）更新、`loading` 切换。
- **异常场景**：请求失败，断言错误状态、错误信息提示。
- **边界情况**：空数据、网络超时等。

## 三、组件交互测试 [T11]
- 使用 `@vue/test-utils` 的 `mount` 挂载组件，`trigger` 模拟点击、输入等。
- 测试正向交互（如点击"领用"按钮后触发对应事件）和边界情况（如必填项为空时提示错误）。
- 使用 `emitted()` 检测事件是否触发及携带的参数。
- 对于异步操作（如 `await nextTick()` 或 `flushPromises`），必须等待 DOM 更新后再断言。

## 四、API Mock 强制 [T12]
- **禁止**在单元测试中发起真实网络请求，必须使用 `vi.mock()` 模拟 `axios` / `fetch`。
- 模拟需覆盖成功和失败两种响应。
- 示例：
  ```typescript
  vi.mock('@/api/asset', () => ({
    getAssets: vi.fn().mockResolvedValue({ data: [...] })
  }))
  ```
## 五、设计令牌回归测试（宪法 CT-4 落地）[T13]
- 针对涉及样式变化的组件（如主题色切换），建议编写快照测试（`toMatchSnapshot()`）或显式断言 CSS 变量值。

- 当 F1-F5 设计令牌变更时，运行快照测试可快速发现视觉回归。

## 六、整体覆盖率检查（宪法 CT-2 落地）[T14]
- 整体红线（宪法 CT-2）：`npm run test:coverage`（等价于 `vitest run --coverage`）
- 阈值由 `vitest.config.ts` 的 `coverage.thresholds` **自动强制**，不达标即判失败，**无需也不应再传 `--threshold`**。
- 阈值为**分层前缀块**（BF-086 / P2-2 落地）：`'src/**/*.ts'` = 80（`'src/stores/**/*.ts'` = 90），`'src/**/*.vue'` = 分层棘轮（现值：语句 51.7 / 分支 38.5 / 函数 35.9 / 行 52.9，批次1 S1–S4+search启用 上调、2026-12-08 [HALT] 批准；次新为 2026-11-27 CT-4/SearchBar 的 47.4/32.8/30.4/48.4——该次上调从未回写本文档，v1.11 登记值 43.4/28.2/27.5/44.3 自此滞后于 config，v1.12 补记此漂移；更早为批次 4 C8 的 42.6/27.8/27.0/43.7（2026-11-13 批准）与 S9/S10 实测 40.8/25.9/24.9/41.5，v8 provider 行覆盖由语句/分支/函数所在行派生聚合）。**无无前缀全局块**——因 `.vue` 存量低覆盖会把并集拖低直接假红（该风险已随批次 4 补测消除，S9 后 .vue 全量 0 覆盖文件为 0）。
- **棘轮语义**：`.vue` 块阈值**只升不降**；覆盖率上移后需**手工同步调高**该块数值，否则棘轮退化为「只记录不阻断」。补组件测试专项时应与该块上移绑定推进。
- **阈值取值口径（2026-11-18 起）**：阈值 = 当日实测 − **0.30pt** 缓冲，再按 0.1 粒度**向下取整**，保证实测与阈值之间恒留 ≥0.30pt 余量。本口径**取代 v1.9 的「仅留取整残差 0.00~0.09pt、不额外预留固定余量」**——余量过薄正是 MA-23 N-11（余量仅 0.03pt、微小波动即击穿门禁）的根因。
- `coverage.include` 现为 `['src/**/*.ts', 'src/**/*.vue']`（120 个组件已进入统计口径）。
- 若 ts 层整体覆盖率 < 80%，触发 `[HALT]` 并补测；若 `.vue` 层跌破当前棘轮阈值，同样触发 `[HALT]`。
- **M-21 注记（2026-11-15）**：CT-2 前端门禁 = `'src/**/*.ts'` 80 / `'src/stores/**/*.ts'` 90 / `'src/**/*.vue'` 棘轮 51.7/38.5/35.9/52.9（2026-12-08 批次1 上调同步）且只升不降；不设无前缀全局块的原因是 `.vue` 存量低覆盖会假红。门禁已在 `ci.yml` `frontend-test` 固化并阻断，**权威覆盖率数字以 CI run 的 `$GITHUB_STEP_SUMMARY` 为准**（本地实测仅讨论中间量，CT-7）；九项固化点由 `scripts/check_ci_orchestration.py` 断言七守护（删任一命令即红），根级口径见 AGENTS.md v3.7.8 §1.4。

> ⚠️ **勿用 `--threshold` CLI 参数（vitest 4 已移除）**：`vitest --coverage --threshold 80` 实测报 `CACError: Unknown option '--threshold'`（exit 1）。
> 该形制在 vitest 3 也不可靠——`docs/compose/specs/2026-07-06-rules-files-fix-plan.md:314` 曾挂待办提议改为 `--coverage.threshold=80`，该待办从未销项，且在 vitest 4 下同样失效。唯一正解是依赖配置文件强制。

## 七、核心 Store 层覆盖率专项检查（宪法 CT-2 落地）[T15]
- 核心模块专项红线（Pinia Store 层）：需在 `vitest.config.ts` 中配置 `coverage.thresholds`（`src/stores/**` = 90），或单独运行带路径的测试：
```bash
npx vitest run --coverage --coverage.include="src/stores/**/*.ts"
```
（运行后人工核对 Store 覆盖率是否 ≥ 90%）

- 若核心 Store 覆盖率 < 90%，即使整体达标，也必须触发 `[HALT]` 并补测。

- 审计票格式：整体覆盖率：XX% | Store 覆盖率：XX%。

## 八、变异测试（强化测试有效性）[T16]
必须使用 `@stryker-mutator/vitest-runner`（Stryker 官方 Vitest 适配器）对核心 Store/Composable 逻辑执行变异测试，**变异通过率（Mutation Score）必须 ≥ 80%**。

> **工具选型修订说明（v1.6, 2026-09-17）**：历史版本要求使用 `vitest-mutant` / `@vitest/mutate` 并禁止引入 Stryker，但经 npm registry 实测该两包均不存在（E404），Vitest v4 亦无 `--mutate` 旗标，原规则无法落地。经根级 §5 协议人工审批，改采唯一真实可用的 Vitest 变异测试适配器 `@stryker-mutator/vitest-runner`（v10.0.0）。本次仅更换工具，**不降低 ≥ 80% 红线**。

执行命令：
```bash
npm run test:mutate
```
若通过率 < 80%，触发 `[HALT]` 并补充/完善测试用例。

## 九、代码质量三项检查 [T17]
代码提交前**必须**依次执行以下三项检查，任一失败触发 `[HALT]`：

| 序号 | 命令 | 工具 | 检查内容 | 失败处理 |
|:----:|:-----|:-----|:---------|:---------|
| 1 | `npm run type-check` | vue-tsc | TypeScript 类型错误 | 修复类型错误后重新执行 |
| 2 | `npm run lint` | ESLint | 代码风格与规范 | 修复 lint 错误后重新执行 |
| 3 | `npm run format:check` | Prettier | 代码格式统一性 | 执行 `npm run format` 自动修复后重新检查 |

> **执行顺序**：type-check → lint → format:check，前一项通过后才执行下一项。
> **自动修复**：lint 可通过 `npm run lint`（含 `--fix`）自动修复部分问题；format 可通过 `npm run format`（含 `--write`）自动格式化。
> **CI 强制（2026-10-31，批次1/M-09+M-10）**：本地三项之外，CI 由 `frontend-type-check`、`frontend-lint`、`frontend-format` 作业强制同样三项；其中 lint 作业跑 `npm run lint:ci`（`= eslint .`，**检查模式不带 `--fix`**），与本地 `npm run lint`（带 `--fix`）语义刻意分离——防止「可自动修复的违规被 CI 静默修好后通过」。上表命令为本地执行口径，不变。

## 十、变更日志
- **v1.12 (2026-12-08)**：**[批次1] §六 T14 `.vue` 棘轮上调 + 2026-11-27 漂移补记 + 版本戳同步**。① 四阈值 47.4/32.8/30.4/48.4 → **51.7/38.5/35.9/52.9**（= `floor_0.1(实测 − 0.30pt)`，实测 52.04/38.83/36.25/53.24，123 个 .vue = 122 跟踪 + 1 工作树新增 ChangePasswordDialog.vue，coverage 口径；四项各自上移、余量 ≥0.33pt；双数据源交叉验证一致：coverage-final.json 派生 = coverage-summary.json 聚合）；② **漂移补记（状态订正）**：2026-11-27 CT-4/SearchBar 批上调（43.4/28.2/27.5/44.3 → 47.4/32.8/30.4/48.4，实测 47.75/33.16/30.76/48.75）只改 `vitest.config.ts` 未回写本文档——§六 现值与 M-21 注记自该日起滞后，本条一并追记；③ M-21 注记数值同步；④ 头部版本戳两处（文档索引行 + 头部行）同步。前置门禁证据（2026-12-08 本地）：全量套件 291 files / 2987 tests 绿、变异分 84.83 ≥ 80（2039 mutants / 15m19s）、后端链全绿（2716 passed、cov 91.34%、ruff/C90/mypy --strict 零错误）。批准依据：[HALT] 阈值提审经用户批准（2026-12-08，「批准：上调 + 漂移修复同批」）；与 `vitest.config.ts` 逐值一致。**§5.4 适用性**：棘轮上移属既有 T14 机制正常执行（只升不降、落地即 0 违规），漂移补记属状态订正，与 v1.9 / v1.10 / v1.11 先例同类，不触发沙盒期。
- **v1.11 (2026-11-18)**：**[PATCH-FE] MA-23 / N-11 —— §六 T14 `.vue` 棘轮重基 + 阈值取值口径改写**。① 四阈值 42.6/27.8/27.0/43.7 → **43.4/28.2/27.5/44.3**（= `floor_0.1(实测 − 0.30pt)`，实测 43.70/28.55/27.84/44.69，四项各自上移、余量 ≥0.30pt）；② 新增「阈值取值口径」条，**取代 v1.9 的「仅留取整残差、不额外预留固定余量」**——余量过薄正是 N-11 根因；③ M-21 注记数值同步。前置：`DepartmentTree.spec.ts` 15 用例补测使 `.vue` 行覆盖由 43.69（**已跌破 43.7、门禁本机红**）升至 44.69。批准依据：merge-audit-20261116 MA-23 拍板 ②「保留 0.3pt 缓冲、四指标各自上移」，[HALT] diff 经用户批准（2026-11-18）；与 `vitest.config.ts` 逐值一致。**§5.4 适用性**：棘轮上移属既有 T14 机制正常执行（只升不降、落地即 0 违规），缓冲口径改写属「余量加厚」而非阈值收紧（阈值仍低于实测），与 BF-191 / v1.9 / v1.10 先例同类，不触发沙盒期。
- **v1.10 (2026-11-15)**：[M-21] §六 T14 棘轮值同步批次 4 C8 上调值（语句 42.6 / 分支 27.8 / 函数 27.0 / 行 43.7，2026-11-13 批准，与 `vitest.config.ts` 工作树版逐值一致）；增 M-21 注记：CT-2 前端分层前缀门禁已在 ci.yml `frontend-test` 固化阻断，权威数字以 CI run 的 `$GITHUB_STEP_SUMMARY` 为准（本地实测仅讨论中间量，CT-7），九项固化点由 `check_ci_orchestration.py` 断言七守护，红绿直证见 PR #2（绿 run 43623471892）。**§5.4 适用性**：棘轮同步属既有 T14 机制正常执行（只升不降），注记属状态订正（门禁已固化），不收紧阈值、不改 CI 阻断行为，不触发沙盒期。
- **v1.9 (2026-11-10)**：[PATCH-FE] 批次 4 / M-04(b)——§六棘轮值同步为 S9 三档补测 + S10 四页重构后的实测值（语句 40.8 / 分支 25.9 / 函数 24.9 / 行 41.5，v8 provider 行覆盖由语句/分支/函数所在行派生聚合），与 `vitest.config.ts` 逐值一致；销项 M-27 遗留的 12.9/11.6/10.9/13.0 旧基线。**阈值只升不降**（T14），按 0.1 粒度向下取整，实际余量为取整残差（0.00~0.09pt），不额外预留固定余量。依子引擎 §4.2 经人工审批（[HALT] 已确认）后应用。§5.4 适用性：棘轮上移属既有 T14 机制的正常执行、落地即 0 违规，不触发沙盒期。
- **v1.8 (2026-10-31)**：T17 补 CI 强制注记（批次1 M-09+M-10，零生产代码）——CI 新增/改造三个作业强制三项检查：`frontend-lint` 与 `frontend-complexity` 改跑 `npm run lint:ci`（检查模式不带 `--fix`，消除「自动修复后静默通过」假绿），新增 `frontend-format` 跑 `npm run format:check`（此前仅本地强制）。**本地三项检查命令与顺序一字未改**（`npm run lint` 仍带 `--fix` 供本地修复），属检查/修复语义分离的口径补记，故不触发根级 §5.4 沙盒期。配套：子模块 `package.json` 新增 `lint:ci` script。依据根级 §5.2，经人工审批（用户指令「同步相关文档」）后应用。
- **v1.7 (2026-10-05)**：T14 / T15 覆盖率命令勘误——`vitest --coverage --threshold 80` → `npm run test:coverage`；T15 的 `vitest --coverage --coverage.include=...` 补 `run` 子命令。**根因**：vitest 4 已移除 `--threshold` CLI 参数，原命令实测报 `CACError: Unknown option '--threshold'`（exit 1），照抄即门禁假红；缺 `run` 则裸 `vitest` 在本地进 watch 模式、在 CI 才有一次性行为，两种环境行为不一致。**阈值效力一字未改**：`vitest.config.ts` 的 `coverage.thresholds`（整体 80 / `src/stores/**` 90）自动强制，不达标仍判失败，故不触发根级 §5.4 沙盒期。同步销项 `docs/compose/specs/2026-07-06-rules-files-fix-plan.md:314` 的历史待办（其提议的 `--coverage.threshold=80` 属 vitest 3 形制，vitest 4 下同样失效）。依据根级 §5.2，经人工审批后应用。
- **v1.6 (2026-09-17)**：修复 T16 工具选型不可落地问题——原指定 `vitest-mutant` / `@vitest/mutate` 在 npm 均不存在（E404）且 Vitest 无 `--mutate` 旗标，经根级 §5 人工审批改用 `@stryker-mutator/vitest-runner` v10.0.0，命令改为 `npm run test:mutate`，≥ 80% 红线不变。

- **v1.5 (2026-07-10)**：新增 T17 代码质量三项检查规范（type-check / lint / format:check）。

- **v1.4 (2026-07-09)**：修复 T8 ID 冲突——规则编号从 T8-T15 重编号为 T9-T16，消除与后端 T8 的重叠。

- **v1.3 (2026-07-09)**：修复 S-6——拆分 T13/T14 为独立规则，消除编号歧义；明确前端变异测试工具选型为 Vitest 插件，禁止引入 Stryker。

- **v1.2 (2026-07-07)**：补全规则ID T8~T14，使编号体系完整对齐子引擎要求。

- v1.1 (2026-07-07): 新增第七节"变异测试"（T15），提升测试有效性。

- v1.0 (2026-07-07): 初始版本，从综合测试规则中拆分，专供前端使用。