"""gate_recheck：部署门禁双名单回查（M-01 / BF-183 批次 1，3a+3c）。

CD 门禁（ci-cd.yml security-gate）原为单名单：只回查 "Dependency Security Scan"，
"Migration Safety Check" 在直推模式下休眠（on: pull_request only，本仓 0 PR 历史）→
CT-6 迁移红线从未进部署链回查面（M-01 根因）。v3.1：双名单回查，缺失/终态红/
超时未完成 → fail-closed 拒部署。

evaluate(runs) 与 evaluate_summary(conclusion) 为纯函数（单测面 test_gate_recheck.py）；
main() 走 gh api（head_sha + event=push）按名单取最新 run，gh 失败/超时/未完成超时 → exit 1。
env 口径与原内联 shell 一致（REPO/SHA/WAIT_SECONDS/POLL_SECONDS；AR-4：等待
上限与轮询间隔由 repo variables 配置管理，不硬编码在逻辑里）。
BF-169 零 Bugs 收口：_gh_api_json 为唯一 gh api 入口（有界重试 + deadline 链），
merge_states 为双名单与 CI 汇总的唯一合并实现（DR-1）。
"""

import json
import os
import re
import subprocess
import sys
import time

# 双名单唯一真源：门禁按这两个 workflow 名回查同 SHA 最新 run 结论。
# 新增回查对象必须登记于此（生效性断言见 check_ci_orchestration.audit_gate_recheck）。
RECHECK_NAMES = ("Dependency Security Scan", "Migration Safety Check")
# CI Pipeline 的结论由 workflow_run 事件直接给出（门禁第 ① 步已校验），此处不回查。
EXCLUDED = ("CI Pipeline",)

# [BF-169] CI 汇总 check-run 存在性门禁：闭合「汇总 job 缺失仍放行」的 fail-open 盲区
# （去伪存真）。独立校验、不并入 RECHECK_NAMES（避免既有 workflow-run 双名单语义混淆）；
# 名称一致性断言见 check_ci_orchestration.py（防 ci.yml 改名静默失效）。
CI_SUMMARY_CHECK_NAME = "CI 汇总"

# [BF-169 S4] gh api 单次调用默认超时（秒）与 HTTP 状态码锚定正则。
# 只匹配 raw.stderr：响应正文（stdout）含 "HTTP 500" 字样不得误判为可重试。
_GH_CALL_TIMEOUT = 30
# AI_REVIEW_NEEDED: regex validation required
_HTTP_STATUS_RE = re.compile(r"(?m)(?:^|[\s(])HTTP ([45]\d{2})(?:\)|\s|$)")


def evaluate_summary(conclusion, details_url=None):
    """[BF-169] 汇总 check-run 四态纯函数 → (state, detail)。

    conclusion: check-runs API 的 conclusion 字段（str | None）。
    - None（无任何候选）→ wait「无 check-run（等待中）」
    - ""（in_progress/queued 未完成）→ wait「未完成（等待中）」
    - "success" → pass（传 details_url 时留痕一行，无 url 仍 []）
    - 其余终态（failure/cancelled/timed_out/skipped）→ fail
    details_url 非空时追加到 detail 行，实现日志留痕（S5）。
    """
    trace = f"（{details_url}）" if details_url else ""
    if conclusion == "success":
        return "pass", [f"{CI_SUMMARY_CHECK_NAME}: conclusion=success{trace}"] if details_url else []
    if conclusion:
        return "fail", [f"{CI_SUMMARY_CHECK_NAME}: conclusion={conclusion}{trace}"]
    if conclusion is None:
        return "wait", [f"{CI_SUMMARY_CHECK_NAME}: 无 check-run（等待中）{trace}"]
    return "wait", [f"{CI_SUMMARY_CHECK_NAME}: 未完成（in_progress/queued，等待中）{trace}"]


def merge_states(base_state, base_details, summary_state, summary_details):
    """[BF-169 S1] 双名单与 CI 汇总的唯一合并实现（DR-1）。

    优先级 fail > wait > pass：任一 fail → fail；否则任一 wait → wait；否则 pass。
    details 为两侧列表拼接（base 先、summary 后）。
    """
    details = list(base_details) + list(summary_details)
    if "fail" in (base_state, summary_state):
        return "fail", details
    if "wait" in (base_state, summary_state):
        return "wait", details
    return "pass", details


def _decode_json_stream(text):
    """[BF-169 S3] 解析 gh api --paginate 的串联 JSON 输出 → list。

    基于 raw_decode 循环（兼容页间无换行分隔）；解码失败或指针不前进 →
    RuntimeError（fail-closed，不得静默跳过已解码部分）。
    """
    decoder = json.JSONDecoder()
    decoded = []
    idx = 0
    while idx < len(text):
        while idx < len(text) and text[idx] in " \t\r\n":
            idx += 1
        if idx >= len(text):
            break
        try:
            value, end = decoder.raw_decode(text, idx)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"gh api 输出解码失败：{exc}") from exc
        if end <= idx:
            raise RuntimeError("gh api 输出解码指针未前进（防死循环，fail-closed）")
        decoded.append(value)
        idx = end
    return decoded


def _parse_nonneg_int_env(name, default):
    """[BF-169 S4] 解析非负整数 env（CD_API_* 配置）；非数值/负数 → RuntimeError。

    main() 捕获后 fail-closed return 1。允许 0（关闭重试/零退避是合法配置）。
    """
    raw = os.environ.get(name, str(default))
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(f"{name} 非数值（{raw!r}，fail-closed）") from None
    if value < 0:
        raise RuntimeError(f"{name} 为负数（{value}，fail-closed）")
    return value


def _gh_api_json(args, timeout, deadline, max_retries, backoff_seconds):
    """[BF-169 S4] 唯一 gh api 调用入口：有界重试 + deadline 链 → stdout str。

    可重试：subprocess.TimeoutExpired、stderr 命中 5xx、stderr 无 HTTP 状态码
    （网络/DNS/TLS 错误）；不可重试：stderr 命中 4xx → 立即 RuntimeError。
    退避 sleep = min(backoff_seconds * 已重试次数, remaining)，剩余不足即停止；
    每次尝试前与退避后均校验 deadline，耗尽 → RuntimeError（调用方 fail-closed）。
    """

    def _remaining():
        return deadline - time.time()

    def _retryable(stderr_text):
        status = _HTTP_STATUS_RE.search(stderr_text or "")
        if status:
            return status.group(1)[0] == "5"
        return True  # 无 HTTP 状态码 = 网络/DNS/TLS 类错误，可重试

    attempts = 0
    while True:
        if _remaining() <= 0:
            raise RuntimeError("gh api deadline 已到期（fail-closed）")
        try:
            raw = subprocess.run(
                ["gh", *args],
                capture_output=True,
                text=True,
                timeout=min(timeout, max(0.0, _remaining())),
                check=False,  # 返回码由下方显式判定（fail-closed 走 RuntimeError），非默认 raise
            )
        except subprocess.TimeoutExpired:
            raw = None
        if raw is not None and raw.returncode == 0:
            return raw.stdout
        stderr_text = (raw.stderr if raw else "") or ""
        status = _HTTP_STATUS_RE.search(stderr_text)
        if status and status.group(1)[0] == "4":
            raise RuntimeError(f"gh api HTTP {status.group(1)}（不可重试，fail-closed）：{stderr_text.strip()[:200]}")
        if attempts >= max_retries:
            detail = stderr_text.strip()[:200] if raw else f"timeout {timeout}s"
            raise RuntimeError(f"gh api 重试耗尽（{attempts + 1} 次）：{detail or 'no stdout'}")
        if not _retryable(stderr_text):
            detail = stderr_text.strip()[:200] if raw else f"timeout {timeout}s"
            raise RuntimeError(f"gh api exit {(raw.returncode if raw else 'timeout')}: {detail or 'no stdout'}")
        attempts += 1
        remaining = _remaining()
        if remaining <= 0:
            raise RuntimeError("gh api 重试退避超出 deadline（fail-closed）")
        sleep_for = min(backoff_seconds * attempts, remaining)  # backoff=0 合法：立即重试不等待
        if sleep_for > 0:
            time.sleep(sleep_for)


def _pick_latest_summary_run(candidates, sha):
    """[BF-169 S5] 同名多条 check-run 取最新 + head_sha 绑定 → (conclusion, details_url)。

    候选：name == CI_SUMMARY_CHECK_NAME 且 head_sha == sha（不匹配者视为不可用）。
    排序键 started_at or created_at（不用 completed_at 作主键，防旧 attempt 终态胜出）；
    任一候选排序键为空 → 整体返回 ("", details_url) → wait，绝不选中旧 attempt 的终态。
    无任何候选 → (None, None)；命中但未完成 → ("", details_url)。
    """
    matched = [
        run
        for run in candidates
        if run.get("name") == CI_SUMMARY_CHECK_NAME and run.get("head_sha") == sha
    ]
    if not matched:
        return None, None
    keys = []
    for run in matched:
        sort_key = run.get("started_at") or run.get("created_at")
        if not sort_key:
            return "", run.get("details_url")
        keys.append((str(sort_key), run))
    keys.sort(key=lambda item: item[0])
    _, winner = keys[-1]
    return str(winner.get("conclusion") or ""), winner.get("details_url")


def _query_summary_check_run(repo, sha, timeout, deadline, max_retries, backoff_seconds):
    """gh api：同 SHA 最新 check-runs 中找「CI 汇总」→ (conclusion, details_url)。

    gh 失败/超时/解析失败 → RuntimeError（调用方 fail-closed）。
    """
    raw_stdout = _gh_api_json(
        ["api", f"repos/{repo}/commits/{sha}/check-runs?filter=latest&per_page=100", "--paginate"],
        timeout,
        deadline,
        max_retries,
        backoff_seconds,
    )
    candidates = []
    for page in _decode_json_stream(raw_stdout):
        candidates.extend(page.get("check_runs", []))
    return _pick_latest_summary_run(candidates, sha)


def evaluate(runs):
    """返回 (state, details)：state ∈ {"pass", "wait", "fail"}（三态而非布尔）。

    runs: {name: {"status", "conclusion", "html_url"} | None}——None = 该名单无 run。
    - "fail"：任一名单 conclusion 终态非 success → 立即拒部署（不再轮询）；
    - "wait"：任一名单无 run 或仍 in progress → 由调用方轮询至 deadline；
    - "pass"：全部名单 conclusion=success。
    缺失 = wait（同 push 的 migration-check run 可能晚于 CI 入队/运行中）；
    deadline 到期仍缺失 → main() 按 fail-closed 拒绝——「缺失」永不得解释为
    「不需要」（静默休眠正是 M-01 的洞）。EXCLUDED 名单不参与判定。
    """
    reasons = []
    waiters = []
    for name in RECHECK_NAMES:
        run = runs.get(name)
        if run is None:
            waiters.append(f"{name}: 无 run（等待中）")
            continue
        conclusion = str(run.get("conclusion") or "")
        status = str(run.get("status") or "")
        if conclusion == "success":
            continue
        if conclusion:
            reasons.append(f"{name}: conclusion={conclusion}（{run.get('html_url') or ''}）")
        else:
            waiters.append(f"{name}: 未完成（status={status}）（{run.get('html_url') or ''}）")
    if reasons:
        return "fail", reasons
    if waiters:
        return "wait", waiters
    return "pass", []


def _query_latest_runs(repo, sha, timeout, deadline, max_retries, backoff_seconds):
    """gh api：同 SHA 的 push runs 按名单取最新 → {name: run}。

    gh 失败/超时/解析失败 → RuntimeError（调用方 fail-closed）。
    """
    raw_stdout = _gh_api_json(
        ["api", f"repos/{repo}/actions/runs?head_sha={sha}&event=push&per_page=100"],
        timeout,
        deadline,
        max_retries,
        backoff_seconds,
    )
    latest = {}
    for page in _decode_json_stream(raw_stdout):
        for run in page.get("workflow_runs", []):
            name = run.get("name")
            if name in EXCLUDED or name not in RECHECK_NAMES:
                continue
            current = latest.get(name)
            if current is None or (run.get("created_at") or "") >= (current.get("created_at") or ""):
                latest[name] = {
                    "status": run.get("status"),
                    "conclusion": run.get("conclusion"),
                    "html_url": run.get("html_url"),
                    "created_at": run.get("created_at"),
                }
    return latest


def main() -> int:
    repo = os.environ.get("REPO", "")
    sha = os.environ.get("SHA", "")
    if not repo or not sha:
        print("❌ REPO/SHA 未设置（fail-closed）")
        return 1
    try:
        wait_seconds = int(os.environ.get("WAIT_SECONDS", "600"))
        poll_seconds = int(os.environ.get("POLL_SECONDS", "20"))
        max_retries = _parse_nonneg_int_env("CD_API_MAX_RETRIES", 2)
        backoff_seconds = _parse_nonneg_int_env("CD_API_RETRY_BACKOFF_SECONDS", 2)
    except (ValueError, RuntimeError) as exc:
        print(f"❌ env 配置非法（{exc}），按 fail-closed 拒绝部署")
        return 1
    deadline = time.time() + wait_seconds
    while True:
        remaining = deadline - time.time()
        if remaining <= 0:
            print(f"❌ 等待 {wait_seconds}s 后回查仍未完成，按 fail-closed 拒绝部署")
            return 1
        timeout = min(_GH_CALL_TIMEOUT, max(0.0, remaining))
        try:
            runs = _query_latest_runs(repo, sha, timeout, deadline, max_retries, backoff_seconds)
            summary_conclusion, summary_details_url = _query_summary_check_run(
                repo, sha, timeout, deadline, max_retries, backoff_seconds
            )
        except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
            print(f"❌ 查询回查 run 失败（API 异常：{exc}），按 fail-closed 拒绝部署")
            return 1
        state, details = merge_states(*evaluate(runs), *evaluate_summary(summary_conclusion, summary_details_url))
        for line in details:
            print("回查: " + line)
        if state == "pass":
            print("✅ 回查名单全部通过，允许部署")
            return 0
        if state == "fail":
            print("❌ 回查名单未通过，拒绝部署")
            return 1
        time.sleep(min(poll_seconds, max(0.0, deadline - time.time())))


if __name__ == "__main__":
    sys.exit(main())