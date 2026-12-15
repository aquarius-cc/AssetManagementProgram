# -*- coding: utf-8 -*-
"""[M-34] FR-5 .vue 行数护栏自测：逐条断言先证红，再证绿。

护栏：scripts/check_frontend_invariants.py（进程内调用 main()，--root/--ledger 注入夹具）。
断言面：
  1. 未登记超长 .vue（template+script 和 > 500）→ 红（防新增回潮）
  2. 恰好 500 逻辑行 → 绿（边界不误伤）
  3. 非 setup 存量 <script> 超长同样被拦（script 段匹配放宽 '<script' 防逃逸）
  4. FR-8 stores：is_store_target 目录全量边界（OP-06）——userStore.ts 不得因
     "use" 前缀被误排除（先证红后证绿，红态 3 failed 为预期基线）
"""

from pathlib import Path

import check_frontend_invariants as fr
from helpers import assign_module_lines, write

VUE_RELPATH = "views/Huge.vue"


def _vue_source(script_lines: int, setup: bool = True) -> str:
    tag = "<script setup>" if setup else "<script>"
    body = "\n".join(f"const v{i} = {i}" for i in range(script_lines))
    return f"<template>\n  <div>demo</div>\n</template>\n\n{tag}\n{body}\n</script>\n"


def _run(tmp_path, source, vue_ledger_text):
    (tmp_path / "vue-assetmanagement" / "src" / VUE_RELPATH).parent.mkdir(
        parents=True, exist_ok=True
    )
    (tmp_path / "vue-assetmanagement" / "src" / VUE_RELPATH).write_text(
        source, encoding="utf-8"
    )
    # composables/stores 目录留空（FR-6/FR-8 零文件，仅 FR-5 断言面）
    ledger = tmp_path / "Rules_Fiels" / "FR6_composable_ledger.md"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("", encoding="utf-8")
    vue_ledger = tmp_path / "Rules_Fiels" / "FR5_vue_ledger.md"
    vue_ledger.write_text(vue_ledger_text, encoding="utf-8")
    return fr.main(
        [
            "--root",
            str(tmp_path),
            "--ledger",
            str(ledger),
            "--vue-ledger",
            str(vue_ledger),
        ]
    )


def test_unregistered_over_limit_vue_is_red(tmp_path, capsys):
    """501 逻辑行未登记 → 退出码 1 且错误含文件路径"""
    # template 1 有效行 + script 500 = 501 > 500
    rc = _run(tmp_path, _vue_source(500), "")
    out = capsys.readouterr().out
    assert rc == 1
    assert "未登记超限 .vue 文件" in out and VUE_RELPATH in out


def test_nonempty_undecodable_vue_is_red(tmp_path, capsys):
    """【MA-26】非空但三种编码均不可解码 → BLOCKING（fail-closed），不得静默跳过"""
    vue_file = tmp_path / "vue-assetmanagement" / "src" / VUE_RELPATH
    vue_file.parent.mkdir(parents=True, exist_ok=True)
    vue_file.write_bytes(b"\xff\xff\xff")  # utf-8-sig/utf-8/gbk 全部解码失败
    ledger = tmp_path / "Rules_Fiels" / "FR6_composable_ledger.md"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("", encoding="utf-8")
    vue_ledger = tmp_path / "Rules_Fiels" / "FR5_vue_ledger.md"
    vue_ledger.write_text("", encoding="utf-8")
    rc = fr.main(["--root", str(tmp_path), "--ledger", str(ledger), "--vue-ledger", str(vue_ledger)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "G-0" in out and VUE_RELPATH in out


def test_exactly_500_lines_passes(tmp_path):
    """恰好 500（边界）→ 通过（退出码 0）"""
    # template 1 有效行 + script 499 = 500，不越线
    rc = _run(tmp_path, _vue_source(499), "")
    assert rc == 0


def test_non_setup_script_over_limit_also_blocked(tmp_path, capsys):
    """存量非 setup <script> 超长同样被拦（防逃逸）"""
    rc = _run(tmp_path, _vue_source(500, setup=False), "")
    out = capsys.readouterr().out
    assert rc == 1
    assert VUE_RELPATH in out


# --------------------------------------------------------------------------
# FR-8 stores：is_store_target 目录全量边界（OP-06，先证红后证绿）
# --------------------------------------------------------------------------


def _write_store(tmp_path, name: str, logic_lines: int) -> None:
    store_dir = tmp_path / "vue-assetmanagement" / "src" / "stores"
    store_dir.mkdir(parents=True, exist_ok=True)
    body = "\n".join(f"const v{i} = {i}" for i in range(logic_lines))
    (store_dir / name).write_text(body + "\n", encoding="utf-8")


def _store_run(tmp_path):
    """store 夹具 + 空 FR-6/FR-5 台账（store 超限严格无台账豁免）"""
    ledger = tmp_path / "Rules_Fiels" / "FR6_composable_ledger.md"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("", encoding="utf-8")
    vue_ledger = tmp_path / "Rules_Fiels" / "FR5_vue_ledger.md"
    vue_ledger.write_text("", encoding="utf-8")
    return fr.main(["--root", str(tmp_path), "--ledger", str(ledger), "--vue-ledger", str(vue_ledger)])


def test_store_named_userstore_over_limit_is_red(tmp_path, capsys):
    """stores/userStore.ts 501 逻辑行 → rc=1（红态基线：现状前缀排除使其假绿 rc=0 → fail）"""
    _write_store(tmp_path, "userStore.ts", 501)
    rc = _store_run(tmp_path)
    out = capsys.readouterr().out
    assert rc == 1
    assert "userStore.ts" in out


def test_store_exactly_500_lines_passes(tmp_path):
    """stores 恰好 500 逻辑行 → 边界不误伤 rc=0"""
    _write_store(tmp_path, "userStore.ts", 500)
    rc = _store_run(tmp_path)
    assert rc == 0


def test_store_target_ignores_use_prefix():
    """is_store_target 不再按 use 前缀排除（红态基线：现实现返回 False → fail）"""
    p = Path("vue-assetmanagement/src/stores/userStore.ts")
    assert fr.is_store_target(p) is True


def test_real_repo_userstore_is_scanned():
    """真实仓库 iter_stores 集合含 userStore.ts（红态基线：缺席 → fail）"""
    scanned = os_set = {p.name for p in fr.iter_stores(fr.STORE_SCOPE_DIR)}
    assert "userStore.ts" in scanned


def test_real_repo_default_root_green(capsys):
    """默认根真仓全量 → rc=0（防旧实现回潮误伤）"""
    assert fr.main([]) == 0
    assert "[PASS]" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# B-31 缺陷族用例（M-17 收窄：FR read_text 单源）
# ---------------------------------------------------------------------------

def test_bom_on_template_is_red(tmp_path, capsys):
    """证红：BOM .vue 不得因 ^<template 失配丢 template 段（501 算 500 假绿）。"""
    rc = _run(tmp_path, "\ufeff" + _vue_source(500), "")
    out = capsys.readouterr().out
    assert rc == 1
    assert "未登记超限 .vue 文件" in out and VUE_RELPATH in out


def test_bom_composable_count_no_drift(tmp_path, capsys):
    """绿-绿锚点：BOM .ts 首行仍计 1 行（有/无 BOM 计数一致，不假红、不丢行）。"""

    def _count(bom: bool) -> int:
        comp = tmp_path / "vue-assetmanagement" / "src" / "composables"
        comp.mkdir(parents=True, exist_ok=True)
        text = assign_module_lines(201)
        (comp / "useDrift.ts").write_bytes(
            (b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8")
        )
        assert fr.main(["--root", str(tmp_path), "--print"]) == 0
        for line in capsys.readouterr().out.splitlines():
            if "useDrift.ts" in line:
                return int(line.split()[1])
        raise AssertionError("useDrift.ts 未出现在 --print 输出")

    assert _count(True) == _count(False) == 201


def test_print_with_blocking_file_is_red(tmp_path, capsys):
    """【G4】--print 在 BLOCKING 非空时判红（fail-closed，LT-3 查数口径）。
    绿锚无需重复：上方 test_bom_composable_count_no_drift 已断言可解码 BOM
    文件下 --print 返回 0，本身就是早退误伤防护。"""
    vue_file = tmp_path / "vue-assetmanagement" / "src" / VUE_RELPATH
    vue_file.parent.mkdir(parents=True, exist_ok=True)
    vue_file.write_bytes(b"\xff\xff\xff")  # utf-8-sig/utf-8/gbk 全部解码失败
    ledger = tmp_path / "Rules_Fiels" / "FR6_composable_ledger.md"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("", encoding="utf-8")
    vue_ledger = tmp_path / "Rules_Fiels" / "FR5_vue_ledger.md"
    vue_ledger.write_text("", encoding="utf-8")
    rc = fr.main(["--root", str(tmp_path), "--ledger", str(ledger), "--vue-ledger", str(vue_ledger), "--print"])
    out = capsys.readouterr().out
    assert rc == 1
    assert "[FAIL] 扫描存在 fail-closed 阻断项" in out and VUE_RELPATH in out


# ---------------------------------------------------------------------------
# [BF-225/P4-9] FR-M：slotProps 伪双向绑定模式不变量（三态红 + 绿）
# ---------------------------------------------------------------------------


def test_vmodel_slotprops_violation_is_red(tmp_path, capsys):
    """证红①：v-model:current-page="slotProps.currentPage" 命中 → BLOCKING。"""
    source = (
        "<template>\n"
        '  <CommonList v-model:current-page="slotProps.currentPage" />\n'
        "</template>\n"
    )
    rc = _run(tmp_path, source, "")
    out = capsys.readouterr().out
    assert rc == 1
    assert "slotProps 伪双向绑定" in out and VUE_RELPATH in out


def test_vmodel_slotprops_inside_html_comment_not_matched(tmp_path, capsys):
    """证红②（防误伤）：注释块内违规样例不得命中（匹配前剥离 <!-- ... -->）。"""
    source = (
        "<template>\n"
        "  <!-- <CommonList v-model:current-page=\"slotProps.currentPage\" /> -->\n"
        "  <div>ok</div>\n"
        "</template>\n"
    )
    rc = _run(tmp_path, source, "")
    out = capsys.readouterr().out
    assert rc == 0
    assert "slotProps 伪双向绑定" not in out


def test_vmodel_other_binding_not_matched(tmp_path, capsys):
    """证红③（防误伤）：v-model:search="other.search" 非 slotProps. 成员访问 → 不命中。"""
    source = (
        "<template>\n"
        '  <CommonList v-model:search="other.search" />\n'
        "</template>\n"
    )
    rc = _run(tmp_path, source, "")
    out = capsys.readouterr().out
    assert rc == 0
    assert "slotProps 伪双向绑定" not in out


def test_strip_html_comments_multiline_block():
    """strip_html_comments 跨行注释块整体剥离（含块内 v-model 样例）。"""
    source = (
        "<template>\n"
        "  <!--\n"
        '  <C v-model:page-size="slotProps.pageSize" />\n'
        "  -->\n"
        "</template>\n"
    )
    stripped = fr.strip_html_comments(source)
    assert "slotProps" not in stripped
    assert "<template>" in stripped


def test_real_repo_vmodel_slotprops_hits_match_13_files(tmp_path):
    """FR-M 命中集合基线（BF-225 收口前 13 文件；收口后由真仓绿锚 test_real_repo_default_root_green 覆盖转 0）。

    用 tmp_path 夹具构造 13 个违规文件，不依赖 fr 全局 VUE_SCOPE_DIR（--root 注入）。
    """
    base = tmp_path / "vue-assetmanagement" / "src" / "components" / "componentsdetails"
    base.mkdir(parents=True, exist_ok=True)
    names = [
        "BrokenAssetDetails", "ContractDetails", "DamagedAssetDetails",
        "DepartmentDetails", "FoundAssetDetails", "HardDiskSNDetails",
        "LostAssetDetails", "OutAssetDetails", "RecycleAssetDetails",
        "RepairAssetDetails", "StorageDetails", "UnregisteredAssetDetails",
        "WasteAssetDetails",
    ]
    for name in names:
        (base / f"{name}.vue").write_text(
            '<template>\n  <CommonList v-model:current-page="slotProps.currentPage" />\n</template>\n',
            encoding="utf-8",
        )
    hits = fr.scan_vmodel_slotprops(tmp_path / "vue-assetmanagement" / "src")
    assert len(hits) == 13
    assert all(h.startswith("components/componentsdetails/") for h in hits)


# ---------------------------------------------------------------------------
# [批次4/G8] FR-C：子资源缓存失效静态护栏（cache_invariant.py 红绿夹具）
# 每个红夹具自建完整 8 模块目录树（防「缺文件」落入存在性门控跳过路径证红失败）
# ---------------------------------------------------------------------------

from cache_invariant import (
    BUSINESS_MODULES,
    SUBRESOURCE_MODULES,
    WIDE_INVALIDATE_MODULE,
    check_api_cache_invariants,
)

# 干净内核镜像（私有 invalidateByRoot + 三薄壳 + 时序内核；无导出形态）
_CLEAN_KERNEL = """import { clearCacheByPattern, unwrapResponse } from '@/api/index'

function invalidateByRoot(root: string, codes?: readonly string[] | null): void {
  const normalized = root.startsWith('/') ? root : `/${root}`
  if (codes === null || codes === undefined) {
    clearCacheByPattern(normalized)
    return
  }
  const valid = codes.filter((code) => code !== '')
  if (valid.length === 0) {
    clearCacheByPattern(`${normalized}?`)
    return
  }
  for (const code of valid) {
    clearCacheByPattern(`${normalized}${code}/`)
  }
  clearCacheByPattern(`${normalized}?`)
}

export function invalidateAssetCache(assetRecordcode?: string | null): void {
  invalidateByRoot('/assets/assets/', assetRecordcode ? [assetRecordcode] : null)
}

export function invalidateSubResourceCache(collectionRoot: string, codes?: readonly string[] | null): void {
  invalidateByRoot(collectionRoot, codes)
}

export async function writeThenInvalidate<T>(write: Promise<unknown>, invalidate: (data: T) => void): Promise<T> {
  const data = (await unwrapResponse(write)) as T
  invalidate(data)
  return data
}
"""

# 每模块 (根串, 资产侧配对次数) —— 与 cache_invariant.SUBRESOURCE_MODULES 同源
_FIXTURE_ROOTS = {name: root for name, (root, _) in SUBRESOURCE_MODULES.items()}


def _clean_subresource_source(name: str) -> str:
    """构造单模块干净源码：单删精确 [rc] + 批删带 codes（damaged 批删宽失效）"""
    root = _FIXTURE_ROOTS[name]
    needs_pair = SUBRESOURCE_MODULES[name][1]
    # 资产侧配对失效：recycle/out/damaged 各 ≥2 次（create 宽 + 批删宽）
    if needs_pair:
        asset_lines = "        invalidateAssetCache()\n        invalidateAssetCache()\n"
    else:
        asset_lines = ""
    if name == WIDE_INVALIDATE_MODULE:
        # damaged 批删：宽失效无第二参（ids 为资产 recordcode 非同源）
        batch_call = f"        invalidateSubResourceCache('{root}')\n"
    else:
        # 其余 6 模块批删：带 codes 实参（success_ids 优先、回退入参）
        batch_call = f"        invalidateSubResourceCache('{root}', codes)\n"
    return (
        "import { invalidateAssetCache, invalidateSubResourceCache, writeThenInvalidate } from './assetCache'\n"
        "\n"
        "export const fixtureAPI = {\n"
        "  deleteItem: (code: string): Promise<void> =>\n"
        "    writeThenInvalidate(request.delete<void>(`x`), () => {\n"
        f"{asset_lines}"
        f"        invalidateSubResourceCache('{root}', [code])\n"
        "      }),\n"
        "\n"
        "  batchDelete: (codes: string[]): Promise<BatchDeleteResult> =>\n"
        "    writeThenInvalidate(request.post<BatchDeleteResult>(`y`, { ids: codes }), (result) => {\n"
        f"{asset_lines}"
        f"{batch_call}"
        "      }),\n"
        "}\n"
    )


def _build_clean_api_tree(tmp_path) -> None:
    """构造完整 8 模块目录树：assetCache.ts 内核 + 7 子资源模块 + asset.ts"""
    api_dir = tmp_path / "vue-assetmanagement" / "src" / "api"
    api_dir.mkdir(parents=True, exist_ok=True)
    (api_dir / "assetCache.ts").write_text(_CLEAN_KERNEL, encoding="utf-8")
    for name in SUBRESOURCE_MODULES:
        (api_dir / name).write_text(_clean_subresource_source(name), encoding="utf-8")
    # asset.ts：仅含合法 timeline 读路径（unwrapResponse 赋值但同方法体无 invalidate）
    (api_dir / "asset.ts").write_text(
        """import { unwrapResponse, request } from './index'

export const assetAPI = {
  getAssetTimeline: async (asset_code: string): Promise<AssetTimelineItem[]> => {
    const items = await unwrapResponse(
      request.get<RawTimelineItem[]>(`/assets/assets/${asset_code}/timeline/`),
    )
    return items
  },
}
""",
        encoding="utf-8",
    )


def _frc_run(tmp_path) -> tuple[list[str], list[str], int]:
    return check_api_cache_invariants(tmp_path)


def test_frc_clean_tree_is_green(tmp_path):
    """绿：完整 8 模块干净镜像 → blocking 为空（真仓绿锚的夹具级等价）"""
    _build_clean_api_tree(tmp_path)
    blocking, warnings, scanned = _frc_run(tmp_path)
    assert blocking == []
    assert scanned == 7


def test_frc_exported_kernel_is_red(tmp_path, capsys):
    """红①：export function invalidateByRoot → FR-C1 BLOCKING"""
    _build_clean_api_tree(tmp_path)
    kernel = tmp_path / "vue-assetmanagement" / "src" / "api" / "assetCache.ts"
    kernel.write_text(_CLEAN_KERNEL.replace("function invalidateByRoot", "export function invalidateByRoot"), encoding="utf-8")
    blocking, _warnings, _scanned = _frc_run(tmp_path)
    assert any("FR-C1" in item and "导出" in item for item in blocking)


def test_frc_missing_subresource_batch_is_red(tmp_path, capsys):
    """红②：抽掉某子资源模块的批删接入（仅剩单删 1 次）→ FR-C3 BLOCKING"""
    _build_clean_api_tree(tmp_path)
    target = tmp_path / "vue-assetmanagement" / "src" / "api" / "lostAsset.ts"
    target.write_text(_clean_subresource_source("lostAsset.ts").split("batchDelete")[0] + "}\n", encoding="utf-8")
    blocking, _warnings, _scanned = _frc_run(tmp_path)
    assert any("FR-C3" in item and "lostAsset.ts" in item for item in blocking)


def test_frc_damaged_batch_with_codes_is_red(tmp_path, capsys):
    """红③：damaged 批删传第二参数（逐条精确）→ FR-C5 BLOCKING"""
    _build_clean_api_tree(tmp_path)
    target = tmp_path / "vue-assetmanagement" / "src" / "api" / "damagedAsset.ts"
    src = target.read_text(encoding="utf-8")
    # 把 damaged 批删的宽失效调用改为带 codes（制造第二次带参调用）
    broken = src.replace(
        "invalidateSubResourceCache('/assets/damaged-assets/')",
        "invalidateSubResourceCache('/assets/damaged-assets/', codes)",
    )
    assert broken != src, "夹具构造失败：damaged 宽失效调用未找到"
    target.write_text(broken, encoding="utf-8")
    blocking, _warnings, _scanned = _frc_run(tmp_path)
    assert any("FR-C5" in item and "damaged" in item for item in blocking)


def test_frc_a55_fire_and_forget_is_red(tmp_path, capsys):
    """红④：A-55 形态（const X = await unwrapResponse( 且同方法体含 invalidate…）→ FR-C2b BLOCKING

    注入到 asset.ts（BUSINESS_MODULES 成员；新增 rogue 文件不在扫描面会被门控跳过）。
    """
    _build_clean_api_tree(tmp_path)
    target = tmp_path / "vue-assetmanagement" / "src" / "api" / "asset.ts"
    target.write_text(
        """import { unwrapResponse, request, invalidateAssetCache } from './index'

export const assetAPI = {
  saveItem: async (data: unknown): Promise<void> => {
    const res = await unwrapResponse(request.post('/assets/assets/', data))
    invalidateAssetCache()
  },
}
""",
        encoding="utf-8",
    )
    blocking, _warnings, _scanned = _frc_run(tmp_path)
    assert any("FR-C2b" in item and "asset.ts" in item for item in blocking)


def test_frc_missing_api_dir_is_warn_skip(tmp_path):
    """门控：src/api/ 不存在 → WARNINGS 跳过、blocking 为空（既有 _run 夹具兼容）"""
    blocking, warnings, scanned = _frc_run(tmp_path)
    assert blocking == []
    assert scanned == 0
    assert any("FR-C 跳过" in item for item in warnings)


def test_real_repo_frc_green(capsys):
    """真仓绿锚：默认根 FR-C 全量 → blocking 为空（防规则回潮误伤真仓）"""
    root = Path(__file__).resolve().parent.parent.parent
    blocking, _warnings, scanned = check_api_cache_invariants(root)
    assert blocking == []
    assert scanned == 7


# ---------------------------------------------------------------------------
# [BF-225 边界① / 批次 6-1 收口] FR-N：R1 三态化语义护栏（冻结 oracle + 红绿夹具）
# ---------------------------------------------------------------------------


def legacy_logical_line_count(source: str) -> int:
    """冻结 oracle：重构前 logical_line_count 原样副本（2026-12-15 自 :212-253 复制）。

    禁止随生产 helper 同步修改——此函数为冻结基准，用于捕捉 strip_comments 重构
    的计数漂移。若两边一起改，本断言失去意义（恒真陷阱已排除：生产侧为薄包装
    len(strip_comments(source)[1]），本侧为独立实现）。
    """
    count = 0
    in_block = False
    in_str = None
    for line in source.splitlines():
        has_code = False
        i = 0
        while i < len(line):
            c = line[i]
            if in_str is not None:
                if c == "\\":
                    i += 2
                    continue
                if c == in_str:
                    in_str = None
                i += 1
                continue
            if in_block:
                if c == "*" and i + 1 < len(line) and line[i + 1] == "/":
                    in_block = False
                    i += 2
                    continue
                i += 1
                continue
            if c in ('"', "'", "`"):
                in_str = c
                i += 1
                continue
            if c == "/" and i + 1 < len(line) and line[i + 1] == "/":
                i = len(line)
                continue
            if c == "/" and i + 1 < len(line) and line[i + 1] == "*":
                in_block = True
                i += 2
                continue
            if not c.isspace():
                has_code = True
            i += 1
        if has_code:
            count += 1
    return count


# 对等断言代表夹具：字符串内 //、跨行块注释、模板串 ${...}、纯空行、转义、嵌套反引号
_PARITY_FIXTURES = [
    'const u = "http://x//y"\n',  # 字符串内 // 不剥
    "/* 块\n   注释跨行 */\ncode\n",  # 跨行块注释
    "const t = `tpl ${scope}：${'{'}x{'}'}`\n",  # 模板串插值花括号
    "\n\n   \n",  # 纯空行/纯空白
    "const s = 'a\\\\b' // 尾注释\n",  # 转义 + 行尾注释
    "const q = `outer ` + 'in' + `back`\n",  # 反引号与单引号交错
    "function f() {\n  if (x) { return { a: 1 }; } // }\n}\n",  # 嵌套花括号+注释内 }
]


def test_frn_parity_manual_fixtures():
    """对等断言（手工夹具）：新 helper 计数 == 冻结 oracle（防静默漂移）"""
    for src in _PARITY_FIXTURES:
        assert len(fr.strip_comments(src)[1]) == legacy_logical_line_count(src), src


def test_frn_parity_real_repo_three_scopes():
    """对等断言（真仓三域 parity）：FR-5/6/8 全扫描域逐文件比对新旧口径。

    覆盖 .vue script 段（vue_logic_line_count 走同一 logical_line_count 链）——
    仅 TS parity 全绿拦不住 FR-5 漂移。
    """
    root = Path(__file__).resolve().parent.parent.parent
    src_dir = root / "vue-assetmanagement" / "src"
    assert src_dir.exists(), "真仓 vue-assetmanagement/src 不存在"
    # FR-6 composables + FR-8 stores（TS 口径）
    ts_files = sorted(src_dir.rglob("*.ts"))
    assert len(ts_files) > 0
    for path in ts_files:
        if "__tests__" in path.parts:
            continue
        source = fr.read_text(path)
        if not source:
            continue
        assert len(fr.strip_comments(source)[1]) == legacy_logical_line_count(source), path
    # FR-5 .vue（script 段经 vue_logic_line_count 同链）
    vue_files = [p for p in sorted(src_dir.rglob("*.vue")) if fr.is_vue_target(p)]
    assert len(vue_files) > 0
    for path in vue_files:
        source = fr.read_text(path)
        if not source:
            continue
        template_lines, script_lines = fr.extract_vue_sections(source)
        script_src = "\n".join(script_lines)
        assert (
            len(fr.strip_comments(script_src)[1]) == legacy_logical_line_count(script_src)
        ), path
        # 整文件口径也须一致（vue_logic_line_count 内部走 logical_line_count）
        assert fr.vue_logic_line_count(source) == (
            fr.template_effective_lines(template_lines) + legacy_logical_line_count(script_src)
        ), path


# ---- FR-N 规则 1/2 夹具（tmp_path 树，--root 注入）----


def _frn_run(tmp_path):
    """FR-N 专用 main() 运行：仅造 FR-N 面，FR-5/6 台账空（既有夹具不造全四文件）"""
    ledger = tmp_path / "Rules_Fiels" / "FR6_composable_ledger.md"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("", encoding="utf-8")
    vue_ledger = tmp_path / "Rules_Fiels" / "FR5_vue_ledger.md"
    vue_ledger.write_text("", encoding="utf-8")
    return fr.main(["--root", str(tmp_path), "--ledger", str(ledger), "--vue-ledger", str(vue_ledger)])


_AUTH_CLEAN = """import { classifyAuthFailure } from '@/utils/requestErrors'

const handled = new WeakSet()

function handleAuthFailure(error: unknown, scope: string): boolean {
  const transient = classifyAuthFailure(error) === 'transient'
  if (!handled.has(error as object)) {
    handled.add(error as object)
  }
  return transient
}

export { handleAuthFailure }
"""


def test_frn_clean_tree_is_green(tmp_path):
    """绿基线：干净 auth.ts（锚点+classifyAuthFailure）+ 其余三文件在场 → rc=0"""
    write(tmp_path / fr.FRN_AUTH_REL, _AUTH_CLEAN)
    for rel in (fr.FRN_GUARDS_REL, fr.FRN_TOKENREFRESH_REL, fr.FRN_REQUEST_REL):
        write(tmp_path / rel, "export const x = 1\n")
    assert _frn_run(tmp_path) == 0


def test_frn_rule1_reverted_to_isTransientError_is_red(tmp_path, capsys):
    """规则 1 红：handleAuthFailure 改回 isTransientError（缺 classifyAuthFailure）→ 红"""
    bad = _AUTH_CLEAN.replace(
        "classifyAuthFailure(error) === 'transient'", "isTransientError(error)"
    ).replace(
        "import { classifyAuthFailure }", "import { isTransientError }"
    )
    write(tmp_path / fr.FRN_AUTH_REL, bad)
    for rel in (fr.FRN_GUARDS_REL, fr.FRN_TOKENREFRESH_REL, fr.FRN_REQUEST_REL):
        write(tmp_path / rel, "export const x = 1\n")
    assert _frn_run(tmp_path) == 1
    out = capsys.readouterr().out
    assert "handleAuthFailure 判定入口漂移" in out


def test_frn_rule1_both_calls_is_red(tmp_path, capsys):
    """规则 1 补充红：体内同时保留 classifyAuthFailure 与 isTransientError → 仍红"""
    both = _AUTH_CLEAN.replace(
        "const transient = classifyAuthFailure(error) === 'transient'",
        "const transient = classifyAuthFailure(error) === 'transient'\n  const legacy = isTransientError(error)",
    ).replace(
        "import { classifyAuthFailure }", "import { classifyAuthFailure, isTransientError }"
    )
    write(tmp_path / fr.FRN_AUTH_REL, both)
    for rel in (fr.FRN_GUARDS_REL, fr.FRN_TOKENREFRESH_REL, fr.FRN_REQUEST_REL):
        write(tmp_path / rel, "export const x = 1\n")
    assert _frn_run(tmp_path) == 1
    out = capsys.readouterr().out
    assert "含 isTransientError" in out


def test_frn_rule1_anchor_missing_is_red(tmp_path, capsys):
    """规则 1 fail-closed：auth.ts 存在但 handleAuthFailure 锚点缺失 → 红（防改名/删除静默假绿）"""
    write(tmp_path / fr.FRN_AUTH_REL, "export function renamedGuard(e: unknown) { return false }\n")
    for rel in (fr.FRN_GUARDS_REL, fr.FRN_TOKENREFRESH_REL, fr.FRN_REQUEST_REL):
        write(tmp_path / rel, "export const x = 1\n")
    assert _frn_run(tmp_path) == 1
    out = capsys.readouterr().out
    assert "handleAuthFailure 锚点缺失" in out


def test_frn_rule2_abortsignal_in_code_is_red(tmp_path, capsys):
    """规则 2 红：guards.ts 代码区接 AbortController → 红（DR-1 单源禁令）"""
    write(tmp_path / fr.FRN_AUTH_REL, _AUTH_CLEAN)
    write(tmp_path / fr.FRN_GUARDS_REL, "const c = new AbortController()\nexport { c }\n")
    write(tmp_path / fr.FRN_TOKENREFRESH_REL, "export const x = 1\n")
    write(tmp_path / fr.FRN_REQUEST_REL, "export const x = 1\n")
    assert _frn_run(tmp_path) == 1
    out = capsys.readouterr().out
    assert "AbortSignal 禁令命中" in out and "guards.ts" in out


def test_frn_rule2_comment_immunity_is_green(tmp_path):
    """注释免疫（必选，load-bearing）：AbortController/ERR_CANCELED 只在注释里 → 绿。

    锁住规则 2 正确性对注释剥离的依赖——auth.ts:87 JSDoc 内 AbortSignal 恰为真实形态。
    """
    commented = (
        "/**\n * AbortController 与 ERR_CANCELED 仅作文档样例\n */\n"
        "// 旧实现用 AbortSignal 取消\n" + _AUTH_CLEAN
    )
    write(tmp_path / fr.FRN_AUTH_REL, commented)
    for rel in (fr.FRN_GUARDS_REL, fr.FRN_TOKENREFRESH_REL, fr.FRN_REQUEST_REL):
        write(tmp_path / rel, "// ERR_CANCELED 注释样例\nexport const x = 1\n")
    assert _frn_run(tmp_path) == 0


def test_frn_missing_files_is_warn_not_red(tmp_path, capsys):
    """缺文件 WARN 夹具（正交对：不创建 auth.ts）：四文件全缺 → rc=0 + WARN（fail-open）

    与「锚点缺失红夹具」（造 auth.ts 但无函数）正交：本夹具保既有 _run/_store_run
    等 tmp_path 夹具（不造 FR-N 四文件）不被 fail-closed 打爆。
    """
    rc = _frn_run(tmp_path)
    out = capsys.readouterr().out
    assert rc == 0
    assert "FR-N 文件缺失" in out
    assert "auth.ts" in out


def test_frn_real_repo_green(capsys):
    """真仓绿锚：默认根 FR-N 全量 → blocking 为空、PASS 摘要含 FR-N 段"""
    assert fr.main([]) == 0
    out = capsys.readouterr().out
    assert "[PASS]" in out and "FR-N 语义护栏" in out
    blocking, _warnings = fr.check_frn(Path(__file__).resolve().parent.parent.parent)
    assert blocking == []
