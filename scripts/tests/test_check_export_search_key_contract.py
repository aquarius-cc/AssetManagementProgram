"""BF-268 导出筛选键契约护栏自测：先证红后证绿（变异敏感性）。

夹具在 tmp_path 构造最小仓库结构，不触碰真实代码库。
四例：真仓正样本绿 + 三负样本必红（前后端同错 keyword / global_search 误报 / 缺 search_fields 回退）。

【BF-274 翻转】原第三例「Unregistered 误入 search_fields 组（契约表回退旧 9 端点口径）」
在 P1 修复后语义反转：Contract / Unregistered 已入 SEARCH_ENDPOINTS 组（10/1/1/0），
负样本随之翻转为「缺 search_fields 即红」——锁死「补了又删」回退。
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
    """构造最小仓库：仅创建契约表内嵌的 12 端点 ViewSet 文件骨架 + 前端登记文件。

    [BF-274] Contract / Unregistered 两夹具改为 **含 search_fields**（post-fix 形态）：
    两者已入 SEARCH_ENDPOINTS 组，缺声明即红。
    """
    # 前端登记文件（空内容即可，X-1 只验文件存在性与显式赋值）
    write(tmp_path / FE_USE_ASSET_LIST_CONFIG, "// 资产平铺列表配置\n")
    write(tmp_path / FE_OUT_ASSET_DETAILS, "// 出库记录列表配置\n")

    # 后端 8 个 search_fields 端点（Damaged/Recycle/Waste/Repair/HardDiskSN 普通端点）
    for view_file in [BE_DAMAGED]:
        write(
            tmp_path / view_file,
            "from rest_framework.filters import SearchFilter\n"
            "class DamagedAssetViewSet:/n"
            "    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]\n"
            "    search_fields = ['asset_recordcode__asset_name']\n",
        )
    # 生命周期 3 端点（Broken/Lost/Found 继承基类）
    write(
        tmp_path / BE_LIFECYCLE,
        "class AssetLifecycleViewSetBase:/n"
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
        "class AssetViewSet:/n"
        "    def get_queryset(self):\n"
        "        keyword = self.request.GET.get('keyword', '').strip()\n"
        "        return Asset.objects.all()\n",
    )
    write(
        tmp_path / BE_OUT_ASSET,
        "class OutAssetViewSet:/n"
        "    def get_queryset(self):\n"
        "        keyword = self.request.query_params.get('keyword', '').strip()\n"
        "        return OutAsset.objects.all()\n"
        "    @action(detail=False, methods=['get'])\n"
        "    def recyclable(self, request):\n"
        "        keyword = request.query_params.get('search', '').strip()\n"
        "        return OutAsset.objects.all()\n",
    )

    # [BF-274] Contract / Unregistered：search_fields 端点（post-fix 形态）
    write(
        tmp_path / BE_CONTRACT,
        "from rest_framework.filters import SearchFilter\n"
        "class ContractViewSet:/n"
        "    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]\n"
        "    search_fields = ['contract_code', 'contract_name', 'supplier_name']\n"
        "    def get_queryset(self):\n"
        "        return Contract.objects.all()\n"
        "    @action(detail=False, methods=['get'])\n"
        "    def global_search(self, request):\n"
        "        keyword = request.query_params.get('keyword', '').strip()\n"
        "        return Contract.objects.all()\n",
    )
    write(
        tmp_path / BE_UNREGISTERED,
        "from rest_framework.filters import SearchFilter\n"
        "class UnregisteredAssetViewSet:/n"
        "    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]\n"
        "    search_fields = ['unregistered_code', 'asset_name']\n"
        "    def get_queryset(self):\n"
        "        return UnregisteredAsset.objects.all()\n",
    )

    return tmp_path


# ======================== 四例测试 ========================


def test_green_anchor(repo_minimal: Path):
    """真仓正样本：12 端点契约全绿（BF-274 后为 10/1/1/0）。"""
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
    """负样本 2：Contract @action global_search 读 keyword 不误报（X-3 排除面判别力）。

    Contract 已入 SEARCH_ENDPOINTS 组后，global_search 读 keyword 不影响
    check_search_fields_endpoint（纯 class_body 正则验声明）；BE_ACTION_EXCLUDES
    保留作 keyword 路径的排除面，双路径均不触红。
    """
    blocking, _ = check_contract(repo_minimal)
    assert blocking == []


def test_unregistered_missing_search_fields_is_red(repo_minimal: Path):
    """负样本 3（BF-274 翻转）：search_fields 组端点缺 search_fields 声明即红。

    锁死「补了又删」回退：Unregistered 主路径删掉 search_fields（或误退回
    no_search 旧口径）→ X-2 判红。与正样本夹具镜像，判别力两态可分。
    """
    write(
        repo_minimal / BE_UNREGISTERED,
        "from rest_framework.filters import SearchFilter\n"
        "class UnregisteredAssetViewSet:/n"
        "    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]\n"
        "    def get_queryset(self):\n"
        "        return UnregisteredAsset.objects.all()\n",
    )
    blocking, _ = check_contract(repo_minimal)
    assert any("未声明 search_fields" in b for b in blocking), f"缺 search_fields 应判红，实得: {blocking}"
