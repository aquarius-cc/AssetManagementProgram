"""G-11 滞留「待拍板/待确认」指针拦截（BF-254，2026-12-25）——独立护栏模块。

【为何独立模块】BF-254 实施期 check_duplicate_invariants.py 增 G-11 后实测 524 逻辑行
> 500 上限（scripts/tests/test_scripts_length_guard.py 真仓断言），按实施前拍板预案抽离
本模块；check_duplicate_invariants.main() 仍为单一入口（import 调用，BLOCKING 聚合与
退出码语义不变，ci.yml 调用方式不变）。本模块自身同样受 ≤500 逻辑行约束。

背景: BF-237 口径①已拍板、BF-243/254 已裁定单价不入 OC-3 登记表，但多处文档/注释
仍滞留「[待确认](BF-237 待拍板)」——已关闭条目挂已决残余、源码注释与生效门控口径
不一致，误导后续 AI/审查按残余把单价加进 AUDIT_SENSITIVE_FIELD_MASKERS（破坏管理员
审计真实前后价格，且 masker 机制不匹配: 仅非空 str/跑在 _to_json_safe 前/不递归 list）。

扫法: .py+.md 全文（read_text 单源，非空不可解码 fail-closed 沿 G-0，不用只处理 .py
的 _source）；排除 scripts/ 目录——本护栏正则字面量与红测夹具自身含目标文本，防自命中
（目录级排除: 本模块位于 scripts/ 内亦天然不被自扫）。

豁免（方案 A 拍板 2026-12-24）: 「文件路径+内容锚」二元组，行级判定——行内含锚即豁免
该行全部命中（零行号依赖，锚须全仓路径内唯一）；另 BF-237 §一~§四段级豁免（H2 起 H3
「### 五、」止，防仅 H2 定位把 §五/§六 误纳）。锚即「已知失准登记」的机器可读形态，
登记处: complete-patterns A-76 失准登记行 + 活账本 BF-236 §四 + BF-243「残余闭环」。
"""

import re
from pathlib import Path
from typing import Any

from line_metrics import read_text

# ---- 扫描根与共享状态由 check_duplicate_invariants.main() 注入（DR-1 单源）----
ROOT: Path = Path(".")
BACKEND: Path = ROOT / "asset_management_backend"
FRONTEND: Path = ROOT / "vue-assetmanagement"
BLOCKING: list[str] = []


def set_scan_context(
    root: Path, backend: Path, frontend: Path, blocking: list[str]
) -> None:
    """由调用方（check_duplicate_invariants.main）注入扫描根与 BLOCKING 聚合列表。"""
    global ROOT, BACKEND, FRONTEND, BLOCKING
    ROOT, BACKEND, FRONTEND, BLOCKING = root, backend, frontend, blocking


G11_FORWARD_RE = re.compile(
    r"(?:单价|采购单价|asset_purchase_price|PURCHASE_PRICE_FIELDS|OC-3|脱敏登记表)"
    r"[^\n]{0,40}(?:\[待确认\]|待拍板|待产品拍板)"
)
G11_REVERSE_RE = re.compile(r"待确认[^\n]{0,12}脱敏登记表")
# ③/⑦ 同内容锚（活账本 BF-236 §四 与 complete-patterns A-76 关联行）——DR-1 单常量双路径
G11_SHARED_STALE_ANCHOR = "采购单价可见性，待产品拍板"
G11_LINE_EXEMPTS = (
    # BF-243 两处历史原文（订正追加后原句保留）
    ("docs/BugFixed/Bug修复活账本.md", "单价是否入 OC-3 表维持"),
    ("docs/BugFixed/Bug修复活账本.md", "OC-3 脱敏登记表 `[待确认]`"),
    # BF-236 §四 与 A-76 关联行（已知失准登记，同锚双路径）
    ("docs/BugFixed/Bug修复活账本.md", G11_SHARED_STALE_ANCHOR),
    ("Rules_Fiels/Duplicate_Codes/complete-patterns.md", G11_SHARED_STALE_ANCHOR),
    # 审查报告三处（:110/:112 处置行已追加、原文保留；:20 由 :23 BF-251 处置）
    ("docs/Review/资产管理系统全仓审查报告20261221.md", "单价是否属 OC-3 敏感项"),
    ("docs/Review/资产管理系统全仓审查报告20261221.md", "脱敏登记表覆盖面过窄"),
    (
        "docs/Review/资产管理系统全仓审查报告20261221.md",
        "`[待确认]`：`Rules_Fiels/backend-business-rules.md:179`",
    ),
    # 本批新登记元文本（BF-254 条目/G-11 设计行引用旧口径措辞与正则描述，属「描述护栏」
    # 而非滞留指针——首跑实扫 3 处自命中后如实扩锚，2026-12-25；锚取各行实际文本）
    (
        "docs/BugFixed/Bug修复活账本.md",
        "BF-243 残余「单价是否入 OC-3 脱敏登记表 [待确认]」闭环",
    ),
    ("docs/BugFixed/Bug修复活账本.md", "窄窗口反向式"),
    (
        "Rules_Fiels/Duplicate_Codes/complete-patterns.md",
        "check_g11_stale_pending_confirmation",
    ),
)
G11_SEGMENT_EXEMPTS = (
    ("docs/BugFixed/Bug修复活账本.md", "## BF-237", "### 五、拍板记录"),
)
G11_EXEMPT_DIRS = ("scripts",)


def _g11_segment_exempt_ranges(lines: list[str], rel: str) -> list[tuple[int, int]]:
    """段级豁免行号区间（1-based 闭区间）：H2 标题起、下一同级标题止；未命中返回空。"""
    ranges: list[tuple[int, int]] = []
    for path_rel, start_marker, end_marker in G11_SEGMENT_EXEMPTS:
        if rel != path_rel:
            continue
        start = next(
            (i for i, ln in enumerate(lines) if ln.startswith(start_marker)), None
        )
        if start is None:
            continue
        end = next(
            (
                i
                for i in range(start + 1, len(lines))
                if lines[i].startswith("## ") or lines[i].startswith(end_marker)
            ),
            len(lines),
        )
        ranges.append((start + 1, end))
    return ranges


def check_g11_stale_pending_confirmation() -> None:
    """G-11: 已拍板口径的文档/注释不得滞留「待拍板/待确认」指针（BF-254）。

    双正则: ①主题词有界窗口→待定词（覆盖 6 处实存变体）；②「待确认」窄窗口反向式→
    脱敏登记表（审查报告「（P2·待确认）脱敏登记表覆盖面过窄」词序专用，窗口 12 防误红）。
    豁免: G11_LINE_EXEMPTS 行级（行内含锚即豁免该行全部命中）+ G11_SEGMENT_EXEMPTS 段级。
    """
    scan_roots: tuple[Path, ...] = (
        ROOT / "docs",
        ROOT / "Rules_Fiels",
        BACKEND,
        FRONTEND,
    )
    for root in scan_roots:
        if not root.exists():
            continue
        paths: set[Path] = set(root.rglob("*.py")) | set(root.rglob("*.md"))
        if root == ROOT:
            paths |= set(ROOT.glob("*.py")) | set(ROOT.glob("*.md"))
        for path in sorted(paths):
            if any(part in G11_EXEMPT_DIRS for part in path.relative_to(ROOT).parts):
                continue
            rel = path.relative_to(ROOT).as_posix()
            if path.stat().st_size == 0:
                continue
            source = read_text(path)
            if not source:
                BLOCKING.append(
                    f"G-0 解码失败 {rel}（非空文件不可解码，fail-closed：G-11 不跳过）"
                )
                continue
            lines = source.splitlines()
            segment_ranges = _g11_segment_exempt_ranges(lines, rel)
            for lineno, line in enumerate(lines, start=1):
                if not (G11_FORWARD_RE.search(line) or G11_REVERSE_RE.search(line)):
                    continue
                if any(
                    seg_start <= lineno <= seg_end
                    for seg_start, seg_end in segment_ranges
                ):
                    continue
                if any(
                    anchor in line
                    for path_rel, anchor in G11_LINE_EXEMPTS
                    if path_rel == rel
                ):
                    continue
                BLOCKING.append(
                    f"G-11 已拍板口径滞留待拍板/待确认指针 {rel}:{lineno}（应订正为已拍板口径"
                    f"或登记已知失准并入 G11_LINE_EXEMPTS，见 BF-254/活账本 BF-243「残余闭环」）"
                )


if (
    __name__ == "__main__"
):  # pragma: no cover - 独立调试入口（CI 经 check_duplicate_invariants.main）
    import argparse

    _parser = argparse.ArgumentParser(description="G-11 滞留指针拦截（独立调试入口）")
    _parser.add_argument("--root", type=Path, default=None)
    _args = _parser.parse_args()
    _root = _args.root or Path(__file__).resolve().parent.parent
    _blocking_local: list[Any] = []
    set_scan_context(
        _root,
        _root / "asset_management_backend",
        _root / "vue-assetmanagement",
        _blocking_local,
    )
    check_g11_stale_pending_confirmation()
    for _item in _blocking_local:
        print(f"[BLOCK] {_item}")
    raise SystemExit(1 if _blocking_local else 0)
