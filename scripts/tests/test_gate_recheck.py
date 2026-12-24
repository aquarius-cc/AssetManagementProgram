# -*- coding: utf-8 -*-
"""gate_recheck 纯函数注入单测（M-01/BF-183 批次 1 + BF-169 零 Bugs 收口，CT-4）。

evaluate 双名单三态 = pass / wait（无 run 或运行中）/ fail（终态非 success）。
merge_states 合并判定单源（BF-169 S1，DR-1）：fail > wait > pass，details 拼接。
分支语义依据：缺失 = wait（deadline 到期由 main() fail-closed 拒绝，
「缺失」永不得解释为「不需要」——静默休眠正是 M-01 的洞）。
"""

import json

import gate_recheck as gr
import pytest


def _run(conclusion, status=None, url=""):
    return {"conclusion": conclusion, "status": status or "completed", "html_url": url}


def test_all_success_passes():
    runs = {"Dependency Security Scan": _run("success"), "Migration Safety Check": _run("success")}
    state, details = gr.evaluate(runs)
    assert state == "pass" and details == []


def test_missing_migration_run_waits():
    """M-01 洞面：migration-check 无 run = wait（deadline 后判红，永不解释为「不需要」）。"""
    runs = {"Dependency Security Scan": _run("success")}
    state, details = gr.evaluate(runs)
    assert state == "wait" and any("Migration Safety Check" in d for d in details)


def test_scan_failure_fails():
    runs = {"Dependency Security Scan": _run("failure"), "Migration Safety Check": _run("success")}
    state, details = gr.evaluate(runs)
    assert state == "fail" and any("Dependency Security Scan" in d for d in details)


def test_migration_cancelled_fails():
    runs = {"Dependency Security Scan": _run("success"), "Migration Safety Check": _run("cancelled")}
    state, details = gr.evaluate(runs)
    assert state == "fail" and any("Migration Safety Check" in d for d in details)


def test_in_progress_waits():
    runs = {"Dependency Security Scan": _run(None, status="in_progress"), "Migration Safety Check": _run("success")}
    state, details = gr.evaluate(runs)
    assert state == "wait" and any("Dependency Security Scan" in d for d in details)


def test_terminal_red_wins_over_wait():
    """终态红优先：一 failure + 一 in progress → fail（不等运行中者）。"""
    runs = {"Dependency Security Scan": _run("failure"), "Migration Safety Check": _run(None, status="in_progress")}
    state, _ = gr.evaluate(runs)
    assert state == "fail"


def test_excluded_ci_pipeline_ignored():
    """EXCLUDED（CI Pipeline）不参与判定：runs 里在场且红也被忽略（门禁第 ① 步已校验）。"""
    runs = {
        "Dependency Security Scan": _run("success"),
        "Migration Safety Check": _run("success"),
        "CI Pipeline": _run("failure"),
    }
    state, _ = gr.evaluate(runs)
    assert state == "pass"


# ---------- [BF-169 S1] merge_states 合并判定单源（DR-1） ----------


@pytest.mark.parametrize("base_state", ["pass", "wait", "fail"])
@pytest.mark.parametrize("summary_state", ["pass", "wait", "fail"])
def test_merge_states_nine_matrix(base_state, summary_state):
    """9 态全组合直调生产函数：fail > wait > pass，details = base + summary 拼接。"""
    base_details = [f"base:{base_state}"]
    summary_details = [f"summary:{summary_state}"]
    state, details = gr.merge_states(base_state, base_details, summary_state, summary_details)
    expected = "fail" if "fail" in (base_state, summary_state) else "wait" if "wait" in (base_state, summary_state) else "pass"
    assert state == expected
    assert details == base_details + summary_details


# ---------- [BF-169] CI 汇总 check-run 四态（S3 契约：details_url 留痕） ----------


def test_summary_success_passes():
    state, details = gr.evaluate_summary("success")
    assert state == "pass" and details == []


def test_summary_success_with_url_passes_and_trace():
    """success 传 details_url → pass 且 detail 一行含 url（日志留痕）；无 url 仍 []。"""
    state, details = gr.evaluate_summary("success", "https://ci.example/run/1/job/9")
    assert state == "pass" and len(details) == 1 and "https://ci.example/run/1/job/9" in details[0]


def test_summary_terminal_red_fails():
    """failure/cancelled/timed_out/skipped 任一终态非 success → fail。"""
    for conclusion in ("failure", "cancelled", "timed_out", "skipped"):
        state, details = gr.evaluate_summary(conclusion)
        assert state == "fail" and any("CI 汇总" in d for d in details)


def test_summary_terminal_red_with_url_traces():
    state, details = gr.evaluate_summary("failure", "https://ci.example/run/1/job/9")
    assert state == "fail" and any("CI 汇总" in d and "https://ci.example/run/1/job/9" in d for d in details)


def test_summary_missing_or_incomplete_waits():
    """None（缺失）与空 conclusion（in_progress/queued）→ wait，deadline 后由 main fail-closed。"""
    for conclusion in (None, ""):
        state, details = gr.evaluate_summary(conclusion)
        assert state == "wait" and any("CI 汇总" in d for d in details)


def test_summary_wait_wording_distinguishes_missing_vs_incomplete():
    """None → 「无 check-run」文案；"" → 「未完成」文案——两态 detail 可区分（S3）。"""
    _, missing_details = gr.evaluate_summary(None)
    _, incomplete_details = gr.evaluate_summary("")
    assert any("无 check-run" in d for d in missing_details)
    assert any("未完成" in d for d in incomplete_details)


def test_summary_wait_with_url_traces():
    state, details = gr.evaluate_summary("", "https://ci.example/run/1/job/9")
    assert state == "wait" and any("https://ci.example/run/1/job/9" in d for d in details)


# ---------- [BF-169 S3] _decode_json_stream 多页串联解码 ----------


def test_decode_json_stream_multi_page():
    """--paginate 多页输出（含换行分隔）→ 逐页解码为完整信封列表。"""
    page1 = json.dumps({"check_runs": [{"name": "a"}]})
    page2 = json.dumps({"check_runs": [{"name": "CI 汇总", "conclusion": "success"}]})
    decoded = gr._decode_json_stream(page1 + "\n" + page2)
    assert decoded == [{"check_runs": [{"name": "a"}]}, {"check_runs": [{"name": "CI 汇总", "conclusion": "success"}]}]


def test_decode_json_stream_concatenated_without_newline():
    """无换行分隔的串联 JSON 也必须可解码（raw_decode 循环）。"""
    decoded = gr._decode_json_stream('{"a": 1}{"b": 2}')
    assert decoded == [{"a": 1}, {"b": 2}]


def test_decode_json_stream_invalid_raises_runtime_error():
    """解码失败 → RuntimeError（fail-closed，不得静默跳过）。"""
    with pytest.raises(RuntimeError):
        gr._decode_json_stream("{not json")


# ---------- [BF-169 S3/S5] _query_summary_check_run 分页遍历 + 绑定 + 取最新 ----------


def _check_run_payload(runs):
    return json.dumps({"check_runs": runs, "total_count": len(runs)})


def _patch_gh(monkeypatch, joined_stdout):
    """monkeypatch subprocess.run：返回预置拼接输出。

    真实 `gh api --paginate` 由 gh CLI 在**单次进程内**把所有页拼接后一次性输出，
    故脚本只发一次调用，翻页展开责任在 gh CLI（_gh_api_json 保持唯一入口）。
    """
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return _FakeProc(0, stdout=joined_stdout, stderr="")

    monkeypatch.setattr(gr.subprocess, "run", fake_run)
    return calls


def test_query_summary_check_run_reads_second_page(monkeypatch):
    """汇总 check-run 在第二页 → 必须遍历全页取到（分页盲区回归）。"""
    page1 = _check_run_payload([{"name": "other", "head_sha": "abc", "conclusion": "success", "details_url": "u1", "started_at": "2026-11-01T00:00:00Z"}])
    page2 = _check_run_payload([{"name": "CI 汇总", "head_sha": "abc", "conclusion": "success", "details_url": "u2", "started_at": "2026-12-01T00:00:00Z"}])
    _patch_gh(monkeypatch, page1 + "\n" + page2)
    conclusion, url = gr._query_summary_check_run("o/r", "abc", 30, gr.time.time() + 60, 2, 2)
    assert conclusion == "success" and url == "u2"


def test_query_summary_check_run_ignores_head_sha_mismatch(monkeypatch):
    """head_sha 不匹配的候选视为不可用：仅不匹配 → (None, None) → wait。"""
    page = _check_run_payload([{"name": "CI 汇总", "head_sha": "other-sha", "conclusion": "success", "details_url": "u", "started_at": "2026-12-01T00:00:00Z"}])
    _patch_gh(monkeypatch, page)
    conclusion, url = gr._query_summary_check_run("o/r", "abc", 30, gr.time.time() + 60, 2, 2)
    assert conclusion is None and url is None
    assert gr.evaluate_summary(conclusion, url)[0] == "wait"


def test_query_summary_check_run_latest_by_started_at(monkeypatch):
    """同名多条 → started_at 最大者胜出（新 attempt 的终态）。"""
    runs = [
        {"name": "CI 汇总", "head_sha": "abc", "conclusion": "failure", "details_url": "old", "started_at": "2026-11-01T00:00:00Z", "completed_at": "2026-11-01T01:00:00Z"},
        {"name": "CI 汇总", "head_sha": "abc", "conclusion": "success", "details_url": "new", "started_at": "2026-12-01T00:00:00Z"},
    ]
    _patch_gh(monkeypatch, _check_run_payload(runs))
    conclusion, url = gr._query_summary_check_run("o/r", "abc", 30, gr.time.time() + 60, 2, 2)
    assert conclusion == "success" and url == "new"


def test_query_summary_check_run_empty_key_forces_wait(monkeypatch):
    """S5 屏障①：新 attempt started_at/created_at 全空 → 整体 wait，绝不选旧 attempt 终态。"""
    runs = [
        {"name": "CI 汇总", "head_sha": "abc", "conclusion": "success", "details_url": "old", "started_at": "2026-11-01T00:00:00Z", "completed_at": "2026-11-01T01:00:00Z"},
        {"name": "CI 汇总", "head_sha": "abc", "conclusion": None, "details_url": "new", "started_at": None, "created_at": None},
    ]
    _patch_gh(monkeypatch, _check_run_payload(runs))
    conclusion, url = gr._query_summary_check_run("o/r", "abc", 30, gr.time.time() + 60, 2, 2)
    assert conclusion == "" and url == "new"
    assert gr.evaluate_summary(conclusion, url)[0] == "wait"


def test_query_summary_check_run_falls_back_to_created_at(monkeypatch):
    """S5 屏障②：started_at 空但 created_at 非空 → 排序键回退 created_at，选新 queued attempt → wait。"""
    runs = [
        {"name": "CI 汇总", "head_sha": "abc", "conclusion": "success", "details_url": "old", "started_at": "2026-11-01T00:00:00Z"},
        {"name": "CI 汇总", "head_sha": "abc", "conclusion": None, "details_url": "new", "started_at": None, "created_at": "2026-12-02T00:00:00Z"},
    ]
    _patch_gh(monkeypatch, _check_run_payload(runs))
    conclusion, url = gr._query_summary_check_run("o/r", "abc", 30, gr.time.time() + 60, 2, 2)
    assert conclusion == "" and url == "new"


def test_query_summary_check_run_incomplete_conclusion_returns_empty_string(monkeypatch):
    """命中候选但 conclusion 为 None（in_progress/queued）→ ("", details_url)，非 (None, None)。"""
    runs = [{"name": "CI 汇总", "head_sha": "abc", "conclusion": None, "details_url": "u", "started_at": "2026-12-01T00:00:00Z"}]
    _patch_gh(monkeypatch, _check_run_payload(runs))
    conclusion, url = gr._query_summary_check_run("o/r", "abc", 30, gr.time.time() + 60, 2, 2)
    assert conclusion == "" and url == "u"


# ---------- [BF-169 S4] _gh_api_json 有界重试 + deadline 链 + env 解析 ----------


class _FakeProc:
    def __init__(self, returncode, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _patch_seq(monkeypatch, outcomes):
    """按次序返回预置结果（_FakeProc / TimeoutExpired 实例 /  callable 异常）。"""
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(gr.subprocess, "run", fake_run)
    return calls


def test_gh_api_json_retries_5xx_then_succeeds(monkeypatch):
    outcomes = [
        _FakeProc(1, stderr="gh: HTTP 502 Bad Gateway"),
        _FakeProc(1, stderr="gh: HTTP 503 Service Unavailable"),
        _FakeProc(0, stdout='{"ok": true}'),
    ]
    calls = _patch_seq(monkeypatch, outcomes)
    result = gr._gh_api_json(["api", "x"], 30, gr.time.time() + 600, 2, 0)
    assert result == '{"ok": true}' and len(calls) == 3


def test_gh_api_json_4xx_fails_immediately(monkeypatch):
    """4xx（403）不可重试：立即 RuntimeError fail-closed，仅一次调用。"""
    calls = _patch_seq(monkeypatch, [_FakeProc(1, stderr="gh: HTTP 403 Forbidden")])
    with pytest.raises(RuntimeError):
        gr._gh_api_json(["api", "x"], 30, gr.time.time() + 600, 2, 0)
    assert len(calls) == 1


def test_gh_api_json_network_error_retries_then_exhausts(monkeypatch):
    """无 HTTP 状态码（网络/DNS/TLS）可重试；耗尽 → RuntimeError。"""
    outcomes = [
        _FakeProc(1, stderr="curl: (6) Could not resolve host: api.github.com"),
        _FakeProc(1, stderr="curl: (7) Failed to connect"),
        _FakeProc(1, stderr="curl: (28) Connection timed out"),
    ]
    calls = _patch_seq(monkeypatch, outcomes)
    with pytest.raises(RuntimeError):
        gr._gh_api_json(["api", "x"], 30, gr.time.time() + 600, 2, 0)
    assert len(calls) == 3


def test_gh_api_json_timeout_expired_retries(monkeypatch):
    import subprocess as _sp

    outcomes = [_sp.TimeoutExpired(cmd="gh", timeout=30), _FakeProc(0, stdout="{}")]
    calls = _patch_seq(monkeypatch, outcomes)
    assert gr._gh_api_json(["api", "x"], 30, gr.time.time() + 600, 2, 0) == "{}"
    assert len(calls) == 2


def test_gh_api_json_deadline_expired_no_call(monkeypatch):
    """deadline 已到期 → 直接 RuntimeError，不得调用 subprocess。"""
    calls = _patch_seq(monkeypatch, [_FakeProc(0, stdout="{}")])
    with pytest.raises(RuntimeError):
        gr._gh_api_json(["api", "x"], 30, gr.time.time() - 1, 2, 0)
    assert calls == []


def test_gh_api_json_body_500_text_not_misretried(monkeypatch):
    """正则只匹配 stderr：stdout 响应正文含 "HTTP 500" 字样不得误判为 5xx 命中。

    stderr 无 HTTP 状态码仍属可重试类（网络/DNS/TLS 口径），故此处断言的是
    「不得因正文含 500 字样而提前判死」——重试按无状态码路径进行至耗尽。
    """
    calls = _patch_seq(
        monkeypatch,
        [
            _FakeProc(1, stderr="gh: some opaque failure", stdout='{"message": "HTTP 500 inner"}'),
            _FakeProc(1, stderr="gh: some opaque failure", stdout='{"message": "HTTP 500 inner"}'),
            _FakeProc(1, stderr="gh: some opaque failure", stdout='{"message": "HTTP 500 inner"}'),
        ],
    )
    with pytest.raises(RuntimeError):
        gr._gh_api_json(["api", "x"], 30, gr.time.time() + 600, 2, 0)
    assert len(calls) == 3  # 走完无状态码重试路径，非因正文 500 字样提前判死


def test_parse_nonneg_int_env_valid_and_zero(monkeypatch):
    monkeypatch.setenv("CD_TEST_VAR", "5")
    assert gr._parse_nonneg_int_env("CD_TEST_VAR", 2) == 5
    monkeypatch.setenv("CD_TEST_VAR", "0")
    assert gr._parse_nonneg_int_env("CD_TEST_VAR", 2) == 0
    monkeypatch.delenv("CD_TEST_VAR")
    assert gr._parse_nonneg_int_env("CD_TEST_VAR", 2) == 2


def test_parse_nonneg_int_env_rejects_nonnumeric_and_negative(monkeypatch):
    monkeypatch.setenv("CD_TEST_VAR", "abc")
    with pytest.raises(RuntimeError):
        gr._parse_nonneg_int_env("CD_TEST_VAR", 2)
    monkeypatch.setenv("CD_TEST_VAR", "-1")
    with pytest.raises(RuntimeError):
        gr._parse_nonneg_int_env("CD_TEST_VAR", 2)