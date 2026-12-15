# -*- coding: utf-8 -*-
"""前端规模回归护栏 (Frontend Size Regression Guard)

三条子规则，计数统一走 logical_line_count（与后端 BR-4 guard 的
logical_line_count 对齐：BR-4 为物理跨度行数 - 空行 - '#' 注释行；TS
对应去除块注释/行注释，因 TS 无 docstring）：

  FR-5 (.vue)：检查 src/**/*.vue 的 template+script 两段逻辑行之和是否超过 500。
       script 段匹配放宽为 '<script'（覆盖 <script setup> 与存量非 setup，防逃逸）；
       template 段计「非空且非纯 <!-- --> 行」。台账：
       Rules_Fiels/FR5_vue_ledger.md（断言规则与 FR-6 同型，超限未登记即红、
       台账条目已达标未移除即红）。

  FR-6 (composables)：检查 composables 目录下所有 use*.ts 文件逻辑行是否超过 200。
       台账（豁免登记表）为唯一事实来源：Rules_Fiels/FR6_composable_ledger.md
       断言规则：
         1. 扫描出的每个逻辑行 > 200 的 composable，必须已登记台账（未登记即红，防新增回潮）。
         2. 台账中的每个条目，当前逻辑行数必须仍 > 200（已拆分/删除未移除即红，防台账腐烂）。
         3. 台账条目登记的断言行数必须 > 200（数值手写非法即红）。

  FR-8 (stores)：检查 stores 目录下所有 *.ts 文件逻辑行是否超过 500（目录即边界，
       `__tests__` 除外；historic「非 use*.ts」前缀排除已废除——OP-06 收编，
       原口径误排除 userStore.ts 致 31/32 假绿盲区）。
       严格模式：超限即红，无台账豁免（当前全仓 stores 均 ≤500，无存量登记必需）。

  FR-M (slotProps 模式不变量，BF-225/P4-9)：检查 src/**/*.vue 中
       `v-model:*="slotProps.*"` 伪双向绑定——slotProps 为 SmartListContainer
       默认插槽的只读快照，v-model 回写无效，实际数据流靠 @current-change/
       @size-change/@search 三事件上行（DR-2 双通道）。命中即红（严格模式，
       无台账豁免）。匹配前剥离 HTML 注释块（<!-- ... -->）防注释内样例误伤；
       正则仅认 slotProps. 成员访问，`v-model:search="other.search"` 不命中。

  FR-N (R1 三态化语义护栏，BF-225 边界① / 批次 6-1 收口)：把 auth.ts 注释
       「认证链无 AbortSignal → canceled 分支不可达」从注释升级为可执行护栏
       （BF-228 关闭依据固化，零行为变化）。两条子规则：
       规则 1（源码锁，fail-closed）：stores/auth.ts 的 handleAuthFailure 函数体
       （strip_comments 同源括号深度配平提取，非 AST/非朴素计数）必须含
       classifyAuthFailure 且不含 isTransientError；锚点缺失 → BLOCKING（函数被
       改名/删除不得静默假绿）。函数体外 isTransientError 合法调用（auth.ts
       :227/:355 等）不受影响。
       规则 2（AbortSignal 禁令）：四具名文件（stores/auth.ts、router/guards.ts、
       utils/tokenRefresh.ts、api/request.ts）剥离注释后禁
       AbortController|AbortSignal|ERR_CANCELED——取消判定单一实现集中于
       utils/requestErrors（DR-1）。**不做目录扫描**（requestErrors.ts:22 与
       requestErrors.spec.ts 合法持有 ERR_CANCELED，目录扫描必双重误红）。
       缺文件语义（2×2 矩阵，FR-C 缺目录先例同构）：文件缺失 → WARN 跳过
       （fail-open，保既有 tmp_path 夹具）；文件存在但锚点缺失 → 规则 1
       BLOCKING（fail-closed）；文件存在且代码区命中 → 规则 2 BLOCKING。
       已知边界：字符串字面量含 AbortSignal 亦命中即红——四文件出现该字面量
       本身即违反 DR-1 单源，判红为正确行为（不加字符串剥离）。

逻辑行口径（FR-6 条文，FR-8/FR-5 script 段沿用）：逻辑行 = 物理行 - 空行 - 整行注释；
行注释 '//' 与块注释 '/* */' 起止行剔除；行内/行尾注释计入代码行；
字符串/模板串内的 '//' 与 '/*' 不视为注释。

退出码：
  0 = 全部通过
  1 = 护栏失败（任一断言命中）；--print 在 BLOCKING 非空时同样返回 1（fail-closed，LT-3 查数口径）

用法：
  python scripts/check_frontend_invariants.py            # 正常检查
  python scripts/check_frontend_invariants.py --print    # 打印全量计数(生成台账用)
"""

import argparse
import re
import sys
from pathlib import Path

from line_metrics import read_text  # M-17 收窄（B-31）：解码序单源（utf-8-sig 打头）

try:
    from cache_invariant import check_api_cache_invariants  # [批次4/G8] FR-C 子资源缓存护栏
except ImportError:  # 独立运行/路径未注入时降级跳过（不阻断 FR-5/6/8/M 主断言）
    check_api_cache_invariants = None  # type: ignore[assignment]

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
ROOT = DEFAULT_ROOT
SCOPE_DIR = ROOT / "vue-assetmanagement" / "src" / "composables"
STORE_SCOPE_DIR = ROOT / "vue-assetmanagement" / "src" / "stores"
VUE_SCOPE_DIR = ROOT / "vue-assetmanagement" / "src"
LEDGER = ROOT / "Rules_Fiels" / "FR6_composable_ledger.md"
VUE_LEDGER = ROOT / "Rules_Fiels" / "FR5_vue_ledger.md"

MAX_LINES = 200
STORE_MAX_LINES = 500
VUE_MAX_LINES = 500

BLOCKING = []
WARNINGS = []


def is_target(path: Path) -> bool:
    if path.suffix != ".ts" or not path.name.startswith("use"):
        return False
    parts = path.parts
    return not any(part == "__tests__" for part in parts)


def is_store_target(path: Path) -> bool:
    """FR-8 目录即边界（OP-06）：stores/ 下全部 .ts（__tests__ 除外）均计入。

    历史口径「非 use*.ts」曾以 ``startswith("use")`` 排除 composable 风格文件，
    实为误伤 ``userStore.ts``（"userStore" 以 "use" 开头）→ 31/32 假绿盲区，已收编。
    """
    if path.suffix != ".ts":
        return False
    parts = path.parts
    return not any(part == "__tests__" for part in parts)


def is_vue_target(path: Path) -> bool:
    """[M-34] FR-5 目标：src/**/*.vue（排除 __tests__）"""
    if path.suffix != ".vue":
        return False
    parts = path.parts
    return not any(part == "__tests__" for part in parts)


def iter_vue_files(scope_dir: Path):
    if not scope_dir.exists():
        WARNINGS.append(f"{scope_dir.as_posix()}: 扫描目录不存在")
        return
    for path in sorted(scope_dir.rglob("*.vue")):
        if is_vue_target(path):
            yield path


def extract_vue_sections(source: str):
    """[M-34] 提取顶层 <template>…</template> 与 <script…>…</script> 行段。

    template 支持嵌套（slot 具名模板），按标签深度取第一个顶层块；
    script 匹配放宽为 '<script'（同时覆盖 <script setup> 与存量非 setup，防逃逸）。
    返回 (template_lines, script_lines)。
    """
    template_lines: list[str] = []
    script_lines: list[str] = []
    section = None
    depth = 0
    for line in source.splitlines():
        stripped = line.strip()
        if section is None:
            if re.match(r"^<template(\s|>)", stripped):
                section, depth = "template", 1
                continue
            if re.match(r"^<script(\s|>|/)", stripped):
                section, depth = "script", 1
                continue
            continue
        if section == "template":
            opens = len(re.findall(r"<template(\s|>)", stripped))
            closes = len(re.findall(r"</template>", stripped))
            depth += opens - closes
            if depth <= 0:
                section = None
                continue
            template_lines.append(line)
        else:
            if "</script" in stripped:
                section = None
                continue
            script_lines.append(line)
    return template_lines, script_lines


def template_effective_lines(lines: list[str]) -> int:
    """[M-34] template 段口径：非空且非纯 <!-- --> 注释行（跨行注释块按行首判定）。"""
    count = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("<!--") and stripped.endswith("-->"):
            continue
        count += 1
    return count


def vue_logic_line_count(source: str) -> int:
    """[M-34] FR-5 口径：template 有效行 + script 逻辑行（logical_line_count）。"""
    template_lines, script_lines = extract_vue_sections(source)
    return template_effective_lines(template_lines) + logical_line_count("\n".join(script_lines))


# [BF-225/P4-9] FR-M：slotProps 伪双向绑定模式不变量。
# slotProps 为 SmartListContainer 默认插槽只读快照，v-model 回写无效（DR-2 双通道：
# 真实数据流靠 @current-change/@size-change/@search 三事件上行）。
VMODEL_SLOTPROPS_RE = re.compile(r"""v-model:[a-zA-Z-]+=["']\s*slotProps\.""")


def strip_html_comments(source: str) -> str:
    """剥离 HTML 注释块 <!-- ... -->（可跨行），防注释内样例误伤 FR-M 匹配。"""
    return re.sub(r"<!--.*?-->", "", source, flags=re.DOTALL)


def scan_vmodel_slotprops(scope_dir: Path) -> list[str]:
    """[BF-225/P4-9] FR-M：扫描 *.vue 中 v-model:*="slotProps.*" 命中，返回相对路径列表。

    与 iter_vue_files 同口径（排除 __tests__）；匹配前剥离 HTML 注释。
    """
    hits: list[str] = []
    if not scope_dir.exists():
        return hits
    for path in sorted(scope_dir.rglob("*.vue")):
        if not is_vue_target(path):
            continue
        source = strip_html_comments(read_text(path))
        if VMODEL_SLOTPROPS_RE.search(source):
            hits.append(path.relative_to(scope_dir).as_posix())
    return hits


def iter_composables(scope_dir: Path):
    if not scope_dir.exists():
        WARNINGS.append(f"{scope_dir.as_posix()}: 扫描目录不存在")
        return
    for path in sorted(scope_dir.rglob("use*.ts")):
        if is_target(path):
            yield path


def iter_stores(scope_dir: Path):
    if not scope_dir.exists():
        WARNINGS.append(f"{scope_dir.as_posix()}: 扫描目录不存在")
        return
    for path in sorted(scope_dir.rglob("*.ts")):
        if is_store_target(path):
            yield path


def _scan_in_str(line: str, i: int, state: dict) -> tuple[list[str], int]:
    """_scan_ts_line 延续态：字符串/模板串内字符（原样保留，转义跳两字符）。"""
    out: list[str] = []
    c = line[i]
    out.append(c)
    if c == "\\":
        if i + 1 < len(line):
            out.append(line[i + 1])
        return out, i + 2
    if c == state["in_str"]:
        state["in_str"] = None
    return out, i + 1


def _scan_in_block(line: str, i: int, state: dict) -> tuple[list[str], int]:
    """_scan_ts_line 延续态：块注释内字符（等长空格占位，'*/' 收尾）。"""
    out: list[str] = [" "]
    c = line[i]
    if c == "*" and i + 1 < len(line) and line[i + 1] == "/":
        state["in_block"] = False
        out.append(" ")
        return out, i + 2
    return out, i + 1


def _scan_ts_line(line: str, state: dict) -> tuple[str, bool, int]:
    """_scan_ts 字符级子循环：扫描单行，返回 (视图行, has_code, 行首深度)。

    state 携带跨行状态（in_block/in_str/depth），由 _scan_ts 初始化并逐行传递。
    口径：注释区等长空格占位；字符串内容原样保留；模板串不解析 ${...}；
    braces 仅计代码区花括号（字符串/注释段内跳过）。
    """
    out: list[str] = []
    has_code = False
    i = 0
    while i < len(line):
        c = line[i]
        if state["in_str"] is not None:
            seg, i = _scan_in_str(line, i, state)
            out.extend(seg)
            continue
        if state["in_block"]:
            seg, i = _scan_in_block(line, i, state)
            out.extend(seg)
            continue
        if c in ('"', "'", "`"):
            state["in_str"] = c
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < len(line) and line[i + 1] == "/":
            out.extend(" " * (len(line) - i))  # 行尾注释等长空格占位
            i = len(line)
            continue
        if c == "/" and i + 1 < len(line) and line[i + 1] == "*":
            state["in_block"] = True
            out.append("  ")
            i += 2
            continue
        if c == "{":
            state["depth"] += 1
        elif c == "}":
            state["depth"] -= 1
        out.append(c)
        if not c.isspace():
            has_code = True
        i += 1
    return "".join(out), has_code, state["depth"]


def _scan_ts(source: str):
    """TS 源字符级扫描单源（DR-1）：字符串/模板串/块注释/行注释状态机。

    产出行级结构（view/code_lines/braces/has_code_lines）供两个消费者共享：
    strip_comments（FR-6 计数 + FR-N 视图）与 brace_depths（FR-N 规则 1 配平）。
    同一状态机、单次遍历，杜绝双份注释剥离逻辑漂移。字符级口径见 _scan_ts_line。
    """
    view_lines: list[str] = []
    code_lines: list[str] = []
    braces: list[int] = []
    has_code_lines: list[bool] = []
    state = {"in_block": False, "in_str": None, "depth": 0}
    for line in source.splitlines():
        view_line, has_code, depth_start = _scan_ts_line(line, state)
        view_lines.append(view_line)
        if has_code:
            code_lines.append(line)
        has_code_lines.append(has_code)
        braces.append(depth_start)
    return view_lines, code_lines, braces, has_code_lines


def strip_comments(source: str) -> tuple[str, list[str]]:
    """FR-N 单源视图：注释区等长空格占位（索引稳定），字符串内容原样保留。

    返回 (view, code_lines)：
      view       — 剥离注释后的完整源码（保留全部行结构与索引，供 FR-N 规则 2
                  正则与规则 1 锚点定位；**非括号-safe 朴素计数视图**——字符串内
                  花括号仍保留，规则 1 须用 brace_depths 而非对 view 朴素计数）。
      code_lines — 仅 has_code 为真的代码行列表（FR-6 逻辑行口径；计数必须取本项，
                  误取 view 的 len() 即总行数，打穿 FR-5/6/8 阈值语义）。
    """
    view_lines, code_lines, _, _ = _scan_ts(source)
    return "\n".join(view_lines), code_lines


def brace_depths(source: str) -> list[int]:
    """FR-N 规则 1 配平数据源：每行行首代码区花括号深度（与 strip_comments 同源）。"""
    return _scan_ts(source)[2]


def logical_line_count(source: str) -> int:
    """FR-6 逻辑行口径：物理行 - 空行 - 整行注释。行内/行尾注释计入代码行。

    薄包装：计数与 strip_comments 的 code_lines 由同一段状态机产出（DR-1 单源）。
    """
    return len(strip_comments(source)[1])


# [BF-225 边界① / 批次 6-1 收口] FR-N：R1 三态化语义护栏（BF-228 关闭依据固化）。
# auth.ts:87-88「认证链无 AbortSignal → canceled 分支不可达」从注释升级为可执行
# 护栏。零行为变化：三守卫点（guards.ts:176/201/260）/isTransientError 布尔面/
# 四消费点（auth.ts:227/355、api/request.ts:192、tokenRefresh.ts:127/156）全不动。

FRN_AUTH_REL = "vue-assetmanagement/src/stores/auth.ts"
FRN_GUARDS_REL = "vue-assetmanagement/src/router/guards.ts"
FRN_TOKENREFRESH_REL = "vue-assetmanagement/src/utils/tokenRefresh.ts"
FRN_REQUEST_REL = "vue-assetmanagement/src/api/request.ts"
FRN_BANDED_FILES = (FRN_AUTH_REL, FRN_GUARDS_REL, FRN_TOKENREFRESH_REL, FRN_REQUEST_REL)
# 规则 2 禁令字面量。语义：取消判定单一实现集中于 utils/requestErrors（DR-1），
# 四文件禁字面量。不做目录扫描——requestErrors.ts:22 与 requestErrors.spec.ts
# 合法持有 ERR_CANCELED（分类测试构造取消错误必需），目录扫描必双重误红。
# 已知边界：字符串字面量含 AbortSignal 亦命中即红——四文件出现该字面量本身即
# 违反 DR-1 单源，判红为正确行为（不加字符串剥离，strip_comments 不引新分支）。
FRN_BAN_RE = re.compile(r"AbortController|AbortSignal|ERR_CANCELED")
FRN_HANDLE_ANCHOR = "function handleAuthFailure("


def _frn_slice_view_and_braces(view: str, braces: list[int]):
    """规则 1 前置：从视图定位 handleAuthFailure 锚点，返回 (函数体起始索引, 行首深度)。

    锚点缺失返回 None（调用方 BLOCKING，fail-closed——函数被改名/删除时源码锁
    不得静默失效假绿）。视图与 source 索引稳定一致（等长空格占位），锚点/切片
    与 braces 同坐标系。
    """
    idx = view.find(FRN_HANDLE_ANCHOR)
    if idx < 0:
        return None
    return idx, braces[view.count("\n", 0, idx)]


def _frn_ban_scan(root: Path, rel: str, blocking: list[str], warnings: list[str]) -> None:
    """规则 2：单文件 AbortSignal 禁令扫描（缺失→WARN，代码区命中→BLOCKING）。

    注释已剥离，JSDoc 内 AbortSignal 不误判（auth.ts:87 真实形态）。
    """
    path = root / rel
    if not path.exists():
        warnings.append(f"{rel}: FR-N 文件缺失（跳过，fail-open）")
        return
    source = read_text(path)
    if not source:
        return  # G-0 语义：空文件/不可解码已由 scan 侧处理，此处不重复
    view, _ = strip_comments(source)
    for m in FRN_BAN_RE.finditer(view):
        line_no = view.count("\n", 0, m.start()) + 1
        blocking.append(
            f"{rel}:{line_no}: AbortSignal 禁令命中（取消判定单源 requestErrors，"
            f"DR-1；BF-225 边界①：认证链禁接取消信号）"
        )


def _frn_source_lock(root: Path, blocking: list[str]) -> None:
    """规则 1：auth.ts 源码锁（函数体切片用 brace_depths 同源配平）。

    锚点缺失 → BLOCKING（fail-closed，防改名/删除静默假绿）；函数体须含
    classifyAuthFailure 且不含 isTransientError。文件缺失由规则 2 侧 WARN 覆盖。
    """
    auth_path = root / FRN_AUTH_REL
    if not auth_path.exists():
        return
    source = read_text(auth_path)
    if not source:
        return
    view, _ = strip_comments(source)
    located = _frn_slice_view_and_braces(view, brace_depths(source))
    if located is None:
        blocking.append(
            f"{FRN_AUTH_REL}: handleAuthFailure 锚点缺失（源码锁 fail-closed，"
            f"函数被改名/删除即静默失效，须同步升级本护栏）"
        )
        return
    start, depth0 = located
    # 括号深度配平提取函数体（字符串/注释段内花括号已在 tokenizer 跳过）
    depth = depth0
    end = None
    for i in range(start, len(view)):
        c = view[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == depth0:
                end = i + 1
                break
    if end is None:
        blocking.append(f"{FRN_AUTH_REL}: handleAuthFailure 函数体括号不配平")
        return
    body = view[start:end]
    if "classifyAuthFailure" not in body:
        blocking.append(
            f"{FRN_AUTH_REL}: handleAuthFailure 判定入口漂移"
            f"（缺 classifyAuthFailure，BF-228/6-1 三态化回潮）"
        )
    if "isTransientError" in body:
        blocking.append(
            f"{FRN_AUTH_REL}: handleAuthFailure 判定入口漂移"
            f"（含 isTransientError，须以 classifyAuthFailure 为唯一入口）"
        )


def check_frn(root: Path):
    """FR-N：R1 三态化语义护栏（规则 1 源码锁 + 规则 2 AbortSignal 禁令）。

    缺文件语义（2×2 矩阵，FR-C 缺目录先例同构）：
      文件缺失            → 规则 1/2 均跳过，WARN（fail-open，保既有 tmp_path 夹具）
      文件存在、锚点缺失  → 规则 1 BLOCKING（fail-closed，防改名/删除静默假绿）
      文件存在、代码区命中 → 规则 2 BLOCKING
    """
    blocking: list[str] = []
    warnings: list[str] = []
    for rel in FRN_BANDED_FILES:
        _frn_ban_scan(root, rel, blocking, warnings)
    _frn_source_lock(root, blocking)
    return blocking, warnings


def scan(scope_dir: Path, target_iter, counter=None):
    """扫描目录，返回 {posix_relpath: logical_count}（counter 缺省 TS 口径）"""
    if counter is None:
        counter = logical_line_count
    result = {}
    for path in target_iter(scope_dir):
        relative = path.relative_to(scope_dir).as_posix()
        # 【MA-26】G-0 fail-closed: 零字节豁免（合法空文件），非空不可解码 → BLOCKING 不跳过
        if path.stat().st_size == 0:
            continue
        source = read_text(path)
        if not source:
            BLOCKING.append(f"{relative}: 非空文件不可解码（G-0 fail-closed，不跳过）")
            continue
        result[relative] = counter(source)
    return result


LEDGER_ROW_RE = re.compile(r"^\|\s*[^|]+\|\s*([^|]+?)\s*\|\s*(\d+)\s*\|\s*[^|]+\|")


def read_ledger(path: Path, min_count: int = MAX_LINES):
    """解析台账，返回 {posix_relpath: int(断言行数)}（min_count 为登记合法性下限）"""
    entries = {}
    if not path.exists():
        WARNINGS.append(f"{path.as_posix()}: 台账文件不存在")
        return entries
    for line in read_text(path).splitlines():
        match = LEDGER_ROW_RE.match(line)
        if not match:
            continue
        relpath, count = match.groups()
        assert_count = int(count)
        if assert_count <= min_count:
            BLOCKING.append(
                f"台账条目非法: {relpath.strip()} 登记行数 {assert_count} <= {min_count}"
            )
            continue
        entries[relpath.strip().replace("\\", "/")] = assert_count
    return entries


def main(argv=None):
    global ROOT, SCOPE_DIR, STORE_SCOPE_DIR, VUE_SCOPE_DIR, LEDGER, VUE_LEDGER
    parser = argparse.ArgumentParser(description="前端规模回归护栏 (FR-5 .vue / FR-6 composables / FR-8 stores)")
    parser.add_argument("--print", action="store_true", help="打印全量逻辑行数(生成台账用)")
    parser.add_argument("--root", type=Path, default=None, help="扫描根目录(默认仓库根)")
    parser.add_argument("--ledger", type=Path, default=None, help="台账路径(默认 Rules_Fiels/FR6_composable_ledger.md)")
    parser.add_argument("--vue-ledger", type=Path, default=None, help="FR-5 台账路径(默认 Rules_Fiels/FR5_vue_ledger.md)")
    args = parser.parse_args(argv)

    BLOCKING.clear()
    WARNINGS.clear()
    ROOT = args.root if args.root is not None else DEFAULT_ROOT
    SCOPE_DIR = ROOT / "vue-assetmanagement" / "src" / "composables"
    STORE_SCOPE_DIR = ROOT / "vue-assetmanagement" / "src" / "stores"
    VUE_SCOPE_DIR = ROOT / "vue-assetmanagement" / "src"
    LEDGER = args.ledger if args.ledger is not None else ROOT / "Rules_Fiels" / "FR6_composable_ledger.md"
    VUE_LEDGER = args.vue_ledger if args.vue_ledger is not None else ROOT / "Rules_Fiels" / "FR5_vue_ledger.md"

    scanned = scan(SCOPE_DIR, iter_composables)
    scanned_stores = scan(STORE_SCOPE_DIR, iter_stores)
    # [M-34] FR-5 必须用 .vue 口径（template 有效行 + script 逻辑行），
    # 复用 scan 的 TS 口径会把 <template>/<script> 标签行一并计入（504−2=502 假超限）
    scanned_vue = scan(VUE_SCOPE_DIR, iter_vue_files, counter=vue_logic_line_count)

    if args.print:
        if BLOCKING:
            print("[FAIL] 扫描存在 fail-closed 阻断项（--print 输出不完整）:")
            for item in BLOCKING:
                print(f"  - {item}")
            return 1
        print("[composables] (FR-6, 红线 200)")
        for relpath, count in sorted(scanned.items(), key=lambda kv: (-kv[1], kv[0])):
            mark = "OVER" if count > MAX_LINES else "ok  "
            print(f"{mark}  {count:4d}  {relpath}")
        print("[stores] (FR-8, 红线 500)")
        for relpath, count in sorted(scanned_stores.items(), key=lambda kv: (-kv[1], kv[0])):
            mark = "OVER" if count > STORE_MAX_LINES else "ok  "
            print(f"{mark}  {count:4d}  {relpath}")
        print("[.vue] (FR-5, 红线 500)")
        for relpath, count in sorted(scanned_vue.items(), key=lambda kv: (-kv[1], kv[0])):
            mark = "OVER" if count > VUE_MAX_LINES else "ok  "
            print(f"{mark}  {count:4d}  {relpath}")
        return 0

    ledger = read_ledger(LEDGER)
    vue_ledger = read_ledger(VUE_LEDGER, min_count=VUE_MAX_LINES)

    over_limit = {r: c for r, c in scanned.items() if c > MAX_LINES}
    over_limit_stores = {r: c for r, c in scanned_stores.items() if c > STORE_MAX_LINES}
    over_limit_vue = {r: c for r, c in scanned_vue.items() if c > VUE_MAX_LINES}

    for relpath in sorted(over_limit):
        if relpath not in ledger:
            BLOCKING.append(f"未登记超限 Composable: {relpath} 逻辑行数 {over_limit[relpath]} > {MAX_LINES}")

    for relpath in sorted(ledger):
        if relpath not in over_limit:
            BLOCKING.append(f"台账含已达标条目(须移除/更新): {relpath}")

    for relpath in sorted(over_limit_stores):
        BLOCKING.append(f"超限 Store 文件(严格, 无台账豁免): {relpath} 逻辑行数 {over_limit_stores[relpath]} > {STORE_MAX_LINES}")

    # [M-34] FR-5：.vue 超限须登记 FR5_vue_ledger.md（未登记即红；已达标未移除即红）
    for relpath in sorted(over_limit_vue):
        if relpath not in vue_ledger:
            BLOCKING.append(f"未登记超限 .vue 文件: {relpath} 逻辑行数 {over_limit_vue[relpath]} > {VUE_MAX_LINES}")

    for relpath in sorted(vue_ledger):
        if relpath not in over_limit_vue:
            BLOCKING.append(f"FR-5 台账含已达标条目(须移除/更新): {relpath}")

    # [BF-225/P4-9] FR-M：slotProps 伪双向绑定模式不变量（严格，无台账豁免）
    vmodel_slotprops_hits = scan_vmodel_slotprops(VUE_SCOPE_DIR)
    for relpath in sorted(vmodel_slotprops_hits):
        BLOCKING.append(f"slotProps 伪双向绑定(改单向 :bind, BF-225/P4-9): {relpath}")

    # [批次4/G8] FR-C：子资源缓存失效静态护栏（薄接线，规则在 cache_invariant.py）
    fr_c_scanned = 0
    if check_api_cache_invariants is not None:
        fr_c_blocking, fr_c_warnings, fr_c_scanned = check_api_cache_invariants(ROOT)
        BLOCKING.extend(fr_c_blocking)
        WARNINGS.extend(fr_c_warnings)

    # [BF-225 边界① / 批次 6-1 收口] FR-N：R1 三态化语义护栏（规则在下方 check_frn）
    frn_blocking, frn_warnings = check_frn(ROOT)
    BLOCKING.extend(frn_blocking)
    WARNINGS.extend(frn_warnings)

    if BLOCKING:
        print("[FAIL] 前端规模护栏失败:")
        for item in BLOCKING:
            print(f"  - {item}")
        if WARNINGS:
            print("[WARN]")
            for item in WARNINGS:
                print(f"  - {item}")
        return 1

    print(
        f"[PASS] 前端规模护栏通过(FR-6 composables {len(scanned)} 文件 / {len(over_limit)} 超限已登记; "
        f"FR-8 stores {len(scanned_stores)} 文件 / {len(over_limit_stores)} 超限; "
        f"FR-5 .vue {len(scanned_vue)} 文件 / {len(over_limit_vue)} 超限已登记; "
        f"FR-M slotProps {len(vmodel_slotprops_hits)} 命中; "
        f"FR-C 缓存护栏 {fr_c_scanned}/7 子资源模块; "
        f"FR-N 语义护栏 {len(FRN_BANDED_FILES) + 1} 文件 / {len(frn_blocking)} 命中)"
    )
    if WARNINGS:
        print("[WARN]")
        for item in WARNINGS:
            print(f"  - {item}")
    return 0


if __name__ == "__main__":
    sys.exit(main())