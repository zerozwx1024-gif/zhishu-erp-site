import json
import re
from threading import Lock


AI_MODEL_CONFIG_KEY = "ai_model_config"
AI_REASONING_EFFORT_OPTIONS = (
    {
        "value": "low",
        "label": "低",
        "label_en": "low",
        "hint": "速度优先，推理开销最低",
    },
    {
        "value": "high",
        "label": "高",
        "label_en": "high",
        "hint": "推理更深入，耗时与费用更高",
    },
    {
        "value": "max",
        "label": "最高",
        "label_en": "max",
        "hint": "使用最大推理强度",
    },
)

AI_PROVIDER_CATALOG = (
    {
        "value": "deepseek",
        "label": "DeepSeek",
        "api_base": "https://api.deepseek.com",
        "models": (
            {
                "value": "deepseek-flash",
                "label": "deepseek-flash",
            },
            {
                "value": "deepseek-v4-pro",
                "label": "deepseek-v4-pro",
            },
        ),
    },
)

DEFAULT_AI_MODEL_CONFIG = {
    "provider": "deepseek",
    "model": "deepseek-flash",
    "reasoning_effort": "high",
    "extra_body": {"thinking": {"type": "enabled"}},
    "api_keys": [],
}

AI_API_KEY_ROTATION_RULE = (
    "每个有效 API Key 对应一个独立 Worker，因此并发数约等于有效 Key 数量。"
    "每个商品任务从第一轮开始到后续修复都会固定使用同一个 Key，"
    "同一商品的四次有效对话严格串行。不同商品可并发执行；"
    "新增或删除 Key 后，Worker 会按最新 Key 数量自动扩容或缩容。"
)


def _provider_map() -> dict:
    return {
        item["value"]: item
        for item in AI_PROVIDER_CATALOG
    }


def normalize_api_keys(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = re.split(r"[\s,]+", value.strip())
    if not isinstance(value, (list, tuple)):
        return []
    keys = []
    seen = set()
    for item in value:
        key = str(item or "").strip()
        if not key or key in seen:
            continue
        keys.append(key)
        seen.add(key)
    return keys


def normalize_ai_model_config(value) -> dict:
    if isinstance(value, str):
        try:
            value = json.loads(value) if value.strip() else {}
        except (TypeError, ValueError):
            value = {}
    if not isinstance(value, dict):
        value = {}

    providers = _provider_map()
    provider_key = str(value.get("provider") or "").strip()
    provider = providers.get(provider_key) or AI_PROVIDER_CATALOG[0]
    models = provider["models"]
    allowed_models = {item["value"] for item in models}
    model_value = str(value.get("model") or "").strip()
    if model_value not in allowed_models:
        model_value = models[0]["value"]

    effort_values = {
        item["value"]
        for item in AI_REASONING_EFFORT_OPTIONS
    }
    reasoning_effort = str(value.get("reasoning_effort") or "").strip()
    if reasoning_effort not in effort_values:
        reasoning_effort = DEFAULT_AI_MODEL_CONFIG["reasoning_effort"]
    if "extra_body" not in value:
        extra_body = {"thinking": {"type": "enabled"}}
    else:
        extra_body = value.get("extra_body")
        if not isinstance(extra_body, dict):
            extra_body = {}

    return {
        "provider": provider["value"],
        "model": model_value,
        "reasoning_effort": reasoning_effort,
        "extra_body": extra_body,
        "api_keys": normalize_api_keys(value.get("api_keys")),
    }


def get_ai_provider(provider_value: str) -> dict:
    normalized = normalize_ai_model_config({"provider": provider_value})
    return _provider_map()[normalized["provider"]]


class ApiKeyRotator:
    def __init__(self):
        self._lock = Lock()
        self._keys: tuple[str, ...] = ()
        self._next_index = 0

    def next_key(self, keys) -> str:
        normalized = tuple(normalize_api_keys(keys))
        with self._lock:
            if normalized != self._keys:
                self._keys = normalized
                self._next_index = 0
            if not self._keys:
                return ""
            key = self._keys[self._next_index]
            self._next_index = (self._next_index + 1) % len(self._keys)
            return key


AI_API_KEY_ROTATOR = ApiKeyRotator()


def next_ai_api_key(keys) -> str:
    return AI_API_KEY_ROTATOR.next_key(keys)
