# 资产管理系统 · 全项目深度审核报告

> 审核日期：2026-11-22　|　模式：ask（只读，未改动任何代码）　|　方法：`project-all-code-review` + `code-quality-check` 五阶段框架，融合 code-explorer / code-reviewer / ponytail 视角
>
> 报告文件：`docs/Review/Hy-codegraph-audit-2026-11-22.md`

---

## 0. 执行边界（Fact-1，先声明再下结论）

本次可用工具仅为只读文件读取与内容检索，**无终端**。因此严格区分"已取证"与"未执行"：

| 检查项 | 本次状态 | 说明 |
|:--|:--|:--|
| 前置阅读（README / 根+前后端 AGENTS / 4 份 Rules / 活账本） | ✅ 已执行 | 逐份读取 |
| 全仓静态结构扫描（`search_content` 替代 rg） | ✅ 已执行 | 覆盖 apps/ 后端与 src/ 前端 |
| `codegraph status / explore / impact` | ⚠️ 降级 | 无终端，改用内容检索 + 源码直读做结构事实定位 |
| `pytest --cov` / `npm run test:coverage` | ❌ 未执行 | 无终端，覆盖率数字**不予引用** |
| `ruff` / `mypy` / `npm run lint:ci` / `type-check` | ❌ 未执行 | 无终端 |
| `pip-audit` / `npm audit` | ❌ 未执行 | 无终端；权威门禁以 CI `security-scan.yml` 为准 |
| 行数护栏 `--print` | ❌ 未执行 | 无终端，改引用 BR6 台账既有结论 |
| `git diff` 基线审查 | ❌ 未执行 | 用户要求"整个项目"，故按目录全量扫描而非 diff |

**核心诚实结论：本次深度静态审核未发现 P0/P1 级新问题。** 该项目已被十余轮历史审计加固（活账本 v2.9.67、BR4/BR6 台账、详尽变更日志），架构与安全面收口程度很高。下方台账多数为**复核既有登记项**，非新发现。

---

## 1. 架构与跨文件逻辑

### 1.1 调用链与分层（结论：清晰，无跨层/循环依赖证据）

后端五层链路完整，逐层验证：

- **View 层只做参数解析 + 权限 + 调用 Service/Selector + 返回 Response**，无业务写逻辑：

```47:56:asset_management_backend/apps/assetmanagement/views/asset_view.py
class AssetViewSet(  # type: ignore[misc]
    RecordcodeLookupMixin,
    AdminWritePermissionMixin,
    ExportExcelMixin,
    PaginateAndRespondMixin,
    BatchDeleteViewMixin,
    LoggingMixin,
    ResponseWrapperMixin,
    viewsets.ModelViewSet[Asset],
):
```

- **依赖方向单向**：`selectors/` 中 `import services` **0 命中**；`services/` 中 `import views` **0 命中**。无反向依赖，无循环调用证据。
- **Service 层承载事务、行锁、审计、越权兜底**：

```211:244:asset_management_backend/apps/assetmanagement/services/asset_service.py
        asset = AssetSelector.get_asset_by_code(asset_code, user=user)
        if not asset:
            raise AppValidationError(detail=f"资产 {asset_code} 不存在", error_code="ASSET_NOT_FOUND")
        asset = Asset.objects.select_for_update().get(pk=asset.pk)
        # B12 TOCTOU 兜底: 锁内重取快照后再次校验行级可见性
        AssetSelector.ensure_asset_visible(asset, user)
```

- **前端 API 收敛合规**：组件内直接 `axios` / `request.get/post` **0 命中**；请求全部经 `api/*.ts` → Store/Composable，符合 F11/FR-3。
- **前端日志单出口**：组件内 `console.log/debug/warn/error` **0 命中**，统一走 `logError` + `notifyCallerError`。

### 1.2 接口契约（结论：四项跨端契约均未破坏）

| 契约项 | 后端事实源 | 前端对齐 | 结论 |
|:--|:--|:--|:--|
| 响应根结构 | `success_response` 唯一入口 `{code, message, data}` | 拦截器按 `code` 判定 | ✅ |
| 状态枚举键名 | `AssetState` 8 态 + `VALID_TRANSITIONS` | `types/asset.ts` / `statusMapping.ts` | ✅（活账本 A-8/B-12 已收敛） |
| 分页参数 | `page` / `page_size`，`MAX_PAGE_SIZE=100` | `api/*.ts` 用 `page_size`；`pagination.ts` 唯一常量 | ✅ 无 `pageSize` 混入请求 |
| 日期格式 | ISO 8601 +08:00 | `Format.ts::toBusinessDateTimeParts` 固定东八区渲染 | ✅ |

唯一响应包装入口：

```23:34:asset_management_backend/utils/response_utils.py
def success_response(data: Any = None, message: str = "操作成功", status_code: int = status.HTTP_200_OK) -> Response:
    response_data = {
        "code": BusinessCode.SUCCESS,
        "message": message,
        "data": data if data is not None else {},
    }
    return Response(response_data, status=status_code)
```

### 1.3 状态机（结论：事实源唯一，旁路均为已登记例外）

- 转换表 `VALID_TRANSITIONS` 是唯一事实源，边名经 `M-30` 唯一化校验；FSM **只改状态字段**，事务/锁/审计归 Service：

```111:112:asset_management_backend/apps/assetmanagement/state_machine/core.py
        cls._validate_transition(asset, target_state, transition_name)
        asset.asset_current_status = target_state.value
```

- 全仓 `asset_current_status =` 命中中，**生产代码直写仅 3 处**，均在 `unregistered.py` 且带前置状态守卫、已在 `transitions.py` 模块文档与业务规则中登记为合法例外：

```51:56:asset_management_backend/apps/assetmanagement/state_machine/unregistered.py
        current_status = asset.asset_current_status
        if current_status and current_status != AssetState.IN_STORE.value:
            raise InvalidTransitionError(f"未登记资产创建时状态必须为空白或'in_store',当前: {current_status}")
        # 直接设置为目标状态(跳过常规状态流转)
        asset.asset_current_status = AssetState.RECYCLED_PENDING.value
```

其余命中均为测试夹具或 View 的只读 `filter()`。**未发现未登记的状态旁路。**

### 1.4 依赖管理

- 前端依赖版本较新且 `package.json` 用 `overrides` 收敛 `uuid@^11.1.1` / `qs@^6.16.0`（历史漏洞收敛痕迹）：

```71:74:vue-assetmanagement/package.json
  "overrides": {
    "uuid": "^11.1.1",
    "qs": "^6.16.0"
  }
```

- 未见明显冗余第三方库；`lodash-es` 仅按需引入 `debounce`。**漏洞结论以 CI `security-scan.yml` 为权威**（本次未跑 audit）。

---

## 2. 深度逻辑与安全漏洞

### 2.1 注入与跨站（结论：到位）

- **SQL 注入**：`.raw()` / `.extra()` / `cursor.execute` 全后端 **0 命中**，全部 ORM 参数化。SC-3 ✅
- **XSS**：`v-html` / `innerHTML` 全前端 **0 命中**。✅
- **密钥硬编码**：仅测试文件与 `config/settings/test.py` 出现测试专用密钥（明确标注 `test-only`）；生产 `SECRET_KEY` 走环境变量且有 insecure-key 启动时校验。SC-1 ✅

### 2.2 CSRF / 认证传输（结论：设计合理）

- JWT Cookie + double-submit CSRF 模式，`CSRF_COOKIE_HTTPONLY=False` 有明确注释说明是 double-submit 必需，真正防线为 `SameSite=Lax + Secure + Origin 校验`；生产 `CORS_ALLOW_ALL_ORIGINS=False` 白名单。

```267:272:asset_management_backend/config/settings/base.py
# CSRF 双通道配套: csrftoken 需 JS 可读 (写入 X-CSRFToken 请求头)
# 安全边界: csrf_token 为公开值(不含敏感信息), httpOnly=False 是 double-submit cookie 模式的必要配置
# 真正的安全依赖: SameSite=Lax + Secure(生产环境) + Origin 校验
CSRF_COOKIE_HTTPONLY = False
```

- 生产 `DEBUG=False`；5xx 由 `notifyServerError` 收口为固定文案 + trace 短号，不直出后端原文/堆栈。

### 2.3 并发与幂等（结论：到位）

- 状态流转与金额读-改-写普遍使用 `select_for_update()` + `lock_row_or_409` 统一映射 409；付款场景定向写字段消除全字段回写并发风险：

```246:271:asset_management_backend/apps/assetmanagement/services/contract_service.py
        # 【BF-092/I-4】行锁防并发丢失更新: 读-改-写 paid_record 前锁定行
        try:
            contract = ContractSelector.get_contract_for_update(contract_code)
        ...
        contract.save(update_fields=["paid_record", "amount_paid", "amount_unpaid", "updated_at"])
```

- WebSocket 有 `intentionallyClosed` 防重连复活、`stopHeartbeat` 防双心跳、写入失败 id 回灌防丢失等竞态防护（BF-095/F2/F4）。
- 批量操作异常分层：DB 错误整批抛（fail-fast），业务错误入 `fail_items`，未静默吞没。

```146:160:asset_management_backend/core/batch_mixins.py
            except DatabaseError:
                # 【M-11 fail-fast】DB 层错误禁止降级为逐条失败...
                logger.error("批量操作第 %s 条数据库错误, 终止整批", idx)
                raise
            except Exception as e:
                capture_exception_safe(e)
                logger.error("批量操作第 %s 条异常(exception_type=%s)", idx, exception_type(e))
```

- 前端提交按钮普遍绑定 `:loading="store.loading"` 抑制重复提交。

### 2.4 资源管理（结论：到位）

- 定时器 / 监听器清理完整：`useDashboardPage` 的 `onUnmounted clearInterval`、`MainView` 的 `removeEventListener`、`useNotificationConnection` 的 `stopHeartbeat/disconnect` + `useNotification` 的 `onUnmounted` 引用计数归零断连：

```206:214:vue-assetmanagement/src/composables/useDashboardPage.ts
  onMounted(async () => {
    updateTime()
    timer = window.setInterval(updateTime, 1000)
    await fetchDashboardData()
  })
  onUnmounted(() => {
    if (timer) window.clearInterval(timer)
  })
```

### 2.5 ⚠️ 需人工确认的疑点（P2，非断言漏洞）

**AUD-1｜审计写失败日志残留 `exc_info=True`，与全仓 A5/OC-3 口径不一致。**

```101:109:asset_management_backend/apps/assetmanagement/audit.py
        except Exception as e:
            AUDIT_WRITE_FAILED.labels(channel="asset_operation_log").inc()
            logger.error(f"日志记录失败: {e}", exc_info=True)
            if strict:
                raise
            return False
```

全仓其他吞异常点均已按 A5 口径"去 `exc_info`、堆栈走 Sentry 唯一出口、日志只留 `exception_type`"处理（如 `unregisteredasset/audit_adapter.py:110-114`、`notification/helpers.py:110-114`、`batch_mixins.py:154-157`），唯独此处仍 `exc_info=True` 且 `f"{e}"` 把异常文案直接落盘。若底层异常携带业务值，存在 OC-3 脱敏面不一致的风险。

- **影响面**：`AuditLogger._safe_log` 的所有调用方（资产 CRUD / 状态流转审计）。
- **建议**：对齐 A5 口径，改为 `logger.error("日志记录失败(exception_type=%s)", exception_type(e))` + `capture_exception_safe(e)`；确认后补一条审计写失败日志内容的测试。
- **状态**：⚠️ 需人工确认——异常对象是否可能含敏感业务值取决于具体 DB 异常，未实测，不判为确证漏洞。

---

## 3. 代码质量与性能

### 3.1 性能瓶颈（结论：无明显 N+1）

- Selector 层普遍 `select_related` 预加载；`asset_selector.py:366-375` 的两段循环是 **2 次 `values_list(__in)` 批量查询**，非逐行 N+1。
- 批量创建/删除走 `BatchOperationMixin` 统一框架，`max_batch_size` 常量已收敛 `core/constants.py`（活账本 B-4 已关闭）。

### 3.2 可读性与规模（结论：合规）

- BR6 台账显示**零豁免**，全仓后端业务 `.py` 最大 `asset_view.py` 471 逻辑行（< 500），无超限。
- 活账本 A 区 40+ 项重复模式已关闭；状态映射、操作日志查询、批量结果组装均已收敛单一实现。

### 3.3 残留低优先级项（P3，均为活账本既有登记，非本次新发现）

| ID | 级别 | 类型 | 位置 | 描述 | 状态 |
|:--|:--|:--|:--|:--|:--|
| DUP-1 | P3 | 重复实现 | `stores/notificationStore.ts` ↔ `composables/useNotification.ts` | `fetchNotifications` 双实现 | 活账本 B-32：经 C-14 裁决**保留双实现**，`notificationDualImpl.contract.spec.ts` 快照锁定；仅未来 S12 收敛 |
| DUP-2 | P3 | 样式重复 | 前端 SCSS `.section-title` ×5 | 同款样式块 | 活账本 B-26：P3 登记观察 |
| DUP-3 | P3 | DR-4 候选 | `UnregisteredAssetForm.vue:405` 等 4-5 处 | `JSON.parse(JSON.stringify(formData))` 做表单快照，未收敛为 util | 本次新观察；表单字段均为 `value-format="YYYY-MM-DD"` 字符串，无 Date 丢失风险，优先级低 |

ponytail 视角补充：DUP-1/DUP-2/C 区多项属"已登记但选择不重构"的决策残留，本质是团队刻意接受的复杂度，**不建议为清零而重构**——收益低于回归风险。

### 3.4 测试覆盖

- 资产域测试资产厚实（`assetmanagement/tests` 89 个 `.py`），CT-3 状态机全路径有 `test_state_machine.py`、`test_contract_fsm.py` 及大量 gaps/mutants 用例。
- **覆盖率数字本次未复核**（无终端），按 CT-7 不作基线引用；权威值以 CI `$GITHUB_STEP_SUMMARY` 为准。

---

## 4. 专项检查结论汇总

- **CT-3 状态机旁路**：生产代码直写状态 3 处，全部为已登记例外（含前置守卫）→ **0 处未登记旁路**。
- **跨端契约 4 项**：响应结构 / 状态枚举 / 分页参数 / 日期格式 → **全部未破坏**。
- **安全 SC 分流**：SC-1 密钥（仅测试）、SC-3 注入（0 命中）、SC-5/6 上传（未深入，建议专项）、SC-8 依赖（以 CI 为权威）。
- **OC-6 健康端点**：`config/urls.py:114-115` 已注册 `/health/`、`/ready/`，含 DB/Redis 探测与 200/503 语义。✅

---

## 5. 问题台账（报告终态）

| ID | 级别(P0-P3) | 类型 | file:line | symbol | 描述 | 修复建议 | 回查命令 | 状态 |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| AUD-1 | P2 | 可观测性/脱敏 | `apps/assetmanagement/audit.py:104-106` | `AuditLogger._safe_log` | 审计写失败日志残留 `exc_info=True` + `f"{e}"` 直落，与全仓 A5/OC-3 口径不一致 | 改 `logger.error("日志记录失败(exception_type=%s)", exception_type(e))` + `capture_exception_safe(e)`，补日志内容测试 | `codegraph node AuditLogger` | 待修（需人工确认异常是否含业务值） |
| DUP-1 | P3 | 重复实现 | `stores/notificationStore.ts` / `composables/useNotification.ts` | `fetchNotifications` | 双实现 | 依 C-14 裁决保留；S12 再收敛 | `codegraph node fetchNotifications` | 不采纳（已裁决保留，快照锁定） |
| DUP-2 | P3 | 样式重复 | 前端 SCSS `.section-title` ×5 | — | 同款样式块 | P3 观察，不重构 | `rg -n "section-title" src` | 不采纳（P3 决策残留） |
| DUP-3 | P3 | DR-4 候选 | `UnregisteredAssetForm.vue:405` 等 4-5 处 | `originalFormData` | 表单快照 `JSON.parse(JSON.stringify())` 未收敛 util | 低风险，暂不处理；如需统一可抽 `deepClone` util | `rg -n "JSON.parse(JSON.stringify" src` | 待核查（低优先级） |

> 台账闭环：无 P0/P1；唯一 P2（AUD-1）已具备证据 + 影响面 + 修复建议 + 建议验证方式；P3 均标注不采纳理由或待核查。本 skill 不产生"已修复"状态。

---

## 6. 最终审计票（根 AGENTS.md §4）

```markdown
[审计票 - 必填项]
- 读取规范：已读 [后端/前端] AGENTS & Rules（README/根AGENTS/前后端AGENTS/4份Rules/活账本）
- CT-1[x] 未执行（无终端，未跑 pytest --cov；静态见 tests 目录覆盖厚实）
- CT-3[√] 状态机全路径静态核对：VALID_TRANSITIONS 8态 + test_state_machine.py 等存在
- CT-5[x] 未执行（无终端，未跑测试，无法确认"测试失败即阻塞"）
- CT-7[x] 未执行（无终端，未比对 dev.txt 工具链版本，覆盖率/类型检查结论作废）
- DR-1[√] 静态核对：活账本A区重复模式已收敛，selectors/services 无反向依赖
- DR-5[√] 引用 BR6 台账：零豁免，最大 471 逻辑行（本次未跑护栏脚本）
- SC-1[√] 密钥硬编码仅测试文件（静态扫描）
- SC-3[√] .raw/.extra/cursor.execute 0 命中（静态扫描）
- 跨端契约：未破坏（四项逐项核对）
- 红线触发：无（本次纯审核，未改动任何代码/契约/状态机/数据库）
- 建议提交：否（本次为审核任务，无代码改动）

[审计票 - 自检项]
- 测试：CT-2[x] 未执行 / CT-4[√] 台账显示修复均补回归用例 / CT-6[N/A] 本次无迁移
- DRY：DR-2[√] / DR-3[√] 查询收敛 selectors / DR-4[~] DUP-3 低优先级 / DR-6[√] 静态无深度违规证据
- 安全：SC-2[x] 未跑CI扫描 / SC-4~SC-6[~] 未逐项深入 / SC-7/SC-8[x] 未跑audit，以CI为准
- 可观测性：OC-1~OC-3[~] 大部分点已做A5脱敏，唯 audit.py:106 exc_info 残留（AUD-1 待确认）/ OC-4[~]OC-5[~] 豁免 / OC-6[√] health&ready 已注册 / OC-7[~] 豁免
- AI鲁棒性：AR-1~AR-5[√] 生产代码中未见 TODO_AI_CONFIRM 遗留（命中均在文档/旧报告）
- AI行为：Fact-1[√] 全程只基于实际读取的代码，未执行项均显式标注
- 写作风格：Style-1~Style-3[√]
- 覆盖率：整体 [x]未复核 / 核心 [x]未复核（无终端，不作基线引用）
```

---

## 7. 后续建议

1. **补齐动态门禁复核**：覆盖率、`npm audit`/`pip-audit`、ruff/mypy/lint、行数护栏均需终端执行，且需确认本地工具版本与 `requirements/dev.txt` / `package-lock.json` 对齐（CT-7）。
2. **唯一技术债确认点**：AUD-1（`audit.py:106` 的 `exc_info=True`）建议人工判定是否按 A5 口径收口。
3. **可深入专项**：上传安全 SC-5/SC-6、通知模块并发路径。
