import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.core.redis import allow_request, cache

QR_SECONDS = 20
RATE_WINDOW_SECONDS = 60
RATE_LIMIT = 40


def limit_requests(seller_id: UUID) -> bool:
    return allow_request(f"followup:connection:limit:{seller_id}", RATE_LIMIT, RATE_WINDOW_SECONDS)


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


def forget_qr(key: str) -> None:
    cache().delete(f"followup:connection:qr:{key}", f"followup:connection:qr-digest:{key}")
