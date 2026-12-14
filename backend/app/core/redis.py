import os
from functools import lru_cache

from redis import Redis


@lru_cache(maxsize=1)
def cache() -> Redis:
    return Redis.from_url(
        os.getenv("FOLLOWUP_REDIS_URL", "redis://redis:6379/1"),
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )


def allow_request(key: str, max_requests: int, window_seconds: int) -> bool:
    count = cache().eval(
        """
        local count = redis.call('INCR', KEYS[1])
        if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
        return count
        """,
        1,
        key,
        window_seconds,
    )
    return count <= max_requests
