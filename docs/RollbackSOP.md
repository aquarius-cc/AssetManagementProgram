# 回滚标准作业程序（Rollback SOP）

> **来源**：BF-005 交付表第 5 行（活账本 :321）所列「回滚 SOP：标准流程(备份前置/migrate 下界/--plan 预览//health 断言)、回滚下界表、蓝绿暂缓决策、演练延后决策」。
> **账实说明**：该文件曾列入交付但**实际从未入库**（BF-262 阶段 6 核实全仓 glob 0 命中），由 BF-262 补齐新建。内容按 BF-005 交付表口径 + 仓库现状（`ci-cd.yml` / `migration-check.yml` / 活账本 BF-005）还原，不回溯改写历史条目。
> **状态**：演练**延后**（§5 决策记录）——发布/回滚演练依赖生产环境，本机不可复现（BF-005 复核标注 2026-11-19 / 2026-11-26 在案）。

---

## 1. 适用范围与前提

- **适用**：`master` 分支生产部署（GHCR 镜像 `ghcr.io/aquarius-cc/asset-management-backend`）的**镜像级回滚**与**迁移级回滚**。
- **前提（缺任一即停止，另立 [HALT]）**：
  1. 回滚前置备份已完成（数据库 dump + 当前镜像 SHA 已记录）；
  2. 目标回滚镜像在 GHCR 仍可用（未被 prune 清理，见 §3 镜像保留策略）；
  3. `PROD_IMAGE_SHA` repo variable 已写入当前生产版本（prune 排除位，`ci-cd.yml` docker/prune-images job）。**BF-276 格式强制：必须 40 位完整 SHA**（禁 7 位短 SHA——`prune_ghcr_versions.py` 短 SHA 前缀歧义时 fail-closed 拒删，精确匹配仅认 40 位；填短 SHA 时排除位静默失效，生产当前版可被 prune 删除致回滚无镜像）。取值：`docker inspect --format '{{.Config.Image}}' <web容器>` 尾段 → `gh variable set PROD_IMAGE_SHA --body <40位SHA>`。

---

## 2. 标准回滚流程（顺序不可颠倒）

```bash
# 0. 备份前置（回滚的唯一安全网，先于一切变更）
#    数据库 dump（按 docker/backup/ 既有脚本口径）+ 记录当前镜像 SHA
#    【BF-273 订正】服务名为 postgres（docker-compose.yml:72），非 db
docker compose exec postgres pg_dump -U <user> <dbname> > backup_$(date +%Y%m%d_%H%M%S).sql
CURRENT_SHA=$(docker inspect --format '{{.Config.Image}}' <web容器> | awk -F: '{print $NF}')
echo "当前生产镜像 SHA: ${CURRENT_SHA}"   # 留痕，回滚失败时据此恢复

# 1. 停止当前 web 服务（避免回滚期间新请求落入旧代码）
docker compose -f docker-compose.yml -f docker-compose.prod.yml stop web

# 2. 迁移下界检查（回滚到的镜像版本必须 ≥ 迁移下界，见 §3 回滚下界表）
#    若目标版本低于下界 → 禁止直接回滚，须先评估数据兼容性（另立 [HALT]）
#    用 --plan 预览迁移计划，确认逆向迁移范围
docker run --rm <目标镜像> ./manage.py migrate --plan

# 3. 切换镜像到目标回滚版本（sha 标签，非 latest——latest 会被新部署覆盖）
#    【BF-273 订正】docker-compose.prod.yml:14 用 ${IMAGE_TAG:-latest} 变量，
#    不改编排受控文件，改为在 .env 设置 IMAGE_TAG 后仅重建 web：
#    .env 中设 IMAGE_TAG=ghcr.io/aquarius-cc/asset-management-backend:<目标SHA>
docker compose -f docker-compose.yml -f docker-compose.prod.yml config --format json | grep -o '"image":[^,]*'   # 断言合并解析后镜像 tag 为目标 SHA 并留痕

# 4. 执行迁移（仅当 --plan 显示有逆向迁移且已通过下界检查）
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --no-deps web
docker compose exec web ./manage.py migrate <app_label> <目标迁移号>

# 5. /health/ 断言（回滚成功的机器判据）
#    【BF-273 订正】实际端点为 /health/（config/urls.py:114；nginx 模板
#    default.conf.tpl:170 的 location /health/），无 /api/v1/health/ 前缀
curl -fsS http://localhost/health/
#    非 200 或响应体异常 → 回滚失败，执行 §4 失败恢复

# 6. 留痕（[HALT] 纪律）：记录回滚耗时、目标 SHA、--plan 输出、/health/ 响应
```

**回滚面**：`docker-compose.prod.yml` 的 web.image 标签 1 处 + 可能的逆向迁移。**监控栈零改动**（prometheus/grafana 等不参与回滚）。

---

## 3. 回滚下界表与镜像保留策略

### 3.1 回滚下界表（迁移级）

| 迁移 | 不可逆点 | 下界约束 | 理由登记 |
|:--|:--|:--|:--|
| `notification/0002_notification_is_active_notification_is_deleted_and_more` | `RunPython.noop` 反向（populate_recordcodes 的逆向为 noop） | **回滚下界 = 本迁移之后** | `ROLLBACK_NOOP_REASON:` 标记（migration 文件 :47-48）：recordcode 为生成型数据（NTF 前缀），反向置 NULL 无业务意义且可能破坏下游引用 |

**硬门禁**：`migration-check.yml` 步骤④（:178-205）——新增迁移含 `RunPython.noop` 反向且无 `ROLLBACK_NOOP_REASON:` 标记 → **CI 硬 fail**。该门禁为**增量约束**（只检查 PR 变更的迁移文件，存量不受影响，BF-005 安全性论证 #2）。

### 3.2 镜像保留策略（prune-images，BF-276 外置为 `scripts/prune_ghcr_versions.py`）

- **保留**：最近 **5** 个 sha 版本 + `latest` + **生产当前版本**（`PROD_IMAGE_SHA` 排除）。
- **GHCR 版本级删除**：删 version 连删其全部 tag；排除按 tag 成员判定，`latest`/生产当前命中即整版豁免；sha 与 latest 同 digest 时折叠为同一版本、同样豁免。
- **BF-276 fail-closed 三锚**（「当前镜像必在保留集内」的成立前提）：① `PROD_IMAGE_SHA` 非空却零命中 → 有界重试 3×5s 后仍零命中即 **fail-closed 禁止删除**（附恢复步骤：核对 40 位完整 SHA 或显式清空变量）；② 短 SHA 前缀命中 ≥2 个不同 40-hex tag → **歧义 fail-closed 拒删**（须改用 40 位完整 SHA）；③ 双 404（/users 与 /orgs 均未命中）→ 统一 fail-closed（包不存在或无 packages 权限，HTTP 404 语义不可区分）。**三锚任一触发即禁删——回滚目标镜像必在保留集内由此保障**，而非仅靠「最近 5 次部署」窗口假设。
- **回滚安全性**：`latest` + `PROD_IMAGE_SHA` 双排除，任何时刻保留 ≥「当前 + 前一版」两个镜像（BF-005 安全性论证 #1）——**回滚目标镜像必在保留集内**，除非其已被 5 个更新版本挤出（故回滚窗口 ≈ 最近 5 次部署）。BF-276 三锚为此前提的 fail-closed 保障（零命中/歧义/双 404 均禁删）。
- **GHCR 包—仓联动**：包名 `asset-management-backend` ≠ 仓库名 `AssetManagementProgram`，不触发名称自动联动；`org.opencontainers.image.source` label 使 push 时自动建联（GitHub 官方机制之一），否则 `GITHUB_TOKEN` 对包的写/删可能 403。**BF-276 断言十**（`check_ci_orchestration.py`）锁 label 在场 + 完整 SHA tag + 外部 prune 脚本三锚（job 块内锚定，防注释假绿）。建联核实端点：`gh api /users/<owner>/packages/container/asset-management-backend --jq '.repository.full_name'`（包元数据端点，非 `/versions`）。

---

## 4. 失败恢复（回滚本身失败时）

1. `/health/` 断言失败或迁移报错 → **不继续向前**，执行备份恢复：`pg_dump` 文件 `psql` 回灌（§2 步骤 0 的备份）。
2. 镜像切回 `CURRENT_SHA`（§2 步骤 0 已记录）——该镜像必在 prune 保留集内（生产当前版本排除位）。**BF-276 前提**：`PROD_IMAGE_SHA` 须为 40 位完整 SHA（短 SHA 排除位静默失效时该镜像可能已被删）；prune 三锚 fail-closed（零命中/歧义/双 404 均禁删）为此前提保障，见 §3.2。
3. 仍失败 → [HALT]：停止自动恢复，人工介入（数据库一致性 / 迁移状态人工核对）。
4. 留痕：失败原因、恢复步骤、最终状态。

---

## 5. 决策记录（BF-005）

| 决策 | 结论 | 依据 |
|:--|:--|:--|
| **蓝绿部署** | **暂缓** | 需双栈并存与流量切换基础设施，当前单机 compose 栈不具备；待真实部署方案确定后另案立项 |
| **回滚演练** | **延后** | 依赖生产环境（与 BF-190/196 B4 部署期包同因），本机不可复现（BF-005 复核标注 2026-11-19 / 2026-11-26）；延后至 staging 落地或 CI 无状态演练方案立项 |
| **deploy-staging job** | **有意未注册** | 原为 echo 占位、staging 从未存在（BF-005 根因修正记录 :311）；`ci-cd.yml:271-274` 注释明示「在真实部署方案确定前此 job 不注册」——非遗漏，属有意决策 |
| **手动重跑部署** | **不可用** | `ci-cd.yml` 仅 `workflow_run` 触发（:39-43），移除 `workflow_dispatch`（该触发下 `workflow_run` 上下文为空、security-gate 必红，:16-18）；只能推空提交触发 |

---

## 6. 关联

- **BF-005**（本 SOP 的来源批次；活账本 :296-353，含 :321 交付表与 :348 遗留事项的 BF-262 账实订正注记）
- **BF-262**（本 SOP 的补齐批次；阶段 6 文档收口）
- **MA-28**（GHCR 迁移致 DockerHub PAT 前提作废；真实待核实项转为 GHCR 包—仓联动与 PROD_IMAGE_SHA 排除位，见遗留问题清单 20261217 的 8-2 销项注记）
- **BF-169**（CD 门禁代码加固；security-gate 回查 CI 汇总，`ci-cd.yml:75-119`）
- **BF-067**（触发改造 2026-10-01；`ci-cd.yml:13-18`）
- **M-02**（真闭合 2026-10-31；触发源改 CI Pipeline、长链触发短链回查，`ci-cd.yml:20-26`）
- **P7-4**（生产窗口验证项：发布回滚演练——本 SOP §2 流程的实机执行与留痕，见 BF-262 证据清单模板）

---

*登记人：AtomCode ｜ BF-262 阶段 6 补齐新建，2026-12-27*
*BF-273 订正（2026-12-30）：§2 三处与现行编排不符——① 步骤 0 服务名 db→postgres（docker-compose.yml:72）；② 步骤 3 改编排文件→.env 设 IMAGE_TAG（docker-compose.prod.yml:14 为 ${IMAGE_TAG:-latest} 变量）+ config --format json 镜像 tag 断言留痕 + up -d --no-deps web；③ 步骤 5 /api/v1/health/→/health/（config/urls.py:114；default.conf.tpl:170）。依据：P7-4 验收前文档审读，BF-273 封版记录。*