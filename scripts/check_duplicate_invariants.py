"""重复代码回归护栏 (Duplicate Code Regression Guard)

守护可验证不变量，防止已在活账本中关闭的重复实现复现。
账本：Rules_Fiels/Duplicate_Codes/complete-patterns.md

退出码：
  0 = 全部通过
  1 = 阻断项失败（G-0、G-1~G-3、G-5~G-9、G-11、G-12 任一命中）

用法：python scripts/check_duplicate_invariants.py
"""

import argparse
import ast
import re
import sys
from pathlib import Path

import check_c2_export_surface  # G-3 扩展（C-2 导出面回潮拦截，BF-269 余量预判抽离，main 单一入口注入调用，DR-1）
import check_stale_pending  # G-11 实现（BF-254 触限抽离，main 单一入口注入调用，DR-1）
import check_user_context  # G-12 实现（B-47 后续批次，逼近 500 逻辑行上限沿 G-11 先例抽离，main 单一入口注入调用，DR-1）
from line_metrics import iter_py_files, read_text

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
ROOT = DEFAULT_ROOT
BACKEND = ROOT / "asset_management_backend"
FRONTEND = ROOT / "vue-assetmanagement"

BLOCKING = []
WARNINGS = []

# G-6/G-7 共享豁免名单（BF-170）：system_admin-only 域的批量删除——
# 权限类（IsSystemAdmin）已在视图层兜底，无部门范围语义可校验。
G6_G7_EXEMPT = frozenset(
    {
        "batch_delete_asset_type",
        "batch_delete_contract",
        "batch_delete_storage",
        "batch_delete_department",
        "batch_delete_employee",
    }
)


def _source(path: Path):
    """G-0 统一入口：返回 .py 文件的可解码源码；合法空文件（零字节）返回 None。

    - 文件不存在 → None（由调用方按各自不变量语义判定，如 G-2 缺服务文件 = 不触发，既有语义）
    - 零字节（如 __init__.py，现实仓 11 个真实实例）→ None（合法空文件，无任何不变量可命中）
    - 非空但解码失败（三种编码均失败）→ BLOCKING「G-0 解码失败」并返回 None——护栏向失败，
      不得静默跳过（B-31 缺陷族：BOM/不可解码文件不得绕过 G-1~G-9）。

    read_text/iter_py_files 为 line_metrics 单源（utf-8-sig 打头，DR-1），
    本地自实现已删（M-02：原解码序 utf-8 先行，BOM 文件 ast.parse 抛
    SyntaxError 被静默跳过 → G-1~G-9 全可绕过，假绿）。
    """
    if not path.exists() or path.stat().st_size == 0:
        return None
    source = read_text(path)
    if not source:
        BLOCKING.append(
            f"G-0 解码失败 {path.relative_to(ROOT)}（非空文件不可解码，fail-closed：不跳过）"
        )
        return None
    return source


def check_g1_closed_patterns_absent():
    """G-1: 已关闭模式名称不得复现"""
    blacklist = [
        r"def validate_asset_status",
        r"def validate_recycling_path",
        r"def check_recycling_chain",
        r"def validate_status_transition",
        r"def filter_assets",
        r"class AssetQueryManager",
        r"class AssetStateValidator",
        r"class AssetSelectionStrategy",
        r"def asset_view_checkout",
        r"def asset_view_create",
        r"def get_by_asset_id",
        r"def user_profile_by_user_id",
        r"def get_asset_recordcode_by_asset_code",
    ]
    for path in iter_py_files(BACKEND / "apps"):
        source = _source(path)
        if source is None:
            continue
        for lineno, line in enumerate(source.splitlines(), start=1):
            for pattern in blacklist:
                if re.search(pattern, line):
                    BLOCKING.append(
                        f"G-1 已关闭模式复发 {path.relative_to(ROOT)}:{lineno} 匹配 {pattern!r}"
                    )


def check_g2_operation_log_single_impl():
    """G-2: 操作日志查询唯一实现（Service 委托 Selector，Manager 不得复现）"""
    svc = BACKEND / "apps" / "assetmanagement" / "services" / "operation_log_service.py"
    if svc.exists():
        source = _source(svc)
        if source is None:
            BLOCKING.append(
                "G-2 operation_log_service.py 为空/不可解码（OperationLogSelector 未委托，fail-closed）"
            )
        elif "OperationLogSelector" not in source:
            BLOCKING.append(
                "G-2 operation_log_service.py 未 import/委托 OperationLogSelector"
            )
    # 文件缺失 → 不触发 G-2（既有语义：夹具多不创建该文件；真仓文件被删的场景
    # 由 CI import 报错兜底，见 BF-183 §四）
    for path in iter_py_files(BACKEND / "apps"):
        source = _source(path)
        if source is None:
            continue
        for lineno, line in enumerate(source.splitlines(), start=1):
            if re.search(r"^\s*class AssetOperationLogManager", line):
                BLOCKING.append(
                    f"G-2 AssetOperationLogManager 重新出现 {path.relative_to(ROOT)}:{lineno}"
                )


def check_g3_frontend_single_source():
    """G-3: 前端状态语义映射单一来源（statusMapping.ts 为唯一字面量来源）。

    批次 4b 扩展（账本 C-16，2026-11-10）——实现追上条文，覆盖全部消费点：
    ① Format.ts 派生检查（原子集，保留）；
    ② 跨端键集全等：后端 Asset.AssetStatus（AST 定位 class AssetStatus 整块）
       与前端 ASSET_STATUS_MAP 键集必须全等 8 键，任一侧解析失败 fail-closed 判红；
    ③ 组件/视图内联语义映射零容忍：形态清单以账本 C-16 命令 A 为唯一真源
       （历史形态 statusMap/getStatusType/typeColorMap 等 + 函数内 `const map: Record<string,string>`），
       豁免名单 = C-16 排除留档面（types 层单源 / Format.ts / statusMapping.ts 自身）。
    """
    fmt = FRONTEND / "src" / "utils" / "Format.ts"
    if fmt.exists():
        text = read_text(fmt)
        if "ASSET_STATUS_MAP" not in text or "./statusMapping" not in text:
            BLOCKING.append(
                "G-3 Format.ts 未从 ./statusMapping 的 ASSET_STATUS_MAP 派生资产状态映射"
            )
        if re.search(r"in_store:\s*'在库'", text):
            BLOCKING.append("G-3 Format.ts 内联了资产状态字面量映射(应改为派生)")
    _check_g3_cross_end_keys()
    _check_g3_inline_maps()


def _g3_backend_status_keys():
    """AST 定位 asset.py 的 class AssetStatus 整块取成员键（lower）；解析失败返回 None。"""
    path = BACKEND / "apps" / "assetmanagement" / "models" / "asset.py"
    source = _source(path)
    if source is None:
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        BLOCKING.append(
            f"G-3 跨端比对失败 {path.relative_to(ROOT)}（AssetStatus 块语法不可解析，fail-closed）"
        )
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "AssetStatus":
            keys = set()
            for stmt in node.body:
                if isinstance(stmt, ast.Assign):
                    keys.update(
                        t.id.lower() for t in stmt.targets if isinstance(t, ast.Name)
                    )
            if keys:
                return keys
    BLOCKING.append(
        f"G-3 跨端比对失败 {path.relative_to(ROOT)}（未定位到 class AssetStatus，fail-closed）"
    )
    return None


def _g3_frontend_status_keys():
    """从 types/asset.ts 的 AssetCurrentStatus 枚举提取 8 态键集；块定位失败返回 None（fail-closed 由调用方判）。

    【BF-252/G-3 对称化】前端键提取锚由 statusMapping.ts 的 ASSET_STATUS_MAP 字面量键
    移到 types/asset.ts 的 AssetCurrentStatus 枚举成员值——与后端 _g3_backend_status_keys
    的 AssetStatus TextChoices 枚举锚对称。不变量不变（仍断言双侧 8 键全等），仅锚点
    归一到枚举单源：statusMapping.ts 两映射表键已收敛 [AssetCurrentStatus.*] 计算属性
    （BF-252/2.4，运行时键值逐字不变），字面量正则对其扫出空集属扫法滞后而非键集分叉。
    """
    path = FRONTEND / "src" / "types" / "asset.ts"
    if not path.exists():
        BLOCKING.append("G-3 跨端比对失败 src/types/asset.ts 不存在（fail-closed）")
        return None
    text = read_text(path)
    if not text:
        BLOCKING.append(
            f"G-0 解码失败 {path.relative_to(ROOT)}（非空文件不可解码，fail-closed）"
        )
        return None
    m = re.search(r"export enum AssetCurrentStatus\s*\{(.*?)\}", text, re.DOTALL)
    if not m:
        BLOCKING.append(
            "G-3 跨端比对失败 src/types/asset.ts（未定位到 AssetCurrentStatus 枚举块，fail-closed）"
        )
        return None
    keys = set(re.findall(r"=\s*'([a-z_]+)'", m.group(1)))
    if not keys:
        BLOCKING.append(
            "G-3 跨端比对失败 src/types/asset.ts（AssetCurrentStatus 枚举无可提取成员值，fail-closed）"
        )
        return None
    return keys


def _check_g3_cross_end_keys():
    """跨端 AssetStatus 8 键全等（G-0 fail-closed：文件在场但解析失败即红，不跳过）。

    前置：types/asset.ts 不存在 → 本检查无守卫对象，直接返回（夹具最小化兼容，
    真仓恒在场）；在场后，任一侧定位/解析失败即红（B-31 族不得静默跳过）。
    【BF-252/G-3 对称化】存在性锚随 _g3_frontend_status_keys 同步移到 types/asset.ts。
    """
    path_ts = FRONTEND / "src" / "types" / "asset.ts"
    if not path_ts.exists():
        return
    backend_keys = _g3_backend_status_keys()
    frontend_keys = _g3_frontend_status_keys()
    if backend_keys is None or frontend_keys is None:
        return
    if len(backend_keys) != 8 or len(frontend_keys) != 8:
        BLOCKING.append(
            f"G-3 跨端键数非 8：后端 {sorted(backend_keys)} vs 前端 {sorted(frontend_keys)}"
            "（AssetStatus 枚举与 ASSET_STATUS_MAP 必须双侧 8 键）"
        )
        return
    if backend_keys != frontend_keys:
        BLOCKING.append(
            f"G-3 跨端键集分叉：仅后端有 {sorted(backend_keys - frontend_keys)}，"
            f"仅前端有 {sorted(frontend_keys - backend_keys)}"
            "（Asset.AssetStatus 与 ASSET_STATUS_MAP 必须全等）"
        )


# 形态清单唯一真源 = 账本 C-16 命令 A（批次4b）：历史内联形态名 + 函数内 Record map 形态。
# 豁免 = C-16 排除留档面（types 层单源导出 / Format.ts 自有检查 / statusMapping.ts 自身）。
G3_INLINE_NAME = re.compile(
    r"\b(typeColorMap|priorityColorMap|paymentMethodMap|statusMap|getStatusType|getTypeLabel)\b"
)
G3_INLINE_FUNC_MAP = re.compile(r"const map: Record<string,\s*string>\s*=\s*\{")
G3_SCAN_EXEMPT = {
    "src/utils/statusMapping.ts",
    "src/utils/Format.ts",
    "src/types/auditlog.ts",
    "src/types/operationlog.ts",
}


def _check_g3_inline_maps():
    """组件/视图内联语义映射零容忍（收编面回潮即红；__tests__ 与豁免名单外全扫）。"""
    src = FRONTEND / "src"
    if not src.exists():
        return
    for path in sorted(list(src.rglob("*.vue")) + list(src.rglob("*.ts"))):
        rel = path.relative_to(FRONTEND).as_posix()
        if "__tests__" in path.parts or rel in G3_SCAN_EXEMPT:
            continue
        text = read_text(path)
        # BF-269 口径对齐：零字节合法跳过（沿 _source 语义）——read_text 对零字节与
        # 解码失败同返空串，裸 not text 会把空 .ts/.vue 误判为解码失败（假红）
        if not text and path.stat().st_size > 0:
            BLOCKING.append(
                f"G-0 解码失败 {path.relative_to(ROOT)}（非空文件不可解码，fail-closed）"
            )
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if G3_INLINE_NAME.search(line):
                BLOCKING.append(
                    f"G-3 内联状态语义映射回潮 {rel}:{lineno}（应改用 ./statusMapping 单源，账本 C-16）"
                )
            if G3_INLINE_FUNC_MAP.search(line):
                BLOCKING.append(
                    f"G-3 函数内联语义 map 回潮 {rel}:{lineno}（应改用 ./statusMapping 单源，账本 C-16）"
                )


def check_g5_no_shadow_modules():
    """G-5: 影子死文件不得复现——同名 .py 不得与包（含 __init__.py）并存（包优先解析使 .py 成死代码）"""
    apps_dir = BACKEND / "apps"
    if not apps_dir.exists():
        return
    for init in apps_dir.rglob("__init__.py"):
        pkg_dir = init.parent
        shadow = pkg_dir.parent / (pkg_dir.name + ".py")
        if shadow.exists():
            BLOCKING.append(
                f"G-5 影子死文件 {shadow.relative_to(ROOT)} 与包 {pkg_dir.relative_to(ROOT)}/ 并存，禁止新增，需删除同名 .py"
            )


def _iter_ast_trees(apps_dir: Path):
    """apps/ 下全部 .py 的 (path, ast_tree)（G-0 fail-closed：不静默跳过）。

    零字节文件合法跳过；非空文件必须可解码且可解析——解码失败/语法错误 →
    G-0 阻断项（M-02/B-31：原 SyntaxError 静默 continue，BOM/语法破损文件
    可绕过 G-6/G-7/G-8/G-9；不可解码文件 ast.parse 空串成空模块，同型假绿）。
    """
    for path in apps_dir.rglob("*.py"):
        source = _source(path)
        if source is None:
            continue
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            BLOCKING.append(
                f"G-0 解析失败 {path.relative_to(ROOT)}:{exc.lineno} {exc.msg}（fail-closed：不跳过）"
            )
            continue
        yield path, tree


def _iter_service_batch_delete_defs(apps_dir: Path):
    """service 层 batch_delete_* 定义的统一遍历入口（G-6 / G-9 共用，DR-1）。

    范围谓词：父目录名 == services 或 文件名 == services.py（覆盖包式与单文件两种布局）。
    仅遍历 service 范围内的 batch_delete_* 函数定义（不含 views/ 与 core/）。

    职责边界：G-6 断言 user「存在」，G-9 断言 user「形态」（kw-only 必填）；
    user 缺失时不判红，交由 G-6 负责。
    """
    for path, tree in _iter_ast_trees(apps_dir):
        is_service_file = path.parent.name == "services" or path.name == "services.py"
        if not is_service_file:
            continue
        rel = path.relative_to(ROOT)
        for node in ast.walk(tree):
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            ) and node.name.startswith("batch_delete_"):
                yield rel, node


def check_g6_batch_delete_services_carry_user():
    """G-6: service 层批量删除必须携带 user 参数（BF-170，B14 逐条校验自动化断言）

    范围谓词与遍历入口见 _iter_service_batch_delete_defs（与 G-9 共用，DR-1）。
    仅断言 user 参数存在（AST arg 检测），不断言默认值/跳过分支——
    「必填无跳过」由签名纪律与 CT-1 用例在运行时约束，形态由 G-9 断言。
    """
    apps_dir = BACKEND / "apps"
    if not apps_dir.exists():
        return
    for rel, node in _iter_service_batch_delete_defs(apps_dir):
        args = {
            a.arg for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs
        }
        if "user" not in args and node.name not in G6_G7_EXEMPT:
            BLOCKING.append(
                f"G-6 批量删除服务缺少 user 参数 {rel}:{node.lineno} {node.name}（B14 逐条校验）"
            )


def check_g9_batch_delete_user_kwonly_required():
    """G-9: 批删 service 的 user 必须 kw-only 必填（B-47 收口纪律）

    职责划分：G-6 断言 user「存在」，G-9 断言 user「形态」——user 落在位置参数
    形态即红（形态 A）；user 在 kw-only 但带默认值（可选形态）即红（形态 B）；
    仅 kw-only 且无默认值为绿。user 完全缺失时不判红，交由 G-6 负责。

    范围谓词与遍历入口复用 _iter_service_batch_delete_defs（DR-1）；豁免名单复用
    G6_G7_EXEMPT 单源（system_admin-only 域权限已在视图层兜底）。
    """
    apps_dir = BACKEND / "apps"
    if not apps_dir.exists():
        return
    for rel, node in _iter_service_batch_delete_defs(apps_dir):
        if node.name in G6_G7_EXEMPT:
            continue
        a = node.args
        if "user" in {x.arg for x in a.posonlyargs} | {x.arg for x in a.args}:
            BLOCKING.append(
                f"G-9 批删 user 为位置参数形态 {rel}:{node.lineno} {node.name}"
                f"（须改为 kw-only 必填：*, user）"
            )
        elif "user" in {x.arg for x in a.kwonlyargs}:
            i = [x.arg for x in a.kwonlyargs].index("user")
            if i < len(a.kw_defaults) and a.kw_defaults[i] is not None:
                BLOCKING.append(
                    f"G-9 批删 user 为可选形态（有默认值）{rel}:{node.lineno} {node.name}"
                    f"（须改为 kw-only 必填：*, user）"
                )


def check_g8_enum_literals_absent():
    """G-8: role/employee_status 历史字面量回归拦截（M-08，枚举收编自动化断言）

    口径（批次 5 v1.1 拍板）：AST 收窄——仅检测两类节点，防 docstring/help_text/
    错误文案噪音误红：
    ① 关键字实参 role=<str> / employee_status=<str>（调用点，含 filter/Q/create 语义）
    ② 赋值/注解赋值目标名为 role / employee_status 且右值为字面量
    值域白名单 = M-08 收编的 4 个字面量（dept_manager/active/left/retirement）；
    范围 = apps/**.py，排除 migrations/（CT-6 禁改历史迁移）与 tests/（夹具不受
    生产收编约束）。
    """
    g8_literals = frozenset({"dept_manager", "active", "left", "retirement"})
    g8_fields = {"role", "employee_status"}
    apps_dir = BACKEND / "apps"
    if not apps_dir.exists():
        return
    for path, tree in _iter_ast_trees(apps_dir):
        parts = path.parts
        if "tests" in parts or "migrations" in parts:
            continue
        rel = path.relative_to(ROOT)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(node, ast.keyword):
                field = node.arg
                if field not in g8_fields:
                    continue
                value = node.value
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                if isinstance(node, ast.Assign):
                    targets = [
                        t.id
                        if isinstance(t, ast.Name)
                        else t.attr
                        if isinstance(t, ast.Attribute)
                        else None
                        for t in node.targets
                    ]
                else:
                    t = node.target
                    targets = [
                        t.id
                        if isinstance(t, ast.Name)
                        else t.attr
                        if isinstance(t, ast.Attribute)
                        else None
                    ]
                if not any(t in g8_fields for t in targets):
                    continue
                value = node.value
            else:
                continue
            if (
                isinstance(value, ast.Constant)
                and isinstance(value.value, str)
                and value.value in g8_literals
            ):
                BLOCKING.append(
                    f"G-8 枚举字面量回潮 {rel}:{node.lineno} "
                    f"{field if isinstance(node, ast.keyword) else targets}={value.value!r}"
                    f"（M-08 收编，应改用 EmployeeRole/EmployeeStatus）"
                )


def check_g7_view_batch_delete_wired():
    """G-7: view 层批量删除必须接线 batch_delete_passes_user = True（BF-170，B12 自动化断言）

    检测含 `batch_delete_service = <X>.<name>` 赋值的类；取赋值尾段标识符（服务函数名）
    查共享豁免名单，未豁免而未接线（或接线非 True）→ BLOCKING。
    """
    apps_dir = BACKEND / "apps"
    if not apps_dir.exists():
        return
    for path, tree in _iter_ast_trees(apps_dir):
        rel = path.relative_to(ROOT)
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            service_name: str | None = None
            passes_user = None
            for stmt in node.body:
                if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1:
                    target = stmt.targets[0]
                    # 类体赋值目标为 ast.Name；属性赋值（self.x = ...）为 ast.Attribute——两者皆收
                    attr = (
                        target.attr
                        if isinstance(target, ast.Attribute)
                        else (target.id if isinstance(target, ast.Name) else None)
                    )
                    if attr not in ("batch_delete_service", "batch_delete_passes_user"):
                        continue
                    if attr == "batch_delete_service":
                        # 取赋值尾段标识符：OutAssetService.batch_delete_outasset → batch_delete_outasset
                        if isinstance(stmt.value, ast.Attribute) and isinstance(
                            stmt.value.attr, str
                        ):
                            service_name = stmt.value.attr
                    else:
                        passes_user = stmt.value
            if service_name is None or service_name in G6_G7_EXEMPT:
                continue
            if not (
                isinstance(passes_user, ast.Constant) and passes_user.value is True
            ):
                BLOCKING.append(
                    f"G-7 批量删除视图未接线 passes_user {rel}:{node.lineno} {node.name} "
                    f"（service={service_name}，需 batch_delete_passes_user = True）"
                )


def main(argv=None) -> int:
    global ROOT, BACKEND, FRONTEND
    parser = argparse.ArgumentParser(
        description="重复代码回归护栏 (G-1~G-3、G-5~G-9、G-11、G-12)"
    )
    parser.add_argument(
        "--root", type=Path, default=None, help="扫描根目录(默认仓库根)"
    )
    args = parser.parse_args(argv)

    BLOCKING.clear()
    WARNINGS.clear()
    ROOT = args.root if args.root is not None else DEFAULT_ROOT
    BACKEND = ROOT / "asset_management_backend"
    FRONTEND = ROOT / "vue-assetmanagement"

    check_g1_closed_patterns_absent()
    check_g2_operation_log_single_impl()
    check_g3_frontend_single_source()
    # C-2 导出面回潮拦截（G-3 扩展，BF-269）——实现抽离至 check_c2_export_surface.py
    # （本文件实测 462 逻辑行余量 38 行，不够本检查约 25-35 行，沿 G-11/G-12 先例
    # 预判性抽离）——main 仍单一入口：注入扫描根与 BLOCKING 聚合列表，退出码语义
    # 与 ci.yml 调用方式不变（DR-1）。
    check_c2_export_surface.set_scan_context(ROOT, FRONTEND, BLOCKING)
    check_c2_export_surface.check_c2_export_surface_absent()
    check_g5_no_shadow_modules()
    check_g6_batch_delete_services_carry_user()
    check_g7_view_batch_delete_wired()
    check_g8_enum_literals_absent()
    check_g9_batch_delete_user_kwonly_required()
    # G-11 实现抽离至 check_stale_pending.py（本文件增 G-11 后实测 524>500 逻辑行触限，
    # 按 BF-254 实施前拍板预案抽离）——main 仍单一入口：注入扫描根与 BLOCKING 聚合列表，
    # 退出码语义与 ci.yml 调用方式不变（DR-1）。
    check_stale_pending.set_scan_context(ROOT, BACKEND, FRONTEND, BLOCKING)
    check_stale_pending.check_g11_stale_pending_confirmation()
    # G-12 实现抽离至 check_user_context.py（本文件当前 457 逻辑行，增 G-12 后将逼近
    # 500 上限，沿 G-11 先例抽离）——main 仍单一入口：注入扫描根、BLOCKING 聚合列表、
    # AST 遍历器与豁免名单，退出码语义与 ci.yml 调用方式不变（DR-1）。
    check_user_context.set_scan_context(
        ROOT, BACKEND, BLOCKING, _iter_ast_trees, G6_G7_EXEMPT
    )
    check_user_context.check_g12_user_context_fail_closed()

    for item in BLOCKING:
        print(f"[BLOCK] {item}")
    for item in WARNINGS:
        print(f"[WARN] {item}")

    if BLOCKING:
        print(f"[RESULT] FAIL: {len(BLOCKING)} 个阻断项")
        return 1
    print("[RESULT] PASS: 重复代码回归护栏全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
