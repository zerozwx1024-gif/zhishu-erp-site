from __future__ import annotations

import hashlib
import math
import os
import random
import time
import uuid
from dataclasses import dataclass

import redis
from redis.exceptions import RedisError


def _float_env(name: str, default: float, minimum: float = 0.0) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, value)


def _int_env(name: str, default: int, minimum: int = 0) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, value)


@dataclass(frozen=True)
class RateLimiterConfig:
    redis_url: str
    request_interval_seconds: float
    request_jitter_seconds: float
    max_requests_per_hour: int
    max_requests_per_day: int
    base_cooldown_seconds: int
    max_cooldown_seconds: int
    strike_retention_seconds: int
    max_short_wait_seconds: float
    redis_timeout_seconds: float
    request_lease_seconds: float

    @classmethod
    def from_env(cls) -> "RateLimiterConfig":
        base_cooldown = _int_env(
            "AMAZON_BLOCKED_COOLDOWN_SECONDS",
            1800,
            minimum=900,
        )
        max_cooldown = _int_env(
            "AMAZON_MAX_BLOCKED_COOLDOWN_SECONDS",
            21600,
            minimum=base_cooldown,
        )
        redis_url = os.getenv("REDIS_URL", "").strip()
        return cls(
            redis_url=redis_url or "redis://127.0.0.1:6379/0",
            request_interval_seconds=_float_env(
                "AMAZON_REQUEST_INTERVAL_SECONDS",
                4.0,
                minimum=3.0,
            ),
            request_jitter_seconds=_float_env(
                "AMAZON_REQUEST_JITTER_SECONDS",
                2.0,
            ),
            max_requests_per_hour=_int_env(
                "AMAZON_MAX_REQUESTS_PER_HOUR",
                500,
                minimum=1,
            ),
            max_requests_per_day=_int_env(
                "AMAZON_MAX_REQUESTS_PER_DAY",
                6000,
                minimum=1,
            ),
            base_cooldown_seconds=base_cooldown,
            max_cooldown_seconds=max_cooldown,
            strike_retention_seconds=_int_env(
                "AMAZON_BLOCK_STRIKE_RETENTION_SECONDS",
                86400,
                minimum=3600,
            ),
            max_short_wait_seconds=_float_env(
                "AMAZON_RATE_LIMIT_MAX_SHORT_WAIT_SECONDS",
                30.0,
                minimum=5.0,
            ),
            redis_timeout_seconds=_float_env(
                "REDIS_SOCKET_TIMEOUT_SECONDS",
                5.0,
                minimum=1.0,
            ),
            request_lease_seconds=_float_env(
                "AMAZON_REQUEST_LEASE_SECONDS",
                35.0,
                minimum=30.0,
            ),
        )


@dataclass(frozen=True)
class RateDecision:
    allowed: bool
    retry_after_seconds: float = 0.0
    reason: str = ""


@dataclass(frozen=True)
class RequestPermit:
    proxy: str | None
    lease_token: str


class RateLimiterUnavailable(RuntimeError):
    pass


class RateLimitReached(RuntimeError):
    def __init__(self, reason: str, retry_after_seconds: float):
        self.reason = reason
        self.retry_after_seconds = max(1.0, float(retry_after_seconds))
        super().__init__(
            f"Amazon 抓取已暂停：{self.reason}；"
            f"约 {math.ceil(self.retry_after_seconds)} 秒后恢复"
        )


_RESERVE_SCRIPT = """
local function ttl_ms(key)
    local ttl = redis.call('PTTL', key)
    if ttl and ttl > 0 then
        return ttl
    end
    return 0
end

local global_block = ttl_ms(KEYS[1])
if global_block > 0 then
    return {0, global_block, 'circuit'}
end

local proxy_block = ttl_ms(KEYS[2])
if proxy_block > 0 then
    return {0, proxy_block, 'circuit'}
end

local hourly_limit = tonumber(ARGV[1])
local daily_limit = tonumber(ARGV[2])
if hourly_limit > 0 then
    local hourly_count = tonumber(redis.call('GET', KEYS[4]) or '0')
    if hourly_count >= hourly_limit then
        return {0, math.max(ttl_ms(KEYS[4]), 1000), 'quota'}
    end
end
if daily_limit > 0 then
    local daily_count = tonumber(redis.call('GET', KEYS[5]) or '0')
    if daily_count >= daily_limit then
        return {0, math.max(ttl_ms(KEYS[5]), 1000), 'quota'}
    end
end

local clock = redis.call('TIME')
local now_ms = (tonumber(clock[1]) * 1000)
    + math.floor(tonumber(clock[2]) / 1000)
local interval_ms = tonumber(ARGV[3])
local last_request_ms = tonumber(redis.call('GET', KEYS[3]) or '0')
local wait_ms = interval_ms - (now_ms - last_request_ms)
if wait_ms > 0 then
    return {0, wait_ms, 'interval'}
end

redis.call('SET', KEYS[3], now_ms, 'PX', math.max(interval_ms * 2, 60000))
if hourly_limit > 0 then
    local hourly_count = redis.call('INCR', KEYS[4])
    if hourly_count == 1 then
        redis.call('EXPIRE', KEYS[4], 3600)
    end
end
if daily_limit > 0 then
    local daily_count = redis.call('INCR', KEYS[5])
    if daily_count == 1 then
        redis.call('EXPIRE', KEYS[5], 86400)
    end
end
return {1, 0, 'ok'}
"""


_RECORD_BLOCK_SCRIPT = """
local function extend_block(key, cooldown_ms, reason)
    local current = redis.call('PTTL', key)
    if not current or current < cooldown_ms then
        redis.call('SET', key, reason, 'PX', cooldown_ms)
    end
end

local strikes = redis.call('INCR', KEYS[1])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[4]))
local exponent = math.min(strikes - 1, 8)
local cooldown_ms = tonumber(ARGV[1]) * (2 ^ exponent)
cooldown_ms = math.min(cooldown_ms, tonumber(ARGV[2]))
cooldown_ms = math.max(cooldown_ms, tonumber(ARGV[5]))
extend_block(KEYS[2], cooldown_ms, ARGV[3])
extend_block(KEYS[3], cooldown_ms, ARGV[3])
return cooldown_ms
"""


_PAUSE_REMAINING_SCRIPT = """
local function ttl_ms(key)
    local ttl = redis.call('PTTL', key)
    if ttl and ttl > 0 then
        return ttl
    end
    return 0
end

local pause_ms = ttl_ms(KEYS[1])
local hourly_limit = tonumber(ARGV[1])
local daily_limit = tonumber(ARGV[2])
if hourly_limit > 0 then
    local hourly_count = tonumber(redis.call('GET', KEYS[2]) or '0')
    if hourly_count >= hourly_limit then
        pause_ms = math.max(pause_ms, ttl_ms(KEYS[2]))
    end
end
if daily_limit > 0 then
    local daily_count = tonumber(redis.call('GET', KEYS[3]) or '0')
    if daily_count >= daily_limit then
        pause_ms = math.max(pause_ms, ttl_ms(KEYS[3]))
    end
end
return pause_ms
"""


_RELEASE_LEASE_SCRIPT = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""


def configured_proxy_urls() -> list[str]:
    raw_values = [
        os.getenv("AMAZON_PROXY_URLS", ""),
        os.getenv("AMAZON_PROXY_URL", ""),
    ]
    proxies: list[str] = []
    seen: set[str] = set()
    for raw in raw_values:
        for part in raw.replace(";", ",").replace("\n", ",").split(","):
            proxy = part.strip()
            if not proxy or proxy in seen:
                continue
            seen.add(proxy)
            proxies.append(proxy)
    return proxies


def proxy_identity(proxy: str | None) -> str:
    value = (proxy or "direct").encode("utf-8")
    return hashlib.sha256(value).hexdigest()[:16]


class RedisAmazonRateLimiter:
    def __init__(self, config: RateLimiterConfig | None = None):
        self.config = config or RateLimiterConfig.from_env()
        self._client = redis.Redis.from_url(
            self.config.redis_url,
            decode_responses=True,
            socket_connect_timeout=self.config.redis_timeout_seconds,
            socket_timeout=self.config.redis_timeout_seconds,
        )

    def _eval(self, script: str, keys: list[str], args: list) -> list | int:
        try:
            return self._client.eval(script, len(keys), *keys, *args)
        except RedisError as exc:
            raise RateLimiterUnavailable(
                "Redis 限流服务不可用，已停止抓取以防继续请求 Amazon"
            ) from exc

    def ping(self) -> bool:
        try:
            return bool(self._client.ping())
        except RedisError as exc:
            raise RateLimiterUnavailable(
                "Redis 限流服务不可用，已停止抓取以防继续请求 Amazon"
            ) from exc

    def _reserve_one(
        self,
        proxy: str | None,
    ) -> tuple[RateDecision, str | None]:
        identity = proxy_identity(proxy)
        interval_ms = int(
            (
                self.config.request_interval_seconds
                + random.uniform(0, self.config.request_jitter_seconds)
            )
            * 1000
        )
        result = self._eval(
            _RESERVE_SCRIPT,
            [
                "amazon:scrape:circuit:global",
                f"amazon:scrape:circuit:proxy:{identity}",
                "amazon:scrape:last:global",
                "amazon:scrape:quota:hour",
                "amazon:scrape:quota:day",
            ],
            [
                self.config.max_requests_per_hour,
                self.config.max_requests_per_day,
                interval_ms,
            ],
        )
        if not isinstance(result, list) or len(result) < 3:
            raise RateLimiterUnavailable("Redis 限流脚本返回了无效结果")
        allowed = bool(int(result[0]))
        retry_after = max(0.0, float(result[1]) / 1000)
        reason = str(result[2])
        return RateDecision(allowed, retry_after, reason), proxy

    def reserve_request(self, marketplace: str = "") -> str | None:
        proxies: list[str | None] = configured_proxy_urls() or [None]
        random.shuffle(proxies)
        shortest = RateDecision(False, 3600, "quota")
        for proxy in proxies:
            decision, selected_proxy = self._reserve_one(proxy)
            if decision.allowed:
                return selected_proxy
            if decision.retry_after_seconds < shortest.retry_after_seconds:
                shortest = decision
        raise RateLimitReached(
            f"{marketplace or 'Amazon'} {shortest.reason}",
            shortest.retry_after_seconds,
        )

    def acquire_lease(self) -> str:
        token = uuid.uuid4().hex
        lease_key = "amazon:scrape:inflight"
        try:
            acquired = self._client.set(
                lease_key,
                token,
                nx=True,
                px=int(self.config.request_lease_seconds * 1000),
            )
        except RedisError as exc:
            raise RateLimiterUnavailable(
                "Redis 限流服务不可用，已停止抓取以防继续请求 Amazon"
            ) from exc
        if not acquired:
            raise RateLimitReached("已有 Amazon 抓取请求正在执行", 1.0)
        return token

    def release_lease(self, token: str) -> None:
        if not token:
            return
        self._eval(
            _RELEASE_LEASE_SCRIPT,
            ["amazon:scrape:inflight"],
            [token],
        )

    def acquire_request(self, marketplace: str = "") -> RequestPermit:
        deadline = (
            time.monotonic() + self.config.max_short_wait_seconds
        )
        while True:
            try:
                lease_token = self.acquire_lease()
            except RateLimitReached as exc:
                if time.monotonic() < deadline:
                    time.sleep(min(exc.retry_after_seconds, 5.0))
                    continue
                raise
            try:
                proxy = self.reserve_request(marketplace)
                return RequestPermit(proxy=proxy, lease_token=lease_token)
            except RateLimitReached as exc:
                self.release_lease(lease_token)
                if (
                    exc.reason.endswith(("interval", "正在执行"))
                    and time.monotonic() < deadline
                ):
                    time.sleep(min(exc.retry_after_seconds, 5.0))
                    continue
                raise
            except Exception:
                self.release_lease(lease_token)
                raise

    def record_block(
        self,
        marketplace: str,
        proxy: str | None,
        reason: str,
        minimum_cooldown_seconds: int = 0,
    ) -> float:
        identity = proxy_identity(proxy)
        cooldown_ms = self._eval(
            _RECORD_BLOCK_SCRIPT,
            [
                "amazon:scrape:block:strikes",
                "amazon:scrape:circuit:global",
                f"amazon:scrape:circuit:proxy:{identity}",
            ],
            [
                self.config.base_cooldown_seconds * 1000,
                self.config.max_cooldown_seconds * 1000,
                f"{marketplace}:{reason[:160]}",
                self.config.strike_retention_seconds,
                max(0, minimum_cooldown_seconds) * 1000,
            ],
        )
        return max(1.0, float(cooldown_ms) / 1000)

    def pause_remaining(self) -> float:
        pause_ms = self._eval(
            _PAUSE_REMAINING_SCRIPT,
            [
                "amazon:scrape:circuit:global",
                "amazon:scrape:quota:hour",
                "amazon:scrape:quota:day",
            ],
            [
                self.config.max_requests_per_hour,
                self.config.max_requests_per_day,
            ],
        )
        return max(0.0, float(pause_ms) / 1000)


_LIMITER: RedisAmazonRateLimiter | None = None


def get_rate_limiter() -> RedisAmazonRateLimiter:
    global _LIMITER
    if _LIMITER is None:
        _LIMITER = RedisAmazonRateLimiter()
    return _LIMITER


def reset_rate_limiter() -> None:
    global _LIMITER
    _LIMITER = None
