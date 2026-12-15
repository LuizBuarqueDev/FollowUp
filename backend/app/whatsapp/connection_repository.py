from datetime import datetime
from uuid import UUID, uuid4

import psycopg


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


def reserve_instance(connection: psycopg.Connection, seller_id: UUID) -> None:
    connection.execute(
        "INSERT INTO whatsapp_instances (id, seller_id, provider_instance_key) VALUES (%s, %s, %s) "
        "ON CONFLICT (seller_id) DO NOTHING",
        (uuid4(), seller_id, f"followup-{seller_id.hex}"),
    )


def find_instance(connection: psycopg.Connection, seller_id: UUID) -> tuple[UUID, str, str, bool] | None:
    return connection.execute(
        "SELECT id, provider_instance_key, connection_status, qr_pairing_pending FROM whatsapp_instances WHERE seller_id = %s",
        (seller_id,),
    ).fetchone()


def is_unlinked(connection: psycopg.Connection, seller_id: UUID) -> bool:
    return connection.execute("SELECT whatsapp_unlinked FROM sellers WHERE id = %s", (seller_id,)).fetchone()[0]


def request_unlink(connection: psycopg.Connection, seller_id: UUID) -> None:
    connection.execute(
        "UPDATE sellers SET whatsapp_unlinked = true, whatsapp_cleanup_requested_at = clock_timestamp(), phone_e164 = NULL "
        "WHERE id = %s",
        (seller_id,),
    )
    connection.execute(
        "UPDATE whatsapp_instances SET connection_status = 'disconnected', contact_webhook_paused = true, qr_pairing_pending = false "
        "WHERE seller_id = %s",
        (seller_id,),
    )


def allow_relink(connection: psycopg.Connection, seller_id: UUID) -> bool:
    return connection.execute(
        "UPDATE sellers SET whatsapp_unlinked = false WHERE id = %s AND whatsapp_cleanup_requested_at IS NULL RETURNING id",
        (seller_id,),
    ).fetchone() is not None


def record_observation(
    connection: psycopg.Connection, instance_id: UUID, status: str, pairing_pending: bool, qr_confirmed: bool,
) -> datetime | None:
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
    return paired_at
