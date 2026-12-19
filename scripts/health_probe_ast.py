# -*- coding: utf-8 -*-
"""[BF-233] health_probe.py probe_database 事务包裹静态守卫（纯函数库，DR-1 单实现）。

判定：probe_database 内每个 ``set_config`` 的 cursor.execute 调用须满足——
  1. 沿 parent 链至少有一个 With 祖先，其 items 含 ``transaction.atomic`` 调用；
  2. 与 ``SELECT 1`` 的 execute 共享同一最近 With 祖先（修复后 = connection.cursor() 层）。
形态无关：atomic 外 cursor 内、cursor 外 atomic 内两种嵌套均通过（护栏目的是防
「atomic 被摘除」回潮，非风格强制）。

消费方（双，判定逻辑零复制）：
  - asset_management_backend/core/tests/test_health_ready.py（后端静态用例 + 红夹具）
  - scripts/tests/test_health_probe_ast_guard.py（红夹具 + 真仓绿锚）

非 check_* 守卫族：本模块是纯函数库（无 main()/CLI），供测试方 import 消费；
check_* 前缀语义为「独立可执行 CI 护栏」（对齐 check_deploy_invariants.py 范式）。
"""

from __future__ import annotations

import ast
from typing import List, Optional


def _build_parent_map(tree: ast.AST) -> dict:
    """自建 parent map（ast.walk 无 parent 指针）。"""
    parents: dict = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
    return parents


def _ancestor_with_nodes(node: ast.AST, parents: dict) -> List[ast.With]:
    """沿 parent 链向上收集全部 With 祖先（自近及远）。"""
    chain: List[ast.With] = []
    current = parents.get(id(node))
    while current is not None:
        if isinstance(current, ast.With):
            chain.append(current)
        current = parents.get(id(current))
    return chain


def _with_has_atomic(with_node: ast.With) -> bool:
    """With 节点的 items 中是否含 transaction.atomic 调用。"""
    for item in with_node.items:
        ctx = item.context_expr
        if isinstance(ctx, ast.Call):
            func = ctx.func
            # transaction.atomic() → Attribute(value=Name('transaction'), attr='atomic')
            if isinstance(func, ast.Attribute) and func.attr == "atomic":
                if isinstance(func.value, ast.Name) and func.value.id == "transaction":
                    return True
    return False


def _nearest_with(node: ast.AST, parents: dict) -> Optional[ast.With]:
    """最近的 With 祖先（自近及远第一个）。"""
    chain = _ancestor_with_nodes(node, parents)
    return chain[0] if chain else None


def _is_set_config_execute(node: ast.AST) -> bool:
    """节点是否为 SQL 含 set_config 的 cursor.execute 调用。"""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if not isinstance(func, ast.Attribute) or func.attr != "execute":
        return False
    if not node.args:
        return False
    first = node.args[0]
    # SQL 字面量（str 常量）含 set_config
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return "set_config" in first.value
    return False


def _is_select1_execute(node: ast.AST) -> bool:
    """节点是否为 ``SELECT 1`` 的 cursor.execute 调用。"""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if not isinstance(func, ast.Attribute) or func.attr != "execute":
        return False
    if not node.args:
        return False
    first = node.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return first.value.strip() == "SELECT 1"
    return False


def find_set_config_atomic_violations(source: str) -> List[str]:
    """对 source 文本跑祖先链谓词，返回违例描述列表（空 = 合规）。

    每个 set_config execute 须：① 有含 transaction.atomic 的 With 祖先；
    ② 与 SELECT 1 共享同一最近 With 祖先。函数内所有 set_config 调用都要满足。
    """
    violations: List[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [f"SyntaxError: {exc.lineno} {exc.msg}"]

    parents = _build_parent_map(tree)

    # 收集所有 set_config execute 与 SELECT 1 execute 节点
    set_config_nodes: List[ast.Call] = []
    select1_nodes: List[ast.Call] = []
    for node in ast.walk(tree):
        if _is_set_config_execute(node):
            set_config_nodes.append(node)
        if _is_select1_execute(node):
            select1_nodes.append(node)

    if not set_config_nodes:
        # 无 set_config 调用（如 SQLite-only 代码路径）——谓词不适用，零违例
        return violations

    # SELECT 1 的最近 With 祖先集合（用于条件②：共享同一最近 With）
    select1_nearest_withs = set()
    for s1 in select1_nodes:
        nw = _nearest_with(s1, parents)
        if nw is not None:
            select1_nearest_withs.add(id(nw))

    for sc in set_config_nodes:
        lineno = getattr(sc, "lineno", "?")
        # 条件①：至少一个 With 祖先含 transaction.atomic
        with_chain = _ancestor_with_nodes(sc, parents)
        has_atomic_ancestor = any(_with_has_atomic(w) for w in with_chain)
        if not has_atomic_ancestor:
            violations.append(
                f"line {lineno}: set_config execute 无 transaction.atomic With 祖先"
                f"（is_local=true 在 autocommit 下保护不到该语句——BF-233 缺口形态）"
            )
            continue

        # 条件②：与 SELECT 1 共享同一最近 With 祖先
        sc_nearest = _nearest_with(sc, parents)
        if sc_nearest is not None and select1_nearest_withs:
            if id(sc_nearest) not in select1_nearest_withs:
                violations.append(
                    f"line {lineno}: set_config execute 与 SELECT 1 不共享同一最近 With 祖先"
                    f"（两条语句不在同一 cursor 上下文——事务包裹形态异常）"
                )

    return violations