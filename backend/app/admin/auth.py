import re
import secrets
from threading import BoundedSemaphore
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.connection_cache import allow_request
from app.database import connect
from app.sellers import token_hash

SESSION_SECONDS = 8 * 60 * 60
PASSWORD_MIN_LENGTH = 15
PASSWORD_MAX_LENGTH = 128
hasher = PasswordHasher(memory_cost=19 * 1024, time_cost=2, parallelism=1)
dummy_hash = hasher.hash(secrets.token_urlsafe(32))
hash_slots = BoundedSemaphore(2)
bearer_pattern = re.compile(r"Bearer ([A-Za-z0-9_-]{43})", re.IGNORECASE | re.ASCII)


class LoginLimited(RuntimeError):
    pass


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email, re.ASCII) or not email.isascii():
        raise ValueError("Invalid administrator email")
    return email


def create_admin(email: str, password: str) -> None:
    email = normalize_email(email)
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise ValueError(f"Password must have between {PASSWORD_MIN_LENGTH} and {PASSWORD_MAX_LENGTH} characters")
    password_hash = hasher.hash(password)
    with connect() as connection:
        connection.execute(
            "INSERT INTO admins (id, email, password_hash) VALUES (%s, %s, %s)",
            (uuid4(), email, password_hash),
        )


def login(email: str, password: str) -> str | None:
    try:
        email = normalize_email(email)
    except ValueError:
        return None

    if not allow_request("followup:admin:login:total", 60, 60):
        raise LoginLimited
    if not allow_request(f"followup:admin:login:{token_hash(email).hex()}", 8, 300):
        raise LoginLimited
    if not hash_slots.acquire(blocking=False):
        raise LoginLimited

    try:
        with connect() as connection:
            admin = connection.execute(
                "SELECT id, password_hash, enabled FROM admins WHERE email = %s", (email,)
            ).fetchone()
            try:
                hasher.verify(admin[1] if admin else dummy_hash, password)
            except (VerificationError, InvalidHashError):
                return None
            if not admin or not admin[2]:
                return None

            token = secrets.token_urlsafe(32)
            connection.execute("DELETE FROM admin_sessions WHERE expires_at <= clock_timestamp()")
            connection.execute(
                "INSERT INTO admin_sessions (token_hash, admin_id, expires_at) "
                "VALUES (%s, %s, clock_timestamp() + make_interval(secs => %s))",
                (token_hash(token), admin[0], SESSION_SECONDS),
            )
            return token
    finally:
        hash_slots.release()


def identify_admin(authorization: list[str]) -> tuple[bytes, UUID, str] | None:
    match = bearer_pattern.fullmatch(authorization[0]) if len(authorization) == 1 else None
    if not match:
        return None

    digest = token_hash(match[1])
    with connect() as connection:
        admin = connection.execute(
            """
            SELECT admin.id, admin.email
            FROM admin_sessions AS session JOIN admins AS admin ON admin.id = session.admin_id
            WHERE session.token_hash = %s AND session.expires_at > clock_timestamp() AND admin.enabled
            """,
            (digest,),
        ).fetchone()
    return (digest, admin[0], admin[1]) if admin else None


def revoke_session(digest: bytes) -> None:
    with connect() as connection:
        connection.execute("DELETE FROM admin_sessions WHERE token_hash = %s", (digest,))
