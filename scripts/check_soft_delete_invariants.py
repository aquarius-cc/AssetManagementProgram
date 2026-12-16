# -*- coding: utf-8 -*-
"""软删写集封闭不变量护栏 (Soft-Delete Write-Set Invariant Guard, D-16/W-3)

把 BaseModel.delete() 的软删写集从「触发时人工扩展的技术债」固化为
「必须封闭的写集不变量」：单一常量真源 + is_active 显式红线 + 覆写探测。

规则（fail-closed，G-0 口径复用 line_metrics 单源，DR-1）：
  A1 封闭性   SOFT_DELETE_UPDATE_FIELDS 常量恰好定义一次，且值恰为
              ("is_deleted", "updated_at") 二元组。红消息：缺失/定义次数≠1/值≠二元组。
  A2 显式红线 常量缺失或歧义（重复定义）时同判红（与 A1 消息区分，消除
              「同跑 A1 红 A2 绿」歧义信号）；值含 "is_active" 判红。
  B 单一真源  AST 限定匹配 save() 调用中 update_fields= 关键字实参的
              字面量列表/元组含 "is_deleted" 即红（必须引用常量）。
              白名单 = 排除常量定义节点（结构判定，禁行号白名单——防实现者
              误加行号豁免放过真实回潮）。
  C 正交红线  "is_active" 与 "is_deleted" 同处任一 update_fields 字面量即红
              （is_active 为独立业务开关，与软删语义正交）。
  D 覆写探测  直接继承 BaseModel 的类自定义 delete() 即红（确需覆写须走
              §5.2 审批 + 豁免登记）。能力边界：静态 AST 只覆盖「直接继承
              BaseModel 的基类名」识别（当前 21 个具体子类全为直接继承）；
              间接/多级子类由 T6 运行时枚举守卫（core/tests/test_soft_delete_write_set.py
              apps.get_models()）兜底。
  G-0         零字节合法跳过；非空 ∧ 解码失败 / SyntaxError → BLOCKING，
              禁静默跳过（B-31 家族口径，不开第五个口）。

扫描域：asset_management_backend/**/*.py，排除 tests/ 与 migrations/
（复用 line_metrics.iter_py_files + is_migration + is_test）。

退出码：
  0 = 全部通过
  1 = 护栏失败（任一规则命中）

用法：
  python scripts/check_soft_delete_invariants.py            # 正常检查
  python scripts/check_soft_delete_invariants.py --root <仓库根>   # 夹具注入
"""

import argparse
import ast
import sys
from pathlib import Path

from line_metrics import (
    is_migration,
    is_test,
    iter_py_files,
    parse_module,
    read_text,
)

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
ROOT = DEFAULT_ROOT
BACKEND = ROOT / "asset_management_backend"

CONST_NAME = "SOFT_DELETE_UPDATE_FIELDS"
# 封闭写集唯一合法值：墓碑标记 + 时间戳（updated_at 为 auto_now，传 update_fields
# 时不自动入写集，必须显式保留——Django 语义约束）。
CANONICAL_VALUE = ("is_deleted", "updated_at")
FORBIDDEN_FIELD = "is_active"

BLOCKING = []


def _const_definition_nodes(tree: ast.Module):
    """收集常量定义节点：模块级赋值 RHS 为字面量元组/列表的 Assign/AnnAssign。

    返回 (节点列表, 值元组或 None)。值非字面量（如拼接/函数调用）时值为 None，
    由 A1 判「值≠二元组」红——结构判定，不依赖行号。
    """
    nodes = []
    values = []
    for node in tree.body:  # 仅模块级（顶层），防函数内同名局部量误判
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            targets = [node.target]
        for target in targets:
            if isinstance(target, ast.Name) and target.id == CONST_NAME:
                nodes.append(node)
                values.append(_literal_tuple(node.value))
    return nodes, values


def _literal_tuple(node):
    """字面量元组/列表 → tuple[str]；非字面量或含非字符串元素 → None。"""
    if isinstance(node, (ast.Tuple, ast.List)):
        items = []
        for elt in node.elts:
            if not isinstance(elt, ast.Constant) or not isinstance(elt.value, str):
                return None
            items.append(elt.value)
        return tuple(items)
    return None


def _update_fields_literal(call: ast.Call):
    """save() 调用中 update_fields= 关键字实参的字面量元组/列表 → tuple[str]，否则 None。"""
    if not (isinstance(call.func, ast.Attribute) and call.func.attr == "save"):
        return None
    for kw in call.keywords:
        if kw.arg == "update_fields":
            return _literal_tuple(kw.value)
    return None


def scan():
    """扫描后端全量 production .py，执行 A1/A2/B/C/D/G-0。"""
    const_nodes = []
    const_values = []
    const_paths = []
    for path in iter_py_files(BACKEND):
        if is_migration(path) or is_test(path):
            continue
        relative = path.relative_to(BACKEND).as_posix()
        # 【G-0 fail-closed】零字节豁免（合法空文件）；非空不可解码 → BLOCKING 不跳过
        if path.stat().st_size == 0:
            continue
        source = read_text(path)
        if not source:
            BLOCKING.append(f"{relative}: 非空文件不可解码（G-0 fail-closed，不跳过）")
            continue
        try:
            tree = parse_module(source)
        except SyntaxError as exc:
            BLOCKING.append(f"{relative}: SyntaxError（G-0 fail-closed，不跳过）:line {exc.lineno}")
            continue

        # A1/A2：常量定义探测（结构判定）
        nodes, values = _const_definition_nodes(tree)
        if nodes:
            const_nodes.extend(nodes)
            const_values.extend(values)
            const_paths.append((relative, nodes[0].lineno))

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                # B/C：save(update_fields=[字面量]) 探测（结构性白名单：常量定义节点在
                # 模块级 body 单独探测，天然不进本分支；禁行号白名单）
                fields = _update_fields_literal(node)
                if fields is not None:
                    if FORBIDDEN_FIELD in fields or "is_deleted" in fields:
                        if FORBIDDEN_FIELD in fields and "is_deleted" in fields:
                            BLOCKING.append(
                                f"{relative}:{node.lineno}: 规则C 正交红线——"
                                f"{FORBIDDEN_FIELD} 与 is_deleted 同处 update_fields"
                            )
                        else:
                            BLOCKING.append(
                                f"{relative}:{node.lineno}: 规则B 字面量写集回潮——"
                                f"save(update_fields=...) 含软删字段字面量，必须引用常量 {CONST_NAME}"
                            )
            elif isinstance(node, ast.ClassDef):
                # D：覆写探测（直接继承 BaseModel 的类内自定义 delete）。
                # 能力边界：仅识别直接基类名 BaseModel（ast.Name）；间接/多级子类
                # 由 T6 运行时枚举守卫兜底（见模块 docstring）。
                for base in node.bases:
                    if isinstance(base, ast.Name) and base.id == "BaseModel":
                        for item in node.body:
                            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == "delete":
                                BLOCKING.append(
                                    f"{relative}:{item.lineno}: 规则D 覆写探测——"
                                    f"{node.name} 直接继承 BaseModel 却自定义 delete()，"
                                    f"须走 §5.2 审批 + 豁免登记（间接子类由 T6 运行时枚举兜底）"
                                )

    # A1：常量恰好定义一次且值恰为二元组
    if len(const_nodes) != 1:
        where = "、".join(f"{p}:{ln}" for p, ln in const_paths) if const_paths else "无"
        BLOCKING.append(
            f"规则A1 封闭性——常量 {CONST_NAME} 定义次数 {len(const_nodes)} ≠ 1"
            f"（定义位置：{where}）；封闭写集必须单源定义"
        )
    else:
        value = const_values[0]
        if value != CANONICAL_VALUE:
            BLOCKING.append(
                f"规则A1 封闭性——常量 {CONST_NAME} 值 {value!r} ≠ 封闭二元组 "
                f"{CANONICAL_VALUE!r}（写集封闭，扩写须走 §5.2 审批并同步测试/护栏/账本）"
            )

    # A2：fail-closed——缺失或歧义同判红（与 A1 消息区分）；值含 is_active 判红
    if len(const_nodes) != 1:
        BLOCKING.append(
            f"规则A2 显式红线——常量 {CONST_NAME} 缺失或歧义（定义 {len(const_nodes)} 次），"
            f"fail-closed 判红：{FORBIDDEN_FIELD} 红线无法在无常量真源时验证"
        )
    elif const_values[0] is not None and FORBIDDEN_FIELD in const_values[0]:
        BLOCKING.append(
            f"规则A2 显式红线——常量 {CONST_NAME} 值含 {FORBIDDEN_FIELD!r}"
            f"（is_active 为独立业务开关，与软删语义正交，永久禁入写集）"
        )

    return const_nodes


def main(argv=None) -> int:
    global ROOT, BACKEND
    parser = argparse.ArgumentParser(description="软删写集封闭不变量护栏（D-16/W-3）")
    parser.add_argument("--root", type=Path, default=None, help="扫描根目录(默认仓库根)")
    args = parser.parse_args(argv)

    BLOCKING.clear()
    ROOT = args.root if args.root is not None else DEFAULT_ROOT
    BACKEND = ROOT / "asset_management_backend"

    if not BACKEND.is_dir():
        BLOCKING.append(f"扫描域缺失: {BACKEND.as_posix()}（--root 指向的仓库根下无 asset_management_backend）")

    if not BLOCKING:
        scan()

    if BLOCKING:
        print("[FAIL] 软删写集封闭不变量护栏失败:")
        for item in BLOCKING:
            print(f"  - {item}")
        return 1

    print(f"[PASS] 软删写集封闭不变量护栏通过（常量 {CONST_NAME} 单源定义，"
          f"写集恰为 {CANONICAL_VALUE!r}，无字面量回潮，无未审批覆写）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
