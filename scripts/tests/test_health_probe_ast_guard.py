# -*- coding: utf-8 -*-
"""[BF-233] health_probe_ast 守卫自测：四档夹具 + 真仓绿锚（对齐 test_check_deploy_invariants.py 范式）。

消费方 B（scripts/tests 侧）：经 conftest.py:12-13 已可扁平导入 health_probe_ast。
判定逻辑唯一实现于 scripts/health_probe_ast.py（DR-1），本文件仅持夹具字符串与断言。
"""

from pathlib import Path

from health_probe_ast import find_set_config_atomic_violations


# ---- 四档夹具（字符串自包含，不依赖真仓状态，可独立证红）----

# 红档 1：裸 set_config（无任何 With）→ 违例非空
BARE_SET_CONFIG = """
def probe():
    cursor.execute("SELECT set_config('statement_timeout', '3000', true)")
    cursor.execute("SELECT 1")
"""

# 红档 2（本案核心）：set_config 在 with connection.cursor() 内、无 atomic 祖先
# = 当前 buggy 代码形态，必须被抓住
BUGGY_CURSOR_ONLY = """
def probe():
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('statement_timeout', '3000', true)")
        cursor.execute("SELECT 1")
"""

# 绿档：正确形态（atomic 外 + cursor 内）→ 零违例
CORRECT_ATOMIC_OUTER = """
def probe():
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('statement_timeout', '3000', true)")
            cursor.execute("SELECT 1")
"""

# 绿档变体：cursor 外 + atomic 内（形态无关验证）→ 零违例
CORRECT_CURSOR_OUTER = """
def probe():
    with connection.cursor() as cursor:
        with transaction.atomic():
            cursor.execute("SELECT set_config('statement_timeout', '3000', true)")
            cursor.execute("SELECT 1")
"""


def test_bare_set_config_is_red():
    """红档 1：裸 set_config（无 With）→ 违例非空。"""
    violations = find_set_config_atomic_violations(BARE_SET_CONFIG)
    assert len(violations) >= 1, f"裸 set_config 应违例，实际: {violations}"


def test_buggy_cursor_only_is_red():
    """红档 2（本案核心）：cursor 内但无 atomic 祖先 → 违例非空。"""
    violations = find_set_config_atomic_violations(BUGGY_CURSOR_ONLY)
    assert len(violations) >= 1, f"buggy 形态应违例，实际: {violations}"


def test_correct_atomic_outer_is_green():
    """绿档：atomic 外 + cursor 内 → 零违例。"""
    violations = find_set_config_atomic_violations(CORRECT_ATOMIC_OUTER)
    assert violations == [], f"正确形态应零违例，实际: {violations}"


def test_correct_cursor_outer_is_green():
    """绿档变体：cursor 外 + atomic 内（形态无关）→ 零违例。"""
    violations = find_set_config_atomic_violations(CORRECT_CURSOR_OUTER)
    assert violations == [], f"形态应无关，实际: {violations}"


def test_real_repo_health_probe_is_green():
    """真仓绿锚：修复后 health_probe.py 零违例（parents[2]=仓根，对齐 test_check_deploy_invariants.py:210）。"""
    repo = Path(__file__).resolve().parents[2]
    probe_path = repo / "asset_management_backend" / "core" / "health_probe.py"
    assert probe_path.exists(), f"真仓 health_probe.py 不存在: {probe_path}"
    source = probe_path.read_text(encoding="utf-8")
    violations = find_set_config_atomic_violations(source)
    assert violations == [], f"真仓修复后应零违例，实际: {violations}"