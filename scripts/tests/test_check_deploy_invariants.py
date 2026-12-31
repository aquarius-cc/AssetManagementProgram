"""check_deploy_invariants 测试套（批次 3/M-05，BF-190）。

规则①② 为 M-36 既有语义（逐字保留断言），规则③④ 为 M-05 新增：
- ③ METRICS_TOKEN 三处形态矩阵（prod :? / monitoring :- / base django-environ）各唯一
- ④ Bearer 链路三要件（PROMETHEUS_CONFIG 变量插值 volume + bearer_token + expand-env）
G-0：护栏输入文件缺失/解码失败必须 exit 2（fail-closed，B-31 缺陷族）。
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from check_deploy_invariants import GuardInfraError, check, main

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND = REPO_ROOT / "asset_management_backend"

ENTRYPOINT_OK = """#!/bin/sh
set -euo pipefail
python manage.py migrate --noinput || exit 1
python manage.py collectstatic --noinput || exit 1
exec "$@"
"""

PROD_OK = (
    "  web:\n"
    "    environment:\n"
    "      - SECRET_KEY=${SECRET_KEY}\n"
    "      - METRICS_TOKEN=${METRICS_TOKEN:?请在 .env 中设置 METRICS_TOKEN}\n"
    "      - REDIS_CACHE_URL=${REDIS_CACHE_URL:?REDIS_CACHE_URL required (set in .env)}\n"
)
PROD_REVERTED = PROD_OK.replace("METRICS_TOKEN:?", "METRICS_TOKEN:-")
PROD_MISSING = PROD_OK.replace("      - METRICS_TOKEN=${METRICS_TOKEN:?请在 .env 中设置 METRICS_TOKEN}\n", "")
PROD_DUP = PROD_OK + "      - METRICS_TOKEN=${METRICS_TOKEN:?dup}\n"
# [BF-276 规则⑥] prod REDIS_CACHE_URL :? 锚红夹具
PROD_REDIS_MISSING = PROD_OK.replace(
    "      - REDIS_CACHE_URL=${REDIS_CACHE_URL:?REDIS_CACHE_URL required (set in .env)}\n", ""
)
PROD_REDIS_REVERTED = PROD_OK.replace("REDIS_CACHE_URL:?", "REDIS_CACHE_URL:-")

MON_OK = (
    "  prometheus:\n"
    "    volumes:\n"
    "      - ${PROMETHEUS_CONFIG:-./config/prometheus.yml}:/etc/prometheus/prometheus.yml\n"
    "    environment:\n"
    "      - METRICS_TOKEN=${METRICS_TOKEN:-}\n"
    '    command:\n'
    '      - "--config.file=/etc/prometheus/prometheus.yml"\n'
    '      - "--config.expand-env"\n'
)
MON_WRONG = MON_OK.replace("METRICS_TOKEN:-}", "METRICS_TOKEN:?wrong}")
MON_VOLUME_HARD = MON_OK.replace(
    "${PROMETHEUS_CONFIG:-./config/prometheus.yml}", "./config/prometheus.yml"
)
MON_NO_EXPAND = MON_OK.replace('      - "--config.expand-env"\n', "")

BASE_OK = 'METRICS_TOKEN = config("METRICS_TOKEN", default="")\n'
BASE_DRIFT = 'METRICS_TOKEN = config("METRICS_TOKEN", default="preset-token")\n'

AUTH_OK = '    bearer_token: ${METRICS_TOKEN}\n'
AUTH_NO_BEARER = "# bearer_token: ${METRICS_TOKEN}\n"

# [D-13②] healthcheck urlopen timeout 锚
COMPOSE_OK = (
    "  backend:\n"
    "    environment:\n"
    "      - REDIS_CACHE_URL=redis://:${REDIS_PASSWORD:-}@redis:6379/1\n"
    "    healthcheck:\n"
    "      test: [\"CMD\", \"python\", \"-c\", \"import urllib.request; urllib.request.urlopen('http://localhost:8000/health/', timeout=3)\"]\n"
)
# [BF-276 规则⑥] base compose DB1 缺省锚红夹具
COMPOSE_REDIS_DB0 = COMPOSE_OK.replace("6379/1", "6379/0")
COMPOSE_REDIS_MISSING = COMPOSE_OK.replace(
    "      - REDIS_CACHE_URL=redis://:${REDIS_PASSWORD:-}@redis:6379/1\n", ""
)

# [BF-276 规则⑥] production.py AST 函数锚夹具（三要件: urlsplit + ImproperlyConfigured raise）
PRODUCTION_OK = (
    "import os\n"
    "from urllib.parse import urlsplit\n"
    "from django.core.exceptions import ImproperlyConfigured\n"
    "\n"
    "REDIS_CACHE_URL = os.getenv('REDIS_CACHE_URL', '')\n"
    "\n"
    "\n"
    "def _validate_redis_config(redis_url, cache_url, key_prefix):\n"
    "    parts = urlsplit(cache_url)\n"
    "    if not parts.password:\n"
    "        raise ImproperlyConfigured('REDIS_CACHE_URL missing password')\n"
    "\n"
    "\n"
    "_validate_redis_config(os.getenv('REDIS_URL', ''), REDIS_CACHE_URL, 'ams:cache')\n"
)
# 红夹具①: 函数名在但三要件不全（无 urlsplit 调用）
PRODUCTION_NO_URLSPLIT = PRODUCTION_OK.replace(
    "    parts = urlsplit(cache_url)\n", "    parts = cache_url  # no urlsplit\n"
)
# 红夹具②: 有 urlsplit 但无 raise
PRODUCTION_NO_RAISE = PRODUCTION_OK.replace(
    "        raise ImproperlyConfigured('REDIS_CACHE_URL missing password')\n",
    "        pass  # no raise\n",
)
# 红夹具③: 校验逻辑藏进注释/字符串（结构锚防假绿直证——子串匹配会放行）
PRODUCTION_COMMENT_FAKE = (
    "# _validate_redis_config: urlsplit(cache_url) -> raise ImproperlyConfigured\n"
    "REDIS_CACHE_URL = os.getenv('REDIS_CACHE_URL', '')\n"
)
COMPOSE_NO_TIMEOUT = COMPOSE_OK.replace(", timeout=3", "")
DOCKERFILE_OK = (
    "HEALTHCHECK CMD python -c \"import urllib.request; urllib.request.urlopen('http://localhost:8000/health/', timeout=3)\" || exit 1\n"
)
DOCKERFILE_NO_TIMEOUT = DOCKERFILE_OK.replace(", timeout=3", "")


def build_repo(tmp_path: Path, *, entrypoint: str = ENTRYPOINT_OK, prod: str = PROD_OK,
               mon: str = MON_OK, base: str = BASE_OK, auth: str = AUTH_OK,
               compose: str = COMPOSE_OK, dockerfile: str = DOCKERFILE_OK,
               production: str = PRODUCTION_OK,
               include: tuple = ("entrypoint", "prod", "mon", "base", "auth",
                                 "compose", "dockerfile", "production")) -> Path:
    root = tmp_path / "repo"
    backend = root / "asset_management_backend"
    cfg = backend / "config"
    (cfg / "settings").mkdir(parents=True)
    paths = {
        "entrypoint": backend / "docker-entrypoint.sh",
        "prod": backend / "docker-compose.prod.yml",
        "mon": backend / "docker-compose.monitoring.yml",
        "base": cfg / "settings" / "base.py",
        "auth": cfg / "prometheus.auth.yml",
        "compose": backend / "docker-compose.yml",
        "dockerfile": backend / "Dockerfile",
        "production": cfg / "settings" / "production.py",
    }
    content = {"entrypoint": entrypoint, "prod": prod, "mon": mon, "base": base,
               "auth": auth, "compose": compose, "dockerfile": dockerfile,
               "production": production}
    for key in include:
        paths[key].write_text(content[key], encoding="utf-8")
    return root


# ---------- 规则①②（M-36 语义逐字保留） ----------

def test_rule1_set_e_removed_is_reported(tmp_path):
    text = ENTRYPOINT_OK.replace("set -euo pipefail", "# set -e removed")
    errors = check(build_repo(tmp_path, entrypoint=text))
    assert any("set -e" in e for e in errors)


def test_rule2_migrate_without_exit1_is_reported(tmp_path):
    text = ENTRYPOINT_OK.replace(
        "python manage.py migrate --noinput || exit 1", "python manage.py migrate --noinput"
    )
    errors = check(build_repo(tmp_path, entrypoint=text))
    assert any("migrate" in e and "|| exit 1" in e for e in errors)


# ---------- 规则③（形态矩阵） ----------

def test_rule3_prod_reverted_to_default_form_is_reported(tmp_path):
    errors = check(build_repo(tmp_path, prod=PROD_REVERTED))
    assert any("prod" in e and ":?" in e for e in errors)


def test_rule3_prod_token_line_missing_is_reported(tmp_path):
    errors = check(build_repo(tmp_path, prod=PROD_MISSING))
    assert any("prod" in e for e in errors)


def test_rule3_prod_duplicated_form_is_reported(tmp_path):
    errors = check(build_repo(tmp_path, prod=PROD_DUP))
    assert any("唯一" in e for e in errors)


def test_rule3_monitoring_required_form_is_reported(tmp_path):
    errors = check(build_repo(tmp_path, mon=MON_WRONG))
    assert any("monitoring" in e and ":-" in e for e in errors)


def test_rule3_base_drift_from_environ_form_is_reported(tmp_path):
    errors = check(build_repo(tmp_path, base=BASE_DRIFT))
    assert any('config("METRICS_TOKEN", default="")' in e for e in errors)


# ---------- 规则④（Bearer 链路三要件） ----------

def test_rule4_volume_interpolation_removed_is_reported(tmp_path):
    errors = check(build_repo(tmp_path, mon=MON_VOLUME_HARD))
    assert any("PROMETHEUS_CONFIG" in e for e in errors)


def test_rule4_bearer_token_removed_is_reported(tmp_path):
    errors = check(build_repo(tmp_path, auth=AUTH_NO_BEARER))
    assert any("bearer_token" in e for e in errors)


def test_rule4_expand_env_removed_is_reported(tmp_path):
    errors = check(build_repo(tmp_path, mon=MON_NO_EXPAND))
    assert any("expand-env" in e for e in errors)


# ---------- G-0（fail-closed） ----------

def test_g0_missing_file_raises_infra(tmp_path):
    with pytest.raises(GuardInfraError):
        check(build_repo(tmp_path, include=("entrypoint", "mon", "base", "auth")))


def test_g0_decode_failure_raises_infra(tmp_path):
    root = build_repo(tmp_path, include=("mon", "base", "auth"))
    (root / "asset_management_backend" / "docker-compose.prod.yml").write_bytes(
        b"\xd6\xd0\xce\xc4"  # GBK 字节, utf-8 解码必失败
    )
    with pytest.raises(GuardInfraError):
        check(root)


def test_g0_main_exit_code_2(tmp_path, capsys):
    assert main(["--root", str(build_repo(tmp_path, include=("mon", "base", "auth")))]) == 2
    assert "护栏输入" in capsys.readouterr().out


# ---------- 规则⑥ [BF-276/P7-5①] REDIS_CACHE_URL 部署形态三锚 ----------

def test_rule6_prod_redis_missing_is_reported(tmp_path):
    """红: prod compose 缺 REDIS_CACHE_URL :? 行 → 判红。"""
    errors = check(build_repo(tmp_path, prod=PROD_REDIS_MISSING))
    assert any("prod" in e and "REDIS_CACHE_URL" in e for e in errors)


def test_rule6_prod_redis_reverted_to_default_form_is_reported(tmp_path):
    """红: prod compose :? 回退为 :- 透传 → 判红。"""
    errors = check(build_repo(tmp_path, prod=PROD_REDIS_REVERTED))
    assert any("prod" in e and "REDIS_CACHE_URL" in e for e in errors)


def test_rule6_base_redis_db0_drift_is_reported(tmp_path):
    """红: base compose DB1 漂移为 DB0 → 判红。"""
    errors = check(build_repo(tmp_path, compose=COMPOSE_REDIS_DB0))
    assert any("docker-compose.yml" in e and "REDIS_CACHE_URL" in e for e in errors)


def test_rule6_base_redis_missing_is_reported(tmp_path):
    """红: base compose 缺 REDIS_CACHE_URL DB1 缺省行 → 判红。"""
    errors = check(build_repo(tmp_path, compose=COMPOSE_REDIS_MISSING))
    assert any("docker-compose.yml" in e and "REDIS_CACHE_URL" in e for e in errors)


def test_rule6_production_validator_missing_is_reported(tmp_path):
    """红: production.py 缺 _validate_redis_config 函数 → 判红。"""
    errors = check(build_repo(tmp_path, production=PRODUCTION_COMMENT_FAKE))
    assert any("_validate_redis_config" in e for e in errors)


def test_rule6_production_validator_incomplete_is_reported(tmp_path):
    """红: 函数在但三要件不全（无 urlsplit / 无 raise）→ 判红（逐要件归因）。

    两次 build_repo 须分目录（同 tmp_path 第二次 mkdir 撞 FileExistsError）。
    """
    errors = check(build_repo(tmp_path / "a", production=PRODUCTION_NO_URLSPLIT))
    assert any("三要件不全" in e and "urlsplit" in e for e in errors)
    errors = check(build_repo(tmp_path / "b", production=PRODUCTION_NO_RAISE))
    assert any("三要件不全" in e and "ImproperlyConfigured" in e for e in errors)


def test_rule6_comment_string_fake_is_rejected(tmp_path):
    """红: 校验逻辑藏进注释（子串匹配会假绿）→ AST 结构锚判红（BF-169 直证）。"""
    errors = check(build_repo(tmp_path, production=PRODUCTION_COMMENT_FAKE))
    assert any("_validate_redis_config" in e for e in errors)
    # 子串匹配口径下该夹具会「通过」（注释含全部关键字）——结构锚必须判红
    assert errors, "注释同字串假绿未被拦截（AST 结构锚失效）"


def test_rule6_real_repo_green():
    """真仓绿锚: 三锚齐全（prod :? / base DB1 / production.py AST 函数）。"""
    errors = check(REPO_ROOT)
    redis_errors = [e for e in errors if "REDIS_CACHE_URL" in e or "_validate_redis_config" in e]
    assert redis_errors == [], f"真仓规则⑥违规: {redis_errors}"


# ---------- 真仓绿锚 + PASS 文案锚 ----------

def test_real_repo_green():
    assert check(REPO_ROOT) == []


def test_real_repo_pass_message_anchors(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "BR-D1" in out
    assert "形态矩阵" in out
    assert "Bearer 链路" in out


# ---------- 规则⑤ [D-13②] healthcheck urlopen timeout ----------

def test_rule5_urlopen_without_timeout_is_reported(tmp_path):
    root = build_repo(tmp_path, compose=COMPOSE_NO_TIMEOUT, dockerfile=DOCKERFILE_NO_TIMEOUT)
    errors = check(root)
    assert any("docker-compose.yml" in e for e in errors)
    assert any("Dockerfile" in e for e in errors)


def test_rule5_compose_only_violation(tmp_path):
    root = build_repo(tmp_path, compose=COMPOSE_NO_TIMEOUT)
    errors = check(root)
    assert any("docker-compose.yml" in e for e in errors)
    assert not any("Dockerfile" in e for e in errors)


def test_real_repo_urlopen_guards_green():
    """真仓绿锚：docker-compose.yml / Dockerfile 的 urlopen 均带 timeout（D-13②）"""
    from pathlib import Path as _P
    repo = _P(__file__).resolve().parents[2]
    compose = (repo / "asset_management_backend" / "docker-compose.yml").read_text(encoding="utf-8")
    dockerfile = (repo / "asset_management_backend" / "Dockerfile").read_text(encoding="utf-8")
    for line in compose.splitlines() + dockerfile.splitlines():
        if "urlopen(" in line:
            assert "timeout=" in line, line
