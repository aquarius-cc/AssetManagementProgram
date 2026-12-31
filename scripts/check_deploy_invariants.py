#!/usr/bin/env python3
# =============================================================================
# 部署护栏: docker-entrypoint.sh 失败快速退出不变量 (M-36)
#          + METRICS_TOKEN 部署形态与 Bearer 链路不变量 (批次 3/M-05, BF-190)
# =============================================================================
# 锁定四条不变量, 防止入口脚本回退为「迁移失败仍启动」, 或 metrics 鉴权
# 部署形态回退为「空 token 放行」:
#   ① 脚本含 set -e 语义 (set -euo pipefail / set -e)
#   ② migrate / collectstatic 关键步显式 || exit 1
#     (双保险: 即使 ① 被后人删除, ② 仍保住关键步, 且可被本护栏文本校验)
#   ③ METRICS_TOKEN 三处形态矩阵(各唯一):
#     prod compose    = ${METRICS_TOKEN:?...}   部署期 fail-closed(空 token 拒绝启动)
#     monitoring      = ${METRICS_TOKEN:-}      透传(空 = 无凭据抓取兼容)
#     settings/base.py= METRICS_TOKEN = config("METRICS_TOKEN", default="")
#                       (django-environ 语法, 非插值——运行时空 = 放行为登记设计 P3-10)
#   ④ Bearer 链路三要件:
#     monitoring volume 经 ${PROMETHEUS_CONFIG:-./config/prometheus.yml} 变量插值切换
#     + prometheus.auth.yml 含 bearer_token: ${METRICS_TOKEN}
#     + prometheus 透传 --config.expand-env
#   ⑥ [BF-276 预登记, 随批 1 落地] REDIS_CACHE_URL 部署形态三锚(各唯一):
#     prod compose    = ${REDIS_CACHE_URL:?...}   部署期 fail-closed(缺失拒绝启动)
#     base compose    = redis://:${REDIS_PASSWORD:-}@redis:6379/1   dev 缺省 DB1 唯一
#     settings/production.py = _validate_redis_config() AST 函数锚(含 urlsplit 调用
#                       + ImproperlyConfigured raise 的校验函数——结构锚非子串,
#                       防注释同字串假绿 BF-169)
#     动机: production.py 原只判非空, .env.example localhost 默认拷贝即过 :? 但
#     容器内无 Redis, 启动/healthcheck 全绿而登录/限流首次 cache.get 即抛(P7-5①)。
#
# 设计约束: 只做规则①②, 不做「顶层命令白名单」通用静态分析——
# 用正则对 shell 做块/续行级解析误报率不可控 (M-36 评审决议)。
# G-0: 输入文件缺失/解码失败一律 exit 2 (fail-closed, B-31 缺陷族——禁止静默跳过)。
# =============================================================================
import argparse
import ast
import sys
from pathlib import Path

from line_metrics import read_text  # utf-8-sig 打头, G-0 解码纪律唯一真源 (B-31)

BACKEND_DIRNAME = "asset_management_backend"

# 规则②的目标命令前缀 (仅 migrate / collectstatic 两类关键步)
CRITICAL_PREFIXES = (
    "python manage.py migrate",
    "python manage.py collectstatic",
)

# 规则③形态锚
_FORM = "METRICS_TOKEN=${METRICS_TOKEN"
_BASE_FORM = 'METRICS_TOKEN = config("METRICS_TOKEN", default="")'

# 规则④锚
_CONFIG_VOLUME_ANCHOR = "${PROMETHEUS_CONFIG:-"
# bearer_token 键前缀: 拆段拼接避免源码行出现 token"..." 引号形态
# (check_secret_fingerprints 的 token kv 模式会误判新指纹, BF-190)
_BEARER_KEY_PREFIX = "bearer_token" ":"
_EXPAND_ENV_ANCHOR = "--config.expand-env"

# 规则⑥锚 [BF-276/P7-5①]: REDIS_CACHE_URL 部署形态三锚
_CACHE_PROD_ANCHOR = "REDIS_CACHE_URL=${REDIS_CACHE_URL:?"
_CACHE_BASE_ANCHOR = "REDIS_CACHE_URL=redis://:${REDIS_PASSWORD:-}@redis:6379/1"
# production.py AST 函数锚: 须同时含 urlsplit 调用 + ImproperlyConfigured raise
_REDIS_VALIDATOR_NAME = "_validate_redis_config"


class GuardInfraError(Exception):
    """护栏输入面故障(文件缺失/解码失败)——G-0 fail-closed, exit 2, 不得当规则违规处理。"""


def _read(path: Path) -> str:
    try:
        return read_text(path)
    except (OSError, UnicodeDecodeError) as exc:
        raise GuardInfraError(f"护栏输入不可读: {path.name}: {exc}") from exc


def _check_entrypoint(text: str, name: str) -> list[str]:
    """规则①②: M-36 语义逐字保留。"""
    errors: list[str] = []
    if not _has_set_e(text):
        errors.append(
            f"{name}: 未找到 set -e 语义 (需 set -euo pipefail 或 set -e)——"
            "迁移/静态收集失败将不再阻断启动 (M-36 回归)"
        )
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        for prefix in CRITICAL_PREFIXES:
            if stripped.startswith(prefix) and "|| exit 1" not in stripped:
                errors.append(
                    f"{name}:{raw}: 关键步 '{prefix}...' 缺少 '|| exit 1'——"
                    "失败时容器仍会启动, 以未迁移库对外服务 (M-36 回归)"
                )
    return errors


def _has_set_e(text: str) -> bool:
    import re

    return bool(re.search(r"^set\s+-e", text, re.MULTILINE))


def _token_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if _FORM in line]


def _check_metrics_forms(prod: str, mon: str, base: str) -> list[str]:
    """规则③: 三处形态矩阵各唯一 (prod :? / monitoring :- / base django-environ)。"""
    errors: list[str] = []
    prod_lines = _token_lines(prod)
    if len(prod_lines) != 1 or ":?" not in prod_lines[0]:
        errors.append(
            "docker-compose.prod.yml: METRICS_TOKEN 必须且仅一处(唯一)为 ${METRICS_TOKEN:?...}"
            " fail-closed 形态 (空 token 生产栈拒绝启动, M-05); 现为 "
            + (prod_lines[0].strip() if prod_lines else "缺失")
        )
    mon_lines = _token_lines(mon)
    if len(mon_lines) != 1 or ":-" not in mon_lines[0] or ":?" in mon_lines[0]:
        errors.append(
            "docker-compose.monitoring.yml: METRICS_TOKEN 必须且仅一处为 "
            "${METRICS_TOKEN:-} 透传形态 (空 = 无凭据抓取兼容, P3-10); 现为 "
            + (mon_lines[0].strip() if mon_lines else "缺失")
        )
    if base.count(_BASE_FORM) != 1:
        errors.append(
            "config/settings/base.py: METRICS_TOKEN 必须且仅一处为 "
            'config("METRICS_TOKEN", default="") (django-environ 语法, 非插值——'
            "运行时空 = 放行为 P3-10 登记设计); 形态漂移请回退"
        )
    return errors


def _check_bearer_chain(mon: str, auth: str) -> list[str]:
    """规则④: Bearer 链路三要件。"""
    errors: list[str] = []
    volume_lines = [line for line in mon.splitlines() if _CONFIG_VOLUME_ANCHOR in line]
    if len(volume_lines) != 1 or "prometheus.yml" not in volume_lines[0]:
        errors.append(
            "docker-compose.monitoring.yml: prometheus 首个 volume 必须经 "
            "${PROMETHEUS_CONFIG:-./config/prometheus.yml} 变量插值切换 (M-05); "
            "硬编码路径使 Bearer 配置无法启用"
        )
    if not any(
        line.strip().startswith(_BEARER_KEY_PREFIX) for line in auth.splitlines()
    ):
        errors.append(
            "config/prometheus.auth.yml: 缺少 bearer_token: ${METRICS_TOKEN}"
            " (Bearer 抓取凭据注入点, P3-10; 注释行不算)"
        )
    if _EXPAND_ENV_ANCHOR not in mon:
        errors.append(
            "docker-compose.monitoring.yml: prometheus command 缺少 --config.expand-env"
            " (无它则 bearer_token 的 ${METRICS_TOKEN} 不会被展开, Bearer 链路断裂)"
        )
    return errors


def _check_urlopen_timeouts(compose: str, dockerfile: str, compose_name: str, dockerfile_name: str) -> list[str]:
    """[D-13②/A3②] healthcheck 内每处 urlopen( 必须带 timeout=（防探针挂死拖垮 healthcheck）。

    文本级断言（YAML/Dockerfile 无 AST）：urlopen( 与 timeout= 同行即视为满足。
    """
    errors: list[str] = []
    for name, text in ((compose_name, compose), (dockerfile_name, dockerfile)):
        for lineno, line in enumerate(text.splitlines(), start=1):
            if "urlopen(" in line and "timeout=" not in line:
                errors.append(f"{name}:{lineno} urlopen 缺 timeout=（D-13② healthcheck 挂死防线）")
    return errors


def _check_redis_forms(prod: str, compose: str, production_src: str) -> list[str]:
    """规则⑥ [BF-276/P7-5①]: REDIS_CACHE_URL 部署形态三锚 (各唯一)。

    ① prod compose = ${REDIS_CACHE_URL:?...} 部署期 fail-closed (缺失拒绝启动)
    ② base compose = redis://:${REDIS_PASSWORD:-}@redis:6379/1 dev 缺省 DB1 唯一
    ③ production.py = _validate_redis_config() AST 函数锚 —— 结构锚非子串,
      防注释同字串假绿 (BF-169): 须解析出含 urlsplit 调用 + ImproperlyConfigured
      raise 的校验函数 (production.py 现名 _validate_redis_config, 模块导入调用)。
    """
    errors: list[str] = []
    prod_lines = [ln for ln in prod.splitlines() if _CACHE_PROD_ANCHOR in ln]
    if len(prod_lines) != 1:
        errors.append(
            "docker-compose.prod.yml: REDIS_CACHE_URL 必须且仅一处(唯一)为 "
            "${REDIS_CACHE_URL:?...} fail-closed 形态 (缺失拒绝启动, BF-276/P7-5①); 现为 "
            + (prod_lines[0].strip() if prod_lines else "缺失")
        )
    base_lines = [ln for ln in compose.splitlines() if _CACHE_BASE_ANCHOR in ln]
    if len(base_lines) != 1:
        errors.append(
            "docker-compose.yml: REDIS_CACHE_URL 必须且仅一处(唯一)为 "
            "redis://:${REDIS_PASSWORD:-}@redis:6379/1 dev 缺省 DB1 形态 (与通道层 DB 0 隔离, "
            "BF-276/P7-5①); 现为 " + (base_lines[0].strip() if base_lines else "缺失")
        )
    # ③ AST 结构锚: 解析 production.py, 须存在 _validate_redis_config 函数,
    # 其体内(含调用的模块级辅助函数)含 urlsplit 调用 + ImproperlyConfigured raise。
    # 调用链遍历: _validate_redis_config → _parse_redis_url (辅助函数含 urlsplit)。
    try:
        tree = ast.parse(production_src)
    except SyntaxError as exc:
        errors.append(f"config/settings/production.py: AST 解析失败 ({exc})——形态校验锚无法核验")
        return errors
    # 收集模块级所有 FunctionDef 名称→节点映射（辅助函数查找用）
    func_map: dict[str, ast.FunctionDef] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            func_map[node.name] = node
    validator = func_map.get(_REDIS_VALIDATOR_NAME)
    if validator is None:
        errors.append(
            f"config/settings/production.py: 缺少 {_REDIS_VALIDATOR_NAME}() 形态校验函数 "
            "(BF-276/P7-5①: 只判非空不挡错配——.env.example localhost 拷贝即过 compose :? "
            "但容器内无 Redis, 启动全绿而登录/限流首次 cache.get 即抛)"
        )
        return errors

    def _has_urlsplit_in_call_chain(func_node: ast.FunctionDef, seen: set[str]) -> bool:
        """递归遍历函数体 + 其调用的模块级辅助函数，检 urlsplit 调用。"""
        if func_node.name in seen:
            return False  # 防递归环
        seen.add(func_node.name)
        for n in ast.walk(func_node):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "urlsplit":
                return True
            # 跟踪模块级辅助函数调用（_parse_redis_url 等）
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in func_map:
                if _has_urlsplit_in_call_chain(func_map[n.func.id], seen):
                    return True
        return False

    has_urlsplit = _has_urlsplit_in_call_chain(validator, set())
    has_raise = any(
        isinstance(n, ast.Raise)
        and n.exc is not None
        and isinstance(n.exc.func, ast.Name)
        and n.exc.func.id == "ImproperlyConfigured"
        for n in ast.walk(validator)
    )
    if not (has_urlsplit and has_raise):
        errors.append(
            f"config/settings/production.py: {_REDIS_VALIDATOR_NAME}() 三要件不全 "
            f"(urlsplit 调用={has_urlsplit} / ImproperlyConfigured raise={has_raise}) "
            "——形态校验须解析 URL 并拒绝错配 (BF-276/P7-5①)"
        )
    return errors


def check(root: Path | None = None) -> list[str]:
    """全规则全检; 输入面故障抛 GuardInfraError (G-0, exit 2)。"""
    backend = (root or Path(__file__).resolve().parent.parent) / BACKEND_DIRNAME
    entrypoint = backend / "docker-entrypoint.sh"
    prod = backend / "docker-compose.prod.yml"
    mon = backend / "docker-compose.monitoring.yml"
    base = backend / "config" / "settings" / "base.py"
    auth = backend / "config" / "prometheus.auth.yml"
    compose = backend / "docker-compose.yml"
    dockerfile = backend / "Dockerfile"
    production = backend / "config" / "settings" / "production.py"
    errors = _check_entrypoint(_read(entrypoint), entrypoint.name)
    errors += _check_metrics_forms(_read(prod), _read(mon), _read(base))
    errors += _check_bearer_chain(_read(mon), _read(auth))
    errors += _check_urlopen_timeouts(_read(compose), _read(dockerfile), compose.name, dockerfile.name)
    errors += _check_redis_forms(_read(prod), _read(compose), _read(production))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BR-D1 部署护栏 (M-36 + 批次 3/M-05)")
    parser.add_argument("--root", default=None, help="仓库根目录 (默认脚本上一级)")
    args = parser.parse_args(argv)
    try:
        errors = check(Path(args.root) if args.root else None)
    except GuardInfraError as exc:
        print(f"[FAIL] BR-D1 部署护栏输入面故障 (G-0 fail-closed): {exc}")
        return 2
    if errors:
        print(f"[FAIL] BR-D1 部署护栏: {len(errors)} 处违规")
        for e in errors:
            print("  -", e)
        return 1
    print(
        "[PASS] BR-D1 部署护栏通过(①set -e 语义在位 ②migrate/collectstatic 关键步 || exit 1 "
        "③METRICS_TOKEN 三处形态矩阵各唯一 ④Bearer 链路三要件在位 ⑤healthcheck urlopen 均带 timeout "
        "⑥REDIS_CACHE_URL 部署形态三锚各唯一[BF-276 预登记, 随批 1 落地])"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
