"""prune_ghcr_versions 测试套（BF-276/MA-28）。

覆盖面（≥10 态，纯函数面 + mock 注入面）：
1. 全 SHA 精确命中 → 生产当前版豁免
2. 短 SHA 前缀命中（唯一）→ 豁免
3. 短 SHA 前缀歧义（≥2 个 40-hex tag）→ fail-closed 拒删
4. 非法 PROD_SHA（非 hex / <7 位）→ _validate_prod_sha 判红
5. 空 PROD_SHA → 合法（仅按时间保留）+ 警告由 main 打印
6. 非空零命中 → 有界重试后 fail-closed（附恢复步骤）
7. created_at 并列 → version id tie-break 排序确定性
8. owner 双 404 → fetch_versions 统一 fail-closed（消息并列两种可能）
9. 版本列表 JSON 解析失败 → G-0 fail-closed
10. --dry-run → 只列不删（delete_fn 零调用）
11. DELETE 失败 → 累计后 exit 1（ok=False）
12. keep 边界：候选 ≤keep → 无需清理（ok=True, delete_fn 零调用）
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from prune_ghcr_versions import (
    _validate_prod_sha,
    fetch_versions,
    prune,
    select_candidates,
)

FULL_SHA_A = "a" * 40
FULL_SHA_B = "b" * 40
FULL_SHA_C = "c" * 40
SHORT_A = "a" * 7


def _version(vid: int, created: str, tags: list[str]) -> dict:
    return {
        "id": vid,
        "created_at": created,
        "metadata": {"container": {"tags": tags}},
    }


# ---------- 态 1: 全 SHA 精确命中豁免 ----------

def test_full_sha_exact_hit_exempted():
    versions = [
        _version(1, "2026-01-03T00:00:00Z", [FULL_SHA_A]),
        _version(2, "2026-01-02T00:00:00Z", ["latest"]),
        _version(3, "2026-01-01T00:00:00Z", [FULL_SHA_B]),
    ]
    ok, candidates, reasons = select_candidates(versions, FULL_SHA_A)
    assert ok, f"全 SHA 命中应豁免生产当前版: {reasons}"
    assert reasons == []
    # 生产当前版(id=1)与 latest(id=2)均被排除, 仅剩 id=3
    assert [vid for _, vid, _ in candidates] == [3]


# ---------- 态 2: 短 SHA 前缀命中（唯一）豁免 ----------

def test_short_sha_prefix_unique_hit_exempted():
    versions = [
        _version(1, "2026-01-03T00:00:00Z", [FULL_SHA_A]),
        _version(2, "2026-01-02T00:00:00Z", [FULL_SHA_B]),
    ]
    ok, candidates, reasons = select_candidates(versions, SHORT_A)
    assert ok, f"短 SHA 唯一前缀命中应豁免: {reasons}"
    assert [vid for _, vid, _ in candidates] == [2]


# ---------- 态 3: 短 SHA 前缀歧义 fail-closed ----------

def test_short_sha_prefix_ambiguous_fail_closed():
    # 两个不同 40-hex tag 同以 "a"*7 开头
    ambiguous_1 = "a" * 39 + "1"
    ambiguous_2 = "a" * 39 + "2"
    versions = [
        _version(1, "2026-01-03T00:00:00Z", [ambiguous_1]),
        _version(2, "2026-01-02T00:00:00Z", [ambiguous_2]),
    ]
    ok, candidates, reasons = select_candidates(versions, SHORT_A)
    assert not ok, "歧义应 fail-closed"
    assert any("歧义拒删" in r for r in reasons)
    assert any("40 位完整 SHA" in r for r in reasons), "消息应附恢复步骤"


# ---------- 态 4: 非法 PROD_SHA 判红 ----------

def test_invalid_prod_sha_rejected():
    ok, reason = _validate_prod_sha("not-a-sha!")
    assert not ok
    assert "非法" in reason
    ok, reason = _validate_prod_sha("abc12")  # <7 位
    assert not ok
    ok, _ = _validate_prod_sha(FULL_SHA_A)
    assert ok
    ok, _ = _validate_prod_sha(SHORT_A)
    assert ok
    # 大写归一: _validate_prod_sha 内部 .lower() 统一小写后再匹配——
    # FULL_SHA_A.upper() = "A"*40 → lower() → "a"*40 → 合法（main 已 lower, 纯函数容错）
    ok, _ = _validate_prod_sha(FULL_SHA_A.upper())
    assert ok, "大写经内部 lower() 归一后应合法"


# ---------- 态 5: 空 PROD_SHA 合法 ----------

def test_empty_prod_sha_valid():
    ok, reason = _validate_prod_sha("")
    assert ok
    assert reason == ""


# ---------- 态 6: 非空零命中 → 重试后 fail-closed ----------

def test_nonempty_zero_hit_fail_closed_after_retry():
    versions = [_version(1, "2026-01-01T00:00:00Z", [FULL_SHA_B])]
    calls = {"n": 0}

    def fetch_fn():
        calls["n"] += 1
        return True, versions, ""

    sleeps = []
    ok, out = prune(
        "owner", "pkg", FULL_SHA_A, 5, False,
        fetch_fn=fetch_fn,
        delete_fn=lambda o, p, v: (True, ""),
        sleep_fn=sleeps.append,
    )
    assert not ok, "零命中应 fail-closed"
    assert "零命中" in out
    assert "恢复步骤" in out, "消息应附恢复步骤"
    # 首轮 + 3 次重试 = 4 次拉取
    assert calls["n"] == 4
    assert sleeps == [5.0, 5.0, 5.0], "有界重试 3×5s"


# ---------- 态 7: created_at 并列 id tie-break ----------

def test_created_at_tiebreak_by_id():
    same_time = "2026-01-01T00:00:00Z"
    versions = [
        _version(3, same_time, ["tag3"]),
        _version(1, same_time, ["tag1"]),
        _version(2, same_time, ["tag2"]),
    ]
    ok, candidates, _ = select_candidates(versions, "")
    assert ok
    # 倒序: id 大者在前
    assert [vid for _, vid, _ in candidates] == [3, 2, 1]


# ---------- 态 8: 双 404 统一 fail-closed ----------

def test_double_404_fail_closed(monkeypatch):
    def fake_gh_api(args, *, expect_json=False):
        return False, "", "gh: Not Found (HTTP 404)"

    monkeypatch.setattr("prune_ghcr_versions._gh_api", fake_gh_api)
    ok, versions, diag = fetch_versions("owner", "pkg")
    assert not ok
    assert versions == []
    assert "包不存在" in diag and "packages 读权限" in diag, "消息应并列两种可能"


# ---------- 态 9: JSON 解析失败 G-0 ----------

def test_bad_json_g0(monkeypatch):
    def fake_gh_api(args, *, expect_json=False):
        return True, "not json", ""

    monkeypatch.setattr("prune_ghcr_versions._gh_api", fake_gh_api)
    ok, versions, diag = fetch_versions("owner", "pkg")
    assert not ok
    assert "G-0" in diag or "JSON" in diag


# ---------- 态 10: --dry-run 零删除 ----------

def test_dry_run_no_delete():
    versions = [_version(i, f"2026-01-0{i + 1}T00:00:00Z", [f"tag{i}"]) for i in range(1, 8)]
    delete_calls = []

    def delete_fn(o, p, v):
        delete_calls.append(v)
        return True, ""

    ok, out = prune("owner", "pkg", "", 5, True,
                   fetch_fn=lambda: (True, versions, ""), delete_fn=delete_fn)
    assert ok
    assert delete_calls == [], "dry-run 禁执行删除"
    assert "DRY-RUN" in out
    assert "WOULD-DELETE" in out


# ---------- 态 11: DELETE 失败传播 ----------

def test_delete_failure_propagates():
    versions = [_version(i, f"2026-01-0{i + 1}T00:00:00Z", [f"tag{i}"]) for i in range(1, 8)]

    def delete_fn(o, p, v):
        return False, "403 forbidden"

    ok, out = prune("owner", "pkg", "", 5, False,
                   fetch_fn=lambda: (True, versions, ""), delete_fn=delete_fn)
    assert not ok, "DELETE 失败应 exit 1"
    assert "删除失败" in out
    assert "403 forbidden" in out


# ---------- 态 12: keep 边界无需清理 ----------

def test_within_keep_no_cleanup():
    versions = [_version(i, f"2026-01-0{i + 1}T00:00:00Z", [f"tag{i}"]) for i in range(1, 4)]
    delete_calls = []

    def delete_fn(o, p, v):
        delete_calls.append(v)
        return True, ""

    ok, out = prune("owner", "pkg", "", 5, False,
                   fetch_fn=lambda: (True, versions, ""), delete_fn=delete_fn)
    assert ok
    assert delete_calls == []
    assert "无需清理" in out


# ---------- 补充: latest 整版豁免 ----------

def test_latest_always_exempted():
    versions = [
        _version(1, "2026-01-02T00:00:00Z", ["latest", FULL_SHA_A]),
        _version(2, "2026-01-01T00:00:00Z", [FULL_SHA_B]),
    ]
    ok, candidates, _ = select_candidates(versions, "")
    assert ok
    assert all(vid != 1 for _, vid, _ in candidates), "latest 整版豁免"


# ---------- 补充: main G-0 缺 PKG_OWNER ----------

def test_main_missing_owner_exits_2(monkeypatch, capsys):
    from prune_ghcr_versions import main
    monkeypatch.delenv("PKG_OWNER", raising=False)
    assert main([]) == 2
    assert "PKG_OWNER" in capsys.readouterr().out


def test_main_invalid_prod_sha_exits_2(monkeypatch, capsys):
    from prune_ghcr_versions import main
    monkeypatch.setenv("PKG_OWNER", "owner")
    monkeypatch.setenv("PROD_SHA", "bad sha!!")
    assert main([]) == 2
    assert "非法" in capsys.readouterr().out