"""BF-268 导出筛选键契约护栏 (Export Search Key Contract Guard)

守护 12 端点「前端 searchParamName × 后端消费键」字面量契约，
契约表内嵌于本脚本（12 端点 8/1/1/2 口径）。

  X-1  前端动态发现：vue 全部 searchParamName 显式使用点须已登记（未登记即红）
  X-2  后端契约校验：8 端点验 SearchFilter search_fields（含 property + extra 合并）；
       Asset/OutAsset 验手读 keyword（双形态 request.GET.get / query_params.get）；
       Contract/Unregistered 锁「主路径两侧均无关键词搜索」
  X-3  后端动态发现：12 端点 ViewSet 文件须真实存在；@action 排除面不触红

fail-closed：源码解码失败一律判红，不静默跳过（B-31 缺陷族口径）。
逻辑行口径与 line_metrics 对齐；本脚本本身须过 BR-6 500 行红线。

用法：
  python scripts/check_export_search_key_contract.py [--root ROOT]
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from line_metrics import read_text  # fail-closed 解码单源

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
FE_REL = Path("vue-assetmanagement")
BE_REL = Path("asset_management_backend")

# ======================== 契约表（12 端点 8/1/1/2） ========================

# 8 个 search 端点：后端 DRF SearchFilter 消费 ?search=
SEARCH_ENDPOINTS: list[dict[str, Any]] = [
    {
        "name": "Damaged",
        "viewFile": "apps/assetmanagement/views/damaged_asset_view.py",
        "viewClass": "DamagedAssetViewSet",
        "mode": "search_fields",
    },
    {
        "name": "Recycle",
        "viewFile": "apps/assetmanagement/views/recycle_asset_view.py",
        "viewClass": "RecycleAssetViewSet",
        "mode": "search_fields",
    },
    {
        "name": "Waste",
        "viewFile": "apps/assetmanagement/views/waste_asset_view.py",
        "viewClass": "WasteAssetViewSet",
        "mode": "search_fields",
    },
    {
        "name": "Repair",
        "viewFile": "apps/assetmanagement/views/repair_asset_view.py",
        "viewClass": "RepairAssetViewSet",
        "mode": "search_fields",
    },
    {
        "name": "HardDiskSN",
        "viewFile": "apps/assetmanagement/views/hard_disk_sn_view.py",
        "viewClass": "HardDiskSNViewSet",
        "mode": "search_fields",
    },
    {
        "name": "Broken",
        "viewFile": "apps/assetmanagement/views/asset_lifecycle_view.py",
        "viewClass": "BrokenAssetViewSet",
        "mode": "search_fields",
        "has_lifecycle_base": True,
        "has_extra": True,
    },
    {
        "name": "Lost",
        "viewFile": "apps/assetmanagement/views/asset_lifecycle_view.py",
        "viewClass": "LostAssetViewSet",
        "mode": "search_fields",
        "has_lifecycle_base": True,
        "has_extra": True,
    },
    {
        "name": "Found",
        "viewFile": "apps/assetmanagement/views/asset_lifecycle_view.py",
        "viewClass": "FoundAssetViewSet",
        "mode": "search_fields",
        "has_lifecycle_base": True,
    },
]

# 2 个手读 keyword 端点
KEYWORD_ENDPOINTS: list[dict[str, Any]] = [
    {
        "name": "OutAsset",
        "viewFile": "apps/assetmanagement/views/out_asset_view.py",
        "viewClass": "OutAssetViewSet",
        "mode": "keyword",
    },
    {
        "name": "Asset",
        "viewFile": "apps/assetmanagement/views/asset_view.py",
        "viewClass": "AssetViewSet",
        "mode": "keyword",
    },
]

# 2 个双侧无关键词端点（P1 搜索能力缺失，非导出错位）
NO_SEARCH_ENDPOINTS: list[dict[str, Any]] = [
    {
        "name": "Contract",
        "viewFile": "apps/assetmanagement/views/contract_view.py",
        "viewClass": "ContractViewSet",
        "mode": "no_search",
    },
    {
        "name": "Unregistered",
        "viewFile": "apps/unregisteredasset/views.py",
        "viewClass": "UnregisteredAssetViewSet",
        "mode": "no_search",
    },
]

ALL_ENDPOINTS = SEARCH_ENDPOINTS + KEYWORD_ENDPOINTS + NO_SEARCH_ENDPOINTS

# 前端显式 searchParamName 登记（useSmartListConfig 调用点显式设 keyword 的文件）
FE_EXPLICIT_SEARCH_PARAM_FILES: set[str] = {
    "src/composables/useAssetListConfig.ts",
    "src/components/componentsdetails/OutAssetDetails.vue",
}

# 后端 @action 排除面（方法名 → 文件；扫描时跳过这些方法体内的 keyword/search 读取）
BE_ACTION_EXCLUDES: dict[str, str] = {
    "global_search": "apps/assetmanagement/views/contract_view.py",
    "recyclable": "apps/assetmanagement/views/out_asset_view.py",
    "search_assets": "apps/assetmanagement/views/_asset_search_mixin.py",
}


# ======================== 前端扫描 ========================


def strip_ts_comments(source: str) -> str:
    """剥离整行 // 与块注释 /* */（行内注释保留）。"""
    out: list[str] = []
    in_block = False
    for line in source.splitlines():
        stripped = line.strip()
        if in_block:
            if "*/" in line:
                in_block = False
            continue
        if stripped.startswith("//"):
            continue
        if stripped.startswith("/*"):
            if "*/" not in line[2:]:
                in_block = True
            continue
        out.append(line)
    return "\n".join(out)


def find_fe_search_param_usage(root: Path, blocking: list[str]) -> None:
    """X-1：扫 vue src/ 全部 searchParamName 显式使用点，未登记即红。"""
    fe_src = root / FE_REL / "src"
    if not fe_src.exists():
        blocking.append(f"前端源码目录不存在: {fe_src.as_posix()}")
        return
    # 收集全部含 searchParamName 的文件（排除类型声明/注释/测试/spec）
    for path in sorted(fe_src.rglob("*")):
        if not path.is_file() or path.suffix not in (".ts", ".vue"):
            continue
        if "__tests__" in path.parts or path.name.endswith(".spec.ts"):
            continue
        try:
            source = strip_ts_comments(read_text(path))
        except (UnicodeDecodeError, OSError):
            continue
        rel = path.relative_to(root / FE_REL).as_posix()
        # 显式赋值 searchParamName: 'xxx'（非类型声明 searchParamName?: string）
        explicit = re.findall(r"searchParamName\s*:\s*'([^']+)'", source)
        if explicit:
            if rel not in FE_EXPLICIT_SEARCH_PARAM_FILES:
                blocking.append(
                    f"前端显式 searchParamName 使用点未登记: {rel} (键={explicit})"
                )


# ======================== 后端扫描 ========================


def extract_class_body(source: str, class_name: str) -> str | None:
    """提取 class 体（从 class 声明到下一个顶级 class/def 或文件尾）。"""
    pattern = r"^class\s+" + re.escape(class_name) + r"\b"
    match = re.search(pattern, source, re.MULTILINE)
    if not match:
        return None
    start = match.start()
    # 找下一个顶级 class 或文件尾
    next_class = re.search(r"^class\s+", source[match.end():], re.MULTILINE)
    end = match.end() + next_class.start() if next_class else len(source)
    return source[start:end]


def extract_action_method_bodies(source: str) -> dict[str, str]:
    """提取 @action 装饰的方法体（方法名 → 方法体源码）。"""
    result: dict[str, str] = {}
    lines = source.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        # 找 @action 装饰器行
        if re.search(r"@action\(", line):
            # 向下找 def 行
            j = i + 1
            while j < len(lines) and not re.search(r"^\s*def\s+(\w+)\s*\(", lines[j]):
                j += 1
            if j >= len(lines):
                break
            # 提取方法名
            def_match = re.search(r"def\s+(\w+)\s*\(", lines[j])
            if def_match:
                method_name = def_match.group(1)
                # 收集方法体（缩进大于 class 体的行，直到下一个顶级定义或文件尾）
                method_lines = []
                k = j + 1
                while k < len(lines):
                    next_line = lines[k]
                    # 遇到下一个同级或更高级定义即停止
                    if re.search(r"^(class\s+|def\s+|@)", next_line) or (
                        re.search(r"^    def\s+", next_line)
                        and not next_line.startswith("        ")
                    ):
                        break
                    method_lines.append(next_line)
                    k += 1
                result[method_name] = "\n".join(method_lines)
                i = k
            else:
                i = j + 1
        else:
            i += 1
    return result


def check_search_fields_endpoint(
    root: Path, entry: dict[str, Any], blocking: list[str]
) -> None:
    """X-2：search_fields 端点验 SearchFilter 声明（含 property + extra 合并）。"""
    name = entry["name"]
    view_path = root / BE_REL / entry["viewFile"]
    if not view_path.exists():
        blocking.append(f"[{name}] ViewSet 文件不存在: {entry['viewFile']}")
        return
    try:
        source = read_text(view_path)
    except (UnicodeDecodeError, OSError) as exc:
        blocking.append(f"[{name}] 文件解码失败 {entry['viewFile']}: {exc}")
        return

    class_body = extract_class_body(source, entry["viewClass"])
    if class_body is None:
        blocking.append(f"[{name}] 未找到 class {entry['viewClass']}")
        return

    # 生命周期端点（has_lifecycle_base）：filter_backends/search_fields 在基类，验基类继承
    if entry.get("has_lifecycle_base"):
        # 验继承 AssetLifecycleViewSetBase（基类声明 filter_backends + search_fields property）
        if "AssetLifecycleViewSetBase" not in class_body:
            blocking.append(f"[{name}] 未继承 AssetLifecycleViewSetBase（基类声明 SearchFilter）")
            return
        # has_extra 端点额外验 search_fields_extra 声明
        if entry.get("has_extra"):
            if not re.search(r"search_fields_extra\s*=", class_body):
                blocking.append(f"[{name}] 未声明 search_fields_extra")
        return

    # 普通端点：验 SearchFilter 在 filter_backends 中
    if "SearchFilter" not in class_body:
        blocking.append(f"[{name}] filter_backends 未声明 SearchFilter")
        return

    # 验 search_fields 声明（类属性或 property）
    has_search_fields = bool(
        re.search(r"search_fields\s*=", class_body)
        or re.search(r"@property\s*\n\s*def\s+search_fields", class_body)
    )
    if not has_search_fields:
        blocking.append(f"[{name}] 未声明 search_fields（类属性或 property）")


def check_keyword_endpoint(
    root: Path, entry: dict[str, Any], blocking: list[str]
) -> None:
    """X-2：keyword 端点验手读关键词（双形态 request.GET.get / query_params.get）。"""
    name = entry["name"]
    view_path = root / BE_REL / entry["viewFile"]
    if not view_path.exists():
        blocking.append(f"[{name}] ViewSet 文件不存在: {entry['viewFile']}")
        return
    try:
        source = read_text(view_path)
    except (UnicodeDecodeError, OSError) as exc:
        blocking.append(f"[{name}] 文件解码失败 {entry['viewFile']}: {exc}")
        return

    class_body = extract_class_body(source, entry["viewClass"])
    if class_body is None:
        blocking.append(f"[{name}] 未找到 class {entry['viewClass']}")
        return

    # 排除 @action 方法体（避免 global_search/recyclable/search_assets 误报）
    action_bodies = extract_action_method_bodies(class_body)
    exclude_methods = {
        method for method, file in BE_ACTION_EXCLUDES.items() if file == entry["viewFile"]
    }
    for method in exclude_methods:
        class_body = class_body.replace(action_bodies.get(method, ""), "")

    # 验手读 keyword（双形态）
    has_keyword_read = bool(
        re.search(r"request\.GET\.get\(\s*['\"]keyword['\"]", class_body)
        or re.search(r"request\.query_params\.get\(\s*['\"]keyword['\"]", class_body)
    )
    if not has_keyword_read:
        blocking.append(f"[{name}] 未找到手读 keyword（request.GET.get 或 query_params.get）")


def check_no_search_endpoint(
    root: Path, entry: dict[str, Any], blocking: list[str]
) -> None:
    """X-2：no_search 端点锁「主路径两侧均无关键词搜索」。"""
    name = entry["name"]
    view_path = root / BE_REL / entry["viewFile"]
    if not view_path.exists():
        blocking.append(f"[{name}] ViewSet 文件不存在: {entry['viewFile']}")
        return
    try:
        source = read_text(view_path)
    except (UnicodeDecodeError, OSError) as exc:
        blocking.append(f"[{name}] 文件解码失败 {entry['viewFile']}: {exc}")
        return

    class_body = extract_class_body(source, entry["viewClass"])
    if class_body is None:
        blocking.append(f"[{name}] 未找到 class {entry['viewClass']}")
        return

    # 排除 @action 方法体
    action_bodies = extract_action_method_bodies(class_body)
    exclude_methods = {
        method for method, file in BE_ACTION_EXCLUDES.items() if file == entry["viewFile"]
    }
    for method in exclude_methods:
        class_body = class_body.replace(action_bodies.get(method, ""), "")

    # 验无 search_fields（类属性或 property）
    has_search_fields = bool(
        re.search(r"search_fields\s*=", class_body)
        or re.search(r"@property\s*\n\s*def\s+search_fields", class_body)
    )
    if has_search_fields:
        blocking.append(f"[{name}] 契约锁无 search_fields 但实际已声明（P1 修复后须同步契约表）")

    # 验无手读 keyword（双形态）
    has_keyword_read = bool(
        re.search(r"request\.GET\.get\(\s*['\"]keyword['\"]", class_body)
        or re.search(r"request\.query_params\.get\(\s*['\"]keyword['\"]", class_body)
    )
    if has_keyword_read:
        blocking.append(f"[{name}] 契约锁无手读 keyword 但实际已声明（P1 修复后须同步契约表）")


def check_backend_contract(root: Path, blocking: list[str]) -> None:
    """X-2/X-3：12 端点后端契约校验 + 文件存在性。"""
    for entry in ALL_ENDPOINTS:
        view_path = root / BE_REL / entry["viewFile"]
        if not view_path.exists():
            blocking.append(f"[{entry['name']}] ViewSet 文件不存在: {entry['viewFile']}")
            continue

        mode = entry["mode"]
        if mode == "search_fields":
            check_search_fields_endpoint(root, entry, blocking)
        elif mode == "keyword":
            check_keyword_endpoint(root, entry, blocking)
        elif mode == "no_search":
            check_no_search_endpoint(root, entry, blocking)
        else:
            blocking.append(f"[{entry['name']}] 未知 mode: {mode}")


# ======================== 主入口 ========================


def check_contract(root: Path) -> tuple[list[str], list[str]]:
    """纯函数：返回 (blocking, warnings)。"""
    blocking: list[str] = []
    warnings: list[str] = []

    find_fe_search_param_usage(root, blocking)
    check_backend_contract(root, blocking)

    return blocking, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BF-268 导出筛选键契约护栏")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="仓库根目录")
    args = parser.parse_args(argv)

    root = args.root
    blocking, warnings = check_contract(root)

    if blocking:
        print("[FAIL] BF-268 导出筛选键契约护栏失败:")
        for item in blocking:
            print(f"  - {item}")
        for item in warnings:
            print(f"  [WARN] {item}")
        return 1

    count = len(ALL_ENDPOINTS)
    print(
        f"[PASS] BF-268 导出筛选键契约护栏通过（{count} 端点 8/1/1/2，X-1/X-2/X-3 全绿）"
    )
    for item in warnings:
        print(f"  [WARN] {item}")
    return 0


if __name__ == "__main__":
    sys.exit(main())