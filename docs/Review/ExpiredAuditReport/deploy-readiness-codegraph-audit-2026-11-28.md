# 生产部署就绪度审计报告（CodeGraph 增强）

> 审计日期：2026-11-28 | 审计范围：全项目部署上线就绪度
> 审计模式：只读（本报告不改任何业务代码） | 工作流：project-all-code-review v1.2.0
> 核心问题：**项目是否符合部署上线标准，能否直接部署上线开始使用？**

---

## 结论（先行）

**可以部署上线，附 2 项前置条件 + 3 项 P3 级整改建议（不阻断）。**

- 部署工件完备性、安全红线、CI/CD 门禁、迁移安全、可观测性均实测通过；
- 未发现任何 P0/P1 级阻断项；
- 前置条件：① 确认 master 最新提交的 CI Pipeline 为绿（本地证据只到 2026-11-26 的 run 45816846109，11-27 的 2 个新提交无本地 CI 记录）；② 部署机按 `.env.example` 生成真实密钥（SECRET_KEY/DB_PASSWORD/REDIS_PASSWORD/METRICS_TOKEN 等）并配置域名。

---

## §一 项目上下文

| 项 | 内容 |
|---|---|
| 架构 | 前后端分离：Django REST Framework（Django 6.0 / DRF 3.16 / PostgreSQL 16 / Redis 7 / Daphne ASGI）+ Vue 3 / Element Plus / Vite / Pinia |
| 部署形态 | Docker Compose（base + prod 覆盖 + monitoring 覆盖），GHCR 镜像，Nginx 反代 + certbot TLS，备份/监控/告警全链路 |
| 部署工件 | `asset_management_backend/`：docker-compose.yml、docker-compose.prod.yml、docker-compose.monitoring.yml、Dockerfile（多阶段）、docker/（nginx、certbot、backup、blackbox、grafana、feishu-webhook）、scripts/backup*.sh |
| CI/CD | `.github/workflows/`：ci.yml（CI Pipeline）、ci-cd.yml（CD Pipeline + 部署门禁）、security-scan.yml、migration-check.yml |
| 审计分域 | 部署配置一致性 / 安全红线 SC / 可观测性 OC / CI-CD 门禁 / 测试覆盖率 CT / 迁移安全 CT-6 / 跨端契约 §3 |

## §二 问题台账

| ID | 级别 | 类型 | file:line | symbol | 描述 | 修复建议 | 影响面/优先级/建议验证方式 | 回查命令 | 状态 |
|:---|:---|:---|:---|:---|:---|:---|:---|:---|:---|
| D-01 | P3 | 文档漂移 | Project_Requirements/02-技术设计/08-部署与环境配置.md:21-55 | — | 部署文档环境变量清单缺 `METRICS_TOKEN`（实际生产必填项，compose 以 `${METRICS_TOKEN:?...}` fail-closed 强制） | 文档环境变量表补 METRICS_TOKEN 行（引用 .env.example:88 生成方式） | 影响面：仅文档；优先级低；验证：文档 diff 复核 | codegraph node verify_metrics_deploy | 待修 |
| D-02 | P3 | 文档漂移 | 08-部署与环境配置.md:146-167 | — | 文档部署步骤只写 migrate/createsuperuser/loaddata，实际 docker-entrypoint.sh 还执行 collectstatic、条件建超管、生产 RBAC 初始化 | 文档补全 entrypoint 实际步骤清单 | 影响面：仅文档；优先级低；验证：文档 diff 复核 | codegraph node verify_metrics_deploy | 待修 |
| D-03 | P3 | 证据缺口 | ci_run.json（记录停在 2026-11-19 run 44493677225）；be8fc43 提及 run 45816846109（head 8472cbf，11-26） | — | master 最新 2 提交（8796216、fb6384f，2026-11-27）本地无 CI 结论证据，无法确认全绿 | 部署前在 GitHub Actions 确认 master 当前 head 的 CI Pipeline conclusion=success（权威口径以 CI run 为准，根级 CT-7/M-21） | 影响面：部署决策前置；优先级高（部署当日执行）；验证：CI run 页面截图/API | — | 待修 |
| D-04 | P3 | 运维留痕 | scripts/verify_metrics_deploy.py | verify_metrics_deploy | 本审计机无 docker，`compose config | verify_metrics_deploy.py --preflight` 未实测 | 部署机执行该预检（08-部署与环境配置.md §4.3 冒烟流程自带） | 影响面：部署时自动覆盖；优先级低 | — | 不采纳（部署机流程自带，无需代码改动） |
| D-05 | P3 | 证据缺口 | requirements/base.txt | pip-audit | 本地 pip-audit 两次未取得结论（①沙盒缓存写受限 ②PyPI advisory 网络不可达 ConnectionReset 10054） | 无需代码修复；以 CI `security-scan.yml` 为权威门禁（含 SC-8 每周全量兜底与 2 条已登记豁免） | 影响面：无；验证：CI security-scan run 绿 | — | 不采纳（本地环境限制，CI 权威门禁在位） |

## §三 分域结论（部署就绪度证据矩阵）

### 1. 部署工件与配置一致性 ✅
- 6 服务（web/postgres/redis/nginx/certbot/backup）+ monitoring 全套（prometheus/grafana/alertmanager/blackbox）定义齐备；
- 生产覆盖 fail-closed：`SECRET_KEY`/`DB_PASSWORD`/`ALLOWED_HOSTS`/`REDIS_URL`/`METRICS_TOKEN` 缺失即拒启（docker-compose.prod.yml:27-38、config/settings/production.py:14-60）；
- 护栏实测：`check_deploy_invariants.py` PASS（BR-D1 五项：set -e / migrate+collectstatic || exit 1 / METRICS_TOKEN 三处形态唯一 / Bearer 链路三要件 / healthcheck timeout）；`check_dockerfile_copy_paths.py` PASS；
- 文档一致性：5 维度核对，仅 D-01/D-02 两处 P3 文档漂移，其余一致。

### 2. 安全红线 SC-1~SC-8 ✅
- SC-1 密钥：`.env` 未入库（`check_secret_tracking.py` PASS：0 tracked/0 staged）；`check_secret_fingerprints.py` PASS（命中均为 tests 白名单夹具）；前端 `.env.production` 被跟踪但仅含非敏感 VITE 配置，`VITE_TOKEN_CRYPTO_KEY` 显式注释禁提交；
- SC-3 参数化：`core/health_probe.py:37-40` 参数化占位符；`scripts/clear_database.py` 用 sql.Identifier + as_string（无字符串拼接注入面）；
- SC-5/6 上传：后端无文件上传端点（仅 Excel 导出），不适用；
- SC-7/8 依赖：前端 `npm audit --omit=dev` = 0 漏洞；后端本地未取得结论（D-05），以 CI security-scan.yml 为权威（fail-closed + 豁免登记表 2 条 + 周扫兜底）；
- 响应头：Nginx 唯一下发 HSTS(preload)/nosniff/X-Frame-Options DENY/Referrer-Policy（default.conf.tpl:68-71），Django 侧双发剥离；
- 生产配置加固：弱密钥黑名单拒绝（production.py:19-35）、安全 Cookie、自注册默认 fail-closed、CORS 白名单、SSL 重定向 + 代理头识别。

### 3. 可观测性 OC ✅
- OC-6：`/health/`、`/ready/` 在位（config/urls.py:114-115），DB/Redis 探针带 statement_timeout 兜底；
- OC-2：JSON 结构化日志（production.py:102-105）；Sentry 可选注入；Grafana 仪表盘 + blackbox 探针 + 飞书告警适配器齐备；
- `/metrics/` Bearer token 部署期 fail-closed（METRICS_TOKEN）。

### 4. CI/CD 门禁 ✅
- `check_ci_orchestration.py` PASS（九项断言：needs 覆盖/CD 监听名/security-summary/迁移触发/双名单生效性/push 面三点/变更面 env 安全/覆盖率门禁固化点九项/CI 汇总 check 名一致性）；
- CD 部署门禁三层：CI 结论校验（event=push、head_branch=master、conclusion=success、head_sha 一致）→ 双名单回查（Dependency Security Scan + Migration Safety Check，fail-closed）→ 镜像推送 GHCR；
- pwn-request 注入防护：门禁值经 env: 传入。

### 5. 测试与覆盖率 CT-2/CT-7 ✅（本地实测，CT-7 无漂移）
- CT-7 工具链对齐：本地 pytest 9.1.1 / pytest-cov 7.1.0 / mypy 2.1.0 / django-stubs 6.1.0 / djangorestframework-stubs 3.18.0 / ruff 0.17.1 / mutmut 3.8.0 与 requirements/dev.txt 声明**完全一致**，本地数字无漂移（权威仍以 CI `$GITHUB_STEP_SUMMARY` 为准）；
- 测试深度：仅 apps/assetmanagement/tests 即 1416 个测试函数（91 文件），test_state_machine.py 48 例；
- 前端 vitest coverage **实测 PASS**（exit 0 = thresholds 强制达标：`src/**/*.ts` 80 / `src/stores/**/*.ts` 90）；coverage-final.json 实测：stores 层 stmts 96.83% / branches 96.86% / functions 91.21%（32 文件）；全量并集（含 .vue 棘轮层）66.29/51.66/50.48——该口径按 Q1=A 分层棘轮不设全局阈值（AGENTS v3.7.8）；
- 前端生产构建：`npm run build` 成功（dist 产物 + postbuild 校验通过）；
- 后端全量 pytest **实测 PASS**：2621 passed / 0 failed（32m25s），`--cov-fail-under=80` 达标，**总覆盖率 91.22%**（12036 statements / 1057 miss）；四个 Service 各 90 的专项门禁由 CI `backend-test` 固化把关（本地未单独重跑专项，权威口径以 CI `$GITHUB_STEP_SUMMARY` 为准）。

### 6. 迁移安全 CT-6 ✅（①实测）
- ① `makemigrations --dry-run` = **No changes detected**（无遗漏迁移）；
- ②③ 由 CI `migration-check.yml`（push 唤醒 + 变更面解析）持续守护，本地无新迁移待审。

### 7. 跨端契约 §3 ✅（抽查）
- 响应根结构：`success_response`（utils/response_utils.py:23）唯一入口，业务代码无手写 dict 旁路（grep 命中均为 OpenApiExample 文档示例）；
- 状态枚举：后端 AssetState 8 键（constants.py:44-51）与前端 AssetCurrentStatus（types/asset.ts:47+）逐键一致；
- 分页参数：后端 `page_size_query_param="page_size"`（core/pagination.py:34）+ 前端 `DEFAULT_PAGE_SIZE` 单源（utils/pagination.ts:18）；
- 日期格式：USE_TZ=True + Asia/Shanghai，DRF ISO-8601 + isoformat 输出，与契约一致。

### 8. 规模护栏 DR-5/DR-6 ✅
- BR-6 文件长度 PASS（228 业务 .py，最大 491/500 逻辑行）；BR-4 函数长度 PASS（0 超限）；前端规模护栏 PASS（FR-5/6/8 全 0 超限）。

---

## 部署上线操作清单（供执行参考）

1. 确认 GitHub Actions 中 master 最新 head 的 CI Pipeline = success（D-03）；
2. 部署机准备 `.env`：按 `.env.example` 生成真实 SECRET_KEY / DB_PASSWORD / REDIS_PASSWORD / METRICS_TOKEN（fail-closed 变量缺一即拒启）；配置 DOMAIN、ALLOWED_HOSTS、CORS_ALLOWED_ORIGINS；
3. `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d`（entrypoint 自动执行 migrate + collectstatic + RBAC 初始化）；
4. 执行 08-部署与环境配置.md §4.3 冒烟验证（含 `verify_metrics_deploy.py --preflight`、/health/、/ready/）；
5. 首次登录后立即创建/修改超管账号（DJANGO_SUPERUSER_* 可选注入）；
6. 确认备份任务与告警通道（飞书 webhook / Grafana）连通。

> [待确认] 目标部署环境（云主机/内网服务器）、域名与 TLS 证书申请方式、是否需要数据初始化/导入——以上不影响代码就绪度结论，仅影响部署执行安排。
