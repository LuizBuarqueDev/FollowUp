from uuid import UUID

from psycopg import Connection
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row


def normalize_name(connection: Connection, name: str) -> str:
    return connection.execute("SELECT seller_name_without_accents(%s)", (name,)).fetchone()[0]


def insert_seller(connection: Connection, seller_id: UUID, name: str, creator_id: UUID | None) -> bool:
    return connection.execute(
        """
        INSERT INTO sellers (id, name, created_by_admin_id) VALUES (%s, %s, %s)
        ON CONFLICT (lower(name)) WHERE status <> 'archived' DO NOTHING
        RETURNING id
        """,
        (seller_id, name, creator_id),
    ).fetchone() is not None


def list_page(connection: Connection, statuses: list[str], limit: int, offset: int) -> tuple[list[dict], int]:
    connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    total = connection.execute("SELECT count(*) FROM sellers WHERE status = ANY(%s)", (statuses,)).fetchone()[0]
    with connection.cursor(row_factory=dict_row) as cursor:
        items = cursor.execute(
            """
            SELECT seller.id, seller.name, (seller.password_hash IS NOT NULL) AS has_password,
                   seller.phone_e164, seller.status, seller.created_at, seller.created_by_admin_id,
                   creator.email AS created_by_admin_email,
                   COALESCE(instance.connection_status, 'idle') AS connection_status
            FROM sellers AS seller LEFT JOIN whatsapp_instances AS instance ON instance.seller_id = seller.id
            LEFT JOIN admins AS creator ON creator.id = seller.created_by_admin_id
            WHERE seller.status = ANY(%s)
            ORDER BY seller.created_at DESC, seller.id DESC
            LIMIT %s OFFSET %s
            """,
            (statuses, limit, offset),
        ).fetchall()
    return items, total


def lock_status(connection: Connection, seller_id: UUID) -> str | None:
    row = connection.execute("SELECT status FROM sellers WHERE id = %s FOR UPDATE", (seller_id,)).fetchone()
    return row[0] if row else None


def lock_status_and_phone(connection: Connection, seller_id: UUID) -> tuple[str, str | None] | None:
    return connection.execute(
        "SELECT status, phone_e164 FROM sellers WHERE id = %s FOR UPDATE", (seller_id,),
    ).fetchone()


def lock_seller_row(connection: Connection, seller_id: UUID) -> None:
    connection.execute("SELECT id FROM sellers WHERE id = %s FOR UPDATE", (seller_id,))


def try_bind_phone(connection: Connection, seller_id: UUID, phone: str) -> bool:
    try:
        with connection.transaction():
            connection.execute("UPDATE sellers SET phone_e164 = %s WHERE id = %s", (phone, seller_id))
    except UniqueViolation:
        return False
    return True


def update_status(connection: Connection, seller_id: UUID, status: str) -> None:
    connection.execute("UPDATE sellers SET status = %s WHERE id = %s", (status, seller_id))


def lock_password(connection: Connection, seller_id: UUID) -> tuple[str | None] | None:
    return connection.execute(
        "SELECT password_hash FROM sellers WHERE id = %s AND status <> 'archived' FOR UPDATE",
        (seller_id,),
    ).fetchone()


def update_password(connection: Connection, seller_id: UUID, password_hash: str) -> None:
    connection.execute("UPDATE sellers SET password_hash = %s WHERE id = %s", (password_hash, seller_id))


def lock_login_record(connection: Connection, name: str) -> tuple[UUID, str | None, str] | None:
    return connection.execute(
        """
        SELECT id, password_hash, status FROM sellers
        WHERE lower(name) = lower(seller_name_without_accents(%s)) AND status <> 'archived'
        FOR UPDATE
        """,
        (name,),
    ).fetchone()


def create_session(connection: Connection, digest: bytes, seller_id: UUID, lifetime_seconds: int) -> None:
    connection.execute("DELETE FROM seller_sessions WHERE expires_at <= clock_timestamp()")
    connection.execute(
        "INSERT INTO seller_sessions (token_hash, seller_id, expires_at) "
        "VALUES (%s, %s, clock_timestamp() + make_interval(secs => %s))",
        (digest, seller_id, lifetime_seconds),
    )


def active_session_profile(connection: Connection, digest: bytes) -> tuple[str, bool] | None:
    return connection.execute(
        """
        SELECT seller.name, seller.whatsapp_unlinked
        FROM seller_sessions AS session JOIN sellers AS seller ON seller.id = session.seller_id
        WHERE session.token_hash = %s AND session.expires_at > clock_timestamp()
            AND seller.status = 'active'
        """,
        (digest,),
    ).fetchone()


def revoke_session(connection: Connection, digest: bytes) -> bool:
    return connection.execute(
        "DELETE FROM seller_sessions WHERE token_hash = %s AND expires_at > clock_timestamp() RETURNING 1",
        (digest,),
    ).fetchone() is not None


def revoke_sessions(connection: Connection, seller_id: UUID) -> None:
    connection.execute("DELETE FROM seller_sessions WHERE seller_id = %s", (seller_id,))


def revoke_links(connection: Connection, seller_id: UUID) -> None:
    connection.execute(
        "UPDATE connection_tokens SET revoked_at = clock_timestamp() "
        "WHERE seller_id = %s AND revoked_at IS NULL AND expires_at > clock_timestamp()",
        (seller_id,),
    )
