"""Optional cache for the latest reading. The city files stay the source of truth."""
import json
import os
from typing import Any

import redis

TTL_S = int(os.environ.get("PULSE_CACHE_TTL", "15"))

_client: redis.Redis | None = None


def get_client() -> redis.Redis | None:
    """A Redis connection if PULSE_REDIS_URL is set, otherwise None (cache off)."""
    global _client
    url = os.environ.get("PULSE_REDIS_URL")
    if not url:
        return None
    if _client is None:
        _client = redis.Redis.from_url(
            url, decode_responses=True, socket_connect_timeout=0.2, socket_timeout=0.2
        )
    return _client


def key(city: str) -> str:
    return f"latest:{city}"


def get_latest(city: str) -> tuple[dict[str, Any] | None, str]:
    """Return (row, status). Status is hit, miss, or bypass when the cache is off or down."""
    r = get_client()
    if r is None:
        return None, "bypass"
    try:
        raw = r.get(key(city))
    except redis.RedisError:
        return None, "bypass"
    if not isinstance(raw, str):
        return None, "miss"
    return json.loads(raw), "hit"


def put_latest(city: str, row: dict[str, Any]) -> None:
    r = get_client()
    if r is None:
        return
    try:
        r.set(key(city), json.dumps(row), ex=TTL_S)
    except redis.RedisError:
        return
