# -*- coding: utf-8 -*-
"""[批次4/G8] 子资源缓存失效静态护栏（FR-C 规则族，invalidateByRoot 面）

内核事实来源：vue-assetmanagement/src/api/assetCache.ts（DR-1 单一实现）。
本脚本只做静态文本断言，不 import 前端代码；由 check_frontend_invariants.py
的 main() 薄接线调用，违规写入其 BLOCKING（退出码 1）。

七条子规则（FR-C1~C6，C2 拆 a/b 两形态）：
  FR-C1 单核：invalidateByRoot 必须以 `function invalidateByRoot(` 私有声明；
        禁止 `export function invalidateByRoot` 或 `export { ... }` 导出。
  FR-C2a 入口唯一：8 个业务模块内禁止直接出现 `clearCacheByPattern(`
        （A-55 fire-and-forget 复发形态；真仓仅内核 assetCache.ts 白名单命中）。
  FR-C2b A-55 精确形态：禁止 `const X = (await )?unwrapResponse(` 且同一
        `export const xxxAPI = { ... }` 对象体内还出现 `invalidate…(` 调用
        （写后失效必须走 writeThenInvalidate 时序内核；纯读路径/豁免 update
        的 unwrapResponse 赋值合法放行——foundAsset.ts:28/32/53/78、
        asset.ts:349 timeline GET 实测放行）。
  FR-C3 完整性：7 个子资源模块每个至少 2 次 `invalidateSubResourceCache(`
        （单删 + 批删）。
  FR-C4 根字面量：每模块携带 assetCache.ts 登记的精确根串（拼错即红）。
  FR-C5 形状：damaged 批删必须无第二参数（宽失效，ids 为资产 recordcode
        非同源）；其余 6 个批删必须带 codes 实参。
  FR-C6 配对：recycleAsset/outAsset/damagedAsset 各至少 2 次
        `invalidateAssetCache(`（防重构删掉资产侧配对失效）。

存在性门控（照 check_frontend_invariants.py iter_vue_files 范式）：
扫描不到 src/api/ 或业务模块为 0 → WARNINGS 跳过，不写 BLOCKING
（test_frontend_invariants.py 既有 _run 夹具只造 .vue 文件，src/api 不存在；
不门控则既有夹具集体变红）。

退出码约定：
  check_api_cache_invariants(root) -> (blocking, warnings, scanned_count)
  由调用方（check_frontend_invariants.main）并入 BLOCKING/WARNINGS 汇总。

用法（独立诊断）：
  python scripts/cache_invariant.py            # 打印命中清单
"""

import re
from pathlib import Path

# 7 个子资源模块 → (FR-C4 精确根串, FR-C6 是否要求资产侧配对)
SUBRESOURCE_MODULES: dict[str, tuple[str, bool]] = {
    "brokenAsset.ts": ("/assets/broken-assets/", False),
    "lostAsset.ts": ("/assets/lost-assets/", False),
    "foundAsset.ts": ("/assets/found-assets/", False),
    "repairAsset.ts": ("/assets/repair-assets/", False),
    "recycleAsset.ts": ("/assets/recycle-assets/", True),
    "outAsset.ts": ("/assets/out-assets/", True),
    "damagedAsset.ts": ("/assets/damaged-assets/", True),
}

# FR-C5：damaged 批删宽失效（无第二参）；其余 6 模块批删带 codes
WIDE_INVALIDATE_MODULE = "damagedAsset.ts"

# 8 个业务模块扫描面（FR-C2a 禁直调 clearCacheByPattern 的范围）
BUSINESS_MODULES = tuple(SUBRESOURCE_MODULES.keys()) + ("asset.ts",)

# FR-C2b：A-55 形态赋值（const/let/var X = (await )?unwrapResponse(）
_A55_ASSIGN_RE = re.compile(r"\b(?:const|let|var)\s+\w+\s*=\s*(?:await\s+)?unwrapResponse\s*\(")
# FR-C2b：函数体内失效调用（invalidate…( 任意薄壳/内核名）
_INVALIDATE_CALL_RE = re.compile(r"\binvalidate[A-Za-z0-9_]*\s*\(")
# export const xxxAPI = { ... } 对象体边界（用于 C2b 同体窗口判定）
_API_OBJECT_START_RE = re.compile(r"export\s+const\s+(\w+)\s*(?::[^=]+)?=\s*\{")
# 箭头函数方法载体（C2b 窗口第二载体）：
#   `  name: async (params): Promise<T> => {` 或 `  name: (params) => {`
# 行首缩进 + 标识符 + 可选 async + 参数表 + 返回类型 + => {
_ARROW_METHOD_RE = re.compile(
    r"^\s*(\w+)\s*:\s*(?:async\s+)?\([^)]*\)\s*:\s*[^=]+?=>\s*\{", re.MULTILINE
)
# FR-C1：私有声明与导出形态
_PRIVATE_KERNEL_RE = re.compile(r"^function\s+invalidateByRoot\s*\(", re.MULTILINE)
_EXPORTED_KERNEL_RE = re.compile(r"^export\s+function\s+invalidateByRoot\s*\(", re.MULTILINE)
_EXPORT_LIST_RE = re.compile(r"export\s*\{[^}]*\binvalidateByRoot\b[^}]*\}", re.MULTILINE | re.DOTALL)


def _strip_comments(source: str) -> str:
    """剥离块注释 /* */ 与整行注释 //（字符串内 '//' 不严格处理——护栏只防
    真实调用复发；命中行号仅用于诊断输出）。"""
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.DOTALL)
    source = re.sub(r"^\s*//.*$", "", source, flags=re.MULTILINE)
    return source


def _method_spans(source: str) -> list[tuple[int, int]]:
    """返回箭头函数方法 `name: (params): T => { ... }` 的 (start, end) 区间。

    C2b 同体窗口唯一载体（实测订正：真仓 A-55 形态与合法 timeline 读路径都存在于
    箭头函数方法内；对象级窗口会把 assetAPI 整对象误判为同体——asset.ts:349
    timeline GET 无失效调用须放行，故窗口必须收窄到方法级）。
    """
    spans: list[tuple[int, int]] = []
    for match in _ARROW_METHOD_RE.finditer(source):
        depth = 0
        idx = match.end() - 1  # 指向 '{'
        for pos in range(idx, len(source)):
            ch = source[pos]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    spans.append((match.start(), pos))
                    break
    return spans


def _has_invalidate_in_span(source: str, spans: list[tuple[int, int]], offset: int) -> bool:
    """A-55 赋值偏移是否落在某箭头函数方法体内，且该体内含 invalidate…( 调用"""
    for start, end in spans:
        if start <= offset < end:
            body = source[start : end + 1]
            return bool(_INVALIDATE_CALL_RE.search(body))
    return False


def check_api_cache_invariants(root: Path) -> tuple[list[str], list[str], int]:
    """执行 FR-C1~C6；返回 (blocking, warnings, 扫描到的子资源模块数)。

    门控：src/api/ 不存在或业务模块为 0 → warnings 跳过（不写 blocking）。
    """
    blocking: list[str] = []
    warnings: list[str] = []
    api_dir = root / "vue-assetmanagement" / "src" / "api"

    # ---- 存在性门控 ----
    if not api_dir.exists():
        warnings.append(f"{(root / 'vue-assetmanagement' / 'src').as_posix()}/api: 扫描目录不存在，FR-C 跳过")
        return blocking, warnings, 0
    business_present = [name for name in BUSINESS_MODULES if (api_dir / name).exists()]
    if not business_present:
        warnings.append(f"{api_dir.as_posix()}: 业务模块为 0，FR-C 跳过")
        return blocking, warnings, 0

    # ---- 读取内核与业务模块源码（剥注释后断言）----
    kernel_path = api_dir / "assetCache.ts"
    kernel_source = ""
    if kernel_path.exists():
        kernel_raw = kernel_path.read_text(encoding="utf-8-sig")
        kernel_source = _strip_comments(kernel_raw)

    # FR-C1 单核：私有声明必须存在；导出形态必须不存在
    if not _PRIVATE_KERNEL_RE.search(kernel_source):
        blocking.append("FR-C1 内核缺失: assetCache.ts 无 `function invalidateByRoot(` 私有声明")
    if _EXPORTED_KERNEL_RE.search(kernel_source) or _EXPORT_LIST_RE.search(kernel_source):
        blocking.append("FR-C1 内核被导出: invalidateByRoot 必须私有（DR-1 单核，禁 export）")

    # 业务模块源码缓存（剥注释）
    biz_sources: dict[str, str] = {}
    for name in business_present:
        raw = (api_dir / name).read_text(encoding="utf-8-sig")
        biz_sources[name] = _strip_comments(raw)

    # FR-C2a 入口唯一：业务模块禁直接 clearCacheByPattern(
    for name, source in biz_sources.items():
        if re.search(r"\bclearCacheByPattern\s*\(", source):
            blocking.append(f"FR-C2a 直调 clearCacheByPattern(A-55 复发形态): api/{name}")

    # FR-C2b A-55 精确形态：const X = (await )?unwrapResponse( 且同方法体含 invalidate…(
    # 窗口为箭头函数方法级（_method_spans）；asset.ts:349 timeline GET 与
    # foundAsset.ts 读路径/豁免 update 的 unwrapResponse 赋值均合法放行。
    for name, source in biz_sources.items():
        spans = _method_spans(source)
        for match in _A55_ASSIGN_RE.finditer(source):
            if _has_invalidate_in_span(source, spans, match.start()):
                blocking.append(f"FR-C2b A-55 形态(写后失效须走 writeThenInvalidate): api/{name} 偏移 {match.start()}")

    # FR-C3/C4/C5/C6：子资源模块逐条断言
    subresource_present = [n for n in SUBRESOURCE_MODULES if n in biz_sources]
    for name in subresource_present:
        source = biz_sources[name]
        root_literal, needs_asset_pair = SUBRESOURCE_MODULES[name]

        # FR-C3 完整性：≥2 次 invalidateSubResourceCache(
        sub_count = len(re.findall(r"\binvalidateSubResourceCache\s*\(", source))
        if sub_count < 2:
            blocking.append(f"FR-C3 接入不完整: api/{name} invalidateSubResourceCache 仅 {sub_count} 次（须 ≥2：单删+批删）")

        # FR-C4 根字面量：精确根串在场（拼错即红）
        if root_literal not in source:
            blocking.append(f"FR-C4 根字面量缺失/拼错: api/{name} 须含 '{root_literal}'")

        # FR-C5 形状：damaged 批删无第二参；其余批删带 codes。
        # 仅约束批删失效调用（同一调用的根串含 batch-delete，如
        # '/assets/x/batch-delete/'）——单删带 codes 精确失效合法
        # （实测订正：damaged 单删 '/assets/damaged-assets/', [code] 不得误伤）。
        # 真仓批删失效调用的根串为集合根（'/assets/x/'），第二参为 codes 实参，
        # 批删识别由 FR-C3 的 ≥2 次接入 + 下方"恰一次带第二参"共同锁定。
        if name == WIDE_INVALIDATE_MODULE:
            # damaged：单参宽失效调用必须存在（批删宽失效形态）
            if not re.search(r"invalidateSubResourceCache\s*\(\s*'/assets/damaged-assets/'\s*\)", source):
                blocking.append("FR-C5 damaged 批删须为宽失效（invalidateSubResourceCache('/assets/damaged-assets/') 无第二参）")
            # damaged：带第二参的失效调用必须恰为单删一次（批删不得逐条；
            # 若出现两次带参调用，说明批删也被精确化——ids 非同源属违规）
            param_calls = re.findall(r"invalidateSubResourceCache\s*\(\s*'/assets/damaged-assets/'\s*,", source)
            if len(param_calls) != 1:
                blocking.append(
                    f"FR-C5 damaged 带 codes 调用须恰为单删一次（实测 {len(param_calls)  } 次；批删须宽失效无第二参）"
                )
        else:
            # 其余 6 模块：带第二参（codes 实参）的失效调用必须恰为批删一次
            # （单删同样带 [recordcode]——两次带参 = 单删 + 批删齐备；
            # 少于两次说明批删接入缺失或单删被删）
            param_calls = re.findall(
                r"invalidateSubResourceCache\s*\(\s*'" + re.escape(root_literal) + r"'?\s*,?", source
            )
            total_calls = len(re.findall(r"\binvalidateSubResourceCache\s*\(", source))
            with_second_arg = len(
                re.findall(r"invalidateSubResourceCache\s*\([^)]*,", source)
            )
            if total_calls < 2 or with_second_arg < 2:
                blocking.append(
                    f"FR-C5 批删须带 codes 实参: api/{name}（总调用 {total_calls}、带第二参 {with_second_arg}，须各 ≥2：单删+批删）"
                )

        # FR-C6 配对：recycle/out/damaged 各 ≥2 次 invalidateAssetCache(
        if needs_asset_pair:
            asset_count = len(re.findall(r"\binvalidateAssetCache\s*\(", source))
            if asset_count < 2:
                blocking.append(f"FR-C6 资产侧配对缺失: api/{name} invalidateAssetCache 仅 {asset_count} 次（须 ≥2）")

    return blocking, warnings, len(subresource_present)


def main() -> int:
    """独立诊断入口：打印 FR-C 命中清单（CI 面经 check_frontend_invariants 汇总）"""
    root = Path(__file__).resolve().parent.parent
    blocking, warnings, scanned = check_api_cache_invariants(root)
    if warnings:
        print("[WARN]")
        for item in warnings:
            print(f"  - {item}")
    if blocking:
        print("[FAIL] FR-C 子资源缓存护栏命中:")
        for item in blocking:
            print(f"  - {item}")
        return 1
    print(f"[PASS] FR-C 子资源缓存护栏通过（扫描 {scanned}/7 子资源模块）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())