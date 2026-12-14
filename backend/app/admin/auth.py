import re
import secrets
from typing import NamedTuple
from uuid import UUID, uuid4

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


def active_admin_id(db, email: str) -> UUID | None:
    row = db.execute("SELECT id FROM admins WHERE email = %s AND enabled", (email.strip().lower(),)).fetchone()
    return row[0] if row else None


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
        connection.execute(
            "INSERT INTO admins (id, email, password_hash) VALUES (%s, %s, %s)",
            (uuid4(), email, password_hash),
        )


def login(email: str, password: str) -> str | None:
    try:
        email = normalize_email(email)
    except ValueError:
        return None

    check_login_total("admin")
    check_login_limit("admin", email)
    with connect() as connection:
        admin = connection.execute(
            "SELECT id, password_hash, enabled FROM admins WHERE email = %s", (email,)
        ).fetchone()
        if not verify_password(admin[1] if admin else None, password) or not admin or not admin[2]:
            return None

        token = secrets.token_urlsafe(32)
        connection.execute("DELETE FROM admin_sessions WHERE expires_at <= clock_timestamp()")
        connection.execute(
            "INSERT INTO admin_sessions (token_hash, admin_id, expires_at) "
            "VALUES (%s, %s, clock_timestamp() + make_interval(secs => %s))",
            (token_hash(token), admin[0], SESSION_SECONDS),
        )
        return token


def identify_admin(authorization: list[str]) -> AdminSession | None:
    digest = bearer_digest(authorization)
    if not digest:
        return None

    with connect() as connection:
        admin = connection.execute(
            """
            SELECT admin.id, admin.email
            FROM admin_sessions AS session JOIN admins AS admin ON admin.id = session.admin_id
            WHERE session.token_hash = %s AND session.expires_at > clock_timestamp() AND admin.enabled
            """,
            (digest,),
        ).fetchone()
    return AdminSession(digest, *admin) if admin else None


def revoke_session(digest: bytes) -> None:
    with connect() as connection:
        connection.execute("DELETE FROM admin_sessions WHERE token_hash = %s", (digest,))
