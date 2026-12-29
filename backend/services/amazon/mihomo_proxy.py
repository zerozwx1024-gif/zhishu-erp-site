from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib import error as urllib_error
from urllib import request as urllib_request
from urllib.parse import urlparse

import yaml


MIHOMO_HOME = Path(
    os.getenv("MIHOMO_HOME", "/var/lib/zhishu-erp/mihomo")
)
MIHOMO_CONFIG_PATH = MIHOMO_HOME / "config.yaml"
MIHOMO_SECRET_PATH = MIHOMO_HOME / "controller.secret"
MIHOMO_MIXED_PORT = max(
    1, min(65535, int(os.getenv("MIHOMO_MIXED_PORT", "7897")))
)
MIHOMO_CONTROLLER_HOST = "127.0.0.1"
MIHOMO_CONTROLLER_PORT = max(
    1, min(65535, int(os.getenv("MIHOMO_CONTROLLER_PORT", "9090")))
)
MIHOMO_SUBSCRIPTION_TIMEOUT = max(
    5, int(os.getenv("MIHOMO_SUBSCRIPTION_TIMEOUT", "30"))
)
MIHOMO_MAX_SUBSCRIPTION_BYTES = 10 * 1024 * 1024
GROUP_TYPES = {
    "Fallback",
    "LoadBalance",
    "Relay",
    "Selector",
    "URLTest",
}


def validate_subscription_url(value) -> str:
    url = str(value or "").strip()
    parsed = urlparse(url)
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or any(character.isspace() for character in url)
    ):
        raise ValueError("请输入有效的 Clash/Mihomo 订阅地址")
    return url


def subscription_url_hint(value) -> str:
    if not value:
        return ""
    parsed = urlparse(str(value))
    return parsed.hostname or ""


def fetch_subscription(url: str) -> str:
    url = validate_subscription_url(url)
    raw_content = b""
    errors = []
    try:
        raw_content = _fetch_subscription_urllib(url)
    except Exception as exc:
        errors.append(str(exc))
    if not raw_content:
        for proxy_url in ("", f"http://127.0.0.1:{MIHOMO_MIXED_PORT}"):
            try:
                raw_content = _fetch_subscription_curl(
                    url,
                    proxy_url=proxy_url,
                )
            except Exception as exc:
                label = "本机 Mihomo 代理" if proxy_url else "curl 直连"
                errors.append(f"{label}：{exc}")
                continue
            if raw_content:
                break
    if not raw_content:
        raise ValueError(
            "无法下载代理订阅，服务器直连与代理重试均超时；"
            "请确认订阅域名在服务器网络可访问，"
            f"或先上传一份 Clash 订阅内容。详情：{'；'.join(errors)}"
        )
    if len(raw_content) > MIHOMO_MAX_SUBSCRIPTION_BYTES:
        raise ValueError("代理订阅内容超过 10 MB 限制")
    try:
        text = raw_content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("代理订阅不是有效的 UTF-8 文本") from exc
    if not text.strip():
        raise ValueError("代理订阅内容为空")
    return text


def _fetch_subscription_urllib(url: str) -> bytes:
    request = urllib_request.Request(
        url,
        headers={
            "User-Agent": "clash-verge/v2.4.2 mihomo/1.19.36",
            "Accept": "application/yaml,text/yaml,text/plain,*/*",
        },
        method="GET",
    )
    try:
        with urllib_request.urlopen(
            request,
            timeout=MIHOMO_SUBSCRIPTION_TIMEOUT,
        ) as response:
            content = response.read(MIHOMO_MAX_SUBSCRIPTION_BYTES + 1)
    except urllib_error.HTTPError as exc:
        raise ValueError(f"订阅地址请求失败（HTTP {exc.code}）") from exc
    except (urllib_error.URLError, TimeoutError) as exc:
        raise ValueError(f"无法下载代理订阅：{exc}") from exc
    return content


def _fetch_subscription_curl(url: str, *, proxy_url: str = "") -> bytes:
    curl = shutil.which("curl")
    if not curl:
        raise ValueError("未安装 curl")
    command = [
        curl,
        "--fail",
        "--silent",
        "--show-error",
        "--location",
        "--compressed",
        "--ipv4",
        "--connect-timeout",
        "10",
        "--max-time",
        str(MIHOMO_SUBSCRIPTION_TIMEOUT),
        "--max-filesize",
        str(MIHOMO_MAX_SUBSCRIPTION_BYTES),
        "--user-agent",
        "clash-verge/v2.4.2 mihomo/1.19.36",
        "--header",
        "Accept: application/yaml,text/yaml,text/plain,*/*",
    ]
    if proxy_url:
        command.extend(["--proxy", proxy_url])
    else:
        command.append("--noproxy")
        command.append("*")
    command.extend(["--", url])
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            check=False,
            timeout=MIHOMO_SUBSCRIPTION_TIMEOUT + 8,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("下载超时") from exc
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(
            detail[-200:] or f"curl 退出码 {result.returncode}"
        )
    return result.stdout


def parse_subscription(content: str) -> dict:
    text = str(content or "").strip()
    try:
        parsed = yaml.safe_load(text)
    except yaml.YAMLError:
        parsed = None
    if not isinstance(parsed, dict):
        try:
            decoded = base64.b64decode(text, validate=True).decode("utf-8")
            parsed = yaml.safe_load(decoded)
        except Exception as exc:
            raise ValueError(
                "订阅内容不是 Clash/Mihomo YAML 配置"
            ) from exc
    if not isinstance(parsed, dict):
        raise ValueError("订阅内容不是 Clash/Mihomo YAML 配置")
    proxies = parsed.get("proxies")
    providers = parsed.get("proxy-providers")
    groups = parsed.get("proxy-groups")
    proxies = proxies if isinstance(proxies, list) else []
    providers = providers if isinstance(providers, dict) else {}
    groups = groups if isinstance(groups, list) else []
    if not proxies and not providers:
        raise ValueError("订阅中未找到代理节点或节点提供方")
    return {
        "proxies": proxies,
        "proxy-providers": providers,
        "proxy-groups": groups,
    }


def _controller_secret() -> str:
    try:
        return MIHOMO_SECRET_PATH.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise ValueError("Mihomo 控制器密钥文件不存在") from exc


def _default_group_name(parsed: dict) -> str:
    groups = parsed.get("proxy-groups") or []
    names = [
        str(item.get("name") or "").strip()
        for item in groups
        if isinstance(item, dict) and str(item.get("name") or "").strip()
    ]
    if names:
        return names[0]
    proxy_names = [
        str(item.get("name") or "").strip()
        for item in parsed.get("proxies") or []
        if isinstance(item, dict) and str(item.get("name") or "").strip()
    ]
    return proxy_names[0] if proxy_names else "DIRECT"


def build_mihomo_config(content: str) -> tuple[str, dict]:
    parsed = parse_subscription(content)
    groups = [
        dict(item)
        for item in parsed.get("proxy-groups") or []
        if isinstance(item, dict)
    ]
    if not groups:
        members = [
            str(item.get("name"))
            for item in parsed.get("proxies") or []
            if isinstance(item, dict) and item.get("name")
        ] + list(parsed.get("proxy-providers") or {})
        groups = [
            {
                "name": "PROXY",
                "type": "select",
                "proxies": members,
            }
        ]
    secret = _controller_secret()
    config = {
        "mixed-port": MIHOMO_MIXED_PORT,
        "bind-address": MIHOMO_CONTROLLER_HOST,
        "allow-lan": False,
        "mode": "rule",
        "log-level": "warning",
        "external-controller": (
            f"{MIHOMO_CONTROLLER_HOST}:{MIHOMO_CONTROLLER_PORT}"
        ),
        "secret": secret,
        "proxies": parsed["proxies"],
        "proxy-providers": parsed["proxy-providers"],
        "proxy-groups": groups,
        "rules": [
            "MATCH,"
            + _default_group_name(
                {
                    "proxy-groups": groups,
                    "proxies": parsed["proxies"],
                }
            )
        ],
    }
    serialized = yaml.safe_dump(
        config,
        allow_unicode=True,
        sort_keys=False,
    )
    metadata = {
        "groups": [
            {
                "name": str(group.get("name") or ""),
                "type": str(group.get("type") or ""),
                "members": [
                    str(member)
                    for member in group.get("proxies") or []
                    if str(member).strip()
                ],
            }
            for group in groups
        ],
        "nodes": [
            {
                "name": str(node.get("name") or ""),
                "type": str(node.get("type") or ""),
            }
            for node in parsed["proxies"]
            if isinstance(node, dict) and node.get("name")
        ],
    }
    return serialized, metadata


def write_mihomo_config(serialized: str) -> None:
    MIHOMO_HOME.mkdir(parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        prefix="config-",
        suffix=".yaml",
        dir=MIHOMO_HOME,
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(serialized)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp_name, 0o640)
        os.replace(temp_name, MIHOMO_CONFIG_PATH)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _controller_request(method: str, path: str, payload=None):
    url = f"http://{MIHOMO_CONTROLLER_HOST}:{MIHOMO_CONTROLLER_PORT}{path}"
    body = (
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if payload is not None
        else None
    )
    request = urllib_request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {_controller_secret()}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method=method,
    )
    opener = urllib_request.build_opener(urllib_request.ProxyHandler({}))
    with opener.open(request, timeout=10) as response:
        raw = response.read()
    if not raw:
        return None
    return json.loads(raw.decode("utf-8"))


def reload_mihomo_config() -> None:
    _controller_request(
        "PUT",
        "/configs?force=true",
        {"path": str(MIHOMO_CONFIG_PATH)},
    )


def get_mihomo_proxy_state() -> dict:
    try:
        version = _controller_request("GET", "/version") or {}
        proxies = (_controller_request("GET", "/proxies") or {}).get(
            "proxies"
        ) or {}
    except Exception as exc:
        return {
            "running": False,
            "version": "",
            "groups": [],
            "nodes": [],
            "error": str(exc),
        }
    groups = []
    nodes = []
    for name, item in proxies.items():
        if not isinstance(item, dict):
            continue
        item_type = str(item.get("type") or "")
        if item_type in GROUP_TYPES and isinstance(item.get("all"), list):
            if name == "GLOBAL":
                continue
            groups.append(
                {
                    "name": name,
                    "type": item_type,
                    "now": str(item.get("now") or ""),
                    "members": [str(member) for member in item["all"]],
                }
            )
            continue
        if item_type in {
            "Compatible",
            "Direct",
            "Dns",
            "Pass",
            "PassRule",
            "Reject",
            "RejectDrop",
        }:
            continue
        history = item.get("history")
        delay = 0
        if isinstance(history, list) and history:
            try:
                delay = int((history[-1] or {}).get("delay") or 0)
            except (TypeError, ValueError):
                delay = 0
        nodes.append(
            {
                "name": name,
                "type": item_type,
                "alive": bool(item.get("alive", True)),
                "delay": delay,
            }
        )
    return {
        "running": True,
        "version": str(version.get("version") or ""),
        "groups": sorted(groups, key=lambda item: item["name"]),
        "nodes": sorted(nodes, key=lambda item: item["name"]),
        "error": "",
    }


def apply_mihomo_subscription(url: str) -> dict:
    subscription_url = validate_subscription_url(url)
    content = fetch_subscription(subscription_url)
    serialized, metadata = build_mihomo_config(content)
    previous = (
        MIHOMO_CONFIG_PATH.read_text(encoding="utf-8")
        if MIHOMO_CONFIG_PATH.exists()
        else ""
    )
    write_mihomo_config(serialized)
    try:
        reload_mihomo_config()
    except Exception as exc:
        if previous:
            write_mihomo_config(previous)
            try:
                reload_mihomo_config()
            except Exception:
                pass
        raise ValueError(f"Mihomo 无法加载订阅配置：{exc}") from exc
    state = get_mihomo_proxy_state()
    if not state.get("running"):
        raise ValueError(
            state.get("error") or "Mihomo 控制器在加载订阅后不可用"
        )
    return {
        "metadata": metadata,
        "state": state,
    }
