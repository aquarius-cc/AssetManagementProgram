# -*- coding: utf-8 -*-
"""CI 编排护栏断言八自测（BF-169 零 Bugs 收口）：「CI 汇总」作业名一致性。

从 test_ci_orchestration.py 拆出（DR-5 文件 ≤500 行红线：主文件已 430 行，
断言八夹具并入后物理行超 500，按预批准降级预案拆分）。ci.yml:backend-lint
护栏自测跑 `pytest ../scripts/tests -q` 全目录，本文件自动纳入 push 面。

断言面：
  1. 作业名与 gate_recheck.CI_SUMMARY_CHECK_NAME 一致 → 绿
  2. job name 改名 → 红（check-runs 按名匹配将静默缺失，fail-open 盲区回潮）
  3. 注释诱饵 + 真实改名 → 仍红（全文子串匹配的假绿面回归）
  4. 真实 name + 注释诱饵 → 绿（诱饵本身不误判）
  5. 残缺引号 → 红（不静默剥离后假绿）
  6. ci-summary 块缺失 → 红
  7. gate_recheck.py 常量缺失 → 红（校验失效不得静默放行）
  8. 真仓绿锚：现行 ci.yml 与 gate_recheck.py 名一致 → 绿
"""

from pathlib import Path

import check_ci_orchestration as guard
from helpers import write

# 单基模板：jobs: 顶格 + 2 空格 job 键 + 4 空格 job 级 name:（派生均由 replace 生成）
SUMMARY_NAME_FORM = """name: T

on:
  push:

jobs:
  ci-summary:
    name: "CI 汇总"
    runs-on: ubuntu-latest
    timeout-minutes: 10
"""
GATE_FORM = 'CI_SUMMARY_CHECK_NAME = "CI 汇总"\n'
SUMMARY_RENAMED = SUMMARY_NAME_FORM.replace('"CI 汇总"', '"Renamed Summary"')
# 残缺引号：仅首引号不配对——不得静默剥离后假绿
SUMMARY_BROKEN_QUOTE = SUMMARY_NAME_FORM.replace('name: "CI 汇总"', 'name: "CI 汇总')
SUMMARY_MISSING_BLOCK = SUMMARY_NAME_FORM.replace("  ci-summary:\n", "  other-job:\n")


def _with_comment_decoy(text):
    """jobs 块内插入注释诱饵（含同字串）——全文子串匹配会假绿，锚定解析不得误命中。"""
    return text.replace("    timeout-minutes: 10\n", '    timeout-minutes: 10\n    #     name: "CI 汇总"\n')


def _audit_summary(tmp_path, ci_text, gate_text=GATE_FORM):
    return guard.audit_summary_check_name(
        write(tmp_path / "ci.yml", ci_text), write(tmp_path / "gate_recheck.py", gate_text)
    )


def test_summary_name_green(tmp_path):
    """正样本：作业名与 CI_SUMMARY_CHECK_NAME 一致 → 绿。"""
    assert _audit_summary(tmp_path, SUMMARY_NAME_FORM) == []


def test_summary_name_renamed_red(tmp_path):
    """证红：job name 改名 → 判红（check-runs 按名匹配将静默缺失）。"""
    assert _audit_summary(tmp_path, SUMMARY_RENAMED) != []


def test_summary_comment_decoy_does_not_falsely_green(tmp_path):
    """注释诱饵 + 真实改名 → 仍判红（全文子串匹配的假绿面回归）。"""
    assert _audit_summary(tmp_path, _with_comment_decoy(SUMMARY_RENAMED)) != []


def test_summary_comment_decoy_with_real_name_green(tmp_path):
    """真实 name + 注释诱饵 → 绿（诱饵本身不误判）。"""
    assert _audit_summary(tmp_path, _with_comment_decoy(SUMMARY_NAME_FORM)) == []


def test_summary_broken_quote_red(tmp_path):
    """残缺引号 → 判红（不静默剥离后假绿）。"""
    assert _audit_summary(tmp_path, SUMMARY_BROKEN_QUOTE) != []


def test_summary_missing_block_red(tmp_path):
    """ci-summary 块缺失 → 判红。"""
    assert _audit_summary(tmp_path, SUMMARY_MISSING_BLOCK) != []


def test_summary_gate_constant_missing_red(tmp_path):
    """gate_recheck.py 常量缺失 → 判红（校验失效不得静默放行）。"""
    assert _audit_summary(tmp_path, SUMMARY_NAME_FORM, "OTHER = 1\n") != []


def test_real_repo_summary_check_name_green():
    """真仓绿锚：现行 ci.yml 与 gate_recheck.py 的「CI 汇总」名一致。"""
    root = Path(guard.__file__).resolve().parent.parent
    assert guard.audit_summary_check_name(root / ".github" / "workflows" / "ci.yml", root / "scripts" / "gate_recheck.py") == []