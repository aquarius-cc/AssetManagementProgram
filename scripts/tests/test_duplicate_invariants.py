"""重复代码回归护栏（G-1~G-3、G-5~G-9、G-11）自测：每条不变量造一个复发夹具证红，干净镜像证绿。

护栏：scripts/check_duplicate_invariants.py（进程内调用 main()，--root 注入夹具根）。
"""

from pathlib import Path

import check_duplicate_invariants as g
from helpers import write, write_bom

SVCS = "asset_management_backend/apps/assetmanagement/services/operation_log_service.py"
FORMAT = "vue-assetmanagement/src/utils/Format.ts"


def test_g1_closed_pattern_reappears_red(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "service.py",
        "def validate_asset_status():\n    pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-1" in capsys.readouterr().out


def test_g2_service_not_delegating_red(tmp_path, capsys):
    write(tmp_path / SVCS, "def query():\n    pass\n")
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-2" in capsys.readouterr().out


def test_g2_manager_reappears_red(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "x.py",
        "class AssetOperationLogManager:\n    pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-2" in capsys.readouterr().out


def test_g3_inline_mapping_red(tmp_path, capsys):
    text = 'import { ASSET_STATUS_MAP } from "./statusMapping";\n'
    text += "export const M = ASSET_STATUS_MAP;\n"
    text += "const X = { in_store: '在库' };\n"
    write(tmp_path / FORMAT, text)
    assert g.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "G-3" in out and "内联" in out


# ---------------- 批次 4b G-3 扩展自测（账本 C-16：全消费点覆盖 + 跨端 8 键全等） ----------------

ASSET_PY = "asset_management_backend/apps/assetmanagement/models/asset.py"
ASSET_TS = "vue-assetmanagement/src/types/asset.ts"
EIGHT_KEYS = [
    "broken",
    "damaged",
    "in_store",
    "in_use",
    "lost",
    "recycled_pending",
    "repairing",
    "scrapped",
]


def _asset_status_py(keys):
    body = "\n".join(f'    {k.upper()} = "{k}", "{k}"' for k in keys)
    return f"from django.db import models\n\nclass AssetStatus(models.TextChoices):\n{body}\n"


def _asset_current_status_ts(keys):
    """G-3 对称化夹具：前端键集锚为 types/asset.ts 的 AssetCurrentStatus 枚举（与后端 TextChoices 对称）。"""
    body = "\n".join(f"  {k.upper()} = '{k}'," for k in keys)
    return f"export enum AssetCurrentStatus {{\n{body}\n}}\n"


def _write_cross_end(tmp_path, backend_keys, frontend_keys):
    write(tmp_path / ASSET_PY, _asset_status_py(backend_keys))
    write(tmp_path / ASSET_TS, _asset_current_status_ts(frontend_keys))


def test_g3_component_inline_semantic_map_red(tmp_path, capsys):
    """组件 .vue 内联语义映射（C-16 形态清单）回潮即红。"""
    write(
        tmp_path / "vue-assetmanagement/src/components/X.vue",
        "<template><div/></template>\n"
        "<script setup>\n"
        "const typeColorMap: Record<string, string> = { approval: 'primary' }\n"
        "</script>\n",
    )
    _write_cross_end(tmp_path, EIGHT_KEYS, EIGHT_KEYS)
    assert g.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "G-3" in out and "内联状态语义映射回潮" in out


def test_g3_function_internal_map_red(tmp_path, capsys):
    """函数内 `const map: Record<string,string>` 形态（C-16 命令 A 命中形态）回潮即红。"""
    write(
        tmp_path / "vue-assetmanagement/src/views/Y.vue",
        "<template><div/></template>\n"
        "<script setup>\n"
        "function f() {\n"
        "  const map: Record<string, string> = { a: 'b' }\n"
        "  return map\n"
        "}\n"
        "</script>\n",
    )
    _write_cross_end(tmp_path, EIGHT_KEYS, EIGHT_KEYS)
    assert g.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "G-3" in out and "函数内联语义 map 回潮" in out


def test_g3_cross_end_key_divergence_red(tmp_path, capsys):
    """跨端键集分叉（双侧各 8 键但键名不一致）即红。"""
    frontend_keys = [k if k != "scrapped" else "scrapped_typo" for k in EIGHT_KEYS]
    _write_cross_end(tmp_path, EIGHT_KEYS, frontend_keys)
    assert g.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "G-3" in out and "键集分叉" in out


def test_g3_cross_end_unparseable_fail_closed(tmp_path, capsys):
    """后端 AssetStatus 块缺失/不可定位 → fail-closed 判红，不得静默跳过（G-0/B-31 族）。"""
    write(
        tmp_path / ASSET_PY,
        "from django.db import models\n\nclass Other(models.TextChoices):\n    A = 'a', 'a'\n",
    )
    write(tmp_path / ASSET_TS, _asset_current_status_ts(EIGHT_KEYS))
    assert g.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "G-3" in out and "未定位到 class AssetStatus" in out


def test_g3_cross_end_eight_keys_green(tmp_path, capsys):
    """干净镜像：双侧 8 键全等 + 组件零内联 → 绿。"""
    _write_cross_end(tmp_path, EIGHT_KEYS, EIGHT_KEYS)
    write(
        tmp_path / FORMAT,
        'import { ASSET_STATUS_MAP } from "./statusMapping";\n'
        "export const fmt = (s: string) => ASSET_STATUS_MAP[s];\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g5_shadow_file_red(tmp_path, capsys):
    write(
        tmp_path
        / "asset_management_backend"
        / "apps"
        / "assetmanagement"
        / "__init__.py",
        "",
    )
    write(
        tmp_path / "asset_management_backend" / "apps" / "assetmanagement.py",
        "class App:\n    pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-5" in capsys.readouterr().out


def test_green_compliant_fixture(tmp_path, capsys):
    write(tmp_path / SVCS, "class OperationLogSelector:\n    pass\n")
    write(
        tmp_path
        / "asset_management_backend"
        / "apps"
        / "assetmanagement"
        / "__init__.py",
        "",
    )
    write(
        tmp_path / FORMAT,
        'import { ASSET_STATUS_MAP } from "./statusMapping";\n'
        "export const fmt = (s: string) => ASSET_STATUS_MAP[s];\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


# --------------------------------------------------------------------------
# G-6：service 层批量删除必须携带 user 参数（BF-170）
# --------------------------------------------------------------------------


def test_g6_service_batch_delete_without_user_red(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "services" / "a.py",
        "class S:\n    def batch_delete_thing(self, ids):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-6" in capsys.readouterr().out


def test_g6_service_batch_delete_with_user_green(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "services" / "a.py",
        "class S:\n    def batch_delete_thing(self, ids, *, user):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g6_exempt_service_green(tmp_path, capsys):
    """豁免名单（system_admin-only 域）不带 user 亦绿。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "services" / "a.py",
        "class S:\n    def batch_delete_employee(self, jobcodes):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g6_single_file_services_layout_red(tmp_path, capsys):
    """范围谓词：文件名 == services.py 的单文件布局同样受检。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "y" / "services.py",
        "class S:\n    def batch_delete_widget(self, ids):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-6" in capsys.readouterr().out


def test_g6_views_dir_not_scanned(tmp_path, capsys):
    """views/ 下的 action 方法不受 G-6 约束（范围谓词仅 services）。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "views" / "a.py",
        "class V:\n    def batch_delete(self, request):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


# --------------------------------------------------------------------------
# G-7：view 层批量删除必须接线 batch_delete_passes_user = True（BF-170）
# --------------------------------------------------------------------------


def test_g7_view_batch_delete_unwired_red(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "views" / "a.py",
        "class V:\n    batch_delete_service = S.batch_delete_thing\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-7" in capsys.readouterr().out


def test_g7_view_batch_delete_wired_green(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "views" / "a.py",
        "class V:\n"
        "    batch_delete_service = S.batch_delete_thing\n"
        "    batch_delete_passes_user = True\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g7_wired_false_red(tmp_path, capsys):
    """接线为 False 同样红（形接线实未通）。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "views" / "a.py",
        "class V:\n"
        "    batch_delete_service = S.batch_delete_thing\n"
        "    batch_delete_passes_user = False\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-7" in capsys.readouterr().out


def test_g7_exempt_service_green(tmp_path, capsys):
    """豁免服务不接线亦绿（system_admin-only 域）。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "views" / "a.py",
        "class V:\n    batch_delete_service = S.batch_delete_department\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


# --------------------------------------------------------------------------
# G-8：role/employee_status 历史字面量回归拦截（M-08）
# --------------------------------------------------------------------------


def test_g8_role_kwarg_literal_red(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "em" / "views" / "a.py",
        'def f():\n    filter(role="dept_manager")\n',
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-8" in capsys.readouterr().out


def test_g8_status_assign_literal_red(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "em" / "services" / "a.py",
        "def f():\n    employee_status = 'left'\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-8" in capsys.readouterr().out


def test_g8_enum_call_form_green(tmp_path, capsys):
    write(
        tmp_path / "asset_management_backend" / "apps" / "em" / "services" / "a.py",
        "from apps.usermanagement.models import EmployeeRole\n"
        "def f():\n"
        "    filter(role=EmployeeRole.DEPT_MANAGER, employee_status=EmployeeStatus.ACTIVE)\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g8_non_whitelist_literal_green(tmp_path, capsys):
    """值域白名单外的字面量（如 asset_admin）不受 G-8 约束。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "em" / "views" / "a.py",
        "def f():\n    filter(role='asset_admin')\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g8_migrations_and_tests_not_scanned(tmp_path, capsys):
    """migrations/（CT-6 禁改）与 tests/（夹具）在范围外。"""
    write(
        tmp_path
        / "asset_management_backend"
        / "apps"
        / "em"
        / "migrations"
        / "0001.py",
        "def seed():\n    Employee.objects.create(role='dept_manager')\n",
    )
    write(
        tmp_path / "asset_management_backend" / "apps" / "em" / "tests" / "test_x.py",
        "def t():\n    Employee(employee_status='active')\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g8_docstring_noise_green(tmp_path, capsys):
    """docstring/help_text/错误文案中的字面量是 AST 字符串表达式，不构成 kwargs/赋值，不误红。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "em" / "views" / "a.py",
        "def f():\n"
        '    """示例: role=\'dept_manager\', employee_status=\'active\'"""\n'
        "    return '有效值为: active, left, retirement'\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# G-9：批删 service 的 user 必须 kw-only 必填（B-47 收口纪律）
# --------------------------------------------------------------------------


def test_g9_user_positional_form_red(tmp_path, capsys):
    """user 落在位置参数形态 → 红（G-9 管形态，user 存在性由 G-6 管）。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "services" / "a.py",
        "class S:\n    def batch_delete_thing(self, ids, user=None):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-9" in capsys.readouterr().out


def test_g9_user_kwonly_with_default_red(tmp_path, capsys):
    """user 在 kw-only 但带默认值（可选形态）→ 红。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "services" / "a.py",
        "class S:\n    def batch_delete_thing(self, ids, *, user=None):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-9" in capsys.readouterr().out


def test_g9_user_kwonly_required_green(tmp_path, capsys):
    """user 为 kw-only 必填 → 绿。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "services" / "a.py",
        "class S:\n    def batch_delete_thing(self, ids, *, user):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g9_exempt_green(tmp_path, capsys):
    """豁免名单（system_admin-only 域）不受 G-9 形态约束。"""
    write(
        tmp_path / "asset_management_backend" / "apps" / "x" / "services" / "a.py",
        "class S:\n    def batch_delete_department(self, jobcodes):\n        pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_real_repo_default_root_green(capsys):
    assert g.main([]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# B-31 缺陷族「解码序/静默跳过」证红用例（M-02，G-0 fail-closed）
# ---------------------------------------------------------------------------


def test_bom_batch_delete_service_missing_user_red(tmp_path, capsys):
    """证红：BOM .py 不得绕过 G-6（修复前 ast.parse 抛 SyntaxError → 静默跳过 → 假绿）。"""
    write_bom(
        tmp_path / SVCS,
        "from .selectors import OperationLogSelector\n"
        "def batch_delete_assets(items):\n    pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-6" in capsys.readouterr().out


def test_bom_enum_literal_red(tmp_path, capsys):
    """证红：BOM .py 不得绕过 G-8（合规 SVCS 随行写入，隔离 G-2 面）。"""
    write(tmp_path / SVCS, "from .selectors import OperationLogSelector\n")
    write_bom(
        tmp_path / "asset_management_backend" / "apps" / "assetmanagement" / "foo.py",
        "role = 'dept_manager'\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-8" in capsys.readouterr().out


def test_no_bom_batch_delete_control_red(tmp_path, capsys):
    """对照组：无 BOM 同型 G-6 夹具亦红（修的是堵绕过，不是变全红）。"""
    write(
        tmp_path / SVCS,
        "from .selectors import OperationLogSelector\n"
        "def batch_delete_warehouses(items):\n    pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-6" in capsys.readouterr().out


def test_syntax_error_is_red(tmp_path, capsys):
    """证红：语法破损非空 .py → G-0 阻断项（修复前静默跳过 → 假绿）。"""
    write(tmp_path / SVCS, "from .selectors import OperationLogSelector\n")
    write(
        tmp_path / "asset_management_backend" / "apps" / "broken.py",
        "def f(:\n    pass\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-0" in capsys.readouterr().out


def test_zero_byte_py_stays_green(tmp_path, capsys):
    """回归锚：零字节文件（现实仓 11 个 __init__.py 实例）合法跳过，不得 G-0 误红。"""
    write(tmp_path / SVCS, "from .selectors import OperationLogSelector\n")
    write(
        tmp_path
        / "asset_management_backend"
        / "apps"
        / "assetmanagement"
        / "__init__.py",
        "",
    )
    write(
        tmp_path
        / "asset_management_backend"
        / "apps"
        / "assetmanagement"
        / "services"
        / "__init__.py",
        "",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_undecodable_nonempty_is_red(tmp_path, capsys, monkeypatch):
    """证红（AR-1：不赌 gbk 字节行为，直接注入解码失败）：非空文件不可解码 → G-0。"""
    write(tmp_path / SVCS, "from .selectors import OperationLogSelector\n")
    write(tmp_path / "asset_management_backend" / "apps" / "weird.py", "x = 1\n")
    monkeypatch.setattr(g, "read_text", lambda path: "")
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-0" in capsys.readouterr().out


# ---- G-11: 已拍板口径滞留「待拍板/待确认」指针拦截（BF-254）四态自测 ----
# 夹具命名纪律：避开 secret/password/token/api_key 四词（kv 指纹护栏恒命中，BF-238 先例）。

G11_STALE_LINE = (
    "- **残余**：单价是否入 OC-3 表维持 `[待确认]`（BF-237 待拍板，本批不收敛）\n"
)
G11_EXEMPT_REL = "docs/BugFixed/Bug修复活账本.md"


def _g11_green_mirror(tmp_path):
    """干净镜像：G-2 必需服务文件在场，其余扫描根不存在 → 除 G-11 外全绿。"""
    write(tmp_path / SVCS, "from .selectors import OperationLogSelector\n")


def test_g11_exempt_anchor_hits_stay_green(tmp_path, capsys):
    """态①：豁免锚所在行命中 → 行级豁免，恒绿（锚与 G11_LINE_EXEMPTS 首锚同源）。"""
    _g11_green_mirror(tmp_path)
    write(tmp_path / G11_EXEMPT_REL, G11_STALE_LINE)
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g11_non_exempt_hit_is_red(tmp_path, capsys):
    """态②：非豁免路径命中（正向式「OC-3 …待确认」）→ G-11 阻断。"""
    _g11_green_mirror(tmp_path)
    write(tmp_path / "docs" / "Review" / "stale_report.md", G11_STALE_LINE)
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-11" in capsys.readouterr().out


def test_g11_reverse_word_order_hit_is_red(tmp_path, capsys):
    """态②b：反向式窄窗口（「待确认」在前、「脱敏登记表」在后，审查报告 :112 词序）→ G-11 阻断。"""
    _g11_green_mirror(tmp_path)
    write(
        tmp_path / "docs" / "Review" / "stale_report2.md",
        "**发现 2（P2·待确认）** 脱敏登记表覆盖面过窄，仅登记 employee_phone。\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-11" in capsys.readouterr().out


def test_g11_scripts_dir_not_scanned(tmp_path, capsys):
    """态③：scripts/ 内目标文本不扫（护栏正则字面量与夹具自身含目标文本，防自命中）。"""
    _g11_green_mirror(tmp_path)
    write(
        tmp_path / "scripts" / "check_stale_pending.py", f"# {G11_STALE_LINE.lstrip()}"
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g11_same_anchor_non_exempt_path_is_red(tmp_path, capsys):
    """态④：同内容锚置于非豁免路径 → 红（证「路径+内容锚」二元组路径绑定真实生效）。"""
    _g11_green_mirror(tmp_path)
    write(tmp_path / "docs" / "Review" / "impersonating.md", G11_STALE_LINE)
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-11" in capsys.readouterr().out


def test_g11_segment_exempt_bf237_head_sections_stay_green(tmp_path, capsys):
    """态①b：BF-237 段级豁免——## BF-237 起、### 五、止，段内命中恒绿；段外同级标题后命中红。"""
    _g11_green_mirror(tmp_path)
    # 行号自算（防拼接空行手工计数漂移）：段内命中行 5，段外命中行 13
    fixture_lines = [
        "## BF-237【已关闭】示例",  # 1
        "",  # 2
        "### 一、问题",  # 3
        "",  # 4
        "- 单价口径 [待确认] 待拍板",  # 5 段内 → 豁免
        "",  # 6
        "### 五、拍板记录",  # 7 段止点
        "",  # 8
        "已拍板。",  # 9
        "",  # 10
        "## BF-999【已关闭】示例",  # 11
        "",  # 12
        "- 单价口径 [待确认] 待拍板",  # 13 段外 → 判红
        "",  # 14
    ]
    in_segment_lineno, out_segment_lineno = 5, 13
    assert fixture_lines[in_segment_lineno - 1].startswith("- 单价口径")
    assert fixture_lines[out_segment_lineno - 1].startswith("- 单价口径")
    write(tmp_path / G11_EXEMPT_REL, "\n".join(fixture_lines) + "\n")
    assert g.main(["--root", str(tmp_path)]) == 1  # 仅 BF-999 段外命中 → 红
    out = capsys.readouterr().out
    assert "G-11" in out
    assert out.count("[BLOCK]") == 1  # 唯一阻断项
    # 精确行号（BLOCK 文案经 as_posix 输出正斜杠相对路径）：段内行豁免、段外行判红
    assert f"docs/BugFixed/{G11_EXEMPT_REL.split('/')[-1]}:{out_segment_lineno}" in out
    assert (
        f"docs/BugFixed/{G11_EXEMPT_REL.split('/')[-1]}:{in_segment_lineno}" not in out
    )


def test_g11_real_repo_green_anchor():
    """真仓绿锚：无 --root 默认扫真实仓——7 处历史滞留 + 本批元文本全豁免 → PASS（零假红）。"""
    assert g.main([]) == 0


# ---------------- G-12 用户上下文失败关闭自测（B-47 后续批次） ----------------


def _g12_green_mirror(tmp_path):
    """干净镜像：G-2 必需服务文件在场 + 一合规 service/selector 文件（user 必填无守卫）→ 除 G-12 外全绿。"""
    write(tmp_path / SVCS, "from .selectors import OperationLogSelector\n")
    # 合规 service: user kw-only 必填、无条件调用作用域单源（G-12 双谓词下恒绿）
    write(
        tmp_path
        / "asset_management_backend/apps/assetmanagement/services/compliant_service.py",
        "from apps.assetmanagement.selectors.asset_selector import AssetSelector\n"
        "\n"
        "\n"
        "def do_thing(recordcode, *, user):\n"
        "    AssetSelector.ensure_asset_visible(obj.asset_recordcode, user)\n"
        "    return recordcode\n",
    )
    # 合规 selector 单文件形态（unregisteredasset 用 selectors.py）
    write(
        tmp_path / "asset_management_backend/apps/unregisteredasset/selectors.py",
        "from core.department_scope import get_asset_linked_queryset_for_user\n"
        "\n"
        "\n"
        "def get_qs(user, qs):\n"
        "    return get_asset_linked_queryset_for_user(user, qs)\n",
    )


def test_g12_user_param_default_in_service_red(tmp_path, capsys):
    """判红①：services/ 中 user 形参带默认值（可选形态回潮）→ G-12 阻断。"""
    _g12_green_mirror(tmp_path)
    write(
        tmp_path
        / "asset_management_backend/apps/assetmanagement/services/bad_service.py",
        "def do_thing(user=None):\n    return user\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-12" in capsys.readouterr().out


def test_g12_user_param_default_kwonly_red(tmp_path, capsys):
    """判红①b：kw-only user 带默认值（形态 B，与 G-9 同构）→ G-12 阻断。"""
    _g12_green_mirror(tmp_path)
    write(
        tmp_path
        / "asset_management_backend/apps/assetmanagement/services/bad_kwonly.py",
        "def do_thing(*, user=None):\n    return user\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-12" in capsys.readouterr().out


def test_g12_user_param_default_in_selector_red(tmp_path, capsys):
    """判红①c：selectors/ 中 user 形参带默认值 → G-12 阻断（范围含 selectors）。"""
    _g12_green_mirror(tmp_path)
    write(
        tmp_path
        / "asset_management_backend/apps/assetmanagement/selectors/bad_selector.py",
        "def get_by_code(asset_code, user=None):\n    return asset_code\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-12" in capsys.readouterr().out


def test_g12_user_guard_calls_scope_source_red(tmp_path, capsys):
    """判红②：If.test 含 user 且体部调用作用域单源（fail-open 守卫回潮）→ G-12 阻断。"""
    _g12_green_mirror(tmp_path)
    write(
        tmp_path
        / "asset_management_backend/apps/assetmanagement/services/bad_guard.py",
        "from apps.assetmanagement.selectors.asset_selector import AssetSelector\n"
        "\n"
        "\n"
        "def do_thing(asset, user):\n"
        "    if user is not None:\n"
        "        AssetSelector.ensure_asset_visible(asset, user)\n"
        "    return asset\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    assert "G-12" in capsys.readouterr().out


def test_g12_guard_in_tests_dir_not_scanned(tmp_path, capsys):
    """范围排除：tests/ 内守卫回潮不扫（与 G-6/G-9 口径一致）→ 恒绿。"""
    _g12_green_mirror(tmp_path)
    write(
        tmp_path
        / "asset_management_backend/apps/assetmanagement/tests/test_bad_guard.py",
        "from apps.assetmanagement.selectors.asset_selector import AssetSelector\n"
        "\n"
        "\n"
        "def test_x(asset, user):\n"
        "    if user is not None:\n"
        "        AssetSelector.ensure_asset_visible(asset, user)\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g12_guard_in_migrations_dir_not_scanned(tmp_path, capsys):
    """范围排除：migrations/ 内守卫回潮不扫 → 恒绿。"""
    _g12_green_mirror(tmp_path)
    write(
        tmp_path
        / "asset_management_backend/apps/assetmanagement/migrations/bad_guard.py",
        "from apps.assetmanagement.selectors.asset_selector import AssetSelector\n"
        "\n"
        "\n"
        "def migration_x(asset, user):\n"
        "    if user is not None:\n"
        "        AssetSelector.ensure_asset_visible(asset, user)\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g12_out_of_scope_app_not_scanned(tmp_path, capsys):
    """范围限定：非 assetmanagement/unregisteredasset 应用域内守卫回潮不扫 → 恒绿。"""
    _g12_green_mirror(tmp_path)
    write(
        tmp_path / "asset_management_backend/apps/usermanagement/services/bad_guard.py",
        "from apps.assetmanagement.selectors.asset_selector import AssetSelector\n"
        "\n"
        "\n"
        "def do_thing(asset, user):\n"
        "    if user is not None:\n"
        "        AssetSelector.ensure_asset_visible(asset, user)\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_g12_real_repo_green_anchor():
    """真仓绿锚：无 --root 默认扫真实仓——提交 1-3 已收口 35 签名 + 25 守卫 → G-12 0 违规 PASS。"""
    assert g.main([]) == 0


# ---------------- C-2 导出面回潮自测（G-3 扩展，BF-269） ----------------

STATUS_MAPPING_TS = "vue-assetmanagement/src/utils/statusMapping.ts"
OUTASSET_TS = "vue-assetmanagement/src/types/outasset.ts"
STATUS_TAG_VUE = "vue-assetmanagement/src/components/commoncomponents/StatusTag.vue"

# 真仓 StatusTag.vue:1-13 头注释实锤形态：HTML 注释体内部行不以 <!-- 开头，
# 仅按行首 <!-- 跳过不足以覆盖（状态机存在的理由）
_G3_C2_JSDOC_COMMENT = (
    "<!--\n"
    "@file 状态标签组件\n"
    "  - detils/OutAssetBasicDetails.vue: 出库详情状态展示\n"
    "  - utils/statusMapping: 状态枚举映射表\n"
    "-->\n"
)


def test_c2_export_decl_in_exempt_file_red(tmp_path, capsys):
    """export 回潮红：刻意写在 statusMapping.ts（正处 G3_SCAN_EXEMPT）——
    直证新检查不复用豁免集，豁免洞已封。"""
    write(
        tmp_path / STATUS_MAPPING_TS,
        "import { AssetCurrentStatus } from '@/types/asset'\n"
        "export const OUTASSET_STATUS_MAP = { in_store: '在库' }\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "G-3" in out and "导出面回潮" in out


def test_c2_reexport_as_outasset_current_status_red(tmp_path, capsys):
    """re-export 回潮红：OP-14 历史形态 export { X as OutAssetCurrentStatus }。"""
    write(
        tmp_path / OUTASSET_TS,
        "export { AssetCurrentStatus as OutAssetCurrentStatus }\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "G-3" in out and "导出面回潮" in out


def test_c2_status_tag_outasset_branch_red(tmp_path, capsys):
    """StatusTag.vue mapType outasset 分支回潮红（联合类型与 MAP_SELECTOR 两面）。"""
    write(
        tmp_path / STATUS_TAG_VUE,
        "<template><div/></template>\n"
        "<script setup lang=\"ts\">\n"
        "const props = defineProps<{\n"
        "  mapType?: 'asset' | 'outasset'\n"
        "}>()\n"
        "</script>\n",
    )
    assert g.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "G-3" in out and "mapType outasset 分支" in out


def test_c2_jsdoc_comment_mentions_stay_green(tmp_path, capsys):
    """绿：真仓 outasset.ts:50 实锤 JSDoc 形态——注释体提及四符号名不判红
    （HTML 注释体 + 星号行双形态；状态机覆盖）。"""
    write(
        tmp_path / OUTASSET_TS,
        "/**\n"
        " * [OP-14/DR-1] 原 OutAssetCurrentStatus 枚举与 AssetCurrentStatus 8 值完全重复，\n"
        " * [C-2 收口 2026-12-24] 别名 re-export 已删除（零消费者）。\n"
        " */\n"
        "export interface OutAssetDetail { recordcode: string }\n",
    )
    write(tmp_path / STATUS_TAG_VUE, _G3_C2_JSDOC_COMMENT + "<template><div/></template>\n")
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_c2_zero_byte_ts_stays_green(tmp_path, capsys):
    """绿：零字节 .ts 合法跳过（新模块 st_size 保护 + 修复后 _check_g3_inline_maps
    :261 口径对齐——main 层双覆盖，任一缺位此处即红）。"""
    write(tmp_path / "vue-assetmanagement/src/types/empty.ts", "")
    assert g.main(["--root", str(tmp_path)]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out


def test_c2_real_repo_green_anchor(tmp_path):
    """真仓双拍探针（tmp_path 等价变异，零工作树写入）：
    第一拍复制真仓 statusMapping.ts 原文 → 绿（兼证真仓现文件零误红，注释留痕被
    状态机正确跳过）；第二拍追加回潮 export 行 → 红且含 G-3 导出面回潮标记。"""
    import shutil

    real_src = (
        Path(__file__).resolve().parents[2] / "vue-assetmanagement" / "src" / "utils" / "statusMapping.ts"
    )
    assert real_src.exists(), f"真仓锚文件缺失: {real_src}"
    mirror = tmp_path / "vue-assetmanagement" / "src" / "utils"
    mirror.mkdir(parents=True)
    shutil.copy(real_src, mirror / "statusMapping.ts")
    # 第一拍：原样复制 → 绿
    assert g.main(["--root", str(tmp_path)]) == 0
    # 第二拍：追加回潮行 → 红（G3_SCAN_EXEMPT 内文件，直证豁免洞已封）
    with open(mirror / "statusMapping.ts", "a", encoding="utf-8") as f:
        f.write("\nexport const OUTASSET_STATUS_MAP = ASSET_STATUS_MAP\n")
    assert g.main(["--root", str(tmp_path)]) == 1


def test_c2_real_repo_default_green(capsys):
    """真仓绿锚：无 --root 默认扫真实仓——C-2 已收口（2026-12-24）→ 导出面 0 违规 PASS。"""
    assert g.main([]) == 0
    assert "[RESULT] PASS" in capsys.readouterr().out
