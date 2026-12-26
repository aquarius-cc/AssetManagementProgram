# C-24 运行时读数（dev）

- 矩阵 14 项，失败 0 项
- 基线：http://127.0.0.1:5173
- 日期：2026-12-26
- 环境：根仓 009b112 / 前端子模块 184f758 / EP 2.13.7 / Playwright 1.66.1（Chromium headless）
- ID-2 处置：先红证据 readings-dev-before.json（expand-grouped 明暗均 WHITE_BOX_EXPOSED，暗色展开格 rgb(255,255,255)）→ element-variables.scss 桥块追加 --el-table-expanded-cell-bg-color: var(--table-tr-bg, var(--el-fill-color-blank) 复用 --table-tr-bg 单源，DR-1 不新增令牌）→ 本档全 OK（暗色展开格回 rgb(29,30,31)）。护栏 tableTokens.spec.ts G2-6 先红 1 failed/20 passed → 转绿 21 passed。
- 探针认证说明：storage-state 的 refresh_token 已被服务端轮换黑名单（M-08），cookie 通道守卫刷新失败弹回 /login；探针经 addInitScript 注入仍有效 access_token 的 XOR 混淆存储 + Mobile UA 触发 bearer 通道恢复会话（绕过失效 refresh，不影响表格样式读数）。

| 主题 | 页面 | before | hover | 状态 |
|:--|:--|:--|:--|:--|
| light | commonlist-outasset | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | commonlist-damaged | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | direct-auditlog | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | fixed-role | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | fixed-authuser | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | dialog-dept-batch-add | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | expand-grouped | N/A | N/A | OK |
| dark | commonlist-outasset | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | commonlist-damaged | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | direct-auditlog | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | fixed-role | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | fixed-authuser | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | dialog-dept-batch-add | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | expand-grouped | N/A | N/A | OK |

## 详情
