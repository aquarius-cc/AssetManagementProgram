"""verify_cache_deploy 测试套（BF-276/P7-5）。

覆盖面:
- G-0: stdin 空/非 JSON/缺 services → exit 2 (fail-closed, B-31)
- 形态校验: 环回拒绝 / DB≠1 拒绝 / 密码缺失拒绝 / 密码漂移拒绝 / 合法放行
- 占位拦截: is_placeholder 命中判红 (.env.example 拷贝靶心)
- 脱敏: 输出零密码原值回显 (G7)
- 跨进程冒烟: _compose_exec 命令形态 (mock subprocess, 不真连容器)
"""
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verify_cache_deploy import (
    _preflight,
    check_redis_cache_form,
    main,
    _mask_password,
    _parse_redis,
)

GOOD_REDIS = "redis://:real-password-abc123@redis:6379/0"
GOOD_CACHE = "redis://:real-password-abc123@redis:6379/1"


def _compose_json(redis_url: str, cache_url: str) -> str:
    return json.dumps({
        "services": {
            "web": {
                "environment": {
                    "REDIS_URL": redis_url,
                    "REDIS_CACHE_URL": cache_url,
                }
            }
        }
    })


# ---------- G-0 (fail-closed) ----------

def test_g0_empty_input_exits_2():
    code, out = _preflight("")
    assert code == 2
    assert "G-0" in out or "为空" in out


def test_g0_non_json_exits_2():
    code, out = _preflight("not json at all")
    assert code == 2
    assert "G-0" in out or "JSON" in out


def test_g0_missing_services_exits_2():
    code, out = _preflight(json.dumps({"foo": "bar"}))
    assert code == 2
    assert "G-0" in out or "services" in out


def test_g0_main_empty_stdin_exits_2():
    assert main(["--preflight"], stdin="") == 2


# ---------- 形态校验 (check_redis_cache_form 纯函数) ----------

def test_valid_form_passes():
    ok, reasons = check_redis_cache_form(GOOD_REDIS, GOOD_CACHE)
    assert ok, f"合法形态应放行: {reasons}"
    assert reasons == []


def test_loopback_cache_host_rejected():
    ok, reasons = check_redis_cache_form(
        "redis://:pw@localhost:6379/0", "redis://:pw@localhost:6379/1"
    )
    assert not ok
    assert any("环回" in r for r in reasons)


def test_loopback_ip_rejected():
    ok, reasons = check_redis_cache_form(
        "redis://:pw@127.0.0.1:6379/0", "redis://:pw@127.0.0.1:6379/1"
    )
    assert not ok
    assert any("环回" in r for r in reasons)


def test_db_zero_rejected():
    ok, reasons = check_redis_cache_form(
        "redis://:pw@redis:6379/0", "redis://:pw@redis:6379/0"
    )
    assert not ok
    assert any("DB index 必须为 1" in r for r in reasons)


def test_db_two_rejected():
    ok, reasons = check_redis_cache_form(
        "redis://:pw@redis:6379/0", "redis://:pw@redis:6379/2"
    )
    assert not ok
    assert any("DB index 必须为 1" in r for r in reasons)


def test_missing_cache_password_rejected():
    ok, reasons = check_redis_cache_form(
        "redis://:pw@redis:6379/0", "redis://redis:6379/1"
    )
    assert not ok
    assert any("缺少密码" in r for r in reasons)


def test_password_drift_rejected():
    ok, reasons = check_redis_cache_form(
        "redis://:pw-one@redis:6379/0", "redis://:pw-two@redis:6379/1"
    )
    assert not ok
    assert any("密码不一致" in r for r in reasons)


def test_percent_encoded_password_match_passes():
    """unquote 后一致 → 放行 (防 percent-encoding 差异误拒)。"""
    ok, reasons = check_redis_cache_form(
        "redis://:p%40ss@redis:6379/0", "redis://:p@ss@redis:6379/1"
    )
    assert ok, f"unquote 后密码一致应放行: {reasons}"


def test_placeholder_password_rejected():
    """is_placeholder 命中判红 (.env.example 拷贝靶心)。"""
    ok, reasons = check_redis_cache_form(
        "redis://:change-this-to-a-real-password@redis:6379/0",
        "redis://:change-this-to-a-real-password@redis:6379/1",
    )
    assert not ok
    assert any("占位值" in r for r in reasons)


def test_host_port_mismatch_rejected():
    ok, reasons = check_redis_cache_form(
        "redis://:pw@redis:6379/0", "redis://:pw@other-host:6379/1"
    )
    assert not ok
    assert any("host/port 不一致" in r for r in reasons)


def test_missing_redis_url_rejected():
    ok, reasons = check_redis_cache_form("", GOOD_CACHE)
    assert not ok
    assert any("REDIS_URL" in r for r in reasons)


# ---------- 脱敏 (G7: 输出零密码原值) ----------

def test_mask_password_hides_value():
    masked = _mask_password("redis://:secret123@redis:6379/1")
    assert "secret123" not in masked
    assert "***" in masked


def test_mask_password_no_password_passthrough():
    masked = _mask_password("redis://redis:6379/1")
    assert masked == "redis://redis:6379/1"


def test_preflight_output_no_password_echo():
    """preflight 输出不含密码原值 (G7)。"""
    _code, out = _preflight(_compose_json(GOOD_REDIS, GOOD_CACHE))
    assert "real-password-abc123" not in out


def test_preflight_fail_output_no_password_echo():
    """preflight 失败输出亦不含密码原值 (G7)。"""
    _code, out = _preflight(_compose_json(
        "redis://:secret-channel@redis:6379/0",
        "redis://:secret-cache@redis:6379/1",
    ))
    assert "secret-channel" not in out
    assert "secret-cache" not in out


# ---------- _parse_redis 纯函数 ----------

def test_parse_redis_valid():
    parsed = _parse_redis("redis://:pw@redis:6379/1")
    assert parsed is not None
    assert parsed["hostname"] == "redis"
    assert parsed["port"] == 6379
    assert parsed["db"] == 1
    assert parsed["password"] == "pw"


def test_parse_redis_invalid_scheme_returns_none():
    assert _parse_redis("http://redis:6379/1") is None


def test_parse_redis_no_hostname_returns_none():
    assert _parse_redis("redis:///1") is None


def test_parse_redis_default_port():
    parsed = _parse_redis("redis://redis/1")
    assert parsed is not None
    assert parsed["port"] == 6379


# ---------- _compose_exec 命令形态 (mock subprocess, 不真连容器) ----------

def test_compose_exec_uses_double_f_and_stdin():
    """命令形态: 双 -f 显式定位 + exec -T + python - (stdin 送脚本)。"""
    with patch("verify_cache_deploy.subprocess.run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = "A_SET_OK probe123"
        mock_run.return_value.stderr = ""
        from verify_cache_deploy import _compose_exec
        ok, out = _compose_exec("web", "print('hi')", "probe123")
        assert ok
        assert "A_SET_OK" in out
        call_args = mock_run.call_args
        cmd = call_args[0][0]
        assert cmd[:2] == ["docker", "compose"]
        assert "-f" in cmd
        # 双 -f: 两个编排文件
        assert cmd.count("-f") == 2
        assert "exec" in cmd
        assert "-T" in cmd
        # stdin 经 input= 传入
        assert call_args[1].get("input") == "print('hi')\n" or "print('hi')" in call_args[1].get("input", "")


def test_compose_exec_failure_is_red():
    """exec 退出码非零 → 判红 (fail-closed)。"""
    with patch("verify_cache_deploy.subprocess.run") as mock_run:
        mock_run.return_value.returncode = 1
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = "connection refused"
        from verify_cache_deploy import _compose_exec
        ok, out = _compose_exec("web", "print('hi')", "probe123")
        assert not ok
        assert "退出码" in out or "connection refused" in out