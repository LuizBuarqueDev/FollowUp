from typing import NamedTuple
from uuid import UUID

from psycopg import Connection

from app.contacts.cards import Contact, GroupMessage


class ReceiptTarget(NamedTuple):
    instance_key: str
    group_jid: str
    customer_name: str | None
    followup_state: str | None
    cancel_requested: bool
    command_result: str | None


def lock_authorized_group(db: Connection, event: GroupMessage) -> tuple[UUID, UUID, UUID] | None:
    owner = db.execute(
        """
        SELECT instance.id, seller.id FROM whatsapp_instances AS instance
        JOIN sellers AS seller ON seller.id = instance.seller_id
        JOIN management_groups AS group_link ON group_link.instance_id = instance.id
        WHERE instance.provider_instance_key = %s AND seller.phone_e164 = %s AND seller.status = 'active'
            AND NOT instance.contact_webhook_paused
            AND group_link.provider_group_id = %s AND group_link.archived_at IS NULL
        FOR UPDATE OF seller
        """,
        (event.instance_key, event.sender_phone, event.group_jid),
    ).fetchone()
    if owner is None:
        return None
    instance_id, seller_id = owner
    group = db.execute(
        """
        SELECT id FROM management_groups
        WHERE instance_id = %s AND provider_group_id = %s AND archived_at IS NULL
            AND welcome_message_id IS DISTINCT FROM %s
            AND NOT EXISTS (
                SELECT 1 FROM contact_receipts
                WHERE seller_id = %s AND provider_message_id = %s
            )
        """,
        (instance_id, event.group_jid, event.message_id, seller_id, event.message_id),
    ).fetchone()
    return (instance_id, seller_id, group[0]) if group else None


def register_message(db: Connection, scope: tuple[UUID, UUID, UUID], message_id: str, *, event_type: str) -> UUID | None:
    row = db.execute(
        """
        INSERT INTO processed_events (instance_id, seller_id, group_id, event_type, dedupe_key)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (instance_id, event_type, dedupe_key) DO NOTHING RETURNING id
        """,
        (*scope, event_type, message_id),
    ).fetchone()
    return row[0] if row else None


def register_contact(db: Connection, seller_id: UUID, contact: Contact, delay_minutes: int) -> tuple[UUID, bool]:
    customer = db.execute(
        """
        INSERT INTO customers (seller_id, name, phone_e164) VALUES (%s, %s, %s)
        ON CONFLICT (seller_id, phone_e164) DO NOTHING RETURNING id
        """,
        (seller_id, contact.name, contact.phone),
    ).fetchone()
    if customer is None:
        # Use when the share reached the database, before it waited for a concurrent send or removal.
        current = db.execute(
            """
            SELECT customer.id, followup.id,
                CASE followup.state
                    WHEN 'sent' THEN NOT EXISTS (
                        SELECT 1 FROM message_logs attempt
                        WHERE attempt.followup_id = followup.id AND attempt.state = 'accepted'
                            AND GREATEST(attempt.completed_at, attempt.reconciled_at) > transaction_timestamp()
                    )
                    WHEN 'cancelled' THEN followup.cancel_requested_at <= transaction_timestamp()
                        AND EXISTS (
                            SELECT 1 FROM contact_receipts removal
                            WHERE removal.followup_id = followup.id AND removal.seller_id = followup.seller_id
                                AND removal.command_result = 'removed'
                        )
                        AND NOT EXISTS (
                            SELECT 1 FROM message_logs attempt
                            WHERE attempt.followup_id = followup.id AND attempt.state IN ('sending', 'uncertain', 'accepted')
                        )
                    ELSE false
                END AS can_schedule_again
            FROM customers AS customer
            JOIN followups AS followup ON followup.customer_id = customer.id AND followup.seller_id = customer.seller_id
            WHERE customer.seller_id = %s AND customer.phone_e164 = %s
            ORDER BY followup.reference DESC LIMIT 1
            """,
            (seller_id, contact.phone),
        ).fetchone()
        if current is None:
            raise RuntimeError("Missing contact follow-up data")
        customer_id, followup_id, can_schedule_again = current
        if not can_schedule_again:
            return followup_id, False
    else:
        (customer_id,) = customer

    (followup_id,) = db.execute(
        """
        INSERT INTO followups (seller_id, customer_id, due_at)
        VALUES (%s, %s, transaction_timestamp() + %s * interval '1 minute') RETURNING id
        """,
        (seller_id, customer_id, delay_minutes),
    ).fetchone()
    return followup_id, customer is not None


def queue_receipt(
    db: Connection, event_id: UUID, seller_id: UUID, followup_id: UUID | None, *,
    new_customer: bool = False, command_result: str | None = None,
) -> None:
    db.execute(
        "INSERT INTO contact_receipts (event_id, seller_id, followup_id, new_customer, command_result) "
        "VALUES (%s, %s, %s, %s, %s)",
        (event_id, seller_id, followup_id, new_customer, command_result),
    )


def reserve_receipt(db: Connection, event_id: UUID) -> UUID | None:
    row = db.execute(
        "UPDATE contact_receipts SET state = 'sending' WHERE event_id = %s AND state = 'pending' RETURNING seller_id",
        (event_id,),
    ).fetchone()
    return row[0] if row else None


def receipt_target(db: Connection, event_id: UUID) -> ReceiptTarget | None:
    row = db.execute(
        """
        SELECT instance.provider_instance_key, group_link.provider_group_id, customer.name,
            followup.state, followup.cancel_requested_at IS NOT NULL, receipt.command_result
        FROM contact_receipts AS receipt
        JOIN processed_events AS event ON event.id = receipt.event_id
        JOIN management_groups AS group_link ON group_link.id = event.group_id
        JOIN whatsapp_instances AS instance ON instance.id = event.instance_id
        LEFT JOIN followups AS followup ON followup.id = receipt.followup_id AND followup.seller_id = receipt.seller_id
        LEFT JOIN customers AS customer ON customer.id = followup.customer_id AND customer.seller_id = receipt.seller_id
        WHERE receipt.event_id = %s AND group_link.archived_at IS NULL AND group_link.provider_group_id IS NOT NULL
            AND event.event_type IN ('forwarded_contact', 'group_command')
        """,
        (event_id,),
    ).fetchone()
    return ReceiptTarget(*row) if row else None


def set_receipt_state(db: Connection, event_id: UUID, state: str, message_id: str | None = None) -> None:
    db.execute(
        "UPDATE contact_receipts SET state = %s, provider_message_id = %s WHERE event_id = %s",
        (state, message_id, event_id),
    )


def defer_receipt(db: Connection, event_id: UUID) -> None:
    db.execute(
        """
        UPDATE contact_receipts SET state = 'pending', next_attempt_at = now() + interval '1 minute'
        WHERE event_id = %s
        """,
        (event_id,),
    )


def review_interrupted_receipts(db: Connection) -> None:
    db.execute("UPDATE contact_receipts SET state = 'review' WHERE state = 'sending'")


def due_receipts(db: Connection, limit: int) -> list[UUID]:
    rows = db.execute(
        """
        SELECT event_id FROM contact_receipts WHERE state = 'pending' AND next_attempt_at <= now()
        ORDER BY next_attempt_at, event_id LIMIT %s
        """,
        (limit,),
    ).fetchall()
    return [event_id for (event_id,) in rows]
