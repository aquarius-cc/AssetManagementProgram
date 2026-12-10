"""FR-9 编辑定位键契约护栏自测：先证红后证绿（变异敏感性）。

夹具在 tmp_path 构造最小仓库结构，不触碰真实代码库。
"""

from pathlib import Path

import pytest
from check_edit_form_contract import check_contract

FORM_REL = "vue-assetmanagement/src/components/componentsdetails/detils/StorageForm.vue"
STORE_REL = "vue-assetmanagement/src/stores/storageStore.ts"
SPEC_REL = "vue-assetmanagement/src/components/componentsdetails/detils/__tests__/StorageForm.spec.ts"
ENTRY_REL = "vue-assetmanagement/src/components/componentsdetails/StorageDetails.vue"


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    write(
        tmp_path / FORM_REL,
        "<script setup>\nconst isEdit = computed(() => !!route.query.code)\n"
        "await store.update({ recordcode: route.query.code })\n</script>\n",
    )
    write(
        tmp_path / STORE_REL, "createEntityStore('storage', { idKey: 'recordcode' })\n"
    )
    write(
        tmp_path / SPEC_REL,
        "// [FR-9-EDIT-CASE]\nexpect(payload).toHaveProperty('recordcode')\n",
    )
    write(
        tmp_path / ENTRY_REL,
        "router.push({ name: 'StorageForm', query: { code: row.recordcode } })\n",
    )
    return tmp_path


def contract(**overrides):
    base = {
        "forms": [
            {
                "formFile": FORM_REL,
                "routeName": "StorageForm",
                "entryFiles": [ENTRY_REL],
                "allowedQueryKeys": ["code"],
                "modeKey": "code",
                "storeFile": STORE_REL,
                "storeIdKey": "recordcode",
                "submitMode": "store-update",
                "submitIdKey": "recordcode",
                "specFile": SPEC_REL,
                "behaviorAsserted": True,
            }
        ],
        "excluded": [],
    }
    base.update(overrides)
    return base


def test_green_anchor(repo: Path):
    blocking, warnings = check_contract(repo, contract())
    assert blocking == []
    assert warnings == []


def test_e1a_form_reads_unregistered_key(repo: Path):
    write(
        repo / FORM_REL,
        "const isEdit = computed(() => !!route.query.recordcode)\n",
    )
    blocking, _ = check_contract(repo, contract())
    assert any("表单读取未登记 query 键" in b for b in blocking)


def test_e1a_comment_line_not_false_positive(repo: Path):
    # 注释里的 route.query.id 不应触发误报（DamagedAssetForm 历史教训）
    write(
        repo / FORM_REL,
        "// 模式判断：route.query.id 存在为编辑模式\n"
        "const isEdit = computed(() => !!route.query.code)\n",
    )
    blocking, _ = check_contract(repo, contract())
    assert blocking == []


def test_e1b_entry_push_unregistered_key(repo: Path):
    write(
        repo / ENTRY_REL,
        "router.push({ name: 'StorageForm', query: { recordcode: row.recordcode } })\n",
    )
    blocking, _ = check_contract(repo, contract())
    assert any("跳转携带未登记 query 键" in b for b in blocking)


def test_e2_store_id_key_mismatch(repo: Path):
    write(repo / STORE_REL, "createEntityStore('storage', { idKey: 'storage_code' })\n")
    blocking, _ = check_contract(repo, contract())
    assert any("store idKey 不一致" in b for b in blocking)


def test_e3_spec_missing_marker(repo: Path):
    write(repo / SPEC_REL, "expect(payload).toHaveProperty('recordcode')\n")
    blocking, _ = check_contract(repo, contract())
    assert any("缺少 [FR-9-EDIT-CASE] 标记" in b for b in blocking)


def test_e3_store_update_missing_submit_key(repo: Path):
    write(repo / SPEC_REL, "// [FR-9-EDIT-CASE]\nexpect(payload).toBeTruthy()\n")
    blocking, _ = check_contract(repo, contract())
    assert any("缺少提交定位键字面量" in b for b in blocking)


def test_e3_static_only_skips_submit_key(repo: Path):
    write(repo / SPEC_REL, "// [FR-9-EDIT-CASE]\nexpect(payload).toBeTruthy()\n")
    c = contract()
    c["forms"][0]["behaviorAsserted"] = False
    blocking, _ = check_contract(repo, c)
    assert blocking == []


def test_behavior_asserted_must_be_bool(repo: Path):
    c = contract()
    c["forms"][0]["behaviorAsserted"] = "yes"
    blocking, _ = check_contract(repo, c)
    assert any("behaviorAsserted 必须为布尔值" in b for b in blocking)


def test_e3_batch_requires_recordcode_expression(repo: Path):
    write(repo / FORM_REL, "const isEdit = computed(() => !!route.query.code)\n")
    write(repo / SPEC_REL, "// [FR-9-EDIT-CASE]\nexpect(payload).toBeTruthy()\n")
    c = contract()
    c["forms"][0]["submitMode"] = "batch"
    blocking, _ = check_contract(repo, c)
    assert any("batch 表单未找到 recordcode" in b for b in blocking)


def test_e3_batch_static_only_skips_recordcode_expression(repo: Path):
    write(repo / FORM_REL, "const isEdit = computed(() => !!route.query.code)\n")
    write(repo / SPEC_REL, "// [FR-9-EDIT-CASE]\nexpect(payload).toBeTruthy()\n")
    c = contract()
    c["forms"][0]["submitMode"] = "batch"
    c["forms"][0]["behaviorAsserted"] = False
    blocking, _ = check_contract(repo, c)
    assert blocking == []


def test_e4_unregistered_form(repo: Path):
    write(
        repo
        / "vue-assetmanagement/src/components/componentsdetails/detils/NewForm.vue",
        "x",
    )
    blocking, _ = check_contract(repo, contract())
    assert any("未登记且未 excluded 的编辑表单" in b for b in blocking)


def test_e4_excluded_form_not_flagged(repo: Path):
    write(
        repo
        / "vue-assetmanagement/src/components/componentsdetails/detils/NewForm.vue",
        "x",
    )
    c = contract(
        excluded=[
            {
                "formFile": "vue-assetmanagement/src/components/componentsdetails/detils/NewForm.vue",
                "reason": "test",
            }
        ]
    )
    blocking, _ = check_contract(repo, c)
    assert blocking == []


def test_missing_registered_file_is_blocking(repo: Path):
    (repo / FORM_REL).unlink()
    blocking, _ = check_contract(repo, contract())
    assert any("契约登记文件不存在" in b for b in blocking)
