from uuid import UUID, uuid4

import psycopg
from psycopg.errors import UniqueViolation

from app import connection_cache, evolution
from app.database import connect
from app.group_worker import GROUP_NOTIFICATION_CHANNEL


class AccessError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def credential_owner(connection: psycopg.Connection, digest: bytes, *, session: bool) -> UUID | None:
    if session:
        query = "SELECT seller_id FROM seller_sessions WHERE token_hash = %s AND expires_at > clock_timestamp()"
    else:
        query = (
            "SELECT seller_id FROM connection_tokens WHERE token_hash = %s "
            "AND revoked_at IS NULL AND expires_at > clock_timestamp()"
        )
    row = connection.execute(query, (digest,)).fetchone()
    return row[0] if row else None


def check_credential(connection: psycopg.Connection, digest: bytes, seller_id: UUID, *, session: bool) -> None:
    if credential_owner(connection, digest, session=session) != seller_id:
        raise AccessError(401, "Invalid connection credential")


def lock_seller(connection: psycopg.Connection, digest: bytes, *, session: bool) -> tuple[UUID, str | None]:
    seller_id = credential_owner(connection, digest, session=session)
    if not seller_id:
        raise AccessError(401, "Invalid connection credential")
    seller = connection.execute(
        "SELECT status, phone_e164 FROM sellers WHERE id = %s FOR UPDATE",
        (seller_id,),
    ).fetchone()
    check_credential(connection, digest, seller_id, session=session)
    if not seller or seller[0] != "active":
        raise AccessError(403, "Seller access disabled")
    return seller_id, seller[1]


def bind_phone(connection: psycopg.Connection, seller_id: UUID, current: str | None, phone: str) -> bool:
    if current:
        return current == phone
    try:
        with connection.transaction():
            connection.execute("UPDATE sellers SET phone_e164 = %s WHERE id = %s", (phone, seller_id))
    except UniqueViolation:
        return False
    return True


def reserve_instance(connection: psycopg.Connection, seller_id: UUID) -> None:
    connection.execute(
        "INSERT INTO whatsapp_instances (id, seller_id, provider_instance_key) VALUES (%s, %s, %s) "
        "ON CONFLICT (seller_id) DO NOTHING",
        (uuid4(), seller_id, f"followup-{seller_id.hex}"),
    )


def observe_instance(
    connection: psycopg.Connection, seller_id: UUID, current_phone: str | None,
    key: str, previous_status: str, *, start: bool,
) -> tuple[str, dict[str, str] | None]:
    provider_state = evolution.instance_state(key)
    if provider_state == "open":
        connection_cache.clear_qr(key)
        phone = evolution.owner_phone(key)
        if not phone:
            return "awaiting_scan", None
        status = "connected" if bind_phone(connection, seller_id, current_phone, phone) else "error"
        return status, None

    if provider_state == "connecting":
        qr = connection_cache.current_qr(key)
        if qr or not start:
            return "awaiting_scan", qr
    else:
        connection_cache.clear_qr(key)
        if not start:
            return ("idle" if previous_status == "idle" else "disconnected"), None

    if provider_state is None:
        evolution.create_instance(key)
    image = evolution.start_connection(key)
    qr = connection_cache.remember_qr(key, image) if image else None
    return "awaiting_scan", qr


def synchronize(
    connection: psycopg.Connection, seller_id: UUID, current_phone: str | None, *, start: bool,
) -> dict:
    instance = connection.execute(
        "SELECT id, provider_instance_key, connection_status, qr_pairing_pending FROM whatsapp_instances WHERE seller_id = %s",
        (seller_id,),
    ).fetchone()
    if not instance:
        return {"status": "idle", "qr_code": None}

    instance_id, key, previous_status, pairing_pending = instance
    status, qr = observe_instance(connection, seller_id, current_phone, key, previous_status, start=start)
    qr_confirmed = status == "connected" and pairing_pending
    pairing_pending = status == "awaiting_scan" and (pairing_pending or qr is not None)
    (paired_at,) = connection.execute(
        """
        UPDATE whatsapp_instances
        SET last_status_at = clock_timestamp(),
            connected_at = CASE WHEN %s = 'connected' AND connection_status <> 'connected'
                                THEN clock_timestamp() ELSE connected_at END,
            connection_status = %s,
            qr_pairing_pending = %s,
            qr_paired_at = CASE WHEN %s THEN clock_timestamp() ELSE qr_paired_at END
        WHERE id = %s
        RETURNING qr_paired_at
        """,
        (status, status, pairing_pending, qr_confirmed, instance_id),
    ).fetchone()
    if qr_confirmed:
        connection.execute(
            """
            INSERT INTO management_groups (seller_id, instance_id, checked_connection_at)
            VALUES (%s, %s, %s)
            ON CONFLICT (seller_id) WHERE archived_at IS NULL DO NOTHING
            """,
            (seller_id, instance_id, paired_at),
        )
        connection.execute("SELECT pg_notify(%s, '')", (GROUP_NOTIFICATION_CHANNEL,))
    return {"status": status, "qr_code": qr}


def connection_status(digest: bytes, *, start: bool, session: bool) -> dict:
    with connect() as connection:
        seller_id, current_phone = lock_seller(connection, digest, session=session)
        if not connection_cache.limit_requests(seller_id):
            raise AccessError(429, "Connection rate limit exceeded")
        if not start:
            result = synchronize(connection, seller_id, current_phone, start=False)
            check_credential(connection, digest, seller_id, session=session)
            return result

        reserve_instance(connection, seller_id)

    # Keep the reservation across provider timeouts, then serialize QR generation for this seller.
    with connect() as connection:
        seller_id, current_phone = lock_seller(connection, digest, session=session)
        result = synchronize(connection, seller_id, current_phone, start=True)
        check_credential(connection, digest, seller_id, session=session)
        return result
