"""G-12 用户上下文失败关闭护栏（B-47 后续批次）——独立护栏模块。

【为何独立模块】check_duplicate_invariants.py 当前 457 逻辑行（537 物理行），新增
G-12 实现后将逼近 500 逻辑行上限，沿用 G-11 抽离先例（BF-254：check_stale_pending.py）
独立成模块；check_duplicate_invariants.main() 仍为单一入口（import 调用，BLOCKING 聚合与
退出码语义不变，ci.yml 调用方式不变）。本模块自身同样受 ≤500 逻辑行约束。

背景: B-47 后续批次将 35 个 service/selector 方法的 user 形参收口为 kw-only 必填，
并删除 25 处 `if user ...` 行级守卫（机制层失败关闭由提交 1 保证）。本护栏防回潮:
  ① 签名纪律——services/ 与 selectors/ 中 user 形参带默认值（可选形态）即红，
     与 G-9（批删 user kw-only 必填）同构，但 G-9 仅覆盖 batch_delete_* 且仅 services，
     G-12 覆盖全部 user 形参且含 selectors；
  ② 守卫回潮——If.test 含 user 且体部调用作用域单源（ensure_asset_visible /
     get_asset_linked_queryset_for_user / apply_user_scope / _visible_asset_of）即红，
     拦「忘传即放行 / 无用户上下文就不校验」的 fail-open 守卫复现。

范围: apps/assetmanagement/** + apps/unregisteredasset/**（两应用域），排除 tests/ 与
migrations/。判红形态谓词对称覆盖四形态: services/ 包、services.py 单文件、
selectors/ 包、selectors.py 单文件。
"""

import ast
from pathlib import Path
from typing import Any

# ---- 扫描根与共享状态由 check_duplicate_invariants.main() 注入（DR-1 单源）----
ROOT: Path = Path(".")
BACKEND: Path = ROOT / "asset_management_backend"
BLOCKING: list[str] = []
# AST 遍历器与豁免名单由 main() 注入（复用主脚本 _iter_ast_trees 的 G-0 fail-closed 语义）
ITER_AST_TREES: Any = None
G6_G7_EXEMPT: frozenset[str] = frozenset()


def set_scan_context(
    root: Path,
    backend: Path,
    blocking: list[str],
    iter_ast_trees: Any,
    g6_g7_exempt: frozenset[str],
) -> None:
    """由调用方（check_duplicate_invariants.main）注入扫描根、BLOCKING 聚合列表、
    AST 遍历器与豁免名单（DR-1 单源，避免本模块自实现第二份 AST 遍历/豁免名单）。"""
    global ROOT, BACKEND, BLOCKING, ITER_AST_TREES, G6_G7_EXEMPT
    ROOT, BACKEND, BLOCKING, ITER_AST_TREES, G6_G7_EXEMPT = (
        root,
        backend,
        blocking,
        iter_ast_trees,
        g6_g7_exempt,
    )


# 作用域单源函数名（判红②: If 体部调用其中任一即守卫回潮）
_SCOPE_SOURCE_FUNCS = frozenset(
    {
        "ensure_asset_visible",
        "get_asset_linked_queryset_for_user",
        "apply_user_scope",
        "_visible_asset_of",
    }
)

# 范围谓词覆盖的应用域（父目录名 == apps 下这两应用）
_IN_SCOPE_APPS = frozenset({"assetmanagement", "unregisteredasset"})


def _in_scope_apps(path: Path) -> bool:
    """路径是否落在两应用域内（apps/assetmanagement 或 apps/unregisteredasset）。"""
    try:
        parts = path.relative_to(BACKEND).parts
    except ValueError:
        return False
    return len(parts) >= 2 and parts[0] == "apps" and parts[1] in _IN_SCOPE_APPS


def _is_excluded(path: Path) -> bool:
    """排除 tests/ 与 migrations/（与 G-6/G-9 扫描口径一致）。"""
    return any(part in ("tests", "migrations") for part in path.parts)


def _is_service_or_selector_file(path: Path) -> bool:
    """判红①范围谓词: services/ 包、services.py 单文件、selectors/ 包、selectors.py 单文件。

    四形态对称覆盖（unregisteredasset 用单文件 selectors.py，assetmanagement 用包）。
    """
    parent_name = path.parent.name
    file_name = path.name
    if parent_name in ("services", "selectors"):
        return True
    return file_name in ("services.py", "selectors.py")


def _user_param_has_default(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """判红①: user 形参是否带默认值（可选形态即红）。

    覆盖位置参数与关键字参数两形态（kw-only 带默认值亦红，与 G-9 形态 B 同构）。
    """
    args = node.args
    pos = list(args.args) + list(getattr(args, "posonlyargs", []))
    for a in pos:
        if a.arg == "user":
            # 位置参数的默认值落在 args.defaults（末 k 个位置参对应 defaults 末 k 个）
            idx = pos.index(a)
            default_idx = idx - (len(pos) - len(args.defaults))
            return default_idx >= 0 and args.defaults[default_idx] is not None
    for a, default in zip(args.kwonlyargs, args.kw_defaults):
        if a.arg == "user":
            return default is not None
    return False


def _if_body_calls_scope_source(if_node: ast.If) -> bool:
    """判红②: If 体部（含 elif/else 链）是否调用作用域单源函数之一。"""
    for stmt in ast.walk(if_node):
        if isinstance(stmt, ast.Call):
            func = stmt.func
            name = None
            if isinstance(func, ast.Attribute):
                name = func.attr
            elif isinstance(func, ast.Name):
                name = func.id
            if name in _SCOPE_SOURCE_FUNCS:
                return True
    return False


def _if_test_references_user(if_node: ast.If) -> bool:
    """判红②: If.test 条件是否引用 user 名（含属性跳转 user.xxx / 比较 user is None）。"""
    for node in ast.walk(if_node.test):
        if isinstance(node, ast.Name) and node.id == "user":
            return True
    return False


def check_g12_user_context_fail_closed() -> None:
    """G-12: user 上下文失败关闭纪律（B-47 后续批次）。

    判红①: services/ 或 selectors/ 中 user 形参带默认值（可选形态回潮）。
    判红②: If.test 含 user 且体部调用作用域单源（fail-open 守卫回潮）。
    范围: 两应用域，排除 tests/ 与 migrations/；AST 遍历复用主脚本 _iter_ast_trees
    （G-0 fail-closed：解码/解析失败判红，不静默跳过）。
    """
    apps_dir = BACKEND / "apps"
    if not apps_dir.exists():
        return
    for path, tree in ITER_AST_TREES(apps_dir):
        if not _in_scope_apps(path) or _is_excluded(path):
            continue
        rel = path.relative_to(ROOT).as_posix()
        in_scope_dir = _is_service_or_selector_file(path)
        for node in ast.walk(tree):
            # 判红①: 签名纪律（仅 services/ selectors/ 范围）
            if in_scope_dir and isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                if node.name in G6_G7_EXEMPT:
                    continue
                if _user_param_has_default(node):
                    BLOCKING.append(
                        f"G-12 user 形参带默认值（可选形态回潮）{rel}:{node.lineno} {node.name}"
                        f"（须改为必填: *, user 无默认值，见 B-47 后续批次签名纪律）"
                    )
            # 判红②: 守卫回潮（全范围，不限 services/ selectors/）
            if (
                isinstance(node, ast.If)
                and _if_test_references_user(node)
                and _if_body_calls_scope_source(node)
            ):
                BLOCKING.append(
                    f"G-12 user 条件守卫调用作用域单源（fail-open 回潮）{rel}:{node.lineno}"
                    f"（须删除守卫改无条件调用，失败关闭由机制层保证，见 B-47 后续批次）"
                )


if (
    __name__ == "__main__"
):  # pragma: no cover - 独立调试入口（CI 经 check_duplicate_invariants.main）
    import argparse

    import check_duplicate_invariants as _g

    _parser = argparse.ArgumentParser(
        description="G-12 用户上下文失败关闭（独立调试入口）"
    )
    _parser.add_argument("--root", type=Path, default=None)
    _args = _parser.parse_args()
    _root = _args.root or Path(__file__).resolve().parent.parent
    _backend = _root / "asset_management_backend"
    _blocking_local: list[Any] = []
    set_scan_context(
        _root, _backend, _blocking_local, _g._iter_ast_trees, _g.G6_G7_EXEMPT
    )
    check_g12_user_context_fail_closed()
    for _item in _blocking_local:
        print(f"[BLOCK] {_item}")
    raise SystemExit(1 if _blocking_local else 0)
