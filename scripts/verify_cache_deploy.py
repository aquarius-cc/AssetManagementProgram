#!/usr/bin/env python3
# =============================================================================
# 缓存部署预检/冒烟: REDIS_CACHE_URL 形态 + 跨进程可见性 (BF-276/P7-5)
# =============================================================================
# 用法一(生产部署清单, 宿主机侧 compose 渲染预检):
#   docker compose -f asset_management_backend/docker-compose.yml \
#                  -f asset_management_backend/docker-compose.prod.yml \
#     config --format json | python scripts/verify_cache_deploy.py --preflight
#   注: Compose V2 以首个 -f 所在目录为项目目录并读该目录 .env, 与生产栈
#   从 asset_management_backend/ 启动的项目名/插值同源——无需 --project-directory。
#
# 用法二(生产部署清单, 容器内网跨进程可见性冒烟):
#   python scripts/verify_cache_deploy.py --smoke
#   宿主机驱动两次 docker compose exec -T web python - (stdin 送脚本):
#   进程 A 断言 backend=RedisCache + DB1 并 set; 进程 B get + delete。
#   父写子读 = 跨进程可见性实证(弥补单进程 Daphne 下「跨 worker」判据无区分力)。
#   探针键仅 ams:cache:deploy-smoke:<uuid>, 禁碰 login_fail_*(防污染真实锁定计数)。
#
# 三道检查(preflight, 全部通过 exit 0, 任一违规 exit 1, 输入面故障 exit 2):
#   1. G-0          stdin 空/非 JSON/缺 services → exit 2 (fail-closed, B-31)
#   2. 形态校验     REDIS_CACHE_URL 非空/非环回/DB=1/与 REDIS_URL 密码一致(unquote)
#   3. 占位拦截     密码命中 check_secret_tracking.is_placeholder → 判红
#                  (.env.example 拷贝靶心: change-this-to-a-real-password)
#
# G-0: stdin 为空 / 非 JSON → exit 2 (fail-closed, B-31 缺陷族——禁止静默跳过)。
# 注意: compose config 管线输出含全量渲染值(含 Secrets), 禁止 tee / 重定向落盘;
# 输出仅 host:port/db 脱敏摘要, 密码打码(G7 纪律)。
# =============================================================================
import argparse
import json
import subprocess
import sys
import uuid
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_secret_tracking import is_placeholder

BACKEND_DIRNAME = "asset_management_backend"
WEB_SERVICE = "web"
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
PROBE_KEY_PREFIX = "ams:cache:deploy-smoke"


def _env_value(env, key: str) -> str:
    """compose config --format json 的 environment 兼容 dict / list 两形态。"""
    if isinstance(env, dict):
        return str(env.get(key, "") or "")
    for item in env or []:
        if isinstance(item, str) and item.startswith(key + "="):
            return item.split("=", 1)[1]
    return ""


def _mask_password(url: str) -> str:
    """URL 密码打码(G7): redis://:pass@host → redis://:***@host。

    仅用于诊断输出——原值永不回显、永不落盘。
    """
    parts = urlsplit(url)
    if not parts.password:
        return url
    netloc = parts.netloc
    if "@" in netloc:
        userinfo, host = netloc.rsplit("@", 1)
        user = userinfo.split(":", 1)[0] if ":" in userinfo else ""
        netloc = f"{user + ':' if user else ''}***@{host}"
    return url.replace(parts.netloc, netloc, 1)


def _parse_redis(url: str) -> dict | None:
    """解析 Redis URL 为结构化字段; 非法形态返回 None(由调用方判红)。"""
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme not in ("redis", "rediss"):
        return None
    if not parts.hostname:
        return None
    try:
        port = parts.port or 6379
    except ValueError:
        return None
    db_path = parts.path.lstrip("/")
    try:
        db = int(db_path) if db_path else 0
    except ValueError:
        return None
    return {
        "scheme": parts.scheme,
        "hostname": parts.hostname,
        "port": port,
        "password": parts.password,
        "db": db,
    }


def check_redis_cache_form(redis_url: str, cache_url: str) -> tuple[bool, list[str]]:
    """REDIS_CACHE_URL 形态校验(P7-5① 错配收口); 诊断零密码回显(G7)。

    校验面: 缓存 URL 非空/合法 / 非环回 / DB=1 / 与通道层 host/port 一致 /
    密码 unquote 后相等且非空 / 两 URL 密码均非占位值。
    """
    reasons: list[str] = []
    if not cache_url.strip():
        return False, ["REDIS_CACHE_URL 为空(部署期 fail-closed, 请在 .env 设置)"]
    cache = _parse_redis(cache_url)
    if cache is None:
        return False, ["REDIS_CACHE_URL 形态非法(scheme 须 redis/rediss + 须有 hostname)"]
    channel = _parse_redis(redis_url) if redis_url.strip() else None
    if channel is None:
        reasons.append("REDIS_URL 缺失或形态非法(缓存与通道层须同实例隔离 DB)")
    else:
        if (channel["hostname"], channel["port"]) != (cache["hostname"], cache["port"]):
            reasons.append(
                "REDIS_CACHE_URL 与 REDIS_URL 的 host/port 不一致"
                "(缓存与通道层须同实例: 缓存 DB1/通道 DB 0)"
            )
        if unquote(cache["password"] or "") != unquote(channel["password"] or ""):
            reasons.append("REDIS_CACHE_URL 与 REDIS_URL 密码不一致(unquote 后比较)")
    if cache["hostname"].lower() in LOOPBACK_HOSTS:
        reasons.append(
            f"REDIS_CACHE_URL 主机名 {cache['hostname']} 为环回地址"
            "(容器内 localhost 无 Redis, 启动全绿而运行期连接失败; 生产须 redis 服务名)"
        )
    if cache["db"] != 1:
        reasons.append(f"REDIS_CACHE_URL 的 DB index 必须为 1(现 {cache['db']}; 与通道层 DB 0 隔离)")
    if not cache["password"]:
        reasons.append("REDIS_CACHE_URL 缺少密码(生产 Redis 须 --requirepass)")
    elif is_placeholder(cache["password"]):
        reasons.append(
            "REDIS_CACHE_URL 密码为占位值(.env.example 拷贝靶心, 请生成正式密码)"
        )
    return (not reasons), reasons


def _preflight(text: str) -> tuple[int, str]:
    """返回 (exit_code, 输出文本); 全输出不含密码原值(G7)。"""
    if not text.strip():
        return 2, "[FAIL] 护栏输入为空(compose config --format json 管线未送入渲染结果, G-0 fail-closed)\n"
    try:
        cfg = json.loads(text)
    except (json.JSONDecodeError, ValueError) as exc:
        return 2, f"[FAIL] 护栏输入非合法 JSON: {exc} (G-0 fail-closed)\n"
    if not isinstance(cfg, dict) or not isinstance(cfg.get("services"), dict):
        return 2, "[FAIL] 护栏输入缺少 services 结构(非 compose config 输出, G-0 fail-closed)\n"
    web_env = (cfg["services"].get(WEB_SERVICE) or {}).get("environment")
    redis_url = _env_value(web_env, "REDIS_URL")
    cache_url = _env_value(web_env, "REDIS_CACHE_URL")
    ok, reasons = check_redis_cache_form(redis_url, cache_url)
    lines: list[str] = []
    # 脱敏摘要: 仅 host:port/db, 密码固定打码(G7——原值永不回显)
    cache = _parse_redis(cache_url) if cache_url.strip() else None
    if cache:
        lines.append(
            f"  缓存 URL 摘要: {cache['scheme']}://{cache['hostname']}:{cache['port']}/db{cache['db']}"
            " (密码 *** 已打码)"
        )
    for r in reasons:
        lines.append(f"  形态校验: FAIL — {r}")
    if ok:
        lines.append("  形态校验: PASS (非环回 + DB1 + 两 URL 同源 + 密码非占位)")
    bad = [ln for ln in lines if "FAIL" in ln]
    header = (
        f"[FAIL] 缓存部署预检 {len(bad)} 项违规(禁止启动生产栈):\n"
        if bad
        else "[PASS] 缓存部署预检通过(REDIS_CACHE_URL 形态合规)\n"
    )
    return (1 if bad else 0), header + "\n".join(lines) + "\n"


# ---- smoke: 容器内跨进程可见性(宿主机驱动两次 exec -T) ----

_SMOKE_SCRIPT_A = """
import os, sys, uuid
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")
import django
django.setup()
from django.core.cache import caches
key = "ams:cache:deploy-smoke:" + sys.argv[1]
cache = caches["default"]
backend = type(cache.cache).__module__ + "." + type(cache.cache).__name__
assert "RedisCache" in backend or "redis" in backend.lower(), f"backend 非 Redis: {backend}"
# DB1 判读: LOCATION 末段
loc = cache.cache.location if hasattr(cache.cache, "location") else ""
assert "/1" in str(loc) or str(loc).endswith("1"), f"LOCATION 非 DB1: {loc}"
cache.set(key, "smoke-a", timeout=30)
print("A_SET_OK", key)
"""

_SMOKE_SCRIPT_B = """
import os, sys
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")
import django
django.setup()
from django.core.cache import caches
key = "ams:cache:deploy-smoke:" + sys.argv[1]
cache = caches["default"]
val = cache.get(key)
assert val == "smoke-a", f"跨进程读失败: got {val!r}"
cache.delete(key)
print("B_GET_DELETE_OK", key)
"""


def _compose_exec(service: str, script: str, arg: str) -> tuple[bool, str]:
    """docker compose exec -T <service> python - < arg (stdin 送脚本, 两独立进程)。

    显式双 -f 定位编排文件(仓根调用不依赖 cwd); Compose V2 项目目录语义见头注。
    返回 (ok, 诊断): 连接/退出码异常一律判红(fail-closed)。
    """
    cmd = [
        "docker", "compose",
        "-f", f"{BACKEND_DIRNAME}/docker-compose.yml",
        "-f", f"{BACKEND_DIRNAME}/docker-compose.prod.yml",
        "exec", "-T", service, "python", "-", arg,
    ]
    result = subprocess.run(
        cmd, input=script, capture_output=True, text=True, check=False, timeout=60,
    )
    if result.returncode != 0:
        return False, f"exec 退出码 {result.returncode}: {result.stderr.strip()[:200]}"
    return True, result.stdout.strip()


def smoke_cross_process() -> tuple[bool, str]:
    """跨进程可见性冒烟: 进程 A set → 进程 B get+delete(父写子读)。

    探针键 ams:cache:deploy-smoke:<uuid>(禁碰 login_fail_*); 输出零密码回显。
    """
    lines: list[str] = []
    probe = uuid.uuid4().hex[:12]
    ok_a, out_a = _compose_exec(WEB_SERVICE, _SMOKE_SCRIPT_A, probe)
    if not ok_a:
        lines.append(f"  进程 A (set): FAIL — {out_a}")
    elif "A_SET_OK" not in out_a:
        lines.append(f"  进程 A (set): FAIL — 期望 A_SET_OK, 实收 {out_a[:120]}")
    else:
        lines.append("  进程 A (set): PASS — RedisCache + DB1 + set 成功")

    ok_b, out_b = _compose_exec(WEB_SERVICE, _SMOKE_SCRIPT_B, probe)
    if not ok_b:
        lines.append(f"  进程 B (get+delete): FAIL — {out_b}")
    elif "B_GET_DELETE_OK" not in out_b:
        lines.append(f"  进程 B (get+delete): FAIL — 期望 B_GET_DELETE_OK, 实收 {out_b[:120]}")
    else:
        lines.append("  进程 B (get+delete): PASS — 跨进程可见性成立(父写子读)")

    bad = [ln for ln in lines if "FAIL" in ln]
    header = (
        f"[FAIL] 缓存冒烟 {len(bad)} 项违规(禁止判定步骤通过):\n"
        if bad
        else "[PASS] 缓存冒烟通过(RedisCache + DB1 + 跨进程可见性)\n"
    )
    return (not bad), header + "\n".join(lines) + "\n"


def main(argv: list[str] | None = None, stdin: str | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="BF-276/P7-5 缓存部署预检(--preflight)/跨进程冒烟(--smoke)"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preflight", action="store_true", help="从 stdin 读 compose 渲染 JSON")
    mode.add_argument("--smoke", action="store_true", help="容器内跨进程可见性冒烟(宿主机驱动)")
    args = parser.parse_args(argv)
    if not args.preflight and not args.smoke:
        print(
            "用法: <compose config --format json> | verify_cache_deploy.py --preflight\n"
            "      python verify_cache_deploy.py --smoke"
        )
        return 2
    if args.smoke:
        ok, out = smoke_cross_process()
        print(out, end="")
        return 0 if ok else 1
    code, out = _preflight(stdin if stdin is not None else sys.stdin.read())
    print(out, end="")
    return code


if __name__ == "__main__":
    sys.exit(main())