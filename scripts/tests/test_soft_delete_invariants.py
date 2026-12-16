# -*- coding: utf-8 -*-
"""软删写集封闭不变量护栏自测：逐规则先证红，再证绿（D-16/W-3，CT-4）。

护栏：scripts/check_soft_delete_invariants.py（进程内调用 main()，--root 注入夹具）。
断言面（红夹具矩阵逐规则显式化）：
  A1 常量缺失 → 红；定义次数≠1（重复定义）→ 红；值≠封闭二元组（多字段/错值）→ 红
  A2 常量缺失（fail-closed，与 A1 消息区分）→ 红；歧义 → 红；值含 is_active → 红
  B  save(update_fields=[... "is_deleted" ...]) 字面量回潮 → 红（白名单=结构判定，
     常量定义节点天然豁免；禁行号白名单）
  C  is_active 与 is_deleted 同处 update_fields → 红（正交红线）
  D  直接继承 BaseModel 的类自定义 delete() → 红（覆写未审批；能力边界：
     静态仅识别直接继承，间接子类由 T6 运行时枚举兜底）
  G-0 非空不可解码 / SyntaxError → BLOCKING 红；零字节合法豁免 → 绿
  真仓绿锚：test_real_repo_default_root_green（步骤②③ 落地后转绿，D-16 收口终态）

夹具树结构（helpers.write 只写 UTF-8 无 BOM）：
  <root>/asset_management_backend/core/models.py        —— 常量真源（可被夹具改写）
  <root>/asset_management_backend/apps/demo/models.py   —— BaseModel 子类 + delete() 覆写
"""

import check_soft_delete_invariants as sd
from helpers import write

# ---- 夹具源模板 ----
# 常量定义节点（结构白名单锚：该节点不进 B 探测分支）
CONST_DEF = (
    "from typing import Final\n\n"
    'SOFT_DELETE_UPDATE_FIELDS: Final = ("is_deleted", "updated_at")\n'
)
CONST_DEF_WRONG_ORDER = 'SOFT_DELETE_UPDATE_FIELDS: Final = ("updated_at", "is_deleted")\n'
CONST_DEF_EXTRA_FIELD = 'SOFT_DELETE_UPDATE_FIELDS: Final = ("is_deleted", "updated_at", "is_active")\n'
CONST_DEF_WITH_IS_ACTIVE = 'SOFT_DELETE_UPDATE_FIELDS: Final = ("is_deleted", "updated_at", "is_active")\n'

# 基类模板：含 delete() 引常量的标准形态（步骤② 落地形态的夹具镜像）
BASE_CLEAN = (
    CONST_DEF
    + "\n\nclass BaseModel:\n"
    "    def delete(self):\n"
    "        self.save(update_fields=list(SOFT_DELETE_UPDATE_FIELDS))\n"
)
# 基类模板：delete() 用字面量写集（B 回潮形态——常量在但 delete 未引用）
BASE_LITERAL_DELETE = (
    CONST_DEF
    + "\n\nclass BaseModel:\n"
    "    def delete(self):\n"
    '        self.save(update_fields=["is_deleted", "updated_at"])\n'
)
# 服务层字面量回潮（B 红夹具）。注意：护栏 B 探测的是「调用点字面量实参」，
# obj.is_deleted = True 是 Attribute 赋值节点，B/C 结构性不探测（D-16 收敛后
# mixin 形态即此类——消除的是字面量写集，不是墓碑赋值本身）。
SERVICE_LITERAL = (
    "class Svc:\n"
    "    def kill(self, obj):\n"
    '        obj.save(update_fields=["is_deleted", "updated_at"])\n'
)
# C 红夹具：is_active 与 is_deleted 同写集（无 is_deleted 赋值行，隔离 C 信号）
SERVICE_C_VIOLATION = (
    "class Svc:\n"
    "    def kill(self, obj):\n"
    '        obj.save(update_fields=["is_active", "is_deleted"])\n'
)
# D 红夹具：直接继承 BaseModel 的类自定义 delete()。覆写体用 pass（不含任何
# 字面量写集），隔离 D 信号——否则覆写体内字面量会同时触发 B 红掩盖 D 断言。
APP_OVERRIDE = (
    "from core.models import BaseModel\n\n\n"
    "class DemoModel(BaseModel):\n"
    "    def delete(self):\n"
    "        pass\n"
)
APP_CLEAN = "from core.models import BaseModel\n\n\nclass DemoModel(BaseModel):\n    name = \"demo\"\n"


def _tree(tmp_path, base_source, app_source=APP_CLEAN, service_source=None):
    """构造夹具树：core/models.py + apps/demo/models.py（+ 可选 service 字面量）。"""
    write(tmp_path / "asset_management_backend" / "core" / "models.py", base_source)
    write(tmp_path / "asset_management_backend" / "apps" / "demo" / "models.py", app_source)
    if service_source is not None:
        write(tmp_path / "asset_management_backend" / "apps" / "demo" / "services.py", service_source)
    return sd.main(["--root", str(tmp_path)])


# ---- A1 封闭性 ----

def test_a1_missing_constant_is_red(tmp_path, capsys):
    """A1 红：无常量定义（步骤① 首红形态）→ 定义次数 0 ≠ 1"""
    rc = _tree(tmp_path, "class BaseModel:\n    pass\n")
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则A1" in out and "定义次数 0 ≠ 1" in out


def test_a1_duplicate_definition_is_red(tmp_path, capsys):
    """A1 红：常量重复定义（歧义）→ 定义次数 2 ≠ 1"""
    rc = _tree(tmp_path, CONST_DEF + "\n" + CONST_DEF)
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则A1" in out and "定义次数 2 ≠ 1" in out


def test_a1_wrong_value_extra_field_is_red(tmp_path, capsys):
    """A1 红：值多字段（扩写）→ 值≠封闭二元组"""
    rc = _tree(tmp_path, CONST_DEF_EXTRA_FIELD.replace("is_active", "extra_field")
              + "\n\nclass BaseModel:\n    pass\n")
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则A1" in out and "extra_field" in out


def test_a1_wrong_value_order_is_red(tmp_path, capsys):
    """A1 红：值元素相同但顺序错 → 元组相等判定为≠（封闭二元组精确匹配）"""
    rc = _tree(tmp_path, CONST_DEF_WRONG_ORDER + "\n\nclass BaseModel:\n    pass\n")
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则A1" in out


# ---- A2 显式红线（fail-closed，消息与 A1 区分）----

def test_a2_missing_constant_fail_closed_is_red(tmp_path, capsys):
    """A2 红：常量缺失时 fail-closed 同判红（消除 A1 红 A2 绿歧义信号）"""
    rc = _tree(tmp_path, "class BaseModel:\n    pass\n")
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则A2" in out and "缺失或歧义" in out and "fail-closed" in out


def test_a2_duplicate_definition_is_red(tmp_path, capsys):
    """A2 红：重复定义（歧义）→ fail-closed 判红，红线无法在歧义真源时验证"""
    rc = _tree(tmp_path, CONST_DEF + "\n" + CONST_DEF)
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则A2" in out


def test_a2_value_contains_is_active_is_red(tmp_path, capsys):
    """A2 红：常量值含 is_active → 显式红线（永久禁入写集）"""
    rc = _tree(tmp_path, CONST_DEF_WITH_IS_ACTIVE + "\n\nclass BaseModel:\n    pass\n")
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则A2" in out and "is_active" in out and "正交" in out


# ---- B 单一真源 ----

def test_b_literal_write_set_regression_is_red(tmp_path, capsys):
    """B 红：服务层 save(update_fields=[字面量含 is_deleted]) 回潮 → 必须引用常量"""
    rc = _tree(tmp_path, BASE_CLEAN, service_source=SERVICE_LITERAL)
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则B" in out and "字面量写集回潮" in out and "services.py" in out


def test_b_constant_definition_node_is_exempt_green(tmp_path, capsys):
    """B 结构白名单：常量定义节点 + delete() 引常量（list(...) 非字面量）→ 绿。

    同时证「禁行号白名单」：豁免来自结构判定（定义节点不进 B 分支），
    删除常量定义行（模拟行号豁免失效场景之外的真实回潮）仍红。
    """
    rc = _tree(tmp_path, BASE_CLEAN)
    assert rc == 0
    assert "[PASS]" in capsys.readouterr().out


def test_b_delete_with_literal_despite_constant_is_red(tmp_path, capsys):
    """B 红：常量在但 delete() 仍用字面量写集（真源未收敛）→ 回潮"""
    rc = _tree(tmp_path, BASE_LITERAL_DELETE)
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则B" in out and "models.py" in out


# ---- C 正交红线 ----

def test_c_is_active_with_is_deleted_same_write_set_is_red(tmp_path, capsys):
    """C 红：is_active 与 is_deleted 同处 update_fields → 语义正交违反"""
    rc = _tree(tmp_path, BASE_CLEAN, service_source=SERVICE_C_VIOLATION)
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则C" in out and "正交红线" in out


# ---- D 覆写探测 ----

def test_d_direct_subclass_delete_override_is_red(tmp_path, capsys):
    """D 红：直接继承 BaseModel 的类自定义 delete() → 须 §5.2 审批 + 豁免登记"""
    rc = _tree(tmp_path, BASE_CLEAN, app_source=APP_OVERRIDE)
    out = capsys.readouterr().out
    assert rc == 1
    assert "规则D" in out and "DemoModel" in out and "§5.2" in out


def test_d_clean_direct_subclass_is_green(tmp_path, capsys):
    """D 绿：直接继承但无 delete() 覆写 → 通过"""
    rc = _tree(tmp_path, BASE_CLEAN, app_source=APP_CLEAN)
    assert rc == 0


# ---- G-0 fail-closed ----

def test_g0_nonempty_undecodable_is_red(tmp_path, capsys):
    """G-0 红：非空但三种编码均不可解码 → BLOCKING，禁静默跳过"""
    write(tmp_path / "asset_management_backend" / "core" / "models.py", BASE_CLEAN)
    target = tmp_path / "asset_management_backend" / "apps" / "demo" / "bad.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"\xff\xff\xff")  # utf-8-sig/utf-8/gbk 全部解码失败
    rc = sd.main(["--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "G-0" in out and "不可解码" in out and "bad.py" in out


def test_g0_syntaxerror_is_red(tmp_path, capsys):
    """G-0 红：SyntaxError → BLOCKING（自捕 parse_module），禁静默跳过"""
    write(tmp_path / "asset_management_backend" / "core" / "models.py", BASE_CLEAN)
    target = tmp_path / "asset_management_backend" / "apps" / "demo" / "broken.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("def f(:\n", encoding="utf-8")
    rc = sd.main(["--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "G-0" in out and "SyntaxError" in out and "broken.py" in out


def test_g0_zero_byte_file_is_exempt_green(tmp_path, capsys):
    """G-0 豁免：零字节合法空文件跳过，不触发 BLOCKING"""
    write(tmp_path / "asset_management_backend" / "core" / "models.py", BASE_CLEAN)
    target = tmp_path / "asset_management_backend" / "apps" / "demo" / "empty.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"")
    rc = sd.main(["--root", str(tmp_path)])
    assert rc == 0


def test_g0_tests_and_migrations_excluded_green(tmp_path, capsys):
    """G-0/扫描域：tests/ 与 migrations/ 内字面量回潮不参与断言（is_test/is_migration 排除）"""
    write(tmp_path / "asset_management_backend" / "core" / "models.py", BASE_CLEAN)
    write(
        tmp_path / "asset_management_backend" / "apps" / "demo" / "tests" / "test_x.py",
        "class T:\n    def kill(self, obj):\n"
        '        obj.save(update_fields=["is_deleted", "updated_at"])\n',
    )
    write(
        tmp_path / "asset_management_backend" / "apps" / "demo" / "migrations" / "0001_x.py",
        "class M:\n    def kill(self, obj):\n"
        '        obj.save(update_fields=["is_deleted", "updated_at"])\n',
    )
    rc = sd.main(["--root", str(tmp_path)])
    assert rc == 0


# ---- 真仓绿锚（D-16 收口终态；步骤②③ 落地前真仓为红——首红取证由直跑承担）----

def test_real_repo_default_root_green(capsys):
    rc = sd.main([])
    assert rc == 0
    assert "[PASS]" in capsys.readouterr().out
