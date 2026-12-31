#!/usr/bin/env python3
# =============================================================================
# GHCR 镜像保留策略: 外置 prune 逻辑 (BF-276/MA-28)
# =============================================================================
# 背景: 原 ci-cd.yml:225-242 内联 python3 -c 脚本存在三处隐患——
#   ① `prod in tags` 精确匹配: PROD_IMAGE_SHA 填 7 位短 SHA 时排除位静默失效,
#      生产当前版被 ≥5 个新版本挤出即被 prune 删除, 回滚无镜像 (RollbackSOP:82
#      「当前镜像必在保留集内」不成立)。
#   ② 内联不可单测/不可 dry-run: 改动可静默回潮, 窗口前无法预演保留集。
#   ③ GHCR 版本 API 分发延迟: push 后立即查 versions 可能零命中, 原逻辑无容差。
# 本脚本把候选筛选外置为纯函数(可单测), subprocess 层走 gh api(BF-181 --jq 'empty'
# 空 body 语义), 并补齐: 短 SHA 前缀匹配 + 歧义 fail-closed / 零命中有界重试 /
# 双 404 统一 fail-closed / created_at 并列 id tie-break / --dry-run。
#
# 用法(CD prune-images step):
#   PROD_SHA=<40位或≥7位hex> python scripts/prune_ghcr_versions.py [--dry-run]
#   env: GH_TOKEN / PKG_OWNER / PROD_SHA / PKG_NAME(默认 asset-management-backend)
#
# 退出码: 0=成功(含无需清理) / 1=删除失败或违规 / 2=输入面故障(G-0 fail-closed)
# =============================================================================
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

KEEP_DEFAULT = 5
RETRY_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 5.0
_FULL_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_SHORT_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
LOOPBACK = frozenset()  # prune 面无环回概念, 保留常量位对齐 verify_cache_deploy 形态


def _gh_api(args: list[str], *, expect_json: bool = False) -> tuple[bool, str, str]:
    """subprocess 层: gh api 调用。返回 (ok, stdout, stderr)。

    GET 走 gh api --paginate --slurp(调用方拼参); DELETE 走 --jq 'empty'
    (BF-181: 空 body 时 gh 默认 JSON 美化崩溃, 显式 empty 仅以 HTTP 状态判成败)。
    """
    result = subprocess.run(
        ["gh", "api"] + args, capture_output=True, text=True, check=False, timeout=120,
    )
    return result.returncode == 0, result.stdout, result.stderr


def fetch_versions(owner: str, pkg_name: str) -> tuple[bool, list[dict], str]:
    """GET 版本列表: /users/{owner} 404 回退 /orgs/{owner}; 双 404 统一 fail-closed。

    返回 (ok, versions, 诊断)。诊断零凭据回显(G7)。
    """
    for scope in ("users", "orgs"):
        url = f"/{scope}/{owner}/packages/container/{pkg_name}/versions?per_page=100"
        ok, out, err = _gh_api(["--paginate", "--slurp", url])
        if ok:
            try:
                pages = json.loads(out)
            except (json.JSONDecodeError, ValueError) as exc:
                return False, [], f"版本列表 JSON 解析失败: {exc} (G-0 fail-closed)"
            versions = [v for page in pages for v in page]
            return True, versions, ""
        # 404 → 尝试下一 scope; 其他错误立即失败
        if "404" in err or "Not Found" in err:
            continue
        return False, [], f"gh api GET 失败(exit {1 if not ok else 0}): {err.strip()[:200]}"
    return False, [], (
        "双 404(/users 与 /orgs 均未命中)——可能: ① 包不存在 ② GITHUB_TOKEN 无 "
        "packages 读权限(HTTP 404 语义不可区分, 统一 fail-closed); "
        "排查: gh api /users/{owner}/packages 确认包在场 + 包页 linked repository"
    )


def _version_tags(version: dict) -> set[str]:
    """提取版本的 container tags 集合(空安全)。"""
    return set(
        t for t in (version.get("metadata", {}).get("container", {}).get("tags") or []) if t
    )


def _version_id(version: dict) -> int:
    """版本 id 转 int(tie-break 排序键); 非法值回退 0。"""
    try:
        return int(str(version.get("id", "0")))
    except (TypeError, ValueError):
        return 0


def select_candidates(
    versions: list[dict], prod_sha: str
) -> tuple[bool, list[tuple[str, int, set[str]]], list[str]]:
    """纯函数: 候选筛选(排除 latest + 生产当前), 返回 (ok, 候选, 违规原因)。

    候选元素 = (created_at, version_id, tags), 按 (created_at, id) 倒序(最新在前)。
    违规原因非空 = fail-closed(调用方禁止删除):
      - prod_sha 非空但零命中(排除 latest 后无生产当前版) → 附恢复步骤
      - prod_sha 短 SHA 前缀命中 ≥2 个不同 40-hex tag → 歧义拒删
    """
    reasons: list[str] = []
    candidates: list[tuple[str, int, set[str]]] = []
    # 短 SHA 前缀歧义检测: 收集所有命中同一前缀的 40-hex tag
    prefix_hits: dict[str, set[str]] = {}
    for v in versions:
        tags = _version_tags(v)
        if "latest" in tags:
            continue  # latest 整版豁免
        is_prod = False
        if prod_sha:
            if prod_sha in tags:
                is_prod = True  # 精确命中
            else:
                # 前缀匹配: 仅对 40-hex tag 做 startswith(短 SHA 歧义检测面)
                for t in tags:
                    if _FULL_SHA_RE.match(t) and t.startswith(prod_sha):
                        is_prod = True
                        prefix_hits.setdefault(prod_sha, set()).add(t)
        if is_prod:
            continue  # 生产当前版整版豁免
        candidates.append((v.get("created_at", ""), _version_id(v), tags))
    # 歧义 fail-closed: 同一前缀命中 ≥2 个不同 40-hex tag
    for prefix, hits in prefix_hits.items():
        if len(hits) >= 2:
            reasons.append(
                f"PROD_SHA 短前缀 '{prefix}' 命中 {len(hits)} 个不同 40-hex tag"
                f"(歧义拒删: 无法确定生产当前版; 请改用 40 位完整 SHA 写入 "
                f"vars.PROD_IMAGE_SHA)"
            )
    # 零命中 fail-closed: prod_sha 非空但候选中无生产当前版(且无歧义)
    if prod_sha and not reasons:
        prod_found = any(
            prod_sha in _version_tags(v) for v in versions if "latest" not in _version_tags(v)
        ) or any(
            _FULL_SHA_RE.match(t) and t.startswith(prod_sha)
            for v in versions if "latest" not in _version_tags(v)
            for t in _version_tags(v)
        )
        if not prod_found:
            reasons.append(
                f"PROD_SHA '{prod_sha}' 在版本列表中零命中(排除 latest 后无生产当前版)"
                "——可能: GHCR 分发延迟(已重试)或 SHA 错误; 恢复步骤: ① 核对 "
                "docker inspect 取当前 40 位完整 SHA 重写 vars.PROD_IMAGE_SHA "
                "② 或显式清空 vars.PROD_IMAGE_SHA(仅按时间保留, 放弃生产当前豁免)"
            )
    # 排序: (created_at, id) 倒序(最新在前, 删除从尾部开始)
    candidates.sort(key=lambda x: (x[0], x[1], sorted(x[2])), reverse=True)
    return (not reasons), candidates, reasons


def _validate_prod_sha(prod_sha: str) -> tuple[bool, str]:
    """PROD_SHA 格式校验: 40 位或 ≥7 位 hex(统一小写); 非法 → fail-closed。"""
    if not prod_sha:
        return True, ""  # 空值合法(仅按时间保留), 警告由调用方打印
    normalized = prod_sha.lower()
    if not _SHORT_SHA_RE.match(normalized):
        return False, (
            f"PROD_SHA '{prod_sha}' 非法(须 40 位或 ≥7 位 hex, 统一小写; "
            "现值含非 hex 字符或长度 <7)"
        )
    return True, ""


def prune(
    owner: str,
    pkg_name: str,
    prod_sha: str,
    keep: int,
    dry_run: bool,
    *,
    fetch_fn=None,
    delete_fn=None,
    sleep_fn=None,
) -> tuple[bool, str]:
    """主流程: 拉版本 → 筛候选 → 保留 keep+latest+prod → 删除其余。

    fetch_fn/delete_fn/sleep_fn 注入点(单测 mock 面); 默认走真实 subprocess。
    返回 (ok, 输出文本)。输出含保留正证 + 删除对照, 零凭据回显。
    """
    lines: list[str] = []
    fetch_fn = fetch_fn or (lambda: fetch_versions(owner, pkg_name))
    delete_fn = delete_fn or _default_delete
    sleep_fn = sleep_fn or time.sleep

    ok_fetch, versions, fetch_reason = fetch_fn()
    if not ok_fetch:
        lines.append(f"  版本拉取: FAIL — {fetch_reason}")
        return False, "[FAIL] GHCR prune 版本拉取失败(G-0 fail-closed):\n" + "\n".join(lines) + "\n"
    lines.append(f"  版本拉取: PASS — 共 {len(versions)} 个版本")

    # 零命中有界重试: prod_sha 非空但首轮零命中 → 重试(RETRY_ATTEMPTS × RETRY_DELAY)
    attempt = 0
    while True:
        ok_sel, candidates, reasons = select_candidates(versions, prod_sha)
        zero_hit = bool(prod_sha) and not ok_sel and any("零命中" in r for r in reasons)
        if not zero_hit or attempt >= RETRY_ATTEMPTS:
            break
        attempt += 1
        lines.append(f"  零命中重试 {attempt}/{RETRY_ATTEMPTS}(GHCR 分发延迟容差)...")
        sleep_fn(RETRY_DELAY_SECONDS)
        ok_fetch, versions, fetch_reason = fetch_fn()
        if not ok_fetch:
            lines.append(f"  重试拉取: FAIL — {fetch_reason}")
            return False, "[FAIL] GHCR prune 重试拉取失败(G-0 fail-closed):\n" + "\n".join(lines) + "\n"

    if not ok_sel:
        for r in reasons:
            lines.append(f"  候选筛选: FAIL — {r}")
        return False, "[FAIL] GHCR prune 候选筛选违规(禁止删除):\n" + "\n".join(lines) + "\n"

    total = len(candidates)
    lines.append(f"  候选版本共 {total} 个(已排除 latest 与生产当前)")
    if total <= keep:
        lines.append(f"  ✅ 数量未超限(≤{keep}), 无需清理")
        return True, "[PASS] GHCR prune 无需清理:\n" + "\n".join(lines) + "\n"

    # 保留正证: 前 keep 个(最新)
    kept = candidates[:keep]
    to_delete = candidates[keep:]
    lines.append(f"  保留集(最近 {keep} 个 + latest + 生产当前):")
    for created, vid, tags in kept:
        lines.append(f"    KEEP id={vid} created={created} tags={','.join(sorted(tags) or ['(无)'])}")

    if dry_run:
        lines.append(f"  [DRY-RUN] 待删除 {len(to_delete)} 个(不执行):")
        for created, vid, tags in to_delete:
            lines.append(f"    WOULD-DELETE id={vid} created={created} tags={','.join(sorted(tags) or ['(无)'])}")
        return True, "[PASS] GHCR prune dry-run(未执行删除):\n" + "\n".join(lines) + "\n"

    # 执行删除(BF-181: --jq 'empty' 仅以 HTTP 状态判成败)
    failed = 0
    lines.append(f"  待删除 {len(to_delete)} 个:")
    for created, vid, tags in to_delete:
        ok_del, diag = delete_fn(owner, pkg_name, vid)
        if ok_del:
            lines.append(f"    DELETE id={vid} tags={','.join(sorted(tags) or ['(无)'])} → OK")
        else:
            lines.append(f"    DELETE id={vid} → FAIL — {diag}")
            failed += 1
    if failed:
        lines.append(f"  ❌ 删除失败 {failed} 个——排查包联动(包页 linked repository 是否为本仓)与 packages: write 权限")
        return False, "[FAIL] GHCR prune 删除失败:\n" + "\n".join(lines) + "\n"
    lines.append(f"  ✅ 清理完成, 已保留最近 {keep} 个版本 + latest + 生产当前版本")
    return True, "[PASS] GHCR prune 完成:\n" + "\n".join(lines) + "\n"


def _default_delete(owner: str, pkg_name: str, vid: int) -> tuple[bool, str]:
    """subprocess 层 DELETE: gh api -X DELETE ... --jq 'empty'(BF-181 空 body 语义)。"""
    url = f"/users/{owner}/packages/container/{pkg_name}/versions/{vid}"
    ok, _out, err = _gh_api(["-X", "DELETE", url, "--jq", "empty"])
    if not ok:
        # /users 404 → 回退 /orgs
        if "404" in err or "Not Found" in err:
            url_org = f"/orgs/{owner}/packages/container/{pkg_name}/versions/{vid}"
            ok, _out, err = _gh_api(["-X", "DELETE", url_org, "--jq", "empty"])
        if not ok:
            return False, f"DELETE 失败(exit 非零): {err.strip()[:200]}"
    return True, ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BF-276/MA-28 GHCR 镜像保留策略(外置 prune)")
    parser.add_argument("--dry-run", action="store_true", help="只列不删(窗口前预演保留集)")
    parser.add_argument("--keep", type=int, default=KEEP_DEFAULT, help=f"保留最近 N 个(默认 {KEEP_DEFAULT})")
    args = parser.parse_args(argv)

    owner = os.environ.get("PKG_OWNER", "").strip()
    pkg_name = os.environ.get("PKG_NAME", "asset-management-backend").strip()
    prod_sha = os.environ.get("PROD_SHA", "").strip().lower()

    if not owner:
        print("[FAIL] env PKG_OWNER 未设置(G-0 fail-closed)\n")
        return 2
    ok_sha, sha_reason = _validate_prod_sha(prod_sha)
    if not ok_sha:
        print(f"[FAIL] PROD_SHA 非法(G-0 fail-closed): {sha_reason}\n")
        return 2
    if not prod_sha:
        print("[WARN] PROD_SHA 未设置——仅按时间保留, 放弃生产当前版豁免"
              "(建议: docker inspect 取 40 位完整 SHA 写入 vars.PROD_IMAGE_SHA)")

    ok, out = prune(owner, pkg_name, prod_sha, args.keep, args.dry_run)
    print(out, end="")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())