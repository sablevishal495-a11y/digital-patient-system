"""Short-lived values in Redis: rate-limit counters and unfinished login steps.

If Redis is down, login stops with a clear error. Letting people in without limits would be
less safe.
"""

import json
from functools import lru_cache
from typing import Any, cast

from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry

from app.core.config import get_settings
from app.core.errors import AppError


@lru_cache
def get_redis() -> Redis:
    return Redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_timeout=2,
        socket_connect_timeout=2,
        retry=Retry(NoBackoff(), 1),
    )


# Counting and setting the expiry in one step means a counter can never live forever.
_COUNT = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return {n, redis.call('TTL', KEYS[1])}
"""


def limit(name: str, who: str, allowed: int, seconds: int) -> None:
    try:
        used, wait = cast(
            "list[int]", get_redis().eval(_COUNT, 1, f"rate:{name}:{who}", str(seconds))
        )
    except RedisError as exc:
        raise AppError("service_unavailable") from exc
    if used > allowed:
        raise AppError("too_many_attempts", {"Retry-After": str(max(wait, 1))})


def put_temporary(key: str, value: dict[str, Any], seconds: int) -> None:
    try:
        get_redis().set(key, json.dumps(value), ex=seconds)
    except RedisError as exc:
        raise AppError("service_unavailable") from exc


def get_temporary(key: str) -> dict[str, Any] | None:
    try:
        raw = cast("str | None", get_redis().get(key))
    except RedisError as exc:
        raise AppError("service_unavailable") from exc
    return cast("dict[str, Any]", json.loads(raw)) if raw else None


def take_temporary(key: str) -> bool:
    """Deletes the value. True for exactly one caller, even when two arrive together."""
    try:
        return get_redis().delete(key) == 1
    except RedisError as exc:
        raise AppError("service_unavailable") from exc
