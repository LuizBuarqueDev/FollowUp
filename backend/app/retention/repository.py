from uuid import UUID

from psycopg import Connection


EVENT_RETENTION_DAYS = 7


def finished_customers(db: Connection, limit: int) -> list[tuple[UUID, UUID]]:
    return db.execute(
        """
        SELECT customer.id, customer.seller_id FROM customers AS customer
        WHERE NOT EXISTS (
            SELECT 1 FROM followups AS followup WHERE followup.customer_id = customer.id
                AND followup.state IN ('pending', 'blocked', 'processing', 'uncertain')
        )
        ORDER BY customer.created_at, customer.id LIMIT %s
        """,
        (limit,),
    ).fetchall()


def remove_finished_customer(db: Connection, seller_id: UUID, customer_id: UUID) -> bool:
    # Callers hold the seller lock shared by ingestion, cancellation and delivery.
    active = db.execute(
        """
        SELECT 1 FROM followups WHERE seller_id = %s AND customer_id = %s
            AND state IN ('pending', 'blocked', 'processing', 'uncertain') LIMIT 1
        """,
        (seller_id, customer_id),
    ).fetchone()
    if active is not None:
        return False

    db.execute(
        """
        UPDATE contact_receipts AS receipt SET followup_id = NULL, new_customer = false
        FROM followups AS followup WHERE receipt.followup_id = followup.id
            AND receipt.seller_id = followup.seller_id AND followup.seller_id = %s AND followup.customer_id = %s
        """,
        (seller_id, customer_id),
    )
    db.execute(
        """
        DELETE FROM message_logs AS log USING followups AS followup
        WHERE log.followup_id = followup.id AND log.seller_id = followup.seller_id
            AND followup.seller_id = %s AND followup.customer_id = %s
        """,
        (seller_id, customer_id),
    )
    db.execute("DELETE FROM customer_consents WHERE seller_id = %s AND customer_id = %s", (seller_id, customer_id))
    db.execute("DELETE FROM followups WHERE seller_id = %s AND customer_id = %s", (seller_id, customer_id))
    return db.execute("DELETE FROM customers WHERE seller_id = %s AND id = %s", (seller_id, customer_id)).rowcount == 1


def expire_unlinked_events(db: Connection, limit: int) -> None:
    db.execute(
        """
        WITH expired AS (
            SELECT event.id FROM processed_events AS event
            LEFT JOIN contact_receipts AS receipt ON receipt.event_id = event.id
            WHERE event.processed_at < statement_timestamp() - %s * interval '24 hours'
                AND (receipt.event_id IS NULL OR (
                    receipt.followup_id IS NULL AND receipt.state IN ('accepted', 'review', 'skipped')
                ))
            ORDER BY event.processed_at LIMIT %s FOR UPDATE OF event SKIP LOCKED
        ), cleared AS (
            DELETE FROM contact_receipts WHERE event_id IN (SELECT id FROM expired) RETURNING event_id
        )
        DELETE FROM processed_events WHERE id IN (SELECT id FROM expired)
        """,
        (EVENT_RETENTION_DAYS, limit),
    )


def seller_cleanup_candidates(db: Connection, limit: int) -> list[UUID]:
    rows = db.execute(
        """
        SELECT id FROM sellers WHERE status = 'archived' OR whatsapp_cleanup_requested_at IS NOT NULL
        ORDER BY created_at, id LIMIT %s
        """,
        (limit,),
    ).fetchall()
    return [seller_id for (seller_id,) in rows]


def lock_seller_cleanup(db: Connection, seller_id: UUID) -> tuple[bool, str | None] | None:
    return db.execute(
        """
        SELECT seller.status = 'archived', instance.provider_instance_key FROM sellers AS seller
        LEFT JOIN whatsapp_instances AS instance ON instance.seller_id = seller.id
        WHERE seller.id = %s AND (seller.status = 'archived' OR seller.whatsapp_cleanup_requested_at IS NOT NULL)
        FOR UPDATE OF seller
        """,
        (seller_id,),
    ).fetchone()


def clear_seller_whatsapp(db: Connection, seller_id: UUID, *, delete_account: bool) -> None:
    db.execute("DELETE FROM contact_receipts WHERE seller_id = %s", (seller_id,))
    db.execute("DELETE FROM processed_events WHERE seller_id = %s", (seller_id,))
    db.execute("DELETE FROM message_logs WHERE seller_id = %s", (seller_id,))
    db.execute("DELETE FROM customer_consents WHERE seller_id = %s", (seller_id,))
    db.execute("DELETE FROM followups WHERE seller_id = %s", (seller_id,))
    db.execute("DELETE FROM customers WHERE seller_id = %s", (seller_id,))
    db.execute("DELETE FROM management_groups WHERE seller_id = %s", (seller_id,))
    db.execute("DELETE FROM whatsapp_instances WHERE seller_id = %s", (seller_id,))
    db.execute("DELETE FROM connection_tokens WHERE seller_id = %s", (seller_id,))
    if delete_account:
        db.execute("DELETE FROM sellers WHERE id = %s", (seller_id,))
    else:
        db.execute(
            "UPDATE sellers SET phone_e164 = NULL, whatsapp_cleanup_requested_at = NULL WHERE id = %s",
            (seller_id,),
        )


def retired_groups(db: Connection, limit: int) -> list[tuple[UUID, UUID]]:
    return db.execute(
        """
        SELECT old.id, old.seller_id FROM management_groups AS old
        JOIN management_groups AS current ON current.instance_id = old.instance_id
        WHERE old.archived_at IS NOT NULL AND current.archived_at IS NULL AND current.state = 'complete'
        ORDER BY old.archived_at, old.id LIMIT %s
        """,
        (limit,),
    ).fetchall()


def remove_retired_group(db: Connection, seller_id: UUID, group_id: UUID) -> None:
    if not db.execute(
        """
        SELECT 1 FROM management_groups AS old JOIN management_groups AS current ON current.instance_id = old.instance_id
        WHERE old.id = %s AND old.seller_id = %s AND old.archived_at IS NOT NULL
            AND current.archived_at IS NULL AND current.state = 'complete'
        """,
        (group_id, seller_id),
    ).fetchone():
        return
    db.execute(
        """
        DELETE FROM contact_receipts AS receipt USING processed_events AS event
        WHERE receipt.event_id = event.id AND event.group_id = %s AND event.seller_id = %s
        """,
        (group_id, seller_id),
    )
    db.execute("DELETE FROM processed_events WHERE group_id = %s AND seller_id = %s", (group_id, seller_id))
    db.execute("DELETE FROM management_groups WHERE id = %s AND seller_id = %s", (group_id, seller_id))
