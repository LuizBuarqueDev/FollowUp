from datetime import datetime
from typing import NamedTuple
from uuid import UUID

from psycopg import Connection


class GroupTarget(NamedTuple):
    id: UUID
    instance_id: UUID
    group_id: str | None
    name: str
    phone: str
    instance_key: str
    qr_paired_at: datetime | None
    missing_connection_at: datetime | None


def group_target(db: Connection, seller_id: UUID, states: list[str], *, lock: bool = False) -> GroupTarget | None:
    query = """
        SELECT group_link.id, group_link.instance_id, group_link.provider_group_id,
               seller.name, seller.phone_e164, instance.provider_instance_key,
               instance.qr_paired_at, group_link.missing_connection_at
        FROM management_groups AS group_link
        JOIN sellers AS seller ON seller.id = group_link.seller_id
        JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
        WHERE seller.id = %s AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
            AND instance.connection_status = 'connected' AND group_link.archived_at IS NULL
            AND group_link.state = ANY(%s)
    """
    if lock:
        query += " FOR UPDATE OF seller, group_link"
    row = db.execute(query, (seller_id, states)).fetchone()
    return GroupTarget(*row) if row else None


def ensure_after_pairing(db: Connection, seller_id: UUID, instance_id: UUID, paired_at: datetime | None) -> None:
    db.execute(
        """
        INSERT INTO management_groups (seller_id, instance_id, checked_connection_at)
        VALUES (%s, %s, %s)
        ON CONFLICT (seller_id) WHERE archived_at IS NULL DO NOTHING
        """,
        (seller_id, instance_id, paired_at),
    )


def mark_pairing_checked(db: Connection, group_link_id: UUID, paired_at: datetime | None) -> None:
    db.execute(
        "UPDATE management_groups SET checked_connection_at = %s, missing_connection_at = NULL WHERE id = %s",
        (paired_at, group_link_id),
    )


def defer_pairing_check(db: Connection, group_link_id: UUID, paired_at: datetime | None) -> None:
    db.execute(
        """
        UPDATE management_groups SET missing_connection_at = %s, next_attempt_at = now() + interval '30 seconds'
        WHERE id = %s
        """,
        (paired_at, group_link_id),
    )


def archive_group(db: Connection, group_link_id: UUID) -> None:
    db.execute("UPDATE management_groups SET archived_at = now() WHERE id = %s", (group_link_id,))


def insert_replacement(db: Connection, seller_id: UUID, instance_id: UUID, paired_at: datetime | None) -> None:
    db.execute(
        "INSERT INTO management_groups (seller_id, instance_id, checked_connection_at) VALUES (%s, %s, %s)",
        (seller_id, instance_id, paired_at),
    )


def due_pairing_checks(db: Connection, seller_id: UUID | None, limit: int) -> list[tuple[UUID, UUID, datetime]]:
    return db.execute(
        """
        SELECT group_link.id, group_link.seller_id, instance.qr_paired_at FROM management_groups AS group_link
        JOIN sellers AS seller ON seller.id = group_link.seller_id
        JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
        WHERE group_link.archived_at IS NULL AND group_link.state = 'complete'
            AND group_link.next_attempt_at <= now() AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
            AND instance.connection_status = 'connected' AND instance.qr_paired_at IS NOT NULL
            AND group_link.checked_connection_at IS DISTINCT FROM instance.qr_paired_at
            AND (%s::uuid IS NULL OR seller.id = %s)
        ORDER BY group_link.next_attempt_at, group_link.id LIMIT %s
        """,
        (seller_id, seller_id, limit),
    ).fetchall()


def archived_group_ids(db: Connection, seller_id: UUID, instance_id: UUID) -> dict[str, UUID]:
    return dict(db.execute(
        """
        SELECT provider_group_id, id FROM management_groups
        WHERE seller_id = %s AND instance_id = %s AND archived_at IS NOT NULL AND provider_group_id IS NOT NULL
        ORDER BY archived_at DESC, id
        """,
        (seller_id, instance_id),
    ).fetchall())


def restore_archived_group(db: Connection, group_link_id: UUID, paired_at: datetime | None) -> None:
    db.execute(
        """
        UPDATE management_groups SET archived_at = NULL, checked_connection_at = %s,
            missing_connection_at = NULL, next_attempt_at = now() WHERE id = %s
        """,
        (paired_at, group_link_id),
    )


def resolve_creation(
    db: Connection, group_link_id: UUID, group_id: str | None, state: str, paired_at: datetime | None,
) -> None:
    db.execute(
        """
        UPDATE management_groups SET provider_group_id = %s, state = %s,
            checked_connection_at = %s, missing_connection_at = NULL, next_attempt_at = now()
        WHERE id = %s
        """,
        (group_id, state, paired_at, group_link_id),
    )


def defer(db: Connection, group_link_id: UUID, state: str) -> None:
    db.execute(
        """
        UPDATE management_groups SET state = %s, next_attempt_at = now() + interval '1 minute'
        WHERE id = %s
        """,
        (state, group_link_id),
    )


def reserve(db: Connection, group_link_id: UUID, state: str, in_flight: str) -> bool:
    return db.execute(
        "UPDATE management_groups SET state = %s WHERE id = %s AND archived_at IS NULL AND state = %s RETURNING id",
        (in_flight, group_link_id, state),
    ).fetchone() is not None


def lock_ready_target(
    db: Connection, group_link_id: UUID,
) -> tuple[str, str, str, str | None, datetime | None] | None:
    return db.execute(
        """
        SELECT seller.name, seller.phone_e164, instance.provider_instance_key, group_link.provider_group_id,
               instance.qr_paired_at
        FROM management_groups AS group_link
        JOIN sellers AS seller ON seller.id = group_link.seller_id
        JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
        WHERE group_link.id = %s AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
            AND instance.connection_status = 'connected'
        FOR UPDATE OF seller
        """,
        (group_link_id,),
    ).fetchone()


def record_created_group(db: Connection, group_link_id: UUID, group_id: str, paired_at: datetime | None) -> None:
    db.execute(
        """
        UPDATE management_groups SET provider_group_id = %s, state = 'linked',
            checked_connection_at = %s, missing_connection_at = NULL WHERE id = %s
        """,
        (group_id, paired_at, group_link_id),
    )


def record_welcome(db: Connection, group_link_id: UUID, message_id: str) -> None:
    db.execute(
        "UPDATE management_groups SET welcome_message_id = %s, state = 'complete' WHERE id = %s",
        (message_id, group_link_id),
    )


def mark_review(db: Connection, group_link_id: UUID, state: str) -> None:
    db.execute("UPDATE management_groups SET state = %s WHERE id = %s", (state, group_link_id))


def review_interrupted(db: Connection, seller_id: UUID | None) -> int:
    return db.execute(
        """
        UPDATE management_groups
        SET state = CASE state WHEN 'creating' THEN 'review_create' ELSE 'review_welcome' END
        WHERE archived_at IS NULL AND state IN ('creating', 'sending')
            AND (%s::uuid IS NULL OR seller_id = %s)
        """,
        (seller_id, seller_id),
    ).rowcount


def due_groups(db: Connection, seller_id: UUID | None, limit: int) -> list[tuple[UUID, str]]:
    return db.execute(
        """
        SELECT group_link.id, group_link.state FROM management_groups AS group_link
        JOIN sellers AS seller ON seller.id = group_link.seller_id
        JOIN whatsapp_instances AS instance ON instance.id = group_link.instance_id
        WHERE group_link.archived_at IS NULL
            AND group_link.state IN ('pending', 'linked') AND group_link.next_attempt_at <= now()
            AND seller.status = 'active' AND seller.phone_e164 IS NOT NULL
            AND instance.connection_status = 'connected' AND (%s::uuid IS NULL OR seller.id = %s)
        ORDER BY group_link.next_attempt_at, group_link.seller_id LIMIT %s
        """,
        (seller_id, seller_id, limit),
    ).fetchall()


def current_state(db: Connection, seller_id: UUID) -> str | None:
    current = db.execute(
        "SELECT state FROM management_groups WHERE seller_id = %s AND archived_at IS NULL",
        (seller_id,),
    ).fetchone()
    return current[0] if current else None
