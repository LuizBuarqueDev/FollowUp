import re
import secrets
from typing import NamedTuple
from uuid import UUID, uuid4

from app.admin import repository
from app.core.database import connect
from app.core.security import (
    PASSWORD_MAX_LENGTH,
    SESSION_SECONDS,
    bearer_digest,
    check_login_limit,
    check_login_total,
    hash_password,
    token_hash,
    verify_password,
)

PASSWORD_MIN_LENGTH = 15


class AdminSession(NamedTuple):
    digest: bytes
    id: UUID
    email: str


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email, re.ASCII) or not email.isascii():
        raise ValueError("Invalid administrator email")
    return email


def create_admin(email: str, password: str) -> None:
    email = normalize_email(email)
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise ValueError(f"Password must have between {PASSWORD_MIN_LENGTH} and {PASSWORD_MAX_LENGTH} characters")
    password_hash = hash_password(password)
    with connect() as connection:
        repository.insert_admin(connection, uuid4(), email, password_hash)


def login(email: str, password: str) -> str | None:
    try:
        email = normalize_email(email)
    except ValueError:
        return None

    check_login_total("admin")
    check_login_limit("admin", email)
    with connect() as connection:
        admin = repository.login_record(connection, email)
        if not verify_password(admin[1] if admin else None, password) or not admin or not admin[2]:
            return None

        token = secrets.token_urlsafe(32)
        repository.create_session(connection, token_hash(token), admin[0], SESSION_SECONDS)
        return token


def identify_admin(authorization: list[str]) -> AdminSession | None:
    digest = bearer_digest(authorization)
    if not digest:
        return None

    with connect() as connection:
        admin = repository.active_session(connection, digest)
    return AdminSession(digest, *admin) if admin else None


def revoke_session(digest: bytes) -> None:
    with connect() as connection:
        repository.revoke_session(connection, digest)
