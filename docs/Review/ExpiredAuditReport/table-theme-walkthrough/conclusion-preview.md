# C-24 运行时读数（preview）

- 矩阵 14 项，失败 0 项
- 基线：http://127.0.0.1:4173（vite preview，继承 server.proxy /api → 127.0.0.1:8000）
- 日期：2026-12-26
- 环境：根仓 009b112 / 前端子模块 184f758 / EP 2.13.7 / Playwright 1.66.1（Chromium headless）/ npm run build 产物（含 type-check + postbuild log-sink 校验 exit 0）
- ID-2 处置：build 产物已含 expanded-cell 桥（dist/assets/css/index-*.css 直证），暗色展开格回 rgb(29,30,31)，与 dev 档一致全 OK。
- 探针认证说明：同 dev 档——bearer 通道注入绕过失效 refresh；混淆密钥取 .env.production.local（CI 模拟注入源，.env.production :14 密钥被注释）。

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
