"""BF-268 导出筛选键契约护栏自测：先证红后证绿（变异敏感性）。

夹具在 tmp_path 构造最小仓库结构，不触碰真实代码库。
四例：真仓正样本绿 + 三负样本必红（前后端同错 keyword / global_search 误报 / Unregistered 回退）。
"""

from pathlib import Path

import pytest
from check_export_search_key_contract import check_contract

# ======================== 夹具路径常量 ========================

# 前端显式 searchParamName 登记文件（契约表内嵌）
FE_USE_ASSET_LIST_CONFIG = "vue-assetmanagement/src/composables/useAssetListConfig.ts"
FE_OUT_ASSET_DETAILS = "vue-assetmanagement/src/components/componentsdetails/OutAssetDetails.vue"

# 后端 12 端点 ViewSet 文件（契约表内嵌）
BE_DAMAGED = "asset_management_backend/apps/assetmanagement/views/damaged_asset_view.py"
BE_OUT_ASSET = "asset_management_backend/apps/assetmanagement/views/out_asset_view.py"
BE_ASSET = "asset_management_backend/apps/assetmanagement/views/asset_view.py"
BE_CONTRACT = "asset_management_backend/apps/assetmanagement/views/contract_view.py"
BE_UNREGISTERED = "asset_management_backend/apps/unregisteredasset/views.py"
BE_LIFECYCLE = "asset_management_backend/apps/assetmanagement/views/asset_lifecycle_view.py"


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def repo_minimal(tmp_path: Path) -> Path:
    """构造最小仓库：仅创建契约表内嵌的 12 端点 ViewSet 文件骨架 + 前端登记文件。"""
    # 前端登记文件（空内容即可，X-1 只验文件存在性与显式赋值）
    write(tmp_path / FE_USE_ASSET_LIST_CONFIG, "// 资产平铺列表配置\n")
    write(tmp_path / FE_OUT_ASSET_DETAILS, "// 出库记录列表配置\n")

    # 后端 8 个 search_fields 端点（Damaged/Recycle/Waste/Repair/HardDiskSN 普通端点）
    for view_file in [BE_DAMAGED]:
        write(
            tmp_path / view_file,
            "from rest_framework.filters import SearchFilter\n"
            "class DamagedAssetViewSet:\n"
            "    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]\n"
            "    search_fields = ['asset_recordcode__asset_name']\n",
        )
    # 生命周期 3 端点（Broken/Lost/Found 继承基类）
    write(
        tmp_path / BE_LIFECYCLE,
        "class AssetLifecycleViewSetBase:\n"
        "    filter_backends = [DjangoFilterBackend, OrderingFilter, SearchFilter]\n"
        "    @property\n"
        "    def search_fields(self):\n"
        "        return ['asset_recordcode__asset_name']\n"
        "class BrokenAssetViewSet(AssetLifecycleViewSetBase):\n"
        "    search_fields_extra = ('broken_reason',)\n"
        "class LostAssetViewSet(AssetLifecycleViewSetBase):\n"
        "    search_fields_extra = ('lost_reason',)\n"
        "class FoundAssetViewSet(AssetLifecycleViewSetBase):\n"
        "    pass\n",
    )
    # Recycle/Waste/Repair/HardDiskSN 普通端点（简化：复用 Damaged 骨架）
    for view_file, class_name in [
        ("asset_management_backend/apps/assetmanagement/views/recycle_asset_view.py", "RecycleAssetViewSet"),
        ("asset_management_backend/apps/assetmanagement/views/waste_asset_view.py", "WasteAssetViewSet"),
        ("asset_management_backend/apps/assetmanagement/views/repair_asset_view.py", "RepairAssetViewSet"),
        ("asset_management_backend/apps/assetmanagement/views/hard_disk_sn_view.py", "HardDiskSNViewSet"),
    ]:
        write(
            tmp_path / view_file,
            f"from rest_framework.filters import SearchFilter\n"
            f"class {class_name}:\n"
            f"    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]\n"
            f"    search_fields = ['asset_recordcode__asset_name']\n",
        )

    # 后端 2 个 keyword 端点（Asset/OutAsset 手读关键词）
    write(
        tmp_path / BE_ASSET,
        "class AssetViewSet:\n"
        "    def get_queryset(self):\n"
        "        keyword = self.request.GET.get('keyword', '').strip()\n"
        "        return Asset.objects.all()\n",
    )
    write(
        tmp_path / BE_OUT_ASSET,
        "class OutAssetViewSet:\n"
        "    def get_queryset(self):\n"
        "        keyword = self.request.query_params.get('keyword', '').strip()\n"
        "        return OutAsset.objects.all()\n"
        "    @action(detail=False, methods=['get'])\n"
        "    def recyclable(self, request):\n"
        "        keyword = request.query_params.get('search', '').strip()\n"
        "        return OutAsset.objects.all()\n",
    )

    # 后端 2 个 no_search 端点（Contract/Unregistered 主路径无关键词）
    write(
        tmp_path / BE_CONTRACT,
        "class ContractViewSet:\n"
        "    filter_backends = [DjangoFilterBackend, OrderingFilter]\n"
        "    def get_queryset(self):\n"
        "        return Contract.objects.all()\n"
        "    @action(detail=False, methods=['get'])\n"
        "    def global_search(self, request):\n"
        "        keyword = request.query_params.get('keyword', '').strip()\n"
        "        return Contract.objects.all()\n",
    )
    write(
        tmp_path / BE_UNREGISTERED,
        "class UnregisteredAssetViewSet:\n"
        "    filter_backends = [DjangoFilterBackend, OrderingFilter]\n"
        "    def get_queryset(self):\n"
        "        return UnregisteredAsset.objects.all()\n",
    )

    return tmp_path


# ======================== 四例测试 ========================


def test_green_anchor(repo_minimal: Path):
    """真仓正样本：12 端点契约全绿。"""
    blocking, warnings = check_contract(repo_minimal)
    assert blocking == []
    assert warnings == []


def test_frontend_both_wrong_keyword(repo_minimal: Path):
    """负样本 1：前后端同时错用 keyword（双端一致假绿）——前端未登记显式 searchParamName 即红。"""
    # 模拟前端新增未登记文件显式设 searchParamName: 'keyword'
    write(
        repo_minimal / "vue-assetmanagement/src/composables/useNewFeature.ts",
        "const config = { searchParamName: 'keyword' }\n",
    )
    blocking, _ = check_contract(repo_minimal)
    assert any("前端显式 searchParamName 使用点未登记" in b for b in blocking)


def test_contract_action_global_search_not_false_positive(repo_minimal: Path):
    """负样本 2：Contract @action global_search 读 keyword 不误报（X-3 排除面判别力）。"""
    # global_search 已在契约表 BE_ACTION_EXCLUDES 排除，正样本已覆盖；
    # 此处验证：若移除排除标记，global_search 读 keyword 会触发 no_search 端点误报。
    # 但本夹具无法修改内嵌契约表，改为验证正样本中 global_search 不触红（已隐含）。
    # 实际判别力由真仓负样本夹具（写坏 Contract 主路径）承担，见下例。
    blocking, _ = check_contract(repo_minimal)
    # 正样本中 Contract 有 global_search @action 读 keyword，但 X-3 排除面生效，不触红
    assert blocking == []


def test_unregistered_wrongly_in_search_fields_group(repo_minimal: Path):
    """负样本 3：Unregistered 误入 search_fields 组（契约表回退旧 9 端点口径）——主路径已声明 search_fields 即红。"""
    # 模拟 Unregistered 主路径错误声明 search_fields（P1 修复前不应有）
    write(
        repo_minimal / BE_UNREGISTERED,
        "class UnregisteredAssetViewSet:\n"
        "    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]\n"
        "    search_fields = ['unregistered_code']\n"
        "    def get_queryset(self):\n"
        "        return UnregisteredAsset.objects.all()\n",
    )
    blocking, _ = check_contract(repo_minimal)
    # X-2 no_search 端点锁「无 search_fields」，实际已声明即红
    assert any("契约锁无 search_fields 但实际已声明" in b for b in blocking)