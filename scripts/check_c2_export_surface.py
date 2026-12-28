# -*- coding: utf-8 -*-
"""C-2 前端导出面回潮拦截（G-3 扩展，BF-269）——独立护栏模块。

【为何独立模块】主脚本 check_duplicate_invariants.py 实测 462 逻辑行（余量 38 行，
scripts/tests/test_scripts_length_guard.py 上限 500），不够本检查所需约 25-35 行，
故按 check_stale_pending.py（G-11，BF-254）与 check_user_context.py（G-12，B-47）
先例**预判性抽离**本模块；check_duplicate_invariants.main() 仍为单一入口（import
调用，BLOCKING 聚合与退出码语义不变，ci.yml 调用方式不变）。本模块自身同样受
≤500 逻辑行约束。注：「524>500 触限」为 G-11 批次的历史事实，非本批实测。

背景: C-2（complete-patterns.md）前端侧 2026-12-24 已收口（方案 A「消别名 + 删冗余
导出」，commit aa89e0f）——OUTASSET_STATUS_MAP 别名、getOutAssetStatusText/
getOutAssetStatusTagType、OutAssetCurrentStatus re-export 与 StatusTag 的 outasset
mapType 分支均已删除，出库资产状态渲染统一走 ASSET_STATUS_MAP 8 态单源。本护栏锁死
上述导出面与分支的回潮，防「双域命名」语义污染复发（真正合并出库单状态与资产状态
会污染语义，C-2 判定）。

扫法: vue-assetmanagement/src 下 *.ts + *.vue（read_text 单源，非空不可解码 fail-closed
沿 G-0）；仅排除 __tests__（测试夹具不受生产导出面约束，且历史留痕注释集中于该处）。
**不复用 check_duplicate_invariants.G3_SCAN_EXEMPT**——该豁免集含 statusMapping.ts 与
Format.ts，恰是本检查最需盯防的回潮面，复用即假绿。

注释跳过: // 行注释 + /* */ 与 <!-- --> 成对状态机。仅按行首标记跳过不足以覆盖
块注释体（如 StatusTag.vue:1-13 的 HTML 头注释内部行不以 <!-- 开头），故用状态机；
防未来在注释里提及符号名触发假红（真仓 outasset.ts:50 JSDoc 即此类留痕）。
"""

import re
from pathlib import Path
from typing import Any

from line_metrics import read_text

# ---- 扫描根与共享状态由 check_duplicate_invariants.main() 注入（DR-1 单源）----
ROOT: Path = Path(".")
FRONTEND: Path = ROOT / "vue-assetmanagement"
BLOCKING: list[str] = []


def set_scan_context(root: Path, frontend: Path, blocking: list[str]) -> None:
    """由调用方（check_duplicate_invariants.main）注入扫描根与 BLOCKING 聚合列表。"""
    global ROOT, FRONTEND, BLOCKING
    ROOT, FRONTEND, BLOCKING = root, frontend, blocking


# C-2 收口后不得回潮的四个导出符号（账本 :887-889 销项段逐条对应）
C2_FORBIDDEN_EXPORTS = (
    "OUTASSET_STATUS_MAP",
    "OutAssetCurrentStatus",
    "getOutAssetStatusText",
    "getOutAssetStatusTagType",
)

# 行首锚定的 export 声明（const/let/var/type/interface/enum/function/class + 四符号）
C2_EXPORT_DECL_RE = re.compile(
    r"^\s*export\s+(?:const|let|var|type|interface|enum|function|class)\s+"
    r"(?:" + "|".join(C2_FORBIDDEN_EXPORTS) + r")\b"
)
# 别名 re-export 形态：export { X as OutAssetCurrentStatus }（OP-14 历史形态）
C2_REEXPORT_RE = re.compile(
    r"^\s*export\s*\{[^}]*\bas\s+OutAssetCurrentStatus\b"
)
# StatusTag.vue 已删的 mapType 分支字面量（:36 联合类型与 :41-47 MAP_SELECTOR 均无）
C2_STATUS_TAG_BRANCH_RE = re.compile(r"['\"]outasset['\"]")
# 块注释起止（// 行注释与状态机标记独立判定，不入本组）
C2_BLOCK_OPEN_RE = re.compile(r"/\*|<!--")
C2_BLOCK_CLOSE_RE = re.compile(r"\*/|-->")


def _iter_code_lines(text: str):
    """产出 (lineno, line)：跳过 // 行注释与 /* */、<!-- --> 块注释体（状态机）。"""
    in_block = False
    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.lstrip()
        if in_block:
            if C2_BLOCK_CLOSE_RE.search(line):
                in_block = False
            continue
        if stripped.startswith("//"):
            continue
        if C2_BLOCK_OPEN_RE.search(line):
            # 同行即闭合（如 /* x */）则不进入块状态；未闭合则后续行皆注释体
            if not C2_BLOCK_CLOSE_RE.search(line):
                in_block = True
            continue
        yield lineno, line


def check_c2_export_surface_absent() -> None:
    """C-2 导出面不回潮（G-3 扩展）：四符号 export/re-export 与 outasset 分支零容忍。

    容缺早退：FRONTEND/src 不存在即直接返回（沿 check_duplicate_invariants 的
    _check_g3_inline_maps 既有语义——夹具最小化兼容，真仓恒在场），避免只写后端
    夹具的既有用例与本检查耦合。
    """
    src = FRONTEND / "src"
    if not src.exists():
        return
    for path in sorted(list(src.rglob("*.ts")) + list(src.rglob("*.vue"))):
        if "__tests__" in path.parts:
            continue
        rel = path.relative_to(ROOT).as_posix()
        # 零字节合法跳过（沿 check_duplicate_invariants._source 语义）：read_text
        # 对零字节与解码失败同返空串，须以 st_size 区分，否则误判 G-0 假红
        if path.stat().st_size == 0:
            continue
        text = read_text(path)
        if not text:
            BLOCKING.append(
                f"G-0 解码失败 {rel}（非空文件不可解码，fail-closed：C-2 检查不跳过）"
            )
            continue
        is_status_tag = path.name == "StatusTag.vue"
        for lineno, line in _iter_code_lines(text):
            hit = None
            if C2_EXPORT_DECL_RE.match(line) or C2_REEXPORT_RE.match(line):
                hit = "export 声明/re-export"
            elif is_status_tag and C2_STATUS_TAG_BRANCH_RE.search(line):
                hit = "mapType outasset 分支"
            if hit:
                BLOCKING.append(
                    f"G-3 导出面回潮 {rel}:{lineno}（{hit}；C-2 已收口于 2026-12-24，"
                    f"出库资产状态统一走 ASSET_STATUS_MAP 8 态单源，见活账本 BF-269）"
                )


if (
    __name__ == "__main__"
):  # pragma: no cover - 独立调试入口（CI 经 check_duplicate_invariants.main）
    import argparse

    _parser = argparse.ArgumentParser(description="C-2 导出面回潮拦截（独立调试入口）")
    _parser.add_argument("--root", type=Path, default=None)
    _args = _parser.parse_args()
    _root = _args.root or Path(__file__).resolve().parent.parent
    _blocking_local: list[Any] = []
    set_scan_context(_root, _root / "vue-assetmanagement", _blocking_local)
    check_c2_export_surface_absent()
    for _item in _blocking_local:
        print(f"[BLOCK] {_item}")
    raise SystemExit(1 if _blocking_local else 0)