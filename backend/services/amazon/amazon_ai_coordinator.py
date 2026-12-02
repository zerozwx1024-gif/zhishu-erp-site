from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime
from threading import Event, Thread
from typing import Optional

import redis
from redis.exceptions import RedisError, ResponseError


DEFAULT_REDIS_URL = "redis://127.0.0.1:6379/0"
DEFAULT_STREAM_NAME = "zhishu:ai:listing:tasks"
DEFAULT_GROUP_NAME = "zhishu-ai-workers"
DEFAULT_NAMESPACE = "zhishu:ai-listing"

_RENEW_LEASE_SCRIPT = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('PEXPIRE', KEYS[1], ARGV[2])
end
return 0
"""

_RELEASE_LEASE_SCRIPT = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(minimum, value)


def log_event(event: str, **fields) -> None:
    print(
        json.dumps(
            {
                "timestamp": datetime.now().isoformat(
                    sep=" ",
                    timespec="seconds",
                ),
                "event": event,
                **fields,
            },
            ensure_ascii=False,
            default=str,
        ),
        flush=True,
    )


class RedisCoordinatorUnavailable(RuntimeError):
    pass


class RedisKeyLease:
    def __init__(
        self,
        client: redis.Redis,
        name: str,
        token: str,
        ttl_ms: int,
    ):
        self.client = client
        self.name = name
        self.token = token
        self.ttl_ms = ttl_ms
        self.stop_event = Event()
        self.released = False
        self.thread = Thread(
            target=self._renew_loop,
            name=f"redis-key-lease-{name.rsplit(':', 1)[-1]}",
            daemon=True,
        )
        self.thread.start()

    def _renew_loop(self) -> None:
        interval_seconds = max(5.0, self.ttl_ms / 3000)
        while not self.stop_event.wait(interval_seconds):
            try:
                renewed = self.client.eval(
                    _RENEW_LEASE_SCRIPT,
                    1,
                    self.name,
                    self.token,
                    self.ttl_ms,
                )
                if not renewed:
                    log_event(
                        "redis_key_lease_lost",
                        lease=self.name,
                    )
                    return
            except RedisError as exc:
                log_event(
                    "redis_key_lease_renew_failed",
                    lease=self.name,
                    error=str(exc),
                )

    def release(self) -> None:
        if self.released:
            return
        self.released = True
        self.stop_event.set()
        self.thread.join(timeout=3)
        try:
            self.client.eval(
                _RELEASE_LEASE_SCRIPT,
                1,
                self.name,
                self.token,
            )
        except RedisError as exc:
            log_event(
                "redis_key_lease_release_failed",
                lease=self.name,
                error=str(exc),
            )


class RedisAITaskCoordinator:
    def __init__(self):
        self.required = _env_bool("AI_LISTING_REDIS_REQUIRED", False)
        self.enabled = self.required or _env_bool(
            "AI_LISTING_REDIS_ENABLED",
            False,
        )
        self.redis_url = (
            os.getenv("REDIS_URL", "").strip() or DEFAULT_REDIS_URL
        )
        self.stream_name = (
            os.getenv("AI_LISTING_STREAM_NAME", "").strip()
            or DEFAULT_STREAM_NAME
        )
        self.group_name = (
            os.getenv("AI_LISTING_STREAM_GROUP", "").strip()
            or DEFAULT_GROUP_NAME
        )
        self.namespace = (
            os.getenv("AI_LISTING_REDIS_NAMESPACE", "").strip()
            or DEFAULT_NAMESPACE
        )
        self.key_lease_ttl_seconds = _env_int(
            "AI_LISTING_KEY_LEASE_TTL_SECONDS",
            7200,
            minimum=300,
        )
        self.stream_block_ms = _env_int(
            "AI_LISTING_STREAM_BLOCK_MS",
            2000,
            minimum=100,
        )
        self.stream_max_length = _env_int(
            "AI_LISTING_STREAM_MAX_LENGTH",
            10000,
            minimum=100,
        )
        self.dispatch_dedupe_seconds = _env_int(
            "AI_LISTING_REDIS_DISPATCH_DEDUPE_SECONDS",
            30,
            minimum=1,
        )
        self.reconcile_interval_seconds = _env_int(
            "AI_LISTING_REDIS_RECONCILE_SECONDS",
            15,
            minimum=1,
        )
        self.socket_timeout_seconds = _env_int(
            "REDIS_SOCKET_TIMEOUT_SECONDS",
            5,
            minimum=1,
        )
        self._client = None
        self._group_ready = False

    @property
    def client(self) -> redis.Redis:
        if self._client is None:
            self._client = redis.Redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=self.socket_timeout_seconds,
                socket_timeout=self.socket_timeout_seconds + 2,
            )
        return self._client

    def ensure_group(self) -> None:
        if not self.enabled or self._group_ready:
            return
        try:
            self.client.xgroup_create(
                self.stream_name,
                self.group_name,
                id="0",
                mkstream=True,
            )
        except ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise
        self._group_ready = True

    def publish_task(self, task_id: int) -> bool:
        if not self.enabled:
            return False
        dispatch_key = f"{self.namespace}:dispatch:{int(task_id)}"
        dispatch_claimed = False
        try:
            self.ensure_group()
            if not self.client.set(
                dispatch_key,
                "1",
                nx=True,
                ex=self.dispatch_dedupe_seconds,
            ):
                return True
            dispatch_claimed = True
            self.client.xadd(
                self.stream_name,
                {"task_id": str(int(task_id))},
                maxlen=self.stream_max_length,
                approximate=True,
            )
            return True
        except RedisError as exc:
            if dispatch_claimed:
                try:
                    self.client.delete(dispatch_key)
                except RedisError:
                    pass
            log_event(
                "redis_stream_publish_failed",
                task_id=task_id,
                error=str(exc),
            )
            if self.required:
                raise RedisCoordinatorUnavailable(str(exc)) from exc
            return False

    def read_task(
        self,
        consumer_name: str,
        block_ms: int | None = None,
    ) -> tuple[int, str] | None:
        if not self.enabled:
            return None
        try:
            self.ensure_group()
            response = self.client.xreadgroup(
                self.group_name,
                consumer_name,
                {self.stream_name: ">"},
                count=1,
                block=self.stream_block_ms if block_ms is None else block_ms,
                noack=True,
            )
            if isinstance(response, dict):
                stream_results = response.values()
            else:
                stream_results = response or []
            for stream_result in stream_results:
                if (
                    isinstance(stream_result, (list, tuple))
                    and len(stream_result) >= 2
                ):
                    messages = stream_result[1]
                else:
                    messages = []
                if not messages:
                    continue
                message_id, fields = messages[0]
                try:
                    task_id = int(fields.get("task_id") or 0)
                except (TypeError, ValueError):
                    task_id = 0
                if task_id <= 0:
                    log_event(
                        "redis_stream_invalid_message",
                        consumer=consumer_name,
                        message_id=str(message_id),
                    )
                    self.discard_message(str(message_id))
                    continue
                return task_id, str(message_id)
            return None
        except (RedisError, TypeError, ValueError) as exc:
            log_event(
                "redis_stream_read_failed",
                consumer=consumer_name,
                error=str(exc),
            )
            raise RedisCoordinatorUnavailable(str(exc)) from exc

    def discard_message(self, message_id: str) -> None:
        if not self.enabled or not message_id:
            return
        try:
            self.client.xdel(self.stream_name, message_id)
        except RedisError as exc:
            log_event(
                "redis_stream_discard_failed",
                message_id=message_id,
                error=str(exc),
            )

    def acquire_key_lease(self, key_tag_value: str) -> Optional[RedisKeyLease]:
        if not self.enabled:
            return None
        name = f"{self.namespace}:key-lease:{key_tag_value}"
        token = uuid.uuid4().hex
        ttl_ms = self.key_lease_ttl_seconds * 1000
        try:
            acquired = self.client.set(
                name,
                token,
                nx=True,
                px=ttl_ms,
            )
            if not acquired:
                return None
            return RedisKeyLease(
                self.client,
                name,
                token,
                ttl_ms,
            )
        except RedisError as exc:
            log_event(
                "redis_key_lease_acquire_failed",
                key_tag=key_tag_value,
                error=str(exc),
            )
            raise RedisCoordinatorUnavailable(str(exc)) from exc

    def describe_mode(self) -> str:
        if not self.enabled:
            return "mysql"
        return "redis-required" if self.required else "redis-optional"

    def wait_retry(self, seconds: float | None = None) -> None:
        time.sleep(seconds or max(1, self.stream_block_ms / 1000))


_coordinator: Optional[RedisAITaskCoordinator] = None


def get_ai_task_coordinator() -> RedisAITaskCoordinator:
    global _coordinator
    if _coordinator is None:
        _coordinator = RedisAITaskCoordinator()
    return _coordinator
