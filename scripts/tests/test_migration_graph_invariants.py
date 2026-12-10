"""迁移图不变量护栏（BF-221，P0-1 复核收口）。

背景：DeepSeekV4pro-audit-20261207 把「数字前缀重复」「空 operations」「孤儿迁移」
误判为建库故障。实测 Django 按完整迁移名 + dependencies 建图，数字前缀仅供开发者
参考；空 operations 属墓碑化快照式迁移（数据迁移由 0025_backfill_legacy_data 接管
或字段已消失）；0010_migrate 是 0019_merge 的传递祖先，非孤儿。

本护栏以纯 AST 静态分析锁定三条不变量（零 DB、零 Django 导入、可离线跑）：
  #1 每 app 恰一个 intra-app sink 且无孤儿节点
  #2 同数字前缀分支（>1 节点）全部是该 app sink 的祖先（分支已被 merge 汇合）
  #3 「空 operations 且保留模块级函数」的存量精确等于白名单（双向断言）

口径注记（#1）：intra-app sink 只按「本 app 内被依赖」判定，不等同
MigrationLoader.leaf_nodes——跨 app 依赖会改变全局叶节点（实测
assetmanagement.0023 → usermanagement.0017_seed_system_config_manage_permission，
故 usermanagement 的 Django 全局叶子数为 0）。

解析注记：dependencies 中 migrations.swappable_dependency(...) 等 Call 形节点
被忽略（均为跨 app auth 依赖，对本 app 内图无影响；实测 usermanagement
0010/0013/0015 各含一处）。

红灯构造（G6）：#1/#2/#3 均用 tmp_path 合成迷你迁移图证红，零真实迁移改动。
合成夹具中依赖一律以 ast.Constant「'app.name'」字符串形态书写（_read_dependencies
两形态均支持，真实仓中 Tuple/Constant 并存）。
"""

import ast
import re
from pathlib import Path

_BE_ROOT = Path(__file__).resolve().parents[2] / "asset_management_backend"
_ASSET_APP = "assetmanagement"
_PREFIX_RE = re.compile(r"^(\d{4})_")

# 「空 operations 且保留模块级函数」存量白名单（2026-12-10 全仓 AST 实测精确 10 节点）。
# 0010_migrate_paid_record_to_json 与 0019_merge 不在此列：二者 operations 为空
# 且模块级函数已随墓碑化删除（零函数命中），与 #3 的双向断言互不冲突。
_KNOWN_EMPTY_OPS_WITH_FUNCTIONS = {
    (
        _ASSET_APP,
        "0002_rename_am_asset_ty_parent__8acf11_idx_idx_asset_type_parent_old_and_more",
    ): "TAKEN_OVER_BY_0025_OPS_2_3",
    (_ASSET_APP, "0009_fill_recycle_record_code_unique"): "DEAD_FIELD_REMOVED",
    (
        _ASSET_APP,
        "0011_assettype_recordcode_contract_recordcode_and_more",
    ): "TAKEN_OVER_BY_0025_OPS_1",
    (
        "authusermanagement",
        "0003_authuser_recordcode_alter_authuser_auth_phone_and_more",
    ): "PARALLEL_BRANCH_DEAD",
    (
        "usermanagement",
        "0002_rename_idx_department_parent_idx_department_parent_old_and_more",
    ): "PARALLEL_BRANCH_DEAD",
    ("usermanagement", "0003_fix_parent_fk_to_recordcode"): "PARALLEL_BRANCH_DEAD",
    (
        "usermanagement",
        "0004_department_is_deleted_department_recordcode_and_more",
    ): "PARALLEL_BRANCH_DEAD",
    ("usermanagement", "0005_rbac_permission_tables"): "MOVED_TO_0015_0016",
    ("usermanagement", "0009_add_system_config_manage_permission"): "MOVED_TO_0017",
    (
        "usermanagement",
        "0012_grant_unregistered_write_to_asset_admin",
    ): "PARALLEL_BRANCH_DEAD",
}


def _migration_dir(root: Path, app: str) -> Path | None:
    """app 迁移目录：apps/<app>/migrations 优先，backend/<app>/migrations 兜底（core）。"""
    for candidate in (root / "apps" / app / "migrations", root / app / "migrations"):
        if candidate.is_dir():
            return candidate
    return None


def _parse_migration(path: Path) -> tuple[list[tuple[str, str]], int, list[str]]:
    """AST 解析单个迁移文件 → (依赖, operations 元素数, 模块级函数名)。"""
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    migration = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "Migration"
    )
    dependencies: list[tuple[str, str]] = []
    operation_count = 0
    for node in migration.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if not isinstance(target, ast.Name):
                continue
            if target.id == "dependencies" and isinstance(node.value, ast.List):
                dependencies = _read_dependencies(node.value.elts)
            if target.id == "operations" and isinstance(node.value, ast.List):
                operation_count = len(node.value.elts)
    functions = [
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    return dependencies, operation_count, functions


def _read_dependencies(items: list[ast.expr]) -> list[tuple[str, str]]:
    """依赖元素解析：仅收 (app, name) 字符串对；Call 形（swappable_dependency 等）忽略。"""
    result: list[tuple[str, str]] = []
    for item in items:
        if isinstance(item, ast.Tuple):
            try:
                value = ast.literal_eval(item)
            except ValueError:
                continue
            if len(value) == 2 and all(isinstance(part, str) for part in value):
                result.append((value[0], value[1]))
        elif isinstance(item, ast.Constant) and isinstance(item.value, str):
            app, separator, name = item.value.partition(".")
            if separator and name:
                result.append((app, name))
    return result


def _migration_graph(
    root: Path,
) -> dict[tuple[str, str], tuple[list[tuple[str, str]], int, list[str]]]:
    """全仓迁移图：apps/*/migrations + backend/<app>/migrations（core），节点 (app, name)。"""
    graph: dict[tuple[str, str], tuple[list[tuple[str, str]], int, list[str]]] = {}
    app_dirs = [path for path in (root / "apps").glob("*/migrations") if path.is_dir()]
    app_dirs += [
        path
        for path in root.glob("*/migrations")
        if path.is_dir() and path.parent.name != "apps"
    ]
    for migration_dir in app_dirs:
        app = migration_dir.parent.name
        for path in sorted(migration_dir.glob("[0-9]*.py")):
            graph[(app, path.stem)] = _parse_migration(path)
    return graph


def _ancestors(
    graph: dict[tuple[str, str], tuple[list[tuple[str, str]], int, list[str]]],
    node: tuple[str, str],
) -> set[tuple[str, str]]:
    """自 node 沿 dependencies 反向遍历的祖先闭包（含 node 自身；跨 app 边允许）。"""
    seen: set[tuple[str, str]] = set()
    stack = [node]
    while stack:
        current = stack.pop()
        if current in seen or current not in graph:
            continue
        seen.add(current)
        stack.extend(graph[current][0])
    return seen


def _intra_app_sinks(
    graph: dict[tuple[str, str], tuple[list[tuple[str, str]], int, list[str]]],
    app: str,
) -> set[tuple[str, str]]:
    """本 app 内汇点：app 节点中「未被本 app 内任何节点依赖」者（真实仓每 app 恰一个）。

    口径（G2）：incoming 只计「本 app 节点作为依赖发起方」指向本 app 节点的边；
    跨 app 边（如 assetmanagement.0023 → usermanagement.0017）不参与本 app sink
    判定——故本函数不等同 MigrationLoader.leaf_nodes（后者把跨 app 子节点也算
    children，会使 usermanagement 全局叶数为 0）。
    """
    nodes = {node for node in graph if node[0] == app}
    incoming: set[tuple[str, str]] = set()
    for node_key in nodes:
        for dependency in graph[node_key][0]:
            if dependency[0] == app and dependency in nodes:
                incoming.add(dependency)
    return nodes - incoming


def _write_migration(path: Path, dependencies: list[str], functions: str = "") -> None:
    """合成迷你迁移文件（红灯夹具专用）。

    依赖以 ast.Constant「'app.name'」字符串形态书写——_read_dependencies 的
    Constant 分支专为此形态解析（Tuple 分支仅真实仓使用）。
    """
    dep_lines = "".join(f"        '{dep}',\n" for dep in dependencies)
    path.write_text(
        f"from django.db import migrations\n\n\n{functions}\n"
        f"class Migration(migrations.Migration):\n\n"
        f"    dependencies = [\n{dep_lines}    ]\n\n"
        f"    operations = []\n",
        encoding="utf-8",
    )


def _detect_empty_ops_with_functions(
    graph: dict[tuple[str, str], tuple[list[tuple[str, str]], int, list[str]]],
) -> set[tuple[str, str]]:
    """#3 谓词：operations == [] 且存在任意模块级函数（零参 helper 亦捕获）。"""
    return {
        node
        for node, (_deps, operation_count, functions) in graph.items()
        if operation_count == 0 and functions
    }


# ---------------------------------------------------------------------------
# 真实仓不变量（#1~#3）
# ---------------------------------------------------------------------------


def test_each_app_has_single_intra_app_sink_no_orphans() -> None:
    """#1 每 app 恰一个 intra-app sink，且全部节点都在该 sink 的祖先闭包内（无孤儿）。

    intra-app sink 只按本 app 内被依赖判定；不等同 MigrationLoader.leaf_nodes，
    跨 app 依赖会改变全局叶节点（assetmanagement.0023 → usermanagement.0017）。
    """
    graph = _migration_graph(_BE_ROOT)
    assert graph, "未解析到任何迁移文件——路径解析失效（fail-closed）"
    for app in sorted({node[0] for node in graph}):
        sinks = _intra_app_sinks(graph, app)
        assert len(sinks) == 1, (app, sorted(sinks))
        sink = next(iter(sinks))
        nodes = {node for node in graph if node[0] == app}
        unreachable = nodes - _ancestors(graph, sink)
        assert not unreachable, (app, sorted(unreachable))


def test_duplicate_number_branches_are_merged_into_sink_ancestry() -> None:
    """#2 同数字前缀分支（>1 节点）全部是该 app intra-app sink 的祖先（分支已汇合）。

    泛化到所有 app（G4 方案①）：assetmanagement 0002~0012、authusermanagement
    0002/0003、usermanagement 0002~0005 三组重复前缀均被各自 merge 汇合。
    """
    graph = _migration_graph(_BE_ROOT)
    assert graph, "未解析到任何迁移文件——路径解析失效（fail-closed）"
    for app in sorted({node[0] for node in graph}):
        sink = next(iter(_intra_app_sinks(graph, app)))
        merged = _ancestors(graph, sink)
        prefix_groups: dict[str, set[tuple[str, str]]] = {}
        for node in graph:
            if node[0] != app:
                continue
            match = _PREFIX_RE.match(node[1])
            if match:
                prefix_groups.setdefault(match.group(1), set()).add(node)
        for prefix, group in sorted(prefix_groups.items()):
            if len(group) > 1:
                assert group <= merged, (app, prefix, sorted(group - merged))


def test_empty_ops_with_data_functions_set_equals_whitelist() -> None:
    """#3 「空 operations 且保留模块级函数」存量精确等于白名单（双向断言，G1+A）。

    多出 → 红（新增未登记存量）；少出 → 红（白名单条目已修复却留残）。
    白名单理由分类见 _KNOWN_EMPTY_OPS_WITH_FUNCTIONS 值；0002/0009/0011（asset）
    由 0025 接管或字段已消失，其余为分支死函数/搬移残留，均属范围外存量（BF-221
    登记），本测试只锁定「不新增、不残留」，不判定其业务处置。
    """
    graph = _migration_graph(_BE_ROOT)
    assert graph, "未解析到任何迁移文件——路径解析失效（fail-closed）"
    detected = _detect_empty_ops_with_functions(graph)
    assert detected == set(_KNOWN_EMPTY_OPS_WITH_FUNCTIONS), (
        sorted(detected - set(_KNOWN_EMPTY_OPS_WITH_FUNCTIONS)),
        sorted(set(_KNOWN_EMPTY_OPS_WITH_FUNCTIONS) - detected),
    )


# ---------------------------------------------------------------------------
# 红灯构造（G6：tmp_path 合成迷你迁移图，零真实迁移改动）
# ---------------------------------------------------------------------------


def _mini_graph_root(tmp_path: Path) -> Path:
    """合成迷你仓骨架：apps/demoapp/migrations + core/migrations（验证双 glob 路径）。"""
    root = tmp_path / "asset_management_backend"
    (root / "apps" / "demoapp" / "migrations").mkdir(parents=True)
    (root / "core" / "migrations").mkdir(parents=True)
    return root


def test_red_chain_break_detected(tmp_path: Path) -> None:
    """红灯①：断链（0002 不依赖 0001）→ 出现双 sink，#1 算法必须捕获。"""
    root = _mini_graph_root(tmp_path)
    migrations = root / "apps" / "demoapp" / "migrations"
    _write_migration(migrations / "0001_initial.py", [])
    _write_migration(migrations / "0002_orphan.py", [])  # 断链：无依赖 → 0001 无人依赖

    graph = _migration_graph(root)
    sinks = _intra_app_sinks(graph, "demoapp")
    # 0001 与 0002 均无人依赖 → 双 sink；真实仓断言 len(sinks)==1 必红
    assert sinks == {("demoapp", "0001_initial"), ("demoapp", "0002_orphan")}, sorted(
        sinks
    )
    assert len(sinks) != 1


def test_red_unmerged_duplicate_prefix_detected(tmp_path: Path) -> None:
    """红灯②：重复前缀分支未汇合 → #2 算法必须捕获（存在组 ⊄ sink 祖先闭包）。

    夹具图论：0002_branch_a 依赖 0001（链尾 → sink），0002_branch_b 无依赖（孤儿）。
    二者同前缀 0002_ 构成重复组，但 branch_b 不在 sink(branch_a) 的祖先闭包内
    → 未汇合，#2 断言 group ⊄ merged 必须红。
    """
    root = _mini_graph_root(tmp_path)
    migrations = root / "apps" / "demoapp" / "migrations"
    _write_migration(migrations / "0001_initial.py", [])
    _write_migration(
        migrations / "0002_branch_a.py", ["demoapp.0001_initial"]
    )  # 链尾 → sink
    _write_migration(migrations / "0002_branch_b.py", [])  # 孤儿，未与 branch_a 汇合

    graph = _migration_graph(root)
    sinks = _intra_app_sinks(graph, "demoapp")
    # branch_a 依赖 0001 是链尾；branch_b 无依赖是孤儿 → 双 sink（真实仓 #1 会先红）
    assert sinks == {("demoapp", "0002_branch_a"), ("demoapp", "0002_branch_b")}, (
        sorted(sinks)
    )
    # 取 branch_a 为 sink：重复组 {branch_a, branch_b} 未全部落入其祖先闭包
    sink = ("demoapp", "0002_branch_a")
    merged = _ancestors(graph, sink)
    group = {
        node for node in graph if node[0] == "demoapp" and node[1].startswith("0002_")
    }
    assert len(group) == 2, sorted(group)
    assert not group <= merged, sorted(group - merged)  # branch_b ∉ merged → 红


def test_red_whitelist_drift_detected(tmp_path: Path) -> None:
    """红灯③：白名单漂移 → #3 双向断言两个方向都必须红（多出 / 少出）。"""
    root = _mini_graph_root(tmp_path)
    migrations = root / "apps" / "demoapp" / "migrations"

    # 方向一：多出（未登记的空 operations + 数据函数）
    _write_migration(
        migrations / "0002_unregistered.py",
        [],
        functions="def data_fn(apps, schema_editor):\n    pass\n",
    )
    graph = _migration_graph(root)
    detected = _detect_empty_ops_with_functions(graph)
    extra = detected - set(_KNOWN_EMPTY_OPS_WITH_FUNCTIONS)
    assert extra == {("demoapp", "0002_unregistered")}, sorted(extra)
    assert detected != set(_KNOWN_EMPTY_OPS_WITH_FUNCTIONS)

    # 方向二：少出（合成图不含真实仓白名单节点 → stale 方向必红）
    missing = set(_KNOWN_EMPTY_OPS_WITH_FUNCTIONS) - detected
    assert missing, "白名单条目应全部缺失（合成图不含真实仓节点）"
    assert detected != set(_KNOWN_EMPTY_OPS_WITH_FUNCTIONS)


def test_core_app_included_via_backend_glob(tmp_path: Path) -> None:
    """路径解析锚：core/migrations 不在 apps/ 下，须经 backend/<app>/migrations 兜底 glob 入图。"""
    root = _mini_graph_root(tmp_path)
    _write_migration(root / "core" / "migrations" / "0001_initial.py", [])
    _write_migration(
        root / "core" / "migrations" / "0002_alter.py", ["core.0001_initial"]
    )

    graph = _migration_graph(root)
    assert ("core", "0001_initial") in graph
    assert ("core", "0002_alter") in graph
    sink = next(iter(_intra_app_sinks(graph, "core")))
    assert sink == ("core", "0002_alter")
    nodes = {node for node in graph if node[0] == "core"}
    assert nodes - _ancestors(graph, sink) == set()
