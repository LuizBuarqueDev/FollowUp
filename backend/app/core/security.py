import hashlib
import re
import secrets
from threading import BoundedSemaphore

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.redis import allow_request

SESSION_SECONDS = 8 * 60 * 60
PASSWORD_MAX_LENGTH = 128
hasher = PasswordHasher(memory_cost=19 * 1024, time_cost=2, parallelism=1)
dummy_hash = hasher.hash(secrets.token_urlsafe(32))
hash_slots = BoundedSemaphore(2)
bearer_pattern = re.compile(r"Bearer ([A-Za-z0-9_-]{43})", re.IGNORECASE | re.ASCII)


class PasswordBusy(RuntimeError):
    pass


def check_login_total(scope: str) -> None:
    if not allow_request(f"followup:{scope}:login:total", 60, 60):
        raise PasswordBusy


def check_login_limit(scope: str, identifier: str) -> None:
    digest = hashlib.sha256(identifier.encode("utf-8")).hexdigest()
    if not allow_request(f"followup:{scope}:login:{digest}", 8, 300):
        raise PasswordBusy


def hash_password(password: str) -> str:
    if not hash_slots.acquire(blocking=False):
        raise PasswordBusy
    try:
        return hasher.hash(password)
    finally:
        hash_slots.release()


def verify_password(stored_hash: str | None, password: str) -> bool:
    if not hash_slots.acquire(blocking=False):
        raise PasswordBusy
    try:
        return hasher.verify(stored_hash or dummy_hash, password) and stored_hash is not None
    except (VerificationError, InvalidHashError):
        return False
    finally:
        hash_slots.release()


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode("ascii")).digest()


def bearer_digest(authorization: list[str]) -> bytes | None:
    match = bearer_pattern.fullmatch(authorization[0]) if len(authorization) == 1 else None
    return token_hash(match[1]) if match else None
