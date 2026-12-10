import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import UUID

from redis import Redis

QR_SECONDS = 20
RATE_WINDOW_SECONDS = 60
RATE_LIMIT = 40


@lru_cache(maxsize=1)
def cache() -> Redis:
    return Redis.from_url(
        os.getenv("FOLLOWUP_REDIS_URL", "redis://redis:6379/1"),
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )


def limit_requests(seller_id: UUID) -> bool:
    return allow_request(f"followup:connection:limit:{seller_id}", RATE_LIMIT, RATE_WINDOW_SECONDS)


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


def current_qr(key: str) -> dict[str, str] | None:
    data = cache().get(f"followup:connection:qr:{key}")
    if not data:
        return None
    qr = json.loads(data)
    return qr if datetime.fromisoformat(qr["expires_at"]) > datetime.now(UTC) else None


def remember_qr(key: str, image: str) -> dict[str, str] | None:
    store = cache()
    fingerprint_key = f"followup:connection:qr-digest:{key}"
    fingerprint = hashlib.sha256(image.encode("ascii")).hexdigest()
    if store.get(fingerprint_key) == fingerprint:
        return current_qr(key)

    qr = {
        "image_data_url": image,
        "expires_at": (datetime.now(UTC) + timedelta(seconds=QR_SECONDS)).isoformat(),
    }
    with store.pipeline() as pipeline:
        pipeline.set(fingerprint_key, fingerprint, ex=3600)
        pipeline.set(f"followup:connection:qr:{key}", json.dumps(qr), ex=QR_SECONDS)
        pipeline.execute()
    return qr


def clear_qr(key: str) -> None:
    cache().delete(f"followup:connection:qr:{key}")
