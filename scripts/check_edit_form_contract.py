"""FR-9 编辑定位键契约护栏 (Edit Form Contract Guard)

守护「列表跳转 query 键 → 表单模式键 → store idKey → 提交定位键」四者一致，
事实来源为 Rules_Fiels/edit_form_contract.json（扩展 schema）。

  E-1a 表单内 route.query.<key> 读取键 ⊆ allowedQueryKeys（剥离整行注释）
  E-1b entryFiles 中 name='<routeName>' 对应的 query:{...} 键 ⊆ allowedQueryKeys
  E-2  storeFile 的 idKey 字面量 == storeIdKey
  E-3  specFile 存在且含 [FR-9-EDIT-CASE]；behaviorAsserted=true 时校验提交定位键：
       store-update 含 submitIdKey 字面量，batch 含 recordcode 后跟表达式（启发式，行为测试兜底）；
       behaviorAsserted=false 的 5 个表单仅靠 E-1/E-2 静态键名守护
  E-4  动态发现：detils/*Form.vue 未登记且未 excluded 即红；登记文件须真实存在

fail-closed：契约表/源码解码失败一律判红，不静默跳过（B-31 缺陷族口径）。
逻辑行口径与 line_metrics 对齐；本脚本本身须过 BR-6 500 行红线。

用法：
  python scripts/check_edit_form_contract.py [--root ROOT] [--contract PATH]
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from line_metrics import read_text  # fail-closed 解码单源

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
FE_REL = Path("vue-assetmanagement")
FORMS_REL = FE_REL / "src/components/componentsdetails/detils"
CONTRACT_REL = Path("Rules_Fiels/edit_form_contract.json")


def strip_line_comments(source: str) -> str:
    """剥离整行 // 与块注释 /* */（行内注释保留，避免误伤代码）。"""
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


def query_keys_read(form_source: str) -> set[str]:
    """表单内 route.query.<key> 读取键集合。"""
    # AI_REVIEW_NEEDED: regex validation required
    return set(
        re.findall(
            r"route\.query\.([A-Za-z_][A-Za-z0-9_]*)", strip_line_comments(form_source)
        )
    )


def push_query_keys(entry_source: str, route_name: str) -> list[set[str]]:
    """entryFiles 中 name='<routeName>' 对应 query:{...} 的键集合列表。

    有界 DOTALL：从 name 起最多 300 字符内取 query:{...}，避免整文件贪婪匹配。
    """
    # AI_REVIEW_NEEDED: regex validation required
    pattern = re.compile(
        r"name:\s*'" + re.escape(route_name) + r"'[\s\S]{0,300}?query:\s*\{([^}]*)\}",
        re.MULTILINE,
    )
    result: list[set[str]] = []
    for match in pattern.finditer(strip_line_comments(entry_source)):
        # AI_REVIEW_NEEDED: regex validation required
        keys = re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*:", match.group(1))
        result.append(set(keys))
    return result


REQUIRED_FIELDS = (
    "formFile",
    "routeName",
    "entryFiles",
    "allowedQueryKeys",
    "modeKey",
    "storeFile",
    "storeIdKey",
    "submitMode",
    "submitIdKey",
    "specFile",
    "behaviorAsserted",
)


def validate_entry(entry: dict[str, Any], blocking: list[str]) -> bool:
    """契约条目必填字段与类型校验；失败即记红并跳过该条目。"""
    missing = [k for k in REQUIRED_FIELDS if k not in entry]
    if missing:
        blocking.append(f"契约条目字段缺失 {entry.get('routeName', '?')}: {missing}")
        return False
    if not isinstance(entry["behaviorAsserted"], bool):
        blocking.append(
            f"[{entry.get('routeName', '?')}] behaviorAsserted 必须为布尔值"
        )
        return False
    return True


def load_entry_sources(
    root: Path, entry: dict[str, Any], blocking: list[str]
) -> dict[str, str] | None:
    """读取条目登记文件；任一缺失/解码失败即返回 None（fail-closed）。"""
    route_name = entry["routeName"]
    sources: dict[str, str] = {}
    rels = [
        entry["formFile"],
        entry["storeFile"],
        entry["specFile"],
        *entry["entryFiles"],
    ]
    for rel in rels:
        path = root / rel
        if not path.exists():
            blocking.append(f"[{route_name}] 契约登记文件不存在: {rel}")
            continue
        try:
            sources[rel] = read_text(path)
        except (UnicodeDecodeError, OSError) as exc:
            blocking.append(f"[{route_name}] 文件解码/读取失败 {rel}: {exc}")
    if len(sources) != 3 + len(entry["entryFiles"]):
        return None
    return sources


def check_query_contract(
    entry: dict[str, Any], sources: dict[str, str], blocking: list[str]
) -> None:
    """E-1a/E-1b：模式键与入口 query 键必须在白名单内。"""
    route_name = entry["routeName"]
    allowed = set(entry["allowedQueryKeys"])
    if entry["modeKey"] not in allowed:
        blocking.append(
            f"[{route_name}] modeKey 未登记于 allowedQueryKeys: {entry['modeKey']}"
        )
    over = sorted(query_keys_read(sources[entry["formFile"]]) - allowed)
    if over:
        blocking.append(f"[{route_name}] 表单读取未登记 query 键: {over}")
    for entry_rel in entry["entryFiles"]:
        for keys in push_query_keys(sources[entry_rel], route_name):
            over = sorted(keys - allowed)
            if over:
                blocking.append(
                    f"[{route_name}] {entry_rel} 跳转携带未登记 query 键: {over}"
                )


def check_store_contract(
    entry: dict[str, Any], sources: dict[str, str], blocking: list[str]
) -> None:
    """E-2：store idKey 字面量与契约登记一致。"""
    route_name = entry["routeName"]
    store_src = sources[entry["storeFile"]]
    # AI_REVIEW_NEEDED: regex validation required
    id_match = re.search(r"idKey:\s*'([^']+)'", store_src)
    if not id_match:
        blocking.append(
            f"[{route_name}] store 未找到 idKey 字面量: {entry['storeFile']}"
        )
    elif id_match.group(1) != entry["storeIdKey"]:
        blocking.append(
            f"[{route_name}] store idKey 不一致: 实际 {id_match.group(1)} / 契约 {entry['storeIdKey']}"
        )


def check_spec_contract(
    entry: dict[str, Any], sources: dict[str, str], blocking: list[str]
) -> None:
    """E-3：spec 标记必查；提交定位键仅对 behaviorAsserted=true 的缺陷表单校验。"""
    route_name = entry["routeName"]
    spec_src = sources[entry["specFile"]]
    if "[FR-9-EDIT-CASE]" not in spec_src:
        blocking.append(
            f"[{route_name}] spec 缺少 [FR-9-EDIT-CASE] 标记: {entry['specFile']}"
        )
    if entry["submitMode"] == "store-update":
        if entry["behaviorAsserted"] and entry["submitIdKey"] not in spec_src:
            blocking.append(
                f"[{route_name}] spec 缺少提交定位键字面量: {entry['submitIdKey']}"
            )
    elif entry["submitMode"] == "batch":
        # AI_REVIEW_NEEDED: regex validation required
        if entry["behaviorAsserted"] and not re.search(
            r"recordcode\s*:\s*[^,}\s]", sources[entry["formFile"]]
        ):
            blocking.append(f"[{route_name}] batch 表单未找到 recordcode:<表达式> 提交")
    else:
        blocking.append(f"[{route_name}] 未知 submitMode: {entry['submitMode']}")


def check_registration(
    root: Path,
    forms: list[dict[str, Any]],
    excluded: list[dict[str, Any]],
    blocking: list[str],
    warnings: list[str],
) -> None:
    """E-4：动态发现 detils/*Form.vue 全部登记或 excluded。"""
    registered = {e["formFile"] for e in forms if e.get("formFile")}
    registered.update(e["formFile"] for e in excluded if e.get("formFile"))
    forms_dir = root / FORMS_REL
    if not forms_dir.exists():
        blocking.append(f"扫描目录不存在: {forms_dir.as_posix()}")
    else:
        for path in sorted(forms_dir.glob("*Form.vue")):
            rel = path.relative_to(root).as_posix()
            if rel not in registered:
                blocking.append(f"未登记且未 excluded 的编辑表单: {rel}")
    for entry in excluded:
        rel = entry.get("formFile")
        if not rel:
            blocking.append("excluded 条目缺少 formFile")
        elif not (root / rel).exists():
            warnings.append(f"excluded 登记文件不存在（可能已删除，请清理台账）: {rel}")


def check_contract(root: Path, contract: dict[str, Any]) -> tuple[list[str], list[str]]:
    """纯函数：返回 (blocking, warnings)。"""
    blocking: list[str] = []
    warnings: list[str] = []
    forms = contract.get("forms")
    excluded = contract.get("excluded")
    if not isinstance(forms, list) or not isinstance(excluded, list):
        blocking.append("契约表缺少 forms/excluded 数组")
        return blocking, warnings

    for entry in forms:
        if not validate_entry(entry, blocking):
            continue
        sources = load_entry_sources(root, entry, blocking)
        if sources is None:
            continue
        check_query_contract(entry, sources, blocking)
        check_store_contract(entry, sources, blocking)
        check_spec_contract(entry, sources, blocking)

    check_registration(root, forms, excluded, blocking, warnings)
    return blocking, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="FR-9 编辑定位键契约护栏")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="仓库根目录")
    parser.add_argument("--contract", type=Path, default=None, help="契约表路径")
    args = parser.parse_args(argv)

    root = args.root
    contract_path = args.contract if args.contract is not None else root / CONTRACT_REL
    try:
        contract = json.loads(read_text(contract_path))
    except (UnicodeDecodeError, OSError, json.JSONDecodeError) as exc:
        print(f"[FAIL] 契约表解码/解析失败（fail-closed）: {contract_path} -> {exc}")
        return 1

    blocking, warnings = check_contract(root, contract)
    if blocking:
        print("[FAIL] FR-9 编辑定位键契约护栏失败:")
        for item in blocking:
            print(f"  - {item}")
        for item in warnings:
            print(f"  [WARN] {item}")
        return 1

    count = len(contract.get("forms", []))
    print(
        f"[PASS] FR-9 编辑定位键契约护栏通过（登记 {count} 个表单，E-1a/E-1b/E-2/E-3/E-4 全绿）"
    )
    for item in warnings:
        print(f"  [WARN] {item}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
