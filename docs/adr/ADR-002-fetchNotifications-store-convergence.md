# ADR-002：fetchNotifications 双实现收敛至 store 单源（B-32/S12）

- **状态**：已执行（2026-12-14，终稿 v4.2）
- **日期**：2026-12-14
- **背景**：C-14（2026-11-09 S4 降级裁决）裁定 store/composable 两份
  `fetchNotifications` 保留双实现（职责/容器/错误语义分叉），收敛另立 S12。
  B-32（complete-patterns.md，2026-11-11 正式立项）承接收敛工作。本 ADR
  记录 4 项架构决策、fetchError 写入权、3 条已知边界与行为变化声明。

> **编号来源划清**：本文件与 `ADR-001-batch-delete-service-convergence.md`
> 同引「B-32」，但**编号来源不同**——ADR-001 的 B-32 是后端「批量删除服务
> 重复实现暂不收敛」的架构决策登记（2026-11-26）；本文件的 B-32 是前端
> 「fetchNotifications 双实现收敛」（complete-patterns.md :728，2026-11-11）。
> 两者无代码交集，引用时须带端与域限定词。

## 决策

### ① WS 推送归属

连接生命周期（单例/refcount/offMessage/onMessage 分发）留 `useNotification`
composable；数据写入 `store.applyNotificationPush(item)`——**替换式**
（`notifications.value = [item, ...notifications.value]`，禁 unshift），Bell
实例间共享同一 store 数组与未读数。

### ② isMarkingAll 归属

存 store。List「全部已读」置位 → Bell 按钮短暂 loading（防并发重复提交），
属**有意行为变化**（§行为变化 #2）。composable 预检拦截 + store 内第二层
守卫并存（JS 单线程，同一 store ref，无竞态）。

### ③ pagination.total 归属

留 store。count/length 兜底为唯一实现；composable 不再解析响应、不持
pagination。

### ④ 8 返回项等价

`notifications / unreadCount / isLoading / isMarkingAll / fetchError /
markAsRead / markAllAsRead / fetchNotifications` 形状不变、来源单一（全部
storeToRefs 解构或 store action 转发）；同 API 响应下两路径等价。

### fetchError 写入权

**store 承载、composable 独占写入**。`store.fetchNotifications` 失败只外抛
异常，不写 fetchError、不 toast、不 log；`useNotification.fetchNotifications`
catch 后置 fetchError=true 并走 notifyCallerError 单出口。List 失败不翻 Bell
错误面板（List 经 usePagedList 自有错误处理）。

### 跨消费者 REST×REST 竞态

`store.fetchNotifications` 返回写回载荷 `{ results, count }` / 过期返回
`null`；List fetcher 映射 `null → { results: [], count: 0, skipWrite: true }`
（复用 usePagedList.ts:87-89 的 skipWrite 通道），保留现有表格数据不写空。

## 已知边界（本批不修，非回归）

统一措辞，三处（ADR/账本/spec 注释）一致：

- **边界①（REST×WS）**：Bell 面板在途 fetch 期间的推送可能被 REST 快照覆盖。
- **边界②（跨消费者对象身份）**：Bell fetch 覆盖 store 数组后，List 快照持旧
  元素对象，List 行已读态需下次拉取才刷新。
- **边界③（List 抢占 Bell）**：List fetch 使 Bell 在途 fetch 过期（null）后，
  Bell 静默展示 store 当前（可能带 List 筛选）数据，无错误/无重试。

## 行为变化声明（替代「UI 完全不变」）

除以下有意变化外行为不变：

1. List 标已读/全部已读联动 Bell 未读数。
2. List 全部已读置 store.isMarkingAll → Bell 按钮短暂 loading（防并发重复提交）。
3. List 在途 fetch 经共享 loading 点亮 Bell 面板 v-loading。
4. Bell 路径对列表外 ID 的已读请求也会打 REST（原 composable 早退；实际列表内不触发）。
5. markAllRead 被并发守卫早退时，List 仍 refresh()（窗口极窄，仅一次只读 GET，登记可接受）。

## 理由

对齐 `eslint.config.ts:97-109` A-45 判据：「composable 在本项目中被定位为
API 适配层……允许——只封装单个/少数端点调用，做参数默认值与响应归一，无跨域
业务编排；违规——编排多个端点、串联业务流程、承载状态机，此时它已是业务层
而非适配层，应下沉进 store/service」。收敛前 `useNotification.fetchNotifications`
自持 `listRequestSeq` 序号守卫、`fetchError` 状态机、`isMarkingAll` 并发守卫
与 `notificationAPI.getNotifications` 直调——属「承载状态机 + 编排端点」，
违反 A-45 违规判据。本次为「违规→下沉 store」的执行（A-45 登记见
`complete-patterns.md:934-940`）。

## 非既有裁决的推测落法（防误引为定论）

以下三项为本次收敛的**推荐落法**，非仓库既有裁决；后人引用须注明出处：

1. **④ 等价判据**：「同 API 响应下两路径等价」为契约 spec 的断言口径，
   非后端/产品既有契约。
2. **readonly 返回类型**：`fetchNotifications` 返回
   `Promise<{ results: readonly NotificationItem[]; count: number } | null>`
   的 readonly 修饰为推荐落法（阻止调用方原地改 store 数组），非既有裁决。
3. **双层 isMarkingAll 保留**：composable 预检拦截 + store 内防重入守卫并存
   为推荐落法（两层职责不同：预检防无谓转发、守卫防重入），非既有裁决。

## 约束

- `store.fetchNotifications` 必须维持：listRequestSeq 序号守卫、过期返回 null
  （不外抛）、当前错误外抛（不写 fetchError）。
- `applyNotificationPush` 必须维持替换式（禁 unshift——破坏快照隔离语义）。
- `markRead` 已读早返回不打 REST；列表外 ID 仍打 REST、不做本地更新。
- 契约快照 `notificationDualImpl.contract.spec.ts` 为回归屏障，改写断言须
  同步（禁按线上缺陷回滚边界①②③）。

## 复评触发条件

满足任一条即重开评估：
1. realtimeBuffer（REST×WS 竞态缓冲）立项——边界①②③可能并入；
2. List 需要 WS 实时插入（筛选/分页/total 重算）——快照隔离语义需重设计；
3. 跨端契约（notification schema）变更——本 ADR 的前端单端收敛前提失效。

## 关联

C-14（M-32 降级 / M-13 立条目）/ B-32（complete-patterns.md :728，前端域）/
BF-188 / merge-audit-20261107 M-32 / M-13 / M-21 / A-45（eslint.config.ts）/
ADR-001（后端域同名 B-32，编号来源不同）。