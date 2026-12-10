# 资产管理系统前后端代码审核报告

- 审查日期：2026-12-07
- 审查对象：`asset_management_backend/`（Django 6.0 + DRF 3.16）、`vue-assetmanagement/`（Vue 3 + TypeScript + Pinia + Element Plus）
- 审查方式：纯静态只读分析（未运行测试或命令、未修改任何文件）
- 依据规范：根级 `AGENTS.md`、后端/前端子引擎 `AGENTS.md`、`Rules_Fiels/backend-business-rules.md`、`Rules_Fiels/frontend-business-rules.md`、跨端契约 §3
- 结论：**不能直接上线运行**

---

## 一、总体结论

前后端都存在**确定性严重 Bug**（当前配置下必然会触发），迁移目录处于脆弱状态，构成独立的上线阻断项。

- 后端：1 处严重（部门单条删除绕过守卫）+ 迁移目录结构性隐患 + 约 9 处中等 + 若干轻微。
- 前端：4 处严重（翻页空转 ×2、绑定账号不可用、清空搜索失效）+ 约 10 处中等 + 若干轻微。
- 性能：无灾难性瓶颈，但有 4 处明确隐患（N+1 并发请求、部门树重建 O(n·h)、选中同步 O(n) 调用、生产缺 CACHES）。
- 测试基建扎实（后端 1595+ 用例、前端大量 spec、CI 门禁、变异测试），但**测试盲区恰好掩盖了最严重的两个前端翻页 bug**（测试 stub 掉了分页器）。

---

## 二、后端 Bug（接口 / 逻辑 / 函数）

### 严重

**S1 · 部门单条删除绕过「有员工/有子部门」守卫，且无审计**

- 位置：`apps/usermanagement/views/department_view.py:37-86`（无 `destroy` 覆写）
- 对照：`apps/usermanagement/services/department_service.py:415-423`
- 问题：批量删除 `batch_delete_department` 明确校验 `EmployeeSelector.exists_by_department` 与 `Department.objects.filter(parent=department).exists()`，不通过返回 `DEPT_HAS_EMPLOYEES` / `HAS_CHILD_DEPARTMENTS`。但 `DepartmentViewSet` 未覆写 `destroy`，`DELETE /departments/{code}/` 走 DRF `perform_destroy` → `BaseModel.delete()` 软删，跳过两条守卫。
- 影响：员工继续指向 `is_deleted=True` 的部门；子部门 `parent` 悬挂；`get_all_descendants` 基于 `path__startswith`，父部门消失后部门经理的 `get_department_codes_for_user`（`core/department_scope.py:82-88`）算出的范围与真实组织不一致；无审计留痕。
- 触发面：仅 `system_admin` 可触发，但属不可逆数据完整性缺陷。

### 上线阻断项 · 迁移目录脆弱

`apps/assetmanagement/migrations/` 目录三处异常：

1. **重复编号前缀**：`0002`~`0012` 各有两个不同名文件（A 分支 `0002_rename_am_asset...` 与 B 分支 `0002_assetoperationlog...`）。属 git 分叉后 `makemigrations --merge` 残留，Django 可接受，但叠加下述两点即成隐患。
2. **迁移被掏空为 no-op**：`0010_migrate_paid_record_to_json.py:163-165` 的 `operations` 被清空（注释「Stripped: Branch B ops are no-ops」）；`0019_merge_20260824_1949.py:13-15` 同样空操作。而该文件完整保留 `parse_text_payment_record` / `migrate_paid_record_forward` 数据迁移函数却不再执行——若仍有文本格式 `paid_record`，转换永远不会跑。
3. **孤儿迁移**：`0010_migrate_paid_record_to_json.py` 依赖 A 分支 `0009`，却编号 `0010`（与 B 分支 `0010_remove_redundant_fields` 撞号），且不在 `0019_merge` 依赖链内（`0019_merge` 只依赖 `0012_fill_recordcodes` 与 `0018_alter_outasset_outasset_type`）。

处置建议（按 CT-6 流程，上线前必须完成）：

- `python manage.py makemigrations --check --dry-run`
- `python manage.py migrate --plan`
- 确认全新数据库可重建出与 `models.py` 一致的 schema，并复核孤儿/被掏空迁移的处置。

> **【勘误 2026-12-10，BF-221】本段三条「故障」表述经复核均不成立，P0-1 降级关闭**：
> ① Django 按**完整迁移名 + dependencies** 建图，数字前缀仅供开发者参考——0002~0012 重复编号是两条 git 分支并存的合法快照，`0019_merge` 依赖 `(0012_fill_recordcodes, 0018_alter_outasset_outasset_type)` 双亲已汇合；
> ② `0010_migrate_paid_record_to_json` **不是孤儿**，是 `0019_merge` 的传递祖先（链：0009 → 0010_migrate → 0011_remove → … → 0018 → 0019_merge）；
> ③ 原文称该文件「完整保留 `parse_text_payment_record` / `migrate_paid_record_forward` 数据迁移函数却不再执行」**与事实不符**——三函数已随墓碑化删除（见该文件 :24-34 墓碑注释），文本→JSON 转换现由 `0025_backfill_legacy_data` 操作 4（`backfill_paid_records`）唯一接管；
> ④ 原文引用的 `0010_migrate_paid_record_to_json.py:163-165` 系**陈旧行号**——该文件现仅 52 行，:163-165 不存在。
> 证据：空库 `p0_fresh_check` 全量 `migrate --noinput` exit 0 + 重建后 `makemigrations --check` 零漂移；迁移图护栏 `scripts/tests/test_migration_graph_invariants.py` 7/7 绿（每 app 单 intra-app sink 无孤儿 / 重复前缀分支已汇合 / 空 operations+函数存量双向白名单）。详见 `docs/BugFixed/Bug修复活账本.md` BF-221。

### 中等

| # | 位置 | 问题 |
|:--|:--|:--|
| M1 | `views/department_view.py:57-63`；`department_serializers.py:33-46` | 部门 PUT/PATCH 走基类 `DepartmentSerializer`（只 create 切到 `DepartmentCreateSerializer`），可直写 `parent`/`path`/`level`/`department_code`，环检测/层级/物化路径校验全绕过，且无审计 |
| M2 | `views/employee_view.py:248-260`；`services/employee_service.py:355-369` | 单员工删除无「关联资产」守卫（批量有）；资产 `asset_manager_recordcode` 被 `SET_NULL` 静默清空，责任人追溯丢失 |
| M3 | `views/department_view.py:69-86` | `list/retrieve/children/path/descendants/parent` 仅 `IsAuthenticated`，未按 §4.2.1 登记豁免——普通用户可枚举完整组织架构 |
| M4 | `apps/authusermanagement/views.py:99-112`；`cookie_utils.py:30-60` | 管理员建号时 `set_auth_cookies` 把**新账号** JWT 写进管理员浏览器，会话被静默替换成新用户（登录 CSRF/会话混淆面） |
| M5 | `services/asset_type_service.py:24-40`；`views/asset_type_view.py:69-80` | 创建子级资产类型必然失败：DRF 对 `to_field` 外键生成 `SlugRelatedField`，`validated_data["parent"]` 是实例，`filter(recordcode=<实例>)` 字符串化后匹配不到 → `PARENT_ASSET_TYPE_NOT_FOUND` |
| M6 | `views/asset_type_view.py:32-90` | 资产类型 PUT/PATCH 绕过 Service：`path`/`level`/`parent` 可任意改写、改父不重算路径、无审计 |
| M7 | `views/dashboard_view.py:37-47`；`selectors/dashboard_selector.py:130,165` | `limit=-1` 只限上界，`order_by(...)[:-1]` 触发 `ValueError` → 500（全局处理器按未知异常返回 500） |
| M8 | `services/hard_disk_sn_service.py:73-121`；`views/hard_disk_sn_view.py:100-112` | 硬盘单条 PATCH 不校验新挂载资产，可跨部门改挂；与 `batch_save` 禁止跨资产改挂的口径矛盾（B12 写入侧缺口） |
| M9 | `services/employee_service.py:48-50`；`views/employee_auth_mixin.py:119-124,145-150,178-183` | 绑定/解绑/替换账号时工号不存在抛 `DoesNotExist` → 全局处理器兜底 500（应为 404） |
| M10 | `config/settings/base.py`（447 行无 CACHES）、`production.py`、`core/throttles.py:112-120` | 生产未配置 `CACHES`，登录锁定/DRF 限流/部门后代缓存退化为 `LocMemCache`，多 worker 下阈值放大为 `5 × worker 数`（推测，取决于部署形态） |

### 轻微

- `core/audit_log_filters.py:76-84`：`days` 无上下界，负数返回空集，超大值触发 `OverflowError` → 500；`RecentAuditLogsView`（`:361-370`）却限制 1-365，口径不一致。
- `core/audit_log_filters.py:79-93`：`days` 与 `start_date/end_date` 的「互斥」只写在文档，实际静默忽略后者。
- `apps/authusermanagement/services.py:136`：登出审计 `record_code` 恒空（refresh payload 只有 `token_type/exp/iat/jti/user_id`，无 `username`）。
- `apps/unregisteredasset/constants.py:8-21` vs `services.py:60-72`：更新白名单两份定义且已漂移，`constants.py` 自称唯一来源但全仓无引用（违反 DR-1）。
- `apps/authusermanagement/views.py:179-181,224`：`RegisterAPIView` 的 system_admin 豁免分支恒不可达（`authentication_classes=[]` 使 `request.user` 恒 Anonymous）。
- `config/urls.py:117`；`core/metrics.py:75-84`；`base.py:32`：`/metrics/` 默认无认证（项目已登记为已知风险，仅提示）。
- `apps/unregisteredasset/views.py:231-246,262-273`：Service update/delete 不复核行级范围，仅靠 View 预检（防御纵深缺口）。
- `apps/notification/models.py:24-27` vs `views.py:27,54,64,77`：通知收件人依赖 `auth_username == employee_jobcode` 隐式约定（推测，若不一致则看不到通知）。

### 已核实排除（避免误报）

- `state_machine/transitions.py`、`scrapping.py` 边集与 §三一致；`in_use` 无 `damaged` 边、`repairing→damaged` 双元组边正确。
- `AssetService` 的锁 + `ensure_asset_visible` + IntegrityError 映射、`RepairAssetService.create` 重复送修拦截、`core/batch_mixins` 逐条 savepoint 与 `batch_delete_passes_user` 均正确。
- `fail_repair` 新建 `DamagedAsset` 非重复键风险（互斥状态 + 软删释放唯一约束）。
- `public_scan_view` 仅 6 字段、`AuditLogger.log_public_scan` 内部补 IP，符合 §4.6。
- `get_department_codes_for_user` 三态语义与 §4.7 一致；未登记资产审批人强制当前用户、越权即 404；生产 `DEBUG=False`/`SECRET_KEY` 必填/自注册默认关闭；禁用账号 JWT 被 SimpleJWT 拒绝；`send_notification_on_commit` 正确（非事务抛错、`on_commit(robust=True)`）。

---

## 三、前端 Bug（逻辑 / 功能 / 结构）

### 严重

**S1 · 通知中心翻页空转**

- 位置：`src/views/NotificationList.vue:258-267`；守卫 `src/composables/usePagedList.ts:118-122`
- 问题：`v-model:page` + `@current-change="changePage"`，而 `changePage` 首行 `if (page === currentPage.value) return`。Element Plus 先 emit `update:current-page`（同步写回 `currentPage`）再 emit `current-change`，守卫必然命中，请求从未发出。
- 证据：`node_modules/element-plus/es/components/pagination/src/pagination.mjs:166-171`。
- 测试盲区：`src/views/__tests__/NotificationList.spec.ts:116-128` 用例名写「翻页发起对应页请求」但只断言按钮存在，未断言 page=2 请求。
- 影响：核心功能翻页不可用。

**S2 · 分组资产汇总翻页空转且子明细缓存不清理**

- 位置：`src/components/GroupedAssetTable.vue:146-153`；守卫 `src/composables/useGroupedAssetList.ts:155-160`
- 同 S1 根因，且 `cache.reset()` 也不执行，展开态残留上一页子明细。
- 测试盲区：`src/components/__tests__/GroupedAssetTable.spec.ts:130` stub 掉 `el-pagination`。
- 不受影响：`ScrapableAssetsSearch.vue:120-128`、`WastedAssetsSearch.vue:114-122`、`RecyclableOutAssetsSearch.vue:133-141`、`ExportableAssetsSearch.vue:88-96` 用单向 `:current-page`，正常。
- 注意：S1/S2 是同一逻辑两处实现（DR-1 层面），修一处必须同步修另一处。

**S3 · 员工「绑定账号」流程完全不可用**

- 位置：`src/components/componentsdetails/UserDetails.vue:100-106`；`src/components/system/BindAuthUserDialog.vue:72-94,121-124,207,256`
- 问题：① 以 `mode="from-employee"` 打开，但提交按钮只在 `mode==='from-authuser'` 时渲染，无任何提交入口；② 父组件监听 `@success`，弹窗 emit 的是 `saved`；③ `handleBind` 要求 `props.authUser`，而 `from-employee` 场景从未传入。三条路径同时断。

**S4 · 清空搜索框后仍按旧关键词过滤**

- 位置：`src/views/system/AuthUserManage.vue:210-212,218-220`；`src/views/system/RoleManage.vue:176-178,184-186`；根因 `src/composables/usePagedList.ts:108-115`
- 问题：调用方写 `search(keyword ? {search:keyword} : undefined)`，而 `usePagedList.search` 把 `undefined` 当「沿用上次参数」，清空后仍带旧词请求，无法恢复全量列表。
- 测试盲区：`useDebouncedSearch` 被整体 mock（`RoleManage.spec.ts:38`）。
- 推测：用户可见影响（须刷新整页）未做运行时验证，仅依据闭包逻辑推演。

### 中等

| # | 位置 | 问题 |
|:--|:--|:--|
| M1 | `src/composables/useFormLinkage.ts:90-94,103`；`DamagedAssetForm.vue:49-55,84-89,114-119` | **数据挂错资产**：选中资产后手动改名，`code` 不清、失焦不再反查，提交 `name=B` + `code=A`（`useEmployeeLinkage.ts:50-60` 用 `selectFlag` 正确处理了同类场景） |
| M2 | `src/composables/useRecyclePersonLinkage.ts:25,43-59`；`RecycleAssetForm.vue:214-218,289-291` | 回收人联动：`handleSelect` 写姓名触发 `watch` 用 `employees[0]` 反查回写工号，覆盖刚选中的那条；同名员工落库第一人；watch 无竞态守卫 |
| M3 | `src/stores/auth.ts:282-289,306-330`；`router/guards.ts:144-171,210` | 任何错误（500/超时/断网）都 `silentLogout()`，未用 `isTransientError`；`authInitialized` 提前置 true，本会话不再重验，瞬时故障强制登出且不自愈 |
| M4 | `src/composables/useNotification.ts:105-113`；`useNotificationConnection.ts:230-236` | 标记已读只走 WebSocket，`send()` 返回 false 被忽略，本地已置已读但服务端未收到，刷新后变回未读（REST 版 `notificationStore.markRead` 未被使用） |
| M5 | `src/components/DashboardPage.vue:190-192`；`DashboardAlertList.vue:45`；`routes-main-core.ts:64-72` | 到期提醒跳 `/main/assetdetails/{code}`，但 `AssetContentDetails` 从不读 `route.params.asset_code`，导航丢失（正确写法见 `AssetQuickScan.vue:139` 的 `query.code`） |
| M6 | `src/views/ContactsView.vue:139-153,179-181` | 关键词搜索时 `statusFilter` 被静默丢弃（`getFuzzySearch` 入参无状态字段），结果与筛选器不符 |
| M7 | `src/components/commoncomponents/DashboardStatCard.vue:13`；`DashboardPage.vue:45,69,97` | `icon` 传字符串但 EP 图标未全局注册（无 `IconsResolver`），`<component :is="'Download'">` 渲染为未知元素，图标空白 |
| M8 | `src/components/componentsdetails/components/DepartmentFormDialog.vue:419-429,464-467` | 表单校验失败被当「操作失败」弹全局错误（同仓正确写法 `validate().catch(()=>false)`） |
| M9 | `src/components/componentsdetails/components/DepartmentTree.vue:34-37,384-393`；`DepartmentManagement.vue:311` | 树刷新后展开态全丢：`setData` 在数据引用变化时重建 `nodesMap` 且不重新应用 `defaultExpandedKeys`，而 `expandedKeys.length===0` 守卫只在首次生效 |
| M10 | `src/views/AssetLogsView.vue:44-45,99-108` | `:key="item.timestamp"` 用非唯一时间串；时间线接口失败与「无日志」渲染成同一空态，审计场景误导 |
| M11 | `src/components/componentsdetails/AssetContentDetails.vue:72-74`；`UserDetails.vue:37-39`；`OperationLogDetails.vue:102-103` | 给 `slotProps` 赋值的 `v-model` 是假双向绑定（只写临时对象），当前靠额外 `@current-change`/`@search` 兜底 |
| M12 | `src/components/AsideMenu.vue:60-90`；`usePermission.ts:112-114`；路由 meta | 菜单用权限码通道、路由守卫用 `requiredMinRole` 角色层级，非 system_admin 被授予权限码后菜单可见但点不进 |
| M13 | `src/components/componentsdetails/DepartmentManagement.vue:305-308` | 部门拖拽保存失败弹两次错误（`ElMessage.error` + 拦截器） |
| M14 | `src/views/system/AuthUserManage.vue:210-220` 等 | 清空搜索见 S4；同类 `lastExtraParams` 语义问题 |

### 轻微

- `ContactsView.vue:25-30`：`ref="departmentTreeRef"` 无对应变量，向 `DepartmentTree` 传未声明的 `selectable`。
- `UserRoleAssignDialog.vue:172-174`、`BindAuthUserDialog.vue:276-278`：`v-loading` 容器常驻 + `min-height`，非加载态留白。
- `OutAssetForm.vue:277,497-524`：`isEditMode` 只在 setup 求值一次，同路由记录 `?code=A` → 无 code 跳转复用实例，模式与数据陈旧。
- `AssetContentDetails.vue:92-109`：分组/平铺两分支 4 个插槽逐字重复（DR-2 候选）。
- `AssetContentDetails.vue:386-388`：`matched.length > 3` 魔法值判断子路由激活。
- `NotificationList.vue:110-123`：`markRead` 成功后不更新 `row.is_read`，返回列表仍显示未读。
- `AssetBatchImport.vue:27-40`：`:limit="1"` 未处理 `on-exceed`，静默拒绝第二个文件。
- `CommonList.vue:43-45`：把所有 `$slots` 无差别转发给每一列。
- `src/utils/tokenRefresh.ts:93,118-126`：重试复用已轮换作废的 refresh token → 必然 400 → 登出。
- `src/utils/requestErrors.ts:15-19`：用户取消请求被判瞬时错误，触发无意义重试与「网络异常」提示。
- `src/utils/Format.ts:421,426,452-456,471`：Excel 序列号日期差一天（1900 闰年 bug）+ 1904 系统未处理；类型声明 `string | null` 实际返回 `''`。
- `src/utils/tokenObfuscator.ts:104`：用长度阈值判断解密有效性，短 JSON（< 21 字符）被误判无效（推测当前载荷不会触发）。
- `src/composables/useDepartmentCache.ts:20-25`：接口成功但无人时 `null` 写入缓存，形成永久负缓存。
- `src/api/request.ts:436-441`；`cache.ts:75-82`：任一写请求使全局 epoch 自增，在途 GET 回填全作废（缓存命中率接近 0）。
- `src/composables/useAssetListConfig.ts:119-127`：过期响应 `results` 取 `[]` 而 `count` 取共享 `total`，不自洽。
- `src/api/notification.ts:54-56,62-64`；`types/notification.ts:60-65`：`MarkReadResponse` 类型声明为外层信封，`unwrapResponse` 后实际是 `null`/`{marked_count}`。
- `src/composables/useGroupChildrenCache.ts:132-134`：同 `groupKey` 在途时第二次请求静默丢弃（推测并发路径）。
- `src/stores/auditLogStore.ts:100-114`：`fetchAllData` 实为第一页 100 条，死接口。
- `src/composables/useNotificationConnection.ts:131-135,242-250`：WebSocket 4401 后 cookie 通道无法自动恢复。
- `useRecycleFormSubmit.ts:110`：把回收记录编码写进后端只读字段 `outasset_recordcode`（当前无功能影响，语义错误）。

### 已核实排除（避免误报）

- `api/request.ts:731-737`：`code!==0` 已抛 Error，`unwrapResponse` 是唯一解包入口。
- `api/cache.ts:91-103`：`setIfFresh` 有 epoch + `timestamp >= startedAt` 双重守卫。
- `stores/createEntityStore.ts:76-79`：缓存层默认关闭且 19 个 store 全显式关闭，属已声明死层。
- `stores/assetStore.ts:153-189`：批删 `asset_code` 与实体键 `recordcode` 双键约定成立。
- `stores/app.ts:120-126` + `useDarkMode.ts:15`：`resetAppState` 无生产调用方，当前不触发。
- `stores/auditLogStore.ts:90-93`：`v-model:page-size` 已先写入 store，函数只重置页码，正确。
- `utils/Format.ts:185-195`：`formatPrice` 不加 `￥` 是测试明确期望，仅注释过期。
- FR-5：`.vue` 最大逻辑行 420（`UnregisteredAssetForm.vue`），零超限；F12 样式未 scoped 零命中；`addEventListener` 仅 1 处且已清理；`v-for` 全带 key。

---

## 四、性能

无灾难性瓶颈，4 处明确隐患：

1. **`src/components/componentsdetails/components/DepartmentEmployeeList.vue:333-345`**：根部门时 `Promise.all(所有部门码.map(...))` 无并发上限、无分批，部门 50+ 首屏并发 50+ 请求，占满浏览器连接并压后端连接池；筛选变化（`:382-385`）重放全部请求且无请求序号守卫（旧响应可覆盖新结果）。
2. **`DepartmentTree.vue:144-177`**：每次数据变化全量深拷贝 + 每节点递归算员工数 O(n·h)，返回全新对象使 `el-tree` 丢弃 `nodesMap` 全部重建（连带展开态丢失）。
3. **`CommonList.vue:305-321`；`GroupedAssetChildTable.vue:230-245`**：`deep:true` 监听 `selectedKeys`，每次变化对当前页每行 `toggleRowSelection`，建议按差集只处理变化项。
4. **后端生产未配置 `CACHES`**：登录失败计数/DRF 限流/部门后代缓存退化为进程内 `LocMemCache`，多 worker 下失效。

不构成风险（已核实）：`.vue` 无超 500 行；表格页容量受限 20/50/100 且 `max-height` 已设，无大表全量渲染；事件监听/定时器/`debounce.cancel()` 正确清理；后端批量保存用 `bulk_create`/`bulk_update`、Selector 多数已 `select_related`。

---

## 五、能否直接上线：不能

上线前按优先级处理：

1. **迁移目录**：跑 `makemigrations --check --dry-run` + `migrate --plan` 验证新库可重建 schema，处置孤儿/被掏空的 `0010_migrate_paid_record_to_json` 与重复编号。
2. **前端 S1/S2 翻页空转**（通知 + 分组资产）+ **S3 绑定账号不可用** + **S4 清空搜索失效**。
3. **前端 M1 数据挂错资产**（提交即产生错误业务数据，比 UI 问题更严重）。
4. **后端 S1 部门单条删除绕过守卫**（数据完整性）+ **M4 建号覆盖管理员 Cookie**（会话混淆）。
5. **后端**：部门/资产类型/员工 update/destroy 统一下沉 Service（同型缺陷一批收口，含审计补全）；仪表盘 `limit` 负值 500；生产补 `CACHES` 指向 Redis。

两个前端翻页 bug 修法（二选一）：去掉 `v-model:current-page` 改单向 `:current-page`，或删除 `changePage` 的等值守卫。**必须补一条不 stub 分页器、断言「点页码 → 发出 page=2 请求」的测试**，否则 CI 仍会假绿。

---

## 六、合规附注

- 本次为纯静态只读分析，未运行测试/命令、未改动任何文件，因此 CT-2/CT-6 覆盖率与迁移验证门禁结论需在真实 CI/环境复核（尤其 CT-7：以上行号结论未在 `dev.txt`/`package.json` 声明工具链下复测）。
- `[可验证]` 上文带行号的均为源码逐行核对；`[推测]` 已单独标注（生产多进程前提、通知收件人隐式约定、短 JSON 当前不触发、清空搜索用户可见影响、并发子请求路径等）。

### 可验证性说明

- [可验证] Element Plus 分页事件顺序（update:current-page 先于 current-change）— 依据：`vue-assetmanagement/node_modules/element-plus/es/components/pagination/src/pagination.mjs:166-171`。
- [可验证] NotificationList 分页测试为空断言 — 依据：`src/views/__tests__/NotificationList.spec.ts:116-128`。
- [可验证] FR-5 零超限 — 依据：`python scripts/check_frontend_invariants.py --print`（最大 420）+ `Rules_Fiels/FR5_vue_ledger.md` 空台账。
- [可验证] 图标未全局注册 — 依据：`src/main.ts:32-50`、`vite.config.ts:111,117-126`（`IconsResolver` 注释）。
- [可验证] DRF 对 `to_field` 外键自动生成 `SlugRelatedField` — 依据：`asset_management_backend/.venv/Lib/site-packages/rest_framework/serializers.py:1357-1360`。
- [可验证] `ValueError` 经全局处理器返回 500 — 依据：`core/exception_handler.py` 与 `core/tests/test_exception_handler.py:122-129`。

---

## 七、修复分类与修复顺序（2026-12-07 二次审核补充）

> 本节为对上文问题清单的复核与排期结论：先给出与原报告不一致的复核差异，再给出修复分类（7.2）与修复顺序（7.3）。
> 编号沿用原报告，为消除前后端同号歧义，一律以「后端 Mx / 前端 Mx」全称引用。

### 7.1 复核差异（抽查结论）

| 原报告条目 | 复核结论 | 依据 |
|:--|:--|:--|
| 后端 S1 部门单条删除绕过守卫 | **已修复，移出排期**（仅留回归验证） | `asset_management_backend/apps/usermanagement/views/department_view.py:70-75` 已有 `perform_destroy` 下沉 `DepartmentService.delete_department`（注释标注 BF-215/S1 收口）；`apps/usermanagement/services/department_service.py:400-441` 含行锁内重取 + 双守卫（DEPT_HAS_EMPLOYEES / HAS_CHILD_DEPARTMENTS）+ on_commit 审计。原报告「无 destroy 覆写」的表述已过时 |
| 后端 M7 `limit=-1` → 500 | **成立**（异常类型表述有偏差） | `apps/assetmanagement/views/dashboard_view.py:37-47` 的 `_parse_int_param` 仅 `min(..., upper)` 钳上界，负值直通到 `selectors/dashboard_selector.py:130,165` 的负切片；Django ORM 负索引切片抛 `AssertionError` 而非 `ValueError`，但「未处理异常 → 500」的影响结论不变 |
| 前端 S1 / S2 翻页空转 | **成立** | `vue-assetmanagement/src/views/NotificationList.vue:258-267`、`src/components/GroupedAssetTable.vue:152` 均为 `v-model:page` + `@current-change="changePage"`，而 `src/composables/usePagedList.ts:118-122` 的 `changePage` 首行等值守卫必然命中 |
| 前端 S3 绑定账号不可用 | **成立** | `src/components/componentsdetails/UserDetails.vue:100-105` 以 `mode="from-employee"` 打开且监听 `@success`，而 `src/components/system/BindAuthUserDialog.vue:74` 提交按钮仅 `mode==='from-authuser'` 渲染、`:121-124` emit 的是 `saved`，三条路径同时断 |
| 前端 S4 清空搜索失效 | **成立** | `src/views/system/AuthUserManage.vue:210-212` 传 `undefined`，`src/composables/usePagedList.ts:108-111` 对 `undefined` 沿用 `lastExtraParams`，旧关键词残留 |

其余条目未逐一复测，按原报告结论排期（原报告行号结论均未在声明工具链下复测，见第六节 CT-7 附注）。

### 7.2 修复分类

按缺陷性质分 7 类（A~G），括号内为所属修复通道：后端代码 / 前端代码 / 配置 / 迁移 / 测试。

| 类别 | 性质与修复原则 | 条目 |
|:--|:--|:--|
| **A 功能阻断** | 主流程不可用，用户可直接感知。原则：修根因不修调用点，同一根因多处实现一次性收口（DR-1） | 前端 S1、S2（同一 `usePagedList`/`useGroupedAssetList` 等值守卫根因，两处实现须同批修）、S3、S4（前端代码 + 测试） |
| **B 数据错误/完整性** | 写入错误业务数据或遗留悬挂数据，事后清理成本高。原则：写路径补守卫与一致性，宁可拒绝写入也不落脏数据 | 前端 M1（数据挂错资产）、M2（回收人覆盖选中值）；后端 M2（单删无关联资产守卫 + `SET_NULL` 清空责任人）、M5（子级资产类型创建必失败）、M8（硬盘单条 PATCH 跨部门改挂）（后端/前端代码） |
| **C 安全与会话** | 权限面、会话混淆、锁定失效。原则：最小权限 + 会话边界清晰 | 后端 M3（组织架构可被普通用户枚举，需收紧或按 §4.2.1 正式登记豁免）、M4（建号把新账号 JWT 写入管理员浏览器）、M10（生产缺 `CACHES`，登录锁定/限流多 worker 失效）；`/metrics/` 无认证（已登记已知风险，随部署加固处理）（后端代码 + 配置） |
| **D 接口健壮性** | 500、错误码错位、死分支。原则：输入边界显式校验，错误码语义与文档一致 | 后端 M7（`limit` 负值）、M9（工号不存在应 404 而非 500）、轻微项：`days` 无上下界 / 互斥校验缺失、登出审计 `record_code` 恒空、`RegisterAPIView` 不可达豁免分支（后端代码） |
| **E 一致性与状态管理** | 前端交互、状态同步、展示一致性。原则：修一处同时检查同型调用点 | 前端 M3（瞬时故障静默登出）、M4（已读仅走 WebSocket）、M5（到期提醒跳转丢参）、M6（状态筛选被丢弃）、M7（图标未注册）、M8（校验失败误报）、M9（树展开态丢失）、M10（时间线 key/空态混淆）、M11（假双向绑定）、M12（菜单/路由双通道口径）、M13、M14（并入 S4）；轻微 20 项（前端代码） |
| **F 性能** | 无灾难项，随所属模块顺带修或单独优化批次 | ① `DepartmentEmployeeList` 无并发上限 + 无请求序号守卫；② `DepartmentTree` 全量重建 O(n·h)（与前端 M9 同源，合并修）；③ `selectedKeys` 深监听全页回写；④ 生产 `CACHES`（与后端 M10 同一条目，归 C 类执行） |
| **G 测试盲区与技术债** | 防回归与规范收敛。原则：每个 A/B 类修复必须带回归测试（CT-4），重复实现按账本流程登记 | ① 翻页/清空搜索/绑定账号测试盲区（stub 掉分页器、mock 掉防抖搜索）；② `unregisteredasset` 更新白名单双份漂移（DR-1，收敛 `constants.py`）；③ 迁移目录重复编号/掏空 no-op/孤儿迁移（CT-6 三步验证 + 处置）；④ DR-2 候选：`AssetContentDetails` 插槽重复；⑤ 前端 M1 的 `useFormLinkage` 与 `useEmployeeLinkage` 同场景双实现（修 M1 时对齐 `selectFlag` 方案，避免第三处实现）（测试 + 迁移 + 文档） |

分类互斥性说明：一条缺陷只归一类（按首要危害）；跨类联动（如后端 M10 既是 C 类又是性能第 ④ 项）在排期时合并执行。

### 7.3 修复顺序

按「先定性、再止血、后收口、终加固」四段推进。同批内按编号顺序执行；每批完成后跑对应端全量测试与覆盖率门禁（CT-2/CT-5），通过后进入下一批。

**第 0 批 · 迁移定性（上线阻断，先于一切代码修复）**

1. 迁移目录（G-③）：执行 CT-6 三步（`makemigrations --check --dry-run` → `migrate --plan` → 新迁移危险操作扫描），在全新库验证 schema 可重建；对 `0010_migrate_paid_record_to_json`（掏空 no-op + 孤儿）与 `0002~0012` 重复编号给出书面处置（修复 / 合并 / 归档），处置方案需人工确认后再动迁移文件（红线保护）。

**第 1 批 · 功能阻断止血（A 类，前端）**

2. 前端 S1 + S2：统一去掉 `v-model:page` 改单向 `:current-page`（或删除等值守卫，二选一，两处同步），`usePagedList` / `useGroupedAssetList` 同批收口；补「点页码 → 断言发出 page=2 请求」且不 stub 分页器的测试（G-①）。
3. 前端 S4：`search(undefined)` 语义改为「清空条件」（或调用方传 `{}`），与第 2 步同文件同批；补清空搜索回归测试。
4. 前端 S3：打通 `from-employee` 提交通道 + 统一事件名（`saved`/`success` 二选一）+ `handleBind` 去除对未传 `authUser` 的硬依赖；补绑定流程测试。

**第 2 批 · 数据正确性止血（B 类，比 UI 问题优先，写错数据不可逆）**

5. 前端 M1：`useFormLinkage` 对齐 `useEmployeeLinkage` 的 `selectFlag` 方案（手动改名即清 `code` 并允许失焦反查），顺带登记 DR-1 收敛项（G-⑤）。
6. 前端 M2：`useRecyclePersonLinkage` 反查改为按选中工号精确匹配，删除 `employees[0]` 兜底，watch 加竞态守卫。
7. 后端 M5：修正子级资产类型创建的 parent 解析（`SlugRelatedField` 实例 vs 编码），补创建子级用例。
8. 后端 M2：单员工删除对齐批量守卫（关联资产拦截），并处置 `SET_NULL` 清空 `asset_manager_recordcode` 的责任人追溯问题（改保留快照或拒绝删除，需人工拍板后实施）。
9. 后端 M8：硬盘单条 PATCH 补挂载资产校验，口径对齐 `batch_save`（B12）。

**第 3 批 · 安全与会话（C 类）**

10. 后端 M4：建号接口移除 `set_auth_cookies`（或改为不写当前浏览器），消除会话替换面。
11. 后端 M3：部门只读接口按行级可见性收口，或走 §4.2.1 流程正式登记豁免（二选一，需人工拍板）。
12. 后端 M10 / 性能 ④：生产 `CACHES` 指向 Redis，登录锁定、限流、部门后代缓存改共享缓存（配置变更，随部署窗口执行）。

**第 4 批 · 同型收口与健壮性（D 类 + 后端 update/destroy 下沉）**

13. 后端 M1 + M6 + 前端 M12 口径核对：部门 / 资产类型 PUT-PATCH 统一下沉 Service（层级、物化路径、环检测、审计一批收口），这是同型缺陷合并修复（DR-1），避免逐个视图打补丁。
14. 后端 M7（`_parse_int_param` 补下界钳位 ≥1）、M9（`DoesNotExist` 映射 404）。
15. 后端轻微项：`days` 上下界与互斥校验、登出审计 `record_code`、`unregisteredasset` 白名单收敛（G-②）、`RegisterAPIView` 死分支清理。

**第 5 批 · 前端一致性与体验（E 类）**

16. 前端 M3（`isTransientError` 区分瞬时故障 + `authInitialized` 时机）、M4（已读补 REST 兜底）、M5（跳转改 `query.code`）、M6（搜索带状态参数）、M7（注册 EP 图标组件或改用已注册组件）、M8、M9 + 性能 ②（树增量更新，合并修）、M10、M11、M13、M14。
17. 前端轻微项按文件就近合并处理（`tokenRefresh` 重试、`requestErrors` 取消判定、`Format.ts` 日期、缓存负缓存/epoch 误杀、类型声明订正等）。

**第 6 批 · 性能收尾与测试补齐（F + G 类）**

18. 性能 ①（`DepartmentEmployeeList` 并发上限 + 请求序号守卫）、③（选中同步按差集处理）。
19. 测试盲区补齐（G-①）：绑定账号流程、清空搜索、翻页请求断言并入第 1 批提交；本批补剩余回归与 DR-2 插槽去重（G-④）。
20. 收尾：重导出 API schema 基线（若第 4 批动了端点行为）、按 §1.8 将本次发现的重复实现登记活账本、更新审计票据。

**顺序理由（摘要）**：迁移定性决定部署可行性，独立且不动业务代码，最先做；A 类是用户可见的主流程瘫痪，先止血；B 类会产生错误业务数据，修复成本随时间放大，排在 UI 类之前；C 类涉及权限与会话，需人工拍板的（M3 豁免与否、M2 删除策略）在批内先出方案再动代码；D/E 类为同型缺陷收口与体验一致性，适合批量处理；F/G 类多为顺带修复与防回归，收尾集中做。涉及红线的三处（迁移文件处置、后端 M2 删除策略、后端 M3 豁免登记）在各自批次内先 [HALT] 待人工确认。

### 7.4 本节可验证性说明

- [可验证] 后端 S1 已修复 — 依据：`asset_management_backend/apps/usermanagement/views/department_view.py:70-75` 与 `apps/usermanagement/services/department_service.py:400-441`（本次逐行核对）。
- [可验证] 前端 S1/S2/S3/S4 复核成立 — 依据：`vue-assetmanagement/src/views/NotificationList.vue:258-267`、`src/components/GroupedAssetTable.vue:152`、`src/composables/usePagedList.ts:108-122`、`src/components/componentsdetails/UserDetails.vue:100-105`、`src/components/system/BindAuthUserDialog.vue:74,121-124`（本次逐行核对）。
- [可验证] 后端 M7 负值直通 — 依据：`apps/assetmanagement/views/dashboard_view.py:37-47`、`apps/assetmanagement/selectors/dashboard_selector.py:130,165`（本次逐行核对）。
- [推测] M7 实际抛 `AssertionError` 而非 `ValueError` — 原因：依据 Django ORM 负切片行为推断，本次未运行请求复现。
- [推测] 未抽查条目的现状与原报告一致 — 原因：本次仅抽查上述 6 项，其余沿用原报告静态结论，未逐条复测。
