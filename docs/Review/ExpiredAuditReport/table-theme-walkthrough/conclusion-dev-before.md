# C-24 运行时读数（dev）

- 矩阵 14 项，失败 2 项
- 基线：http://127.0.0.1:5173
- 日期：2026-12-26

| 主题 | 页面 | before | hover | 状态 |
|:--|:--|:--|:--|:--|
| light | commonlist-outasset | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | commonlist-damaged | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | direct-auditlog | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | fixed-role | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | fixed-authuser | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | dialog-dept-batch-add | rgb(255, 255, 255) | rgb(245, 247, 250) | OK |
| light | expand-grouped | N/A | N/A | WHITE_BOX_EXPOSED |
| dark | commonlist-outasset | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | commonlist-damaged | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | direct-auditlog | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | fixed-role | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | fixed-authuser | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | dialog-dept-batch-add | rgb(29, 30, 31) | rgb(43, 43, 44) | OK |
| dark | expand-grouped | N/A | N/A | WHITE_BOX_EXPOSED |

## 详情

### light/expand-grouped
- 状态：WHITE_BOX_EXPOSED
- 错误：ID-2 白框暴露：展开单元格底色为 rgb(255,255,255) 而非期望 rgb(29,30,31)
- 展开单元格底色：rgb(255, 255, 255)

### dark/expand-grouped
- 状态：WHITE_BOX_EXPOSED
- 错误：ID-2 白框暴露：暗色展开单元格底色 rgb(255,255,255) 而非期望行底 rgb(29,30,31)
- 展开单元格底色：rgb(255, 255, 255)
