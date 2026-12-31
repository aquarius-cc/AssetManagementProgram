# -*- coding: utf-8 -*-
"""CI 编排护栏自测（M-02/M-24）：先证红，再证绿。

断言面：
  1. job 未挂 needs → 红（本护栏存在的理由）
  2. 内联 needs 全覆盖 → 绿
  3. 块状 needs 全覆盖 → 绿
  4. 汇总 job 缺失 → 红（防止汇总节点被误删后护栏静默放行）
  5. CD 监听名不一致 → 红（防 CI 改名后 CD 静默停摆）
  6. CD 监听名一致 → 绿
  7. 真实仓库两个 workflow + 监听链 → 绿
"""

from pathlib import Path

import check_ci_orchestration as guard
from helpers import write

BLOCK_FORM = """name: T

on:
  push:
    branches: [master]

jobs:
  alpha:
    runs-on: ubuntu-latest

  beta:
    runs-on: ubuntu-latest

  summary:
    runs-on: ubuntu-latest
    needs:
      - alpha
      - beta
"""

INLINE_FORM = """name: T

on:
  push:

jobs:
  alpha:
    runs-on: ubuntu-latest

  summary:
    needs: [alpha]
"""

MISSING_FORM = """name: T

on:
  push:

jobs:
  alpha:
    runs-on: ubuntu-latest

  beta:
    runs-on: ubuntu-latest

  summary:
    needs:
      - alpha
"""

CI_NAME = """name: CI Pipeline

on:
  push:

jobs:
  alpha:
    runs-on: ubuntu-latest
"""

CD_MATCH = """name: CD Pipeline

on:
  workflow_run:
    workflows: ["CI Pipeline"]
    types: [completed]

jobs:
  gate:
    runs-on: ubuntu-latest
"""

CD_MISMATCH = CD_MATCH.replace('"CI Pipeline"', '"Renamed Pipeline"')


def _workflow(tmp_path, text):
    return write(tmp_path / ".github" / "workflows" / "ci.yml", text)


def test_unlisted_job_is_red(tmp_path):
    problems = guard.audit(_workflow(tmp_path, MISSING_FORM), "summary")
    assert len(problems) == 1
    assert "beta" in problems[0]


def test_inline_needs_green(tmp_path):
    assert guard.audit(_workflow(tmp_path, INLINE_FORM), "summary") == []


def test_block_needs_green(tmp_path):
    assert guard.audit(_workflow(tmp_path, BLOCK_FORM), "summary") == []


def test_missing_summary_job_is_red(tmp_path):
    problems = guard.audit(_workflow(tmp_path, INLINE_FORM), "absent-summary")
    assert len(problems) == 1
    assert "未找到汇总 job" in problems[0]


def test_listener_mismatch_is_red(tmp_path):
    ci = write(tmp_path / "ci.yml", CI_NAME)
    cd = write(tmp_path / "ci-cd.yml", CD_MISMATCH)
    problems = guard.audit_listener(ci, cd)
    assert len(problems) == 1
    assert "Renamed Pipeline" in problems[0] and "CI Pipeline" in problems[0]


def test_listener_match_green(tmp_path):
    ci = write(tmp_path / "ci.yml", CI_NAME)
    cd = write(tmp_path / "ci-cd.yml", CD_MATCH)
    assert guard.audit_listener(ci, cd) == []


SECURITY_SCAN_FORM = """name: Dependency Security Scan

on:
  push:

jobs:
  changes:
    runs-on: ubuntu-latest
    outputs:
      deps-changed: "true"
  python-audit:
    runs-on: ubuntu-latest
  node-audit:
    runs-on: ubuntu-latest
  secret-scan:
    runs-on: ubuntu-latest
  weekly-report:
    runs-on: ubuntu-latest
    needs: [python-audit, node-audit]
    if: always() && github.event_name == 'schedule'
  security-summary:
    runs-on: ubuntu-latest
    needs: [changes, python-audit, node-audit, secret-scan]
    if: always()
    steps:
      - name: 汇总
        run: echo inline-shell
"""


def test_security_summary_missing_weekly_needs_red(tmp_path):
    """证红（M-18）：needs 缺 weekly-report → 窄断言红。"""
    p = write(tmp_path / ".github" / "workflows" / "security-scan.yml", SECURITY_SCAN_FORM)
    problems = guard.audit_security_summary(p)
    assert any("weekly-report" in item for item in problems)


def test_security_summary_inline_step_red(tmp_path):
    """证红（S-3）：汇总 step 内联（未走外部脚本）→ 窄断言红。"""
    text = SECURITY_SCAN_FORM.replace(
        "needs: [changes, python-audit, node-audit, secret-scan]",
        "needs: [changes, python-audit, node-audit, secret-scan, weekly-report]",
    )
    p = write(tmp_path / ".github" / "workflows" / "security-scan.yml", text)
    problems = guard.audit_security_summary(p)
    assert any("security_summary.py" in item for item in problems)


def test_real_repo_security_summary_green():
    """真仓正样本：现行 security-scan.yml 通过窄断言。"""
    root = Path(guard.__file__).resolve().parent.parent
    assert guard.audit_security_summary(root / ".github" / "workflows" / "security-scan.yml") == []


MIG_YAML_NO_PUSH = """name: Migration Safety Check

on:
  pull_request:
    branches: [master]
    paths:
      - "**/migrations/**"

jobs:
  migration-safety:
    runs-on: ubuntu-latest
"""

MIG_YAML_WITH_PUSH = MIG_YAML_NO_PUSH.replace(
    "on:\n  pull_request:", "on:\n  push:\n    branches: [master]\n  pull_request:"
)


def test_on_parser_extracts_events(tmp_path):
    """on 段解析器：只认 2 空格缩进的事件键，branches/paths 子键不误命中。"""
    p = write(tmp_path / ".github" / "workflows" / "migration-check.yml", MIG_YAML_NO_PUSH)
    assert guard._on_events(p) == ["pull_request"]


def test_migration_trigger_missing_push_red(tmp_path):
    """证红（M-01）：on 段缺 push（本仓直推模式下的休眠形态）→ 断言三红。"""
    p = write(tmp_path / ".github" / "workflows" / "migration-check.yml", MIG_YAML_NO_PUSH)
    assert any("push" in item for item in guard.audit_migration_trigger(p))


def test_migration_trigger_push_green(tmp_path):
    p = write(tmp_path / ".github" / "workflows" / "migration-check.yml", MIG_YAML_WITH_PUSH)
    assert guard.audit_migration_trigger(p) == []


def test_gate_recheck_inline_fallback_red(tmp_path):
    """证红（M-01）：门禁回查 step 未走 gate_recheck.py（内联单名单回潮）→ 断言四红。"""
    p = write(tmp_path / ".github" / "workflows" / "ci-cd.yml",
              "name: CD Pipeline\non:\n  workflow_run:\n    workflows: [\"CI Pipeline\"]\n"
              "jobs:\n  security-gate:\n    steps:\n      - run: echo inline-single-name\n")
    assert any("gate_recheck" in item for item in guard.audit_gate_recheck(p))


def test_guard_push_surface_real_repo_green():
    """真仓正样本：ci.yml 自测 step + 6 真仓绿锚 + BR-4/BR-6/软删写集直跑文本全在场。"""
    root = Path(guard.__file__).resolve().parent.parent
    assert guard.audit_guard_push_surface(root) == []


def test_guard_push_surface_missing_selftest_red(tmp_path):
    """证红（S-1）：ci.yml 缺护栏自测 step → G/FR push 面消失红。"""
    write(tmp_path / ".github" / "workflows" / "ci.yml",
          "name: CI Pipeline\njobs:\n  backend-lint:\n    steps:\n"
          "      - run: python ../scripts/check_function_length_guard.py\n"
          "      - run: python ../scripts/check_file_length_guard.py\n")
    problems = guard.audit_guard_push_surface(tmp_path)
    assert any("pytest ../scripts/tests -q" in item for item in problems)


# ==================== BF-063 0b：全 job 必须声明 timeout-minutes ====================

TIMEOUT_GREEN = """name: T

on:
  push:

jobs:
  alpha:
    runs-on: ubuntu-latest
    timeout-minutes: 30

  summary:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    needs: [alpha]
"""

TIMEOUT_RED = """name: T

on:
  push:

jobs:
  alpha:
    runs-on: ubuntu-latest
    timeout-minutes: 30

  summary:
    runs-on: ubuntu-latest
    needs: [alpha]
"""

STEP_TIMEOUT_ONLY = """name: T

on:
  push:

jobs:
  alpha:
    runs-on: ubuntu-latest
    steps:
      - run: echo hi
        timeout-minutes: 5

  summary:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    needs: [alpha]
"""


def test_timeout_all_declared_green(tmp_path):
    assert guard.audit_timeouts(_workflow(tmp_path, TIMEOUT_GREEN)) == []


def test_timeout_missing_job_red(tmp_path):
    problems = guard.audit_timeouts(_workflow(tmp_path, TIMEOUT_RED))
    assert len(problems) == 1
    assert "summary" in problems[0]
    assert "timeout-minutes" in problems[0]


def test_timeout_step_level_does_not_count(tmp_path):
    """step 级 timeout（8 空格缩进）不充当 job 级声明——alpha 只有 step 级 → 仍红。"""
    problems = guard.audit_timeouts(_workflow(tmp_path, STEP_TIMEOUT_ONLY))
    assert len(problems) == 1
    assert "alpha" in problems[0]


def test_timeout_real_repo_green():
    """真仓绿锚：ci.yml 全部 job 均声明 job 级 timeout-minutes（BF-063 0b 落地后为真）。"""
    root = Path(guard.__file__).resolve().parent.parent
    assert guard.audit_timeouts(root / ".github" / "workflows" / "ci.yml") == []


MIG_ENV_HEREDOC_TEXT = """      - name: 变更面解析
        run: |
          set -euo pipefail
          {
            echo "MIGRATION_FILES<<MIG_DELIM"
            if [ -n "$MIGRATION_FILES" ]; then
              printf '%s\\n' "$MIGRATION_FILES"
            fi
            echo "MIG_DELIM"
          } >> "$GITHUB_ENV"
      - name: 步骤③ 检查危险操作
        run: |
          set -euo pipefail
          MIG_FILES="${MIGRATION_FILES-}"
          if [ -z "$MIG_FILES" ]; then exit 0; fi
"""

MIG_ENV_BARE_WRITE = MIG_ENV_HEREDOC_TEXT.replace(
    """          {
            echo "MIGRATION_FILES<<MIG_DELIM"
            if [ -n "$MIGRATION_FILES" ]; then
              printf '%s\\n' "$MIGRATION_FILES"
            fi
            echo "MIG_DELIM"
          } >> "$GITHUB_ENV"
""",
    """          printf '%s' "$MIGRATION_FILES" >> "$GITHUB_ENV"
""",
)

MIG_ENV_UNSAFE_READ = MIG_ENV_HEREDOC_TEXT.replace(
    'MIG_FILES="${MIGRATION_FILES-}"',
    'if [ -z "$MIGRATION_FILES" ]; then exit 0; fi',
)


def test_migration_env_safety_green(tmp_path):
    """正样本（42432138344 修复形态）：heredoc 写入 + set -u 安全读取 → 断言六绿。"""
    p = write(tmp_path / ".github" / "workflows" / "migration-check.yml", MIG_ENV_HEREDOC_TEXT)
    assert guard.audit_migration_env_safety(p) == []


def test_migration_env_safety_bare_write_red(tmp_path):
    """证红（42432138344 根因 A）：裸 printf GITHUB_ENV 写入（空值变量未定义 / 多行解析错位）→ 红。"""
    p = write(tmp_path / ".github" / "workflows" / "migration-check.yml", MIG_ENV_BARE_WRITE)
    problems = guard.audit_migration_env_safety(p)
    assert any("heredoc" in item for item in problems)


def test_migration_env_safety_unsafe_read_red(tmp_path):
    """证红（42432138344 根因 B）：③/④ 读取非 ${MIGRATION_FILES-} 形式（set -u unbound）→ 红。"""
    p = write(tmp_path / ".github" / "workflows" / "migration-check.yml", MIG_ENV_UNSAFE_READ)
    problems = guard.audit_migration_env_safety(p)
    assert any("${MIGRATION_FILES-}" in item for item in problems)


def test_real_repo_workflows_green(capsys):
    assert guard.main([]) == 0
    assert "[PASS]" in capsys.readouterr().out


# 断言七（M-21）：覆盖率门禁固化点九项
# 【BF-270，2026-12-29】CI 侧核心 Service 专项已从 4 次全量 pytest 改为单次全量
# 生成 .coverage + 4 条 python -m coverage report 分域判定（双通配 services* 与
# services*/* 兼容 services/ 包与 services.py 单文件两种形态；* 不跨 / 故须双段）。
COVERAGE_CI_FORM = """name: CI Pipeline
jobs:
  backend-test:
    steps:
      - run: pip install -r requirements/dev.txt
      - run: pytest --cov=. --cov-fail-under=80
      - run: |
          set -euo pipefail
          echo "### assetmanagement" >> "$GITHUB_STEP_SUMMARY"
          python -m coverage report --include="*/apps/assetmanagement/services*,*/apps/assetmanagement/services*/*" --fail-under=90 | tee -a "$GITHUB_STEP_SUMMARY"
          echo "### authusermanagement" >> "$GITHUB_STEP_SUMMARY"
          python -m coverage report --include="*/apps/authusermanagement/services*,*/apps/authusermanagement/services*/*" --fail-under=90 | tee -a "$GITHUB_STEP_SUMMARY"
          echo "### usermanagement" >> "$GITHUB_STEP_SUMMARY"
          python -m coverage report --include="*/apps/usermanagement/services*,*/apps/usermanagement/services*/*" --fail-under=90 | tee -a "$GITHUB_STEP_SUMMARY"
          echo "### unregisteredasset" >> "$GITHUB_STEP_SUMMARY"
          python -m coverage report --include="*/apps/unregisteredasset/services*,*/apps/unregisteredasset/services*/*" --fail-under=90 | tee -a "$GITHUB_STEP_SUMMARY"
      - run: tail -n 25 pytest-coverage.log >> "$GITHUB_STEP_SUMMARY"
  frontend-test:
    steps:
      - run: npm ci
      - run: npm run test:coverage
"""

SERVICE_LINES = [
    'python -m coverage report --include="*/apps/assetmanagement/services*,*/apps/assetmanagement/services*/*" --fail-under=90',
    'python -m coverage report --include="*/apps/authusermanagement/services*,*/apps/authusermanagement/services*/*" --fail-under=90',
    'python -m coverage report --include="*/apps/usermanagement/services*,*/apps/usermanagement/services*/*" --fail-under=90',
    'python -m coverage report --include="*/apps/unregisteredasset/services*,*/apps/unregisteredasset/services*/*" --fail-under=90',
]


def test_coverage_gate_service_lines_shrink_red(tmp_path):
    """证红：删 3 条 Service 路径留 1 条 → 断言七返回 3 条违规。"""
    text = COVERAGE_CI_FORM
    for line in SERVICE_LINES[1:]:
        text = text.replace(line, "pytest -q")
    problems = guard.audit_coverage_gate(write(tmp_path / "ci.yml", text))
    assert len(problems) == 3
    assert all("Service 专项" in item for item in problems)


def test_coverage_gate_missing_summary_red(tmp_path):
    """证红：夹具只含一处 GITHUB_STEP_SUMMARY；Python str.replace 为全量替换，
    单处夹具可消除日后移植到 JS 时「只换首个」的歧义。"""
    fixture = COVERAGE_CI_FORM.replace("GITHUB_STEP_SUMMARY", "GITHUB_ENV")
    assert "GITHUB_STEP_SUMMARY" not in fixture
    problems = guard.audit_coverage_gate(write(tmp_path / "ci.yml", fixture))
    assert any("覆盖率数字证据" in item for item in problems)


def test_real_repo_coverage_gate_green():
    """真仓正样本（M-21 Step 1 落地后状态）：ci.yml 九项固化点齐备。"""
    root = Path(guard.__file__).resolve().parent.parent
    assert guard.audit_coverage_gate(root / ".github" / "workflows" / "ci.yml") == []


def test_real_repo_service_report_form_static_green():
    """BF-270 静态断言（26→27）：真仓 ci.yml 四域各有且仅有一条双通配 coverage
    report 行（--include 双段 + --fail-under=90），且旧 pytest --cov=apps.X.services
    全量重跑写法不存在（防回潮）。运行时单域独立判红证明归验证矩阵（99.9 破坏性
    直证），本用例仅锁静态文本形态。"""
    root = Path(guard.__file__).resolve().parent.parent
    text = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for line in SERVICE_LINES:
        assert text.count(line) == 1, f"双通配 report 行应恰有 1 条：{line[:60]}…（实为 {text.count(line)}）"
    for old in ("pytest --cov=apps.assetmanagement.services", "pytest --cov=apps.authusermanagement.services",
                "pytest --cov=apps.usermanagement.services", "pytest --cov=apps.unregisteredasset.services"):
        assert old not in text, f"旧全量重跑写法回潮：{old}"


# ==================== BF-276/MA-28：断言十 GHCR 部署链三锚 ====================

CD_GHCR_FORM = """name: CD Pipeline

on:
  workflow_run:
    workflows: ["CI Pipeline"]
    types: [completed]

jobs:
  docker:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: docker/build-push-action@v5
        with:
          labels: |
            org.opencontainers.image.source=https://github.com/${{ github.repository }}
          tags: |
            ghcr.io/aquarius-cc/asset-management-backend:latest
            ghcr.io/aquarius-cc/asset-management-backend:${{ github.sha }}

  prune-images:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    needs: [docker]
    steps:
      - name: prune
        env:
          PROD_SHA: ${{ vars.PROD_IMAGE_SHA || '' }}
        run: python3 scripts/prune_ghcr_versions.py
"""


def test_ghcr_chain_green(tmp_path):
    """正样本（BF-276 落地形态）：三锚齐全 → 断言十绿。"""
    p = write(tmp_path / ".github" / "workflows" / "ci-cd.yml", CD_GHCR_FORM)
    assert guard.audit_ghcr_deploy_chain(p) == []


def test_ghcr_source_label_missing_red(tmp_path):
    """证红（MA-28①）：docker job 块内缺 source label → 红。"""
    text = CD_GHCR_FORM.replace(
        "          labels: |\n            org.opencontainers.image.source=https://github.com/${{ github.repository }}\n",
        "",
    )
    p = write(tmp_path / ".github" / "workflows" / "ci-cd.yml", text)
    problems = guard.audit_ghcr_deploy_chain(p)
    assert any("source label" in item for item in problems)


def test_ghcr_full_sha_tag_missing_red(tmp_path):
    """证红（MA-28②）：docker job 块内缺完整 SHA tag → 红。"""
    text = CD_GHCR_FORM.replace(
        "            ghcr.io/aquarius-cc/asset-management-backend:${{ github.sha }}\n", ""
    )
    p = write(tmp_path / ".github" / "workflows" / "ci-cd.yml", text)
    problems = guard.audit_ghcr_deploy_chain(p)
    assert any("完整 SHA tag" in item for item in problems)


def test_ghcr_prune_inline_red(tmp_path):
    """证红（MA-28③）：prune-images 内联回潮（未走外部脚本）→ 红。"""
    text = CD_GHCR_FORM.replace(
        "        run: python3 scripts/prune_ghcr_versions.py",
        "        run: |\n          gh api --paginate --slurp ... | python3 -c '...'",
    )
    p = write(tmp_path / ".github" / "workflows" / "ci-cd.yml", text)
    problems = guard.audit_ghcr_deploy_chain(p)
    assert any("外部脚本" in item for item in problems)


def test_ghcr_prod_sha_env_missing_red(tmp_path):
    """证红（MA-28②）：prune-images env 缺 vars.PROD_IMAGE_SHA → 红。"""
    text = CD_GHCR_FORM.replace(
        "          PROD_SHA: ${{ vars.PROD_IMAGE_SHA || '' }}\n", ""
    )
    p = write(tmp_path / ".github" / "workflows" / "ci-cd.yml", text)
    problems = guard.audit_ghcr_deploy_chain(p)
    assert any("PROD_IMAGE_SHA" in item for item in problems)


def test_ghcr_comment_fake_is_rejected(tmp_path):
    """证红（BF-169 防注释假绿）：三锚字串藏进注释行 → job 块内锚定仍须命中真实
    指令；本夹具把 label/tag/script 全移入注释，断言十必须判红。"""
    text = CD_GHCR_FORM.replace(
        "            org.opencontainers.image.source=https://github.com/${{ github.repository }}",
        "            # org.opencontainers.image.source=https://github.com/other/repo",
    ).replace(
        "            ghcr.io/aquarius-cc/asset-management-backend:${{ github.sha }}",
        "            # ghcr.io/aquarius-cc/asset-management-backend:shortsha",
    ).replace(
        "        run: python3 scripts/prune_ghcr_versions.py",
        "        run: echo inline  # scripts/prune_ghcr_versions.py 注释不算",
    )
    p = write(tmp_path / ".github" / "workflows" / "ci-cd.yml", text)
    problems = guard.audit_ghcr_deploy_chain(p)
    # 注释里的 script 路径不算数——prune 块内无真实外部脚本调用 → 红
    assert any("外部脚本" in item for item in problems)


def test_real_repo_ghcr_chain_green():
    """真仓正样本（BF-276 落地后状态）：ci-cd.yml 三锚齐全。"""
    root = Path(guard.__file__).resolve().parent.parent
    assert guard.audit_ghcr_deploy_chain(root / ".github" / "workflows" / "ci-cd.yml") == []


def test_real_repo_cd_timeouts_green():
    """真仓绿锚（BF-276 断言九扩面）：ci-cd.yml 三 job 均声明 job 级 timeout。"""
    root = Path(guard.__file__).resolve().parent.parent
    assert guard.audit_timeouts(root / ".github" / "workflows" / "ci-cd.yml") == []
