from uuid import UUID

from psycopg import Connection


def active_admin_id(db: Connection, email: str) -> UUID | None:
    row = db.execute("SELECT id FROM admins WHERE email = %s AND enabled", (email.strip().lower(),)).fetchone()
    return row[0] if row else None


def lock_active_admin(db: Connection, admin_id: UUID) -> bool:
    return db.execute(
        "SELECT id FROM admins WHERE id = %s AND enabled FOR SHARE", (admin_id,),
    ).fetchone() is not None


def insert_admin(db: Connection, admin_id: UUID, email: str, password_hash: str) -> None:
    db.execute(
        "INSERT INTO admins (id, email, password_hash) VALUES (%s, %s, %s)",
        (admin_id, email, password_hash),
    )


def login_record(db: Connection, email: str) -> tuple[UUID, str, bool] | None:
    return db.execute("SELECT id, password_hash, enabled FROM admins WHERE email = %s", (email,)).fetchone()


def create_session(db: Connection, digest: bytes, admin_id: UUID, lifetime_seconds: int) -> None:
    db.execute("DELETE FROM admin_sessions WHERE expires_at <= clock_timestamp()")
    db.execute(
        "INSERT INTO admin_sessions (token_hash, admin_id, expires_at) "
        "VALUES (%s, %s, clock_timestamp() + make_interval(secs => %s))",
        (digest, admin_id, lifetime_seconds),
    )


def active_session(db: Connection, digest: bytes) -> tuple[UUID, str] | None:
    return db.execute(
        """
        SELECT admin.id, admin.email
        FROM admin_sessions AS session JOIN admins AS admin ON admin.id = session.admin_id
        WHERE session.token_hash = %s AND session.expires_at > clock_timestamp() AND admin.enabled
        """,
        (digest,),
    ).fetchone()


def revoke_session(db: Connection, digest: bytes) -> None:
    db.execute("DELETE FROM admin_sessions WHERE token_hash = %s", (digest,))
