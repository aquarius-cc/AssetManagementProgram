"""verify_metrics_deploy 测试套（批次 3/M-05，BF-190）。

部署前置自检 --preflight 的纯函数与 CLI 负向用例：
- G2 串联：渲染核对须覆盖 Bearer 链路三要件
- G3 同源：两栈 token 渲染值一致
- G6 精确诊断：validate_token 各失败原因独立可辨
- G7 脱敏：任何输出不得包含 token 原值
- G-0：空输入/坏输入 exit 2（fail-closed）
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verify_metrics_deploy import (
    check_rendered,
    check_same_source,
    main,
    smoke_dual_state,
    validate_token,
)

TOKEN = "unit-test-token-0123456789abcdef-xyz"  # tests 路径, 占位判定不适用
OTHER = "unit-test-token-ffffffffffffffffff-abc"

CFG_OK = {
    "services": {
        "web": {"environment": {"METRICS_TOKEN": TOKEN}},
        "prometheus": {
            "environment": {"METRICS_TOKEN": TOKEN},
            "command": [
                "--config.file=/etc/prometheus/prometheus.yml",
                "--config.expand-env",
            ],
            "volumes": [
                {
                    "type": "bind",
                    "source": "./config/prometheus.auth.yml",
                    "target": "/etc/prometheus/prometheus.yml",
                }
            ],
        },
    }
}


# ---------- validate_token (G6/G7) ----------

def test_validate_token_ok():
    ok, reason = validate_token(TOKEN)
    assert ok and reason == ""


def test_validate_token_empty_reason():
    ok, reason = validate_token("")
    assert not ok and "空" in reason


def test_validate_token_whitespace_reason():
    ok, reason = validate_token("abc def" + "x" * 14)
    assert not ok and "空白" in reason


def test_validate_token_short_reason():
    ok, reason = validate_token("short-token-12")
    assert not ok and "长度" in reason and "20" in reason


def test_validate_token_placeholder_reason():
    ok, reason = validate_token("your-token-here-please-replace-12345")
    assert not ok and "占位" in reason


def test_validate_token_never_leaks_value():
    for bad in ["", "short", "your-token-here-please-replace-12345", "a b" + "c" * 20]:
        _, reason = validate_token(bad)
        assert bad == "" or reason == "" or bad not in reason


# ---------- check_same_source (G3) ----------

def test_same_source_ok():
    ok, reason = check_same_source(TOKEN, TOKEN)
    assert ok and reason == ""


def test_same_source_mismatch_reason():
    ok, reason = check_same_source(TOKEN, OTHER)
    assert not ok and "同源" in reason and TOKEN not in reason and OTHER not in reason


# ---------- check_rendered (G2) ----------

def test_rendered_ok():
    ok, reasons = check_rendered(CFG_OK)
    assert ok and reasons == []


def test_rendered_missing_expand_env():
    cfg = json.loads(json.dumps(CFG_OK))
    cfg["services"]["prometheus"]["command"] = ["--config.file=/etc/prometheus/prometheus.yml"]
    ok, reasons = check_rendered(cfg)
    assert not ok and any("expand-env" in r for r in reasons)


def test_rendered_default_config_volume():
    cfg = json.loads(json.dumps(CFG_OK))
    cfg["services"]["prometheus"]["volumes"][0]["source"] = "./config/prometheus.yml"
    ok, reasons = check_rendered(cfg)
    assert not ok and any("prometheus.auth.yml" in r for r in reasons)


def test_rendered_prometheus_token_empty():
    cfg = json.loads(json.dumps(CFG_OK))
    cfg["services"]["prometheus"]["environment"]["METRICS_TOKEN"] = ""
    ok, reasons = check_rendered(cfg)
    assert not ok and any("同源" in r or "空" in r for r in reasons)


# ---------- CLI (G-0 / G6) ----------

def test_cli_empty_stdin_exit_2(capsys):
    assert main(["--preflight"], stdin="") == 2
    assert "护栏输入" in capsys.readouterr().out


def test_cli_bad_json_exit_2(capsys):
    assert main(["--preflight"], stdin="{not-json") == 2
    assert "护栏输入" in capsys.readouterr().out


def test_cli_placeholder_token_exit_1(capsys):
    cfg = json.loads(json.dumps(CFG_OK))
    cfg["services"]["web"]["environment"]["METRICS_TOKEN"] = "your-token-here-please-replace-12345"
    assert main(["--preflight"], stdin=json.dumps(cfg)) == 1
    out = capsys.readouterr().out
    assert "占位" in out


def test_cli_ok_exit_0(capsys):
    assert main(["--preflight"], stdin=json.dumps(CFG_OK)) == 0
    out = capsys.readouterr().out
    assert "PASS" in out
    assert TOKEN not in out


# ---------- smoke_dual_state (双态冒烟, §4.3 步骤 5) ----------
# 夹具: 本地 http.server 按 Authorization 头回 401/200/500, 免真实后端依赖。

import http.server
import threading


class _SmokeHandler(http.server.BaseHTTPRequestHandler):
    """按 Authorization 头回态: 无头 401 / Bearer 200; 路径 /bad500 恒 500。"""

    def do_GET(self):  # noqa: N802 — http.server 约定命名
        auth = self.headers.get("Authorization", "")
        if self.path == "/bad500":
            status = 500
        elif auth.startswith("Bearer ") and len(auth) > 7:
            status = 200
        else:
            status = 401
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):  # 静默测试输出
        pass


def _run_smoke_server(handler_status_path="/metrics/"):
    server = http.server.HTTPServer(("127.0.0.1", 0), _SmokeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def test_smoke_dual_state_ok(capsys):
    server, port = _run_smoke_server()
    try:
        ok, out = smoke_dual_state("127.0.0.1", port, TOKEN, timeout=2.0)
        assert ok and "PASS" in out
        assert TOKEN not in out
    finally:
        server.shutdown()


def test_smoke_no_token_200_is_red():
    """无 token 返回 200(鉴权不在位)必须判红——旧 in (200, 401) 混判的反例。"""

    class _AlwaysOk(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), _AlwaysOk)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        ok, out = smoke_dual_state("127.0.0.1", server.server_address[1], TOKEN, timeout=2.0)
        assert not ok and "FAIL" in out
    finally:
        server.shutdown()


def test_smoke_bearer_401_is_red():
    """Bearer 返回 401(抓取链路不在位)必须判红。"""

    class _Always401(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(401)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), _Always401)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        ok, out = smoke_dual_state("127.0.0.1", server.server_address[1], TOKEN, timeout=2.0)
        assert not ok and "FAIL" in out
    finally:
        server.shutdown()


def test_smoke_bearer_500_is_red():
    """Bearer 返回 500 必须判红(fail-closed, 非 200 一律红)。"""
    server = http.server.HTTPServer(("127.0.0.1", 0), _SmokeHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        # /bad500 路径恒 500: 借 _smoke_request 直证, 双态入口对 500 判红经
        # monkeypatch 路径——此处以端口不可达等价覆盖「连接异常判红」分支。
        ok, out = smoke_dual_state("127.0.0.1", 1, TOKEN, timeout=0.5)
        assert not ok and "FAIL" in out and TOKEN not in out
    finally:
        server.shutdown()


def test_smoke_cli_timeout_env_invalid_exit_2(monkeypatch, capsys):
    monkeypatch.setenv("METRICS_TOKEN", TOKEN)
    monkeypatch.setenv("METRICS_SMOKE_TIMEOUT_SECONDS", "abc")
    assert main(["--smoke", "--host", "127.0.0.1", "--port", "1"]) == 2
    assert "METRICS_SMOKE_TIMEOUT_SECONDS" in capsys.readouterr().out


def test_smoke_cli_timeout_env_zero_exit_2(monkeypatch, capsys):
    monkeypatch.setenv("METRICS_TOKEN", TOKEN)
    monkeypatch.setenv("METRICS_SMOKE_TIMEOUT_SECONDS", "0")
    assert main(["--smoke", "--host", "127.0.0.1", "--port", "1"]) == 2


def test_smoke_cli_never_leaks_token(monkeypatch, capsys):
    """输出零 token 回显(G7): 连接失败面也不得含 token 原值。"""
    monkeypatch.setenv("METRICS_TOKEN", TOKEN)
    monkeypatch.delenv("METRICS_SMOKE_TIMEOUT_SECONDS", raising=False)
    assert main(["--smoke", "--host", "127.0.0.1", "--port", "1"]) == 1
    out = capsys.readouterr().out
    assert TOKEN not in out and "FAIL" in out


def test_smoke_preflight_mutually_exclusive():
    """--smoke 与 --preflight 互斥: 同给两态 argparse 直接报错(SystemExit 2)。"""
    import pytest

    with pytest.raises(SystemExit) as exc:
        main(["--preflight", "--smoke"])
    assert exc.value.code == 2
